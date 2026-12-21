"""Vorwärtsprotokoll der Prognose-Engine, Phase 1b (docs/PROGNOSE.md 2.9; Nachtrag 21.12.2026 (2), V1 und V2).

Reine Diagnose: kein Handel, keine Wirkung auf Bücher, Freigaben, Risk-Manager oder Journal. Ruft den eingefrorenen Code
von Version 1 (Merkmale aus Phase 1, Vorwärtsmodell aus dem gewerteten Lauf) nur auf und ändert ihn nicht.

Prognose je Monats-Stichtag t, **gerechnet nur aus dem Schnappschuss** (`betrieb/prognose_schnappschuss`):
- Modell-Universum: gefilterte Rangliste wie Buch A aus `bewertung.parquet` (nicht ausgeschlossen, mit Symbol;
  `gesamtscore` mit `konfig_variante(fundamental, "A")`).
- Sechs Merkmale nach 2.4 mit dem Code aus Phase 1 (`prognose/fundamental.py`, `prognose/kursmerkmale.py`), Signaltag = t,
  Größe = `marktwert_usd`, `verfuegbar_ab` der Fundamentalmerkmale = `bekannt_ab` (fehlt es: t, gezählt).
- p = σ(β₀ + Σ βₖ rₖ) mit dem eingefrorenen Vorwärtsmodell; k = (r_Q + r_B + r_Mom + r_Cross)/4, p_k = σ(a + b·k) mit der
  Platt-Kalibrierung von k aus derselben Datei; Grundrate aus derselben Datei; Rang von p und k = (r − 1)/(N − 1).

Label (V1, Änderung 1 Jakob 21.12.2026: exakt wie im Training, `prognose/ziel.label_faktor`):
    F = TRI(V)/TRI(e) · C(e)/O(e) · O(e')/C(V),   y = 1, wenn F > Median aller F des Stichtags
e = nächster NYSE-Handelstag nach t, e' = nächster NYSE-Handelstag nach dem dritten folgenden Monats-Stichtag.
Ausgeschiedener Titel (Reihe endet vor dem letzten NYSE-Handelstag vor e', Abgang belegt): F bis zum letzten Kurs L mal
(1 + Delisting-Rendite) nach `daten/delisting.py` (Übernahme 0 %, sonst −30 %). Kein Label nur, wenn auch das nicht
bestimmbar ist (keine Kurse, kein Eröffnungskurs an e, Datenlücke ohne belegten Abgang); gezählt je Grund.

Abspaltung im Horizont (G2, Nachtrag 21.12.2026 (3)): Für eine bestätigte Abspaltung (Liste `abspaltungen` in
config/prognose_vorwaerts.yaml) mit Ex-Tag in (e, e'] werden `faktor_roh` (Reihe wie geladen) und `faktor` (Tochterwert als
Ausschüttung am Ex-Tag ergänzt, wie `daten/sp500_nachbau.buche_abspaltungen`) gespeichert, dazu `y_roh` und die Markierung
`abspaltung`. Die Auswertung nutzt `faktor`/`y`. Führt die Reihe am Ex-Tag (±3 Handelstage) schon ein Ereignis, wird nichts
ergänzt (sonst doppelt), nur markiert.

Reservierung: Stichtage vor dem 01.10.2016 werden verweigert (Daten 2012–2016 für Version 2 reserviert).
Auswertung (V2) erst ab 12 Quartals-Stichtagen mit Label; vorher nur `zaehlung`.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from tradingbot.prognose.rang import rang_0_1

RESERVIERT_VOR = pd.Timestamp("2016-10-01")
MIN_QUARTALS_LABELS = 12
KOMBINATION = ["qualitaet", "bewertung", "momentum_12_1", "crossover_abstand"]
KEIN_LABEL = ("keine_kurse", "ohne_eroeffnung", "datenluecke")


class ReserviertFuerVersion2(RuntimeError):
    """Prognose-Daten vor dem 01.10.2016 werden nicht berechnet (reserviert für den Test von Version 2)."""


class AuswertungZuFrueh(RuntimeError):
    """Vor 12 Quartals-Stichtagen mit Label wird nichts ausgewertet (V2), nur gezählt."""


def pruefe_nicht_reserviert(tag) -> None:
    if pd.Timestamp(tag) < RESERVIERT_VOR:
        raise ReserviertFuerVersion2(f"Stichtag {pd.Timestamp(tag):%d.%m.%Y} vor dem 01.10.2016: reserviert für Version 2")


# --- Vorwärtsmodell ---------------------------------------------------------------------------------------------------
def _sha256(pfad: Path) -> str:
    h = hashlib.sha256()
    h.update(Path(pfad).read_bytes())
    return h.hexdigest()


def lade_vorwaertsmodell(lauf: Path, merkmale: list[str]) -> dict:
    """`vorwaertsmodell.json` des gewerteten Laufs, Prüfsumme gegen dessen Manifest; Namen müssen passen."""
    lauf = Path(lauf)
    manifest = json.loads((lauf / "manifest.json").read_text(encoding="utf-8"))
    erwartet = manifest["dateien"]["vorwaertsmodell.json"]
    ist = _sha256(lauf / "vorwaertsmodell.json")
    if ist != erwartet:
        raise ValueError(f"vorwaertsmodell.json: Prüfsumme weicht vom Manifest ab ({ist[:12]} statt {erwartet[:12]})")
    m = json.loads((lauf / "vorwaertsmodell.json").read_text(encoding="utf-8"))
    if list(m["modell"]["namen"]) != ["konstante", *merkmale]:
        raise ValueError(f"Vorwärtsmodell: Namen {m['modell']['namen']} passen nicht zu den Merkmalen {merkmale}")
    if list(m["kombination_k"]["namen"]) != ["konstante", "k"]:
        raise ValueError(f"Vorwärtsmodell: Kalibrierung k mit Namen {m['kombination_k']['namen']}")
    return {**m, "sha256": ist, "lauf": lauf.name}


def _sigmoid(z: np.ndarray) -> np.ndarray:
    from tradingbot.prognose.modell import sigmoid

    return sigmoid(np.asarray(z, dtype=float))


# --- Merkmale und Prognose aus dem Schnappschuss ----------------------------------------------------------------------
def kurse_je_symbol(kurse_lang: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Lange Kurstabelle des Schnappschusses (ticker, datum, Kursspalten) → Symbol → Tageskerzen."""
    ergebnis = {}
    for s, g in kurse_lang.groupby("ticker", sort=True):
        k = g.drop(columns=["ticker"]).set_index(pd.to_datetime(g["datum"]).dt.normalize()).drop(columns=["datum"]).sort_index()
        if "dividende" in k.columns:
            k["dividende"] = k["dividende"].fillna(0.0)
        ergebnis[str(s)] = k
    return ergebnis


def modell_universum(bewertung: pd.DataFrame, konfig_fundamental: dict) -> pd.DataFrame:
    """Gesamtscore-Rangliste A des gefilterten Universums wie Buch A (`engines.fundamental.aktuell.rangliste`)."""
    from tradingbot.engines.fundamental.aktuell import konfig_variante
    from tradingbot.engines.fundamental.gesamtscore import gesamtscore

    ausgeschlossen = bewertung["ausgeschlossen"].astype(bool)
    g = bewertung[~ausgeschlossen & bewertung["symbol"].notna()].copy()
    g["piotroski_filter"] = g["piotroski_filter"].astype(float)
    g["firma"] = g["firma"].astype(int)
    if g["firma"].duplicated().any():
        raise ValueError("Bewertung: Firma doppelt")
    return gesamtscore(g, konfig_variante(konfig_fundamental, "A")).reset_index(drop=True)


def merkmale_aus_schnappschuss(stichtag, bewertung: pd.DataFrame, kurse_lang: pd.DataFrame, *, konfig_prognose: dict,
                               konfig_fundamental: dict, konfig_technik: dict, versionen: dict[str, str]) -> tuple[pd.DataFrame, dict]:
    """Breite Tabelle je Titel (firma, ticker, roh_/r_/fehlt_/verfuegbar_ab_<merkmal>) und Zählung."""
    from tradingbot.prognose import fundamental as fa
    from tradingbot.prognose import kursmerkmale as km

    tag = pd.Timestamp(stichtag)
    pruefe_nicht_reserviert(tag)
    r = modell_universum(bewertung, konfig_fundamental)
    symbol = {int(f): str(s) for f, s in zip(r["firma"], r["symbol"])}
    zeilen = bewertung.assign(firma=bewertung["firma"].astype(int)).set_index("firma")
    bekannt = pd.to_datetime(zeilen["bekannt_ab"], errors="coerce") if "bekannt_ab" in zeilen.columns else pd.Series(pd.NaT, index=zeilen.index)
    schranke, ohne_bekannt = {}, 0
    for f in symbol:
        b = bekannt.get(f, pd.NaT)
        if pd.isna(b) or b > tag:
            schranke[(f, tag)] = tag
            ohne_bekannt += 1
        else:
            schranke[(f, tag)] = pd.Timestamp(b).normalize()
    bewertbar = pd.DataFrame({"stichtag": tag, "firma": list(symbol),
                              "marktwert": [float(zeilen.loc[f, "marktwert_usd"]) if pd.notna(zeilen.loc[f, "marktwert_usd"]) else np.nan
                                            for f in symbol]})
    ticker = lambda f, _t=None: symbol[int(f)]  # noqa: E731
    tabellen = fa.fundamental_merkmale({tag: r}, bewertbar, konfig_prognose, schranke=schranke,
                                       engine_version=versionen["fundamental"], ticker=ticker)
    universum = {tag: pd.DataFrame({"firma": list(symbol), "ticker": [symbol[f] for f in symbol]})}
    tabellen.update(km.kurs_merkmale(universum, kurse_je_symbol(kurse_lang), {tag: tag}, konfig_prognose, konfig_technik,
                                     versionen, schluessel=lambda f: symbol[int(f)]))
    breit = pd.DataFrame({"firma": list(symbol), "ticker": [symbol[f] for f in symbol]})
    for m in konfig_prognose["merkmale"]:
        t = tabellen[m][["firma", "score", "rang", "fehlt", "verfuegbar_ab"]].rename(
            columns={"score": f"roh_{m}", "rang": f"r_{m}", "fehlt": f"fehlt_{m}", "verfuegbar_ab": f"verfuegbar_ab_{m}"})
        breit = breit.merge(t, on="firma", how="left", validate="one_to_one")
    breit.insert(0, "datum", tag)
    zaehlung = {"titel": int(len(breit)), "ohne_bekannt_ab": ohne_bekannt,
                "fehlend": {m: int(breit[f"fehlt_{m}"].sum()) for m in konfig_prognose["merkmale"]}}
    return breit.sort_values("firma").reset_index(drop=True), zaehlung


def prognose_rechnen(breit: pd.DataFrame, modell: dict, merkmale: list[str]) -> pd.DataFrame:
    """p (Vorwärtsmodell), k, p_k (Platt aus dem gewerteten Lauf), Grundrate, Rang von p und k."""
    t = breit.copy()
    beta = np.asarray(modell["modell"]["beta"], dtype=float)
    x = t[[f"r_{m}" for m in merkmale]].to_numpy(dtype=float)
    if np.isnan(x).any():
        raise ValueError("Ränge fehlen (NaN) – Rang 0,5 für fehlende Werte erwartet")
    t["p_modell"] = _sigmoid(beta[0] + x @ beta[1:])
    t["k"] = t[[f"r_{m}" for m in KOMBINATION]].mean(axis=1)
    a, b = (float(v) for v in modell["kombination_k"]["beta"])
    t["p_k"] = _sigmoid(a + b * t["k"].to_numpy(dtype=float))
    t["p_grundrate"] = float(modell["grundrate"])
    t["rang_p"] = rang_0_1(t["p_modell"]).to_numpy()
    t["rang_k"] = rang_0_1(t["k"]).to_numpy()
    return t


# --- Termine und Label ---------------------------------------------------------------------------------------------
def naechster_nyse_tag(tag) -> date:
    from tradingbot.betrieb.kalender import ist_handelstag

    d = pd.Timestamp(tag).date() + timedelta(days=1)
    while not ist_handelstag("nyse", d):
        d += timedelta(days=1)
    return d


def vorheriger_nyse_tag(tag) -> date:
    from tradingbot.betrieb.kalender import ist_handelstag

    d = pd.Timestamp(tag).date() - timedelta(days=1)
    while not ist_handelstag("nyse", d):
        d -= timedelta(days=1)
    return d


def monatsstichtag_spaeter(stichtag, monate: int) -> date:
    """Monats-Stichtag (erster NYSE-Handelstag) `monate` Monate nach dem Monat von `stichtag`."""
    from tradingbot.betrieb.prognose_schnappschuss import monatsbeginn_stichtag

    t = pd.Timestamp(stichtag) + pd.DateOffset(months=monate)
    return monatsbeginn_stichtag(date(t.year, t.month, 1))


def label_termine(stichtag, horizont_monate: int = 3) -> tuple[date, date]:
    """(e, e'): Ausführung nach dem Stichtag und nach dem dritten folgenden Monats-Stichtag."""
    return naechster_nyse_tag(stichtag), naechster_nyse_tag(monatsstichtag_spaeter(stichtag, horizont_monate))


@dataclass
class Abgang:
    """Belegter Abgang eines Titels (wie `backtest.simulation.Delisting`: letzter_tag, rendite, grund)."""
    letzter_tag: pd.Timestamp
    rendite: float
    grund: str
    beleg: str = ""


def _normiert(k: pd.DataFrame | None) -> pd.DataFrame | None:
    if k is None or len(k) == 0:
        return None
    k = k.copy()
    if "datum" in k.columns:
        k = k.set_index("datum")
    idx = pd.DatetimeIndex(pd.to_datetime(k.index))
    k.index = (idx.tz_convert(None) if idx.tz is not None else idx).normalize()
    k = k[~k.index.duplicated(keep="last")].sort_index()
    if "dividende" not in k.columns:
        k["dividende"] = 0.0
    k["dividende"] = k["dividende"].fillna(0.0)
    return k


EREIGNIS_FENSTER = 3                   # Handelstage um den Ex-Tag, in denen ein Ereignis der Reihe als „schon bereinigt“ gilt


def abspaltungen_je_firma(eintraege: list[dict] | None) -> Callable:
    """`abspaltungen(firma, symbol)` → Liste der bestätigten Abspaltungen der Firma (config/prognose_vorwaerts.yaml,
    `abspaltungen`: firma (CIK), ticker, datum (Ex-Tag), kursfaktor, quelle). Ein Eintrag ohne Kursfaktor > 1 ist ein Fehler."""
    je: dict[int, list[dict]] = {}
    for e in eintraege or []:
        if not float(e.get("kursfaktor") or 0) > 1:
            raise ValueError(f"Abspaltung {e}: Kursfaktor fehlt oder ≤ 1")
        je.setdefault(int(e["firma"]), []).append(dict(e))
    return lambda firma, symbol: je.get(int(firma), [])


def _hat_ereignis(k: pd.DataFrame, tag: pd.Timestamp, fenster: int = EREIGNIS_FENSTER) -> bool:
    if "split" not in k.columns or k.empty:
        return False
    s = k["split"].fillna(0.0).astype(float)
    i = int(k.index.searchsorted(tag))
    teil = s.iloc[max(0, i - fenster):i + fenster + 1]
    return bool(((teil != 0.0) & (teil != 1.0)).any())


def labels_rechnen(prognose: pd.DataFrame, e, e2, *, kurse_quelle: Callable, abgang: Callable,
                   abspaltungen: Callable | None = None) -> pd.DataFrame:
    """Label je Titel der Prognose. `kurse_quelle(symbol, start, ende)` → Tageskerzen; `abgang(firma, symbol, letzter_tag, e2)`
    → `Abgang` oder None (kein belegter Abgang = Datenlücke); `abspaltungen(firma, symbol)` → bestätigte Abspaltungen (G2)."""
    from tradingbot.daten.sp500_nachbau import buche_abspaltungen
    from tradingbot.prognose.ziel import label_faktor

    e, e2 = pd.Timestamp(e), pd.Timestamp(e2)
    v_tag = pd.Timestamp(vorheriger_nyse_tag(e2))
    zeilen = []
    for _, z in prognose.iterrows():
        firma, symbol = int(z["firma"]), str(z["ticker"])
        zeile = {"datum": z["datum"], "firma": firma, "ticker": symbol, "ausfuehrung": e, "ausfuehrung_naechste": e2,
                 "faktor": np.nan, "faktor_roh": np.nan, "abspaltung": None, "ende_art": None, "letzter_kurstag": pd.NaT,
                 "abgang_grund": None, "abgang_beleg": None}
        k = _normiert(kurse_quelle(symbol, (e - pd.Timedelta(days=10)).date(), e2.date()))
        k = None if k is None else k.loc[:e2]
        if k is None or k.empty:
            zeile["ende_art"] = "keine_kurse"
            zeilen.append(zeile)
            continue
        zeile["letzter_kurstag"] = k.index.max()
        dl = None
        if k.index.max() < v_tag:
            dl = abgang(firma, symbol, k.index.max(), e2)
            if dl is None:
                zeile["ende_art"] = "datenluecke"
                zeilen.append(zeile)
                continue
            zeile["abgang_grund"], zeile["abgang_beleg"] = dl.grund, dl.beleg
        f, art = label_faktor(k, e, e2, e2, delisting=dl)
        zeile["faktor_roh"] = zeile["faktor"] = np.nan if f is None else f
        zeile["ende_art"] = art
        im_horizont = [a for a in (abspaltungen(firma, symbol) if abspaltungen else [])
                       if e < pd.Timestamp(str(a["datum"])) <= e2]
        if im_horizont:
            schon = [a for a in im_horizont if _hat_ereignis(k, pd.Timestamp(str(a["datum"])))]
            ergaenzen = [a for a in im_horizont if a not in schon]
            texte = [f"{pd.Timestamp(str(a['datum'])).date()} f={float(a['kursfaktor']):g} yahoo_ereignis ({a.get('quelle', '')})" for a in schon]
            texte += [f"{pd.Timestamp(str(a['datum'])).date()} f={float(a['kursfaktor']):g} ergaenzt ({a.get('quelle', '')})" for a in ergaenzen]
            zeile["abspaltung"] = "; ".join(texte)
            if ergaenzen and f is not None:
                f2, _ = label_faktor(buche_abspaltungen(k, [a | {"ticker": symbol} for a in ergaenzen]), e, e2, e2, delisting=dl)
                zeile["faktor"] = np.nan if f2 is None else f2
        zeilen.append(zeile)
    t = pd.DataFrame(zeilen)
    for spalte, ziel in (("faktor", ("median", "y")), ("faktor_roh", ("median_roh", "y_roh"))):
        mit = t[spalte].notna()
        median = float(t.loc[mit, spalte].median()) if mit.any() else np.nan
        t[ziel[0]] = median
        t[ziel[1]] = np.where(mit, (t[spalte] > median).astype(float), np.nan)
    return t


def _keine_einreichungen() -> pd.DataFrame:
    return pd.DataFrame({"datum": pd.to_datetime([]), "form": pd.Series([], dtype=object), "items": pd.Series([], dtype=object)})


def abgang_betrieb(universum: pd.DataFrame, konfig_fundamental: dict, *, submissions: Callable | None = None,
                   korrekturen: list[dict] | None = None) -> Callable:
    """`abgang`-Funktion für `labels_rechnen` aus dem Betriebsuniversum: belegt, wenn die Firma bis e' das Universum
    verlassen hat (alle Mitgliedschaften mit `bis` ≤ e'). Grund wie im Training (`delisting_grund_mit_korrektur`)."""
    from tradingbot.daten.delisting import delisting_grund_mit_korrektur, delisting_rendite, einreichungen

    def finde(firma: int, symbol: str, letzter_tag, e2) -> Abgang | None:
        z = universum[pd.to_numeric(universum["cik"], errors="coerce") == int(firma)]
        if z.empty:
            return None
        bis = pd.to_datetime(z["bis"])
        if bis.isna().any() or bis.max() > pd.Timestamp(e2):
            return None
        letzte = z.loc[bis.idxmax()]
        try:
            subs = submissions(int(firma)) if submissions is not None else None
            filings = einreichungen(subs) if subs else _keine_einreichungen()
        except Exception:  # noqa: BLE001 – wie im Backtest: ohne Einreichungen bleibt der Text, sonst „unbekannt“
            filings = _keine_einreichungen()
        grund, beleg = delisting_grund_mit_korrektur(symbol, filings, letzter_tag, letzte.get("grund_abgang"), korrekturen, cik=int(firma))
        return Abgang(pd.Timestamp(letzter_tag), delisting_rendite(grund, konfig_fundamental), grund, beleg)

    return finde


# --- Zählung und Auswertung (V2) -------------------------------------------------------------------------------------
def zaehlung(labels: dict[str, pd.DataFrame], quartalsstichtag: dict[str, bool]) -> dict:
    """Nur Zählung (vor dem Januar 2030 das Einzige, was angesehen wird): Stichtage, Titel, Labels, kein Label je Grund."""
    titel = sum(len(t) for t in labels.values())
    mit = sum(int(t["y"].notna().sum()) for t in labels.values())
    gruende = {g: sum(int((t["ende_art"] == g).sum()) for t in labels.values()) for g in KEIN_LABEL}
    return {"stichtage_mit_label": len(labels), "quartals_stichtage_mit_label": sum(bool(quartalsstichtag.get(s)) for s in labels),
            "titel": titel, "mit_label": mit, "kein_label": gruende}


def auswerten(daten: pd.DataFrame, quartalsstichtage: list, merkmale: list[str]) -> dict:
    """V2: Rang-IC je Merkmal, für k und p; Log-Loss von p und p_k gegen die Grundrate. Erst ab 12 Quartals-Stichtagen."""
    from tradingbot.prognose.auswertung import log_loss, rang_ic

    q = {pd.Timestamp(t) for t in quartalsstichtage}
    d = daten[daten["y"].notna()].copy()
    d["datum"] = pd.to_datetime(d["datum"])
    haupt = d[d["datum"].isin(q)]
    if haupt["datum"].nunique() < MIN_QUARTALS_LABELS:
        raise AuswertungZuFrueh(f"{haupt['datum'].nunique()} Quartals-Stichtage mit Label, Auswertung ab {MIN_QUARTALS_LABELS}")
    spalten = [f"r_{m}" for m in merkmale] + ["k", "p_modell"]
    ergebnis = {"haupt": {}, "monat": {}}
    for s in spalten:
        ergebnis["haupt"][s] = rang_ic(haupt, s)[1]
        z = rang_ic(d, s)[1]
        ergebnis["monat"][s] = {k: v for k, v in z.items() if k != "t_wert"}
    y = haupt["y"].to_numpy()
    ergebnis["log_loss"] = {s: log_loss(y, haupt[s].to_numpy()) for s in ("p_modell", "p_k", "p_grundrate")}
    return ergebnis
