"""Stresstests der Risiko-Übersicht (docs/RISIKO_UEBERSICHT.md, Abschnitt 7; Festlegungen Jakob 25.11.2026, Plan und
Annahmen A1–A9 freigegeben 30.11.2026). Reine Auswertung ohne Wirkung auf Vorschläge, Urteile, Freigaben, Orders oder
Journal; liest nur den Kurs-Cache des Betriebs, ohne Netz.

Methode (Quelle: wissen/04_Finanzielles_Risikomanagement.md, Abschnitt 3, Stresstests und historische Szenarien):
- Heutiger Bestand statisch auf ein festes historisches Fenster (Konfiguration `stress.szenarien`, alle vor dem Tresor).
- Wertpfad je Posten: Vᵢ(t) = Wertᵢ,EUR · Iᵢ(t) / Iᵢ(von), Iᵢ = Gesamtrendite-Index in EUR auf Xetra-Tagen
  (USD-Titel: I_USD / EURUSD, wie beim VaR, `risiko.var.reihe_fuer`). Fremdwährungskasse: EURUSD(von) / EURUSD(t);
  EUR-Kasse 0 %.
- Buch: V(t) = Buchwert + Σᵢ (Vᵢ(t) − Wertᵢ). Kennzahlen:
  GuV = V(bis) − V(von) in EUR und in % des Buchwerts;
  maximaler Drawdown = minₜ V(t) / maxₛ≤ₜ V(s) − 1 (mit Tag des Tiefs; EUR-Betrag am selben Tag);
  schlechtester 10-Tages-Verlust im Fenster = minₜ V(t+10) − V(t) (A3; direkt vergleichbar mit VaR/ES über 10 Tage).
- Reihen nach Abschnitt 6a (eigen → Vorgänger aus Tickerwechsel → Ersatz) über das Stressfenster. Szenario in
  USD-Sicht (2008, Variante b): US-Einzelaktien (eigen, Vorgänger, sonst `us_index`) und `us_titel` über `us_index`
  in USD ohne Währungseffekt, Kasse 0 %; alles Übrige ist Lücke.
- Lücke (A1): nie mit 0 % gerechnet, sondern in EUR und als Anteil am Buchwert ausgewiesen; Prozentwerte beziehen sich
  immer auf den ganzen Buchwert. Status: nicht berechenbar (Kurs fehlt) > nicht aussagekräftig (Lücke > 25 % des
  Buchwerts oder > 50 % des Positionswerts, also Buchwert ohne Kasse; Ergänzung Jakob 30.11.2026) >
  unvollständig (Lücke > 0) > eingeschränkt (Ersatz > 25 %) > ok.
- Gewinne werden nicht gekappt (A9). Sprünge über ±25 % je Tag werden nur gemeldet (A7).

Annahmen: keine Stops, Signale, Umschichtungen oder Rebalancing; keine Steuern, Gebühren, Spreads; Kasse 0 %;
Ersatz ohne Beta. Text für die Ausgabe: NICHT_ABGEBILDET.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from tradingbot.betrieb.kalender import ist_handelstag
from tradingbot.risiko import var as rv
from tradingbot.risiko.klumpen import Basis

TRESOR_AB = date(2025, 1, 1)
ZEHN_TAGE = 10
LUECKE_SCHWELLE = 0.25
LUECKE_SCHWELLE_POSITIONEN = 0.50                    # A1-Ergänzung (Jakob 30.11.2026): Lücke am Positionswert
SPRUNG_SCHWELLE = 0.25

OK, EINGESCHRAENKT, UNVOLLSTAENDIG = "ok", "eingeschränkt", "unvollständig"
NICHT_AUSSAGEKRAEFTIG, NICHT_BERECHENBAR = "nicht aussagekräftig", "nicht berechenbar"
LUECKE = "Lücke"

NICHT_ABGEBILDET = (
    "Nicht abgebildet: statischer Bestand von heute; keine Stops, Zeit-Stops, Signale, Umschichtungen oder Rebalancing; "
    "keine Käufe aus der Kasse; keine Steuern, Gebühren oder Spreads; keine Liquiditäts- oder Ausführungsprobleme; "
    "Kasse 0 %. Kurse auf Xetra-Tage vorgetragen (US-Schluss 22:00 gegen Xetra 17:30). Ersatzreihen ohne Beta.")
ZEILE_2008 = ("2008: nur US-Index-Näherung (_SP500TR, USD-Sicht). Bücher ohne US-Bezug nicht abbildbar. "
              "Keine Aussage über das Gesamtportfolio.")
KENNZEICHEN_USD = "USD-Sicht ohne Währungseffekt, überzeichnet für Euro-Anleger"


@dataclass(frozen=True)
class Szenario:
    name: str
    von: date
    bis: date
    sicht: str = "EUR"                                # EUR | USD (ohne Währungseffekt)
    begruendung: str = ""
    us_index: str | None = None                       # nur USD-Sicht: Näherungsreihe für US-Titel
    us_titel: tuple[str, ...] = ()                    # ETFs, die in der USD-Sicht über us_index laufen


def pruefe_szenario(sz: Szenario) -> None:
    """Fenster vor dem Tresor, von < bis, beide Xetra-Handelstage, Sicht bekannt."""
    if sz.bis >= TRESOR_AB:
        raise ValueError(f"Szenario {sz.name}: Fenster bis {sz.bis} reicht in den Tresor (ab {TRESOR_AB}) – verweigert")
    if sz.von >= sz.bis:
        raise ValueError(f"Szenario {sz.name}: von {sz.von} liegt nicht vor bis {sz.bis}")
    if sz.sicht not in ("EUR", "USD"):
        raise ValueError(f"Szenario {sz.name}: Sicht {sz.sicht!r} unbekannt")
    if sz.sicht == "USD" and not sz.us_index:
        raise ValueError(f"Szenario {sz.name}: USD-Sicht ohne us_index")
    for d in (sz.von, sz.bis):
        if not ist_handelstag("xetra", d):
            raise ValueError(f"Szenario {sz.name}: {d} ist kein Xetra-Handelstag")


def szenarien_aus_konfig(konfig: dict) -> list[Szenario]:
    """Szenarien aus config/risiko_uebersicht.yaml (`stress.szenarien`), geprüft."""
    erg = []
    for s in konfig["stress"]["szenarien"]:
        sz = Szenario(str(s["name"]), pd.Timestamp(str(s["von"])).date(), pd.Timestamp(str(s["bis"])).date(),
                      s.get("sicht", "EUR"), s.get("begruendung", ""), s.get("us_index"), tuple(s.get("us_titel") or ()))
        pruefe_szenario(sz)
        erg.append(sz)
    return erg


def fenster_tage(sz: Szenario) -> pd.DatetimeIndex:
    """Xetra-Handelstage von … bis (beide eingeschlossen)."""
    tage, d = [], sz.von
    while d <= sz.bis:
        if ist_handelstag("xetra", d):
            tage.append(d)
        d += timedelta(days=1)
    return pd.DatetimeIndex(tage)


@dataclass
class StressErgebnis:
    name: str
    szenario: str
    sicht: str
    status: str
    buchwert_eur: float
    guv_eur: float = float("nan")
    guv_prozent: float = float("nan")
    mdd_eur: float = float("nan")
    mdd_prozent: float = float("nan")
    tief_tag: pd.Timestamp | None = None
    schlechteste_10t_eur: float = float("nan")
    schlechteste_10t_prozent: float = float("nan")
    schlechteste_10t_ab: pd.Timestamp | None = None
    ersatz_anteil: float = 0.0
    luecke_eur: float = 0.0
    luecke_anteil: float = 0.0
    luecke_positionen_eur: float = 0.0                   # Lücke nur aus Titeln (ohne Fremdwährungskasse)
    luecke_anteil_positionen: float = float("nan")       # Lücke der Titel / Positionswert (Buchwert ohne Kasse)
    vergleich: dict = field(default_factory=dict)        # VaR/ES (10 Tage, 99 %) und Verhältnisse
    posten: pd.DataFrame | None = None                   # je Posten: Quelle, Kurse, Renditen, GuV (CSV)
    pfad: pd.DataFrame | None = None                     # je Tag: GuV je Posten, Wert, Spitze, Drawdown (CSV)
    hinweise: list[str] = field(default_factory=list)


def _reihe_usd(p, sz: Szenario, kurse, tage, vorgaenger) -> tuple[pd.Series | None, rv.Reihenquelle]:
    """USD-Sicht (2008, Variante b): US-Einzelaktie eigen → Vorgänger → us_index; us_titel → us_index; sonst Lücke."""
    t, z = p.ticker, p.zuordnung
    einzelaktie_us = z.art == "Einzelaktie" and z.waehrung_notierung == "USD"
    if not einzelaktie_us and t not in sz.us_titel:
        return None, rv.Reihenquelle(t, None, None, f"{t}: {sz.name} nicht abbildbar (ohne US-Bezug) – Lücke")
    if einzelaktie_us:
        eigen = rv.gesamtrendite_index(kurse(t), tage)
        if eigen is not None:
            return eigen, rv.Reihenquelle(t, rv.EIGEN, t)
        if t in vorgaenger:
            alt, tag = vorgaenger[t]
            idx = rv.vorgaenger_index(kurse(alt), kurse(t), tag, tage)
            if idx is not None:
                return idx, rv.Reihenquelle(t, rv.VORGAENGER, f"{alt} bis {pd.Timestamp(tag):%d.%m.%Y}, dann {t}")
    idx = rv.gesamtrendite_index(kurse(sz.us_index), tage)
    if idx is None:
        return None, rv.Reihenquelle(t, None, None, f"{t}: {sz.us_index} fehlt im Kurs-Cache oder deckt {sz.name} nicht ab – Lücke")
    zusatz = "" if einzelaktie_us or z.land == "USA" else f" – Näherung: {z.land} über USA"
    return idx, rv.Reihenquelle(t, rv.ERSATZ, sz.us_index, f"{t}: {sz.name} über {sz.us_index} (USD){zusatz}")


def _schluss(kurse, ticker: str | None, tage) -> pd.Series | None:
    if not ticker:
        return None
    df = kurse(ticker)
    if df is None or df.empty or "close" not in df:
        return None
    return rv._auf_tage(df["close"].copy(), tage)


def stress(basis: Basis, sz: Szenario, kurse, *, etfs: dict, vorgaenger: dict | None = None, var_erg=None,
           luecke_schwelle: float = LUECKE_SCHWELLE, luecke_schwelle_positionen: float = LUECKE_SCHWELLE_POSITIONEN,
           sprung_schwelle: float = SPRUNG_SCHWELLE,
           titel_hinweise: dict | None = None) -> StressErgebnis:
    """Stresstest eines Buchs oder Gesamtblocks für ein Szenario. `kurse(ticker) -> DataFrame | None` (close, dividende).
    `var_erg`: VaR-Ergebnis derselben Basis (Schritt 2) für den Vergleich."""
    vorgaenger = vorgaenger or {}
    titel_hinweise = titel_hinweise or {}
    erg = StressErgebnis(basis.name, sz.name, sz.sicht, OK, basis.wert_eur, hinweise=list(basis.hinweise))
    if sz.sicht == "USD":
        erg.hinweise.append(f"{basis.name}: {sz.name} {KENNZEICHEN_USD}")
    if not basis.vollstaendig:
        erg.status = NICHT_BERECHENBAR
        erg.hinweise.append(f"{basis.name}: Bewertungsbasis unvollständig (Kurs fehlt) – Stresstest {sz.name} nicht berechenbar")
        return erg
    tage = fenster_tage(sz)
    fremd_kasse = {w: b for w, b in basis.kasse_je_waehrung.items() if w != "EUR" and abs(b) > 1e-9}
    waehrungen = {p.zuordnung.waehrung_notierung or "EUR" for p in basis.posten} | set(fremd_kasse)
    fx_reihen = rv.fx_reihen_laden(kurse, tage, waehrungen) if sz.sicht == "EUR" else {}
    fx_usd = fx_reihen.get("USD")

    werte: dict[str, float] = {}
    reihen: dict[str, pd.Series] = {}
    zeilen: list[dict] = []
    for p in basis.posten:
        if abs(p.wert_eur) < 1e-12:
            continue
        if sz.sicht == "USD":
            reihe, q = _reihe_usd(p, sz, kurse, tage, vorgaenger)
        else:
            reihe, q = rv.reihe_fuer(p.ticker, p.zuordnung, kurse, tage, fx_reihen, etfs, vorgaenger)
        hinweis = q.hinweis
        if q.quelle == rv.ERSATZ and q.genutzt == rv.ERSATZ_EINZELAKTIE and p.ticker in titel_hinweise:   # A8: Ersatz IUSA.DE
            hinweis = (hinweis + " | " if hinweis else "") + titel_hinweise[p.ticker]
        if hinweis:
            erg.hinweise.append(f"{basis.name}: {hinweis}")
        waehrung = p.zuordnung.waehrung_notierung or "EUR"
        z = {"posten": p.ticker, "buecher": ",".join(p.buecher), "stueck": p.stueck, "kurs_eur_stichtag": p.kurs_eur,
             "wert_eur": p.wert_eur, "quelle": q.quelle or LUECKE, "genutzt": q.genutzt or "", "waehrung": waehrung}
        if reihe is None:
            erg.luecke_eur += p.wert_eur
            erg.luecke_positionen_eur += p.wert_eur
            zeilen.append({**z, "rendite": np.nan, "guv_eur": np.nan, "hinweis": hinweis})
            continue
        werte[p.ticker], reihen[p.ticker] = p.wert_eur, reihe
        einzeln = q.genutzt if q.quelle in (rv.EIGEN, rv.ERSATZ) else None
        schluss = _schluss(kurse, einzeln, tage)
        tri = rv.gesamtrendite_index(kurse(einzeln), tage) if einzeln else None
        mit_fx = sz.sicht == "EUR" and q.quelle != rv.ERSATZ and waehrung != "EUR" and fx_usd is not None
        zeilen.append({**z, "schluss_von": schluss.iloc[0] if schluss is not None else np.nan,
                       "schluss_bis": schluss.iloc[-1] if schluss is not None else np.nan,
                       "index_von": tri.iloc[0] if tri is not None else np.nan, "index_bis": tri.iloc[-1] if tri is not None else np.nan,
                       "eurusd_von": fx_usd.iloc[0] if mit_fx else np.nan, "eurusd_bis": fx_usd.iloc[-1] if mit_fx else np.nan,
                       "rendite": reihe.iloc[-1] / reihe.iloc[0] - 1.0, "guv_eur": p.wert_eur * (reihe.iloc[-1] / reihe.iloc[0] - 1.0),
                       "hinweis": hinweis})
    for w, betrag in fremd_kasse.items():
        name = f"Kasse {w}"
        wert = betrag / basis.fx[w] if basis.fx.get(w) else np.nan
        z = {"posten": name, "buecher": ",".join(basis.buecher), "stueck": betrag, "kurs_eur_stichtag": np.nan,
             "wert_eur": wert, "waehrung": w}
        if sz.sicht == "USD":
            zeilen.append({**z, "quelle": "0 % (USD-Sicht)", "genutzt": "", "rendite": 0.0, "guv_eur": 0.0,
                           "hinweis": f"{name}: {KENNZEICHEN_USD}, Kasse 0 %"})
            continue
        fx = fx_reihen.get(w)
        if fx is None or not np.isfinite(wert):
            erg.luecke_eur += 0.0 if not np.isfinite(wert) else wert
            erg.hinweise.append(f"{basis.name}: keine Kursreihe für {w} im Fenster {sz.name} – {name} als Lücke")
            zeilen.append({**z, "quelle": LUECKE, "genutzt": "", "rendite": np.nan, "guv_eur": np.nan, "hinweis": "keine Kursreihe"})
            continue
        werte[name], reihen[name] = wert, 1.0 / fx
        r = fx.iloc[0] / fx.iloc[-1] - 1.0
        zeilen.append({**z, "quelle": "Wechselkurs", "genutzt": rv.FX_TICKER.get(w, ""), "eurusd_von": fx.iloc[0],
                       "eurusd_bis": fx.iloc[-1], "rendite": r, "guv_eur": wert * r, "hinweis": ""})
    erg.posten = pd.DataFrame(zeilen)

    # Sprünge (A7): nur Meldung
    for n, r in reihen.items():
        tagesrendite = r.pct_change().iloc[1:]
        for d, x in tagesrendite[tagesrendite.abs() > sprung_schwelle].items():
            erg.hinweise.append(f"{basis.name}: {n} Tagesrendite {x:+.1%} am {d:%d.%m.%Y} im Fenster {sz.name} – prüfen (nichts korrigiert)")

    wert_buch = basis.wert_eur
    guv_pfad = pd.DataFrame({n: werte[n] * (r / r.iloc[0] - 1.0) for n, r in reihen.items()}, index=tage)
    summe = guv_pfad.sum(axis=1) if not guv_pfad.empty else pd.Series(0.0, index=tage)
    v = wert_buch + summe
    spitze = v.cummax()
    dd = v / spitze - 1.0
    tief = dd.idxmin()
    erg.guv_eur = float(summe.iloc[-1])
    erg.mdd_prozent = float(dd.loc[tief])
    erg.mdd_eur = float(v.loc[tief] - spitze.loc[tief])
    erg.tief_tag = tief
    if len(v) > ZEHN_TAGE:
        d10 = v.iloc[ZEHN_TAGE:].to_numpy() - v.iloc[:-ZEHN_TAGE].to_numpy()
        i = int(np.argmin(d10))
        erg.schlechteste_10t_eur, erg.schlechteste_10t_ab = float(d10[i]), v.index[i]
    if wert_buch > 0:
        erg.guv_prozent = erg.guv_eur / wert_buch
        erg.schlechteste_10t_prozent = erg.schlechteste_10t_eur / wert_buch
        erg.ersatz_anteil = sum(werte[t] for t in werte if _quelle(erg.posten, t) == rv.ERSATZ) / wert_buch
        erg.luecke_anteil = erg.luecke_eur / wert_buch
    if basis.positionen_eur > 0:
        erg.luecke_anteil_positionen = erg.luecke_positionen_eur / basis.positionen_eur
    erg.pfad = guv_pfad.assign(wert_eur=v, spitze_eur=spitze, drawdown=dd)
    erg.pfad.index.name = "tag"

    if erg.luecke_anteil > luecke_schwelle:
        erg.status = NICHT_AUSSAGEKRAEFTIG
        erg.hinweise.append(f"{basis.name}: {sz.name} Lücke {erg.luecke_anteil:.1%} des Buchwerts – nicht aussagekräftig")
    elif erg.luecke_anteil_positionen > luecke_schwelle_positionen:
        erg.status = NICHT_AUSSAGEKRAEFTIG
        erg.hinweise.append(f"{basis.name}: {sz.name} Positionen {erg.luecke_anteil_positionen:.0%} Lücke – nicht aussagekräftig")
    elif erg.luecke_eur > 1e-9:
        erg.status = UNVOLLSTAENDIG
        erg.hinweise.append(f"{basis.name}: {sz.name} Lücke {erg.luecke_anteil:.1%} des Buchwerts nicht gerechnet – unvollständig")
    elif erg.ersatz_anteil > rv.ERSATZ_SCHWELLE:
        erg.status = EINGESCHRAENKT
        erg.hinweise.append(f"{basis.name}: {sz.name} {erg.ersatz_anteil:.1%} des Werts mit Ersatzreihen – eingeschränkt")
    erg.vergleich = vergleich_var(erg, var_erg)
    return erg


def _quelle(posten: pd.DataFrame, ticker: str) -> str | None:
    z = posten[posten["posten"] == ticker]
    return None if z.empty else z["quelle"].iloc[0]


def vergleich_var(erg: StressErgebnis, var_erg) -> dict:
    """Vergleich mit VaR/ES (10 Tage, 99 %) aus Schritt 2: Verluste als Vielfaches (positiv = Verlust)."""
    if var_erg is None or (10, 0.99) not in getattr(var_erg, "kennzahlen", {}):
        return {}
    k = var_erg.kennzahlen[(10, 0.99)]
    var10, es10 = float(k["var"]), float(k["es"])

    def faktor(verlust_eur, nenner):
        return -verlust_eur / nenner if nenner > 0 and np.isfinite(verlust_eur) else float("nan")
    return {"var_10_99_eur": var10, "es_10_99_eur": es10, "var_status": var_erg.status,
            "guv_zu_es": faktor(erg.guv_eur, es10), "mdd_zu_es": faktor(erg.mdd_eur, es10),
            "schlechteste_10t_zu_var": faktor(erg.schlechteste_10t_eur, var10),
            "schlechteste_10t_zu_es": faktor(erg.schlechteste_10t_eur, es10)}


# --- Ablage (Format für Schritt 4) ----------------------------------------------------------------------------------
KENNZAHLEN = ("buchwert_eur", "guv_eur", "guv_prozent", "mdd_eur", "mdd_prozent", "schlechteste_10t_eur",
              "schlechteste_10t_prozent", "ersatz_anteil", "luecke_eur", "luecke_anteil",
              "luecke_anteil_positionen", "var_10_99_eur", "es_10_99_eur")


def zeilen(stichtag, ergebnisse: list[StressErgebnis]) -> pd.DataFrame:
    """Lang-Format für `daten/betrieb/risiko/stress.parquet`: eine Zeile je Stichtag × Buch/Block × Szenario × Kennzahl."""
    tag = pd.Timestamp(stichtag).strftime("%Y-%m-%d")
    out = []
    for e in ergebnisse:
        for k in KENNZAHLEN:
            wert = e.vergleich.get(k, float("nan")) if k in ("var_10_99_eur", "es_10_99_eur") else getattr(e, k)
            out.append({"tag": tag, "buch": e.name, "szenario": e.szenario, "sicht": e.sicht, "status": e.status,
                        "kennzahl": k, "wert": float(wert),
                        "tief_tag": e.tief_tag.strftime("%Y-%m-%d") if e.tief_tag is not None else None})
    return pd.DataFrame(out, columns=["tag", "buch", "szenario", "sicht", "status", "kennzahl", "wert", "tief_tag"])


def speichern(df: pd.DataFrame, pfad: Path) -> Path:
    """Schreibt die Zeilen eines Stichtags; vorhandene Zeilen desselben Tags werden ersetzt, andere Tage bleiben.
    Probe: lesen über `lesepfad`, schreiben nur über `schreibpfad` (Schicht). Atomar (temporäre Datei, dann ersetzen)."""
    from tradingbot.daten.schicht import lesepfad, schreibpfad

    quelle = lesepfad(Path(pfad))
    if quelle.exists():
        alt = pd.read_parquet(quelle)
        df = pd.concat([alt[~alt["tag"].isin(set(df["tag"]))], df], ignore_index=True)
    ziel = schreibpfad(Path(pfad))
    ziel.parent.mkdir(parents=True, exist_ok=True)
    temp = ziel.with_name(ziel.name + ".neu")
    df.to_parquet(temp, index=False)
    os.replace(temp, ziel)
    return ziel
