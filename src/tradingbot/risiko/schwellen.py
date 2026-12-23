"""Schwellen, Meldungen und Anzeige der Risiko-Übersicht (docs/RISIKO_UEBERSICHT.md, Abschnitt 8; Schritt 5, Plan
freigegeben von Jakob 22.12.2026).

Alle Schwellen sind Hinweise ohne jede Wirkung: kein Veto, kein Zwangsverkauf, keine Sperre. Ausgewertet wird je Buch
und je Gesamtblock:

| Schwelle | Bücher | Grenze |
| --- | --- | --- |
| `var_nicht_berechenbar` | alle | VaR-Status „nicht berechenbar“ (auch: ganze Übersicht fehlgeschlagen) |
| `ersatz_anteil` | alle | Anteil mit Ersatzreihen > 25 % des Buchwerts (`var.ERSATZ_SCHWELLE`) |
| `var_10_99` | Core / Satellite | VaR(10 Tage, 99 %) > 15 % bzw. 10 % des Buchwerts |
| `einzelaktie` | Core / Satellite | eine Einzelaktie > 7,5 % bzw. 12,5 % des Buchwerts (Drift, `drift`) |
| `stress_mdd` | alle | maximaler Drawdown > 20 % in einem aussagekräftigen Stressszenario (A4) |

Blöcke haben keine Rolle und bekommen deshalb keine rollenabhängige Schwelle.

**Telegram** (`schwellen.telegram` in `config/risiko_uebersicht.yaml`): nur für Bücher, nur beim Wechsel von „unter“ auf
„über“ gegenüber dem letzten abgelegten Stand (ein früherer Lauf am selben Tag zählt als letzter Stand, damit ein zweiter
Lauf nicht doppelt meldet). Danach erst wieder, wenn der Wert zwischendurch unter die Schwelle gefallen ist. Für Tage
vor Schritt 5 (ohne Zeilen `schwelle:*`) wird der Stand aus `var_status` und `var_ersatz_anteil` gelesen. Probe und
Kopie senden nie (die Kurzfassung geht nur im echten Lauf hinaus). Die Texte enthalten keine Eurobeträge.

Ablage: Zeilen `schwelle:<name>` in `uebersicht.parquet` (wert 1 = über, 0 = unter, nan = nicht anwendbar; text = Messwert
und Grenze). Schlägt die ganze Übersicht fehl, steht für den Tag nur die Zeile `uebersicht_fehler` (buch „alle“).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from tradingbot.risiko import stress as rs, var as rv

VAR_NB, ERSATZ, VAR10, EINZELAKTIE, STRESS = "var_nicht_berechenbar", "ersatz_anteil", "var_10_99", "einzelaktie", "stress_mdd"
SCHWELLEN = (VAR_NB, ERSATZ, VAR10, EINZELAKTIE, STRESS)
FEHLER = "uebersicht_fehler"
ALLE = "alle"
NAMEN = {VAR_NB: "VaR nicht berechenbar", ERSATZ: "Ersatzanteil", VAR10: "VaR(10 T, 99 %)", EINZELAKTIE: "Einzelaktie",
         STRESS: "Stressverlust"}


@dataclass
class Befund:
    name: str                        # Buch oder Block
    art: str                         # buch | block
    schwelle: str
    ueber: bool | None               # None = nicht anwendbar (z. B. VaR nicht berechenbar)
    wert: float
    grenze: float
    text: str


def _proz(x) -> str:
    return "–" if x is None or not np.isfinite(x) else f"{x * 100:.1f} %".replace(".", ",")


def _eur(x) -> str:
    return "–" if x is None or not np.isfinite(x) else f"{x:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")


def _alle(u) -> list[tuple[str, str, object]]:
    return [*((n, "buch", b) for n, b in u.basen.items()), *((b.name, "block", b) for b in u.bloecke.values())]


def auswerten(u, konfig: dict) -> list[Befund]:
    """Alle Schwellen aus Abschnitt 8 für eine berechnete Übersicht (`uebersicht.Uebersicht`)."""
    sk, drift = konfig["schwellen"], konfig["drift"]
    erg: list[Befund] = []
    for name, art, b in _alle(u):
        v = u.var.get(name)
        berechenbar = v is not None and v.status != rv.NICHT_BERECHENBAR
        erg.append(Befund(name, art, VAR_NB, not berechenbar, float(not berechenbar), 1.0,
                          "VaR nicht berechenbar (Details im Bericht)" if not berechenbar else "VaR berechenbar"))
        if berechenbar:
            erg.append(Befund(name, art, ERSATZ, v.ersatz_anteil > rv.ERSATZ_SCHWELLE, v.ersatz_anteil, rv.ERSATZ_SCHWELLE,
                              f"Ersatzanteil {_proz(v.ersatz_anteil)} des Buchwerts (Grenze {_proz(rv.ERSATZ_SCHWELLE)}, VaR eingeschränkt)"))
        else:
            erg.append(Befund(name, art, ERSATZ, None, float("nan"), rv.ERSATZ_SCHWELLE, "Ersatzanteil nicht bestimmbar"))
        grenze = sk["var_10_99"].get(b.rolle or "")
        if grenze is not None:
            kz = v.kennzahlen.get((10, 0.99)) if berechenbar else None
            if kz is None or not b.wert_eur:
                erg.append(Befund(name, art, VAR10, None, float("nan"), grenze, "VaR(10 T, 99 %) nicht berechenbar"))
            else:
                a = kz["var"] / b.wert_eur
                erg.append(Befund(name, art, VAR10, a > grenze, a, grenze,
                                  f"VaR(10 T, 99 %) {_proz(a)} des Buchwerts (Grenze {_proz(grenze)}, {b.rolle})"))
        grenze = {"core": drift["core_einzelaktie"], "satellite": drift["satellite_einzelaktie"]}.get(b.rolle or "")
        if grenze is not None and b.wert_eur:
            anteile = {p.ticker: p.wert_eur / b.wert_eur for p in b.posten if p.zuordnung.art == "Einzelaktie"}
            hoch = {t: a for t, a in anteile.items() if a > grenze}
            groesste = max(anteile.values(), default=0.0)
            text = (f"Einzelaktie über {_proz(grenze)} ({b.rolle}; nur Hinweis, kein Zwangsverkauf): "
                    + ", ".join(f"{t} {_proz(a)}" for t, a in sorted(hoch.items(), key=lambda x: -x[1]))
                    if hoch else f"größte Einzelaktie {_proz(groesste)} (Grenze {_proz(grenze)})")
            erg.append(Befund(name, art, EINZELAKTIE, bool(hoch), groesste, grenze, text))
        grenze = sk["stress_mdd"]
        gueltig = [e for e in u.stress.get(name, []) if e.status not in (rs.NICHT_AUSSAGEKRAEFTIG, rs.NICHT_BERECHENBAR)
                   and np.isfinite(e.mdd_prozent)]
        if gueltig:
            e = min(gueltig, key=lambda x: x.mdd_prozent)
            erg.append(Befund(name, art, STRESS, -e.mdd_prozent > grenze, -e.mdd_prozent, grenze,
                              f"Stressverlust {e.szenario}: max. Drawdown {_proz(e.mdd_prozent)} (Grenze {_proz(grenze)})"))
        else:
            erg.append(Befund(name, art, STRESS, None, float("nan"), grenze, "kein aussagekräftiges Stressszenario"))
    return erg


def zeilen(befunde: list[Befund], stichtag) -> pd.DataFrame:
    """Zeilen `schwelle:<name>` für `uebersicht.parquet`."""
    tag = f"{pd.Timestamp(stichtag):%Y-%m-%d}"
    return pd.DataFrame([{"tag": tag, "buch": b.name, "art": b.art, "kennzahl": f"schwelle:{b.schwelle}",
                          "wert": float("nan") if b.ueber is None else float(b.ueber), "text": b.text} for b in befunde],
                        columns=["tag", "buch", "art", "kennzahl", "wert", "text"])


def fehler_zeilen(stichtag, fehler: BaseException) -> pd.DataFrame:
    tag = f"{pd.Timestamp(stichtag):%Y-%m-%d}"
    return pd.DataFrame([{"tag": tag, "buch": ALLE, "art": "lauf", "kennzahl": FEHLER, "wert": 1.0,
                          "text": f"{type(fehler).__name__}: {fehler}"}], columns=["tag", "buch", "art", "kennzahl", "wert", "text"])


def vorheriger_stand(ablage: pd.DataFrame | None, stichtag) -> pd.DataFrame | None:
    """Letzter abgelegter Stand vor diesem Lauf: ein früherer Lauf desselben Tags, sonst der letzte Tag davor."""
    if ablage is None or ablage.empty:
        return None
    tag = f"{pd.Timestamp(stichtag):%Y-%m-%d}"
    heute = ablage[ablage["tag"] == tag]
    if not heute.empty:
        return heute
    frueher = ablage[ablage["tag"] < tag]
    return None if frueher.empty else frueher[frueher["tag"] == frueher["tag"].max()]


def war_ueber(vorher: pd.DataFrame | None, buch: str, schwelle: str) -> bool:
    """Stand „über“ im letzten Stand; ohne Zeile `schwelle:*` (Tage vor Schritt 5) aus `var_status`/`var_ersatz_anteil`."""
    if vorher is None or vorher.empty:
        return False
    if schwelle == VAR_NB and (vorher["kennzahl"] == FEHLER).any():
        return True
    z = vorher[(vorher["buch"] == buch) & (vorher["kennzahl"] == f"schwelle:{schwelle}")]
    if not z.empty:
        return z["wert"].iloc[-1] == 1.0
    if schwelle == VAR_NB:
        z = vorher[(vorher["buch"] == buch) & (vorher["kennzahl"] == "var_status")]
        return not z.empty and z["text"].iloc[-1] == rv.NICHT_BERECHENBAR
    if schwelle == ERSATZ:
        z = vorher[(vorher["buch"] == buch) & (vorher["kennzahl"] == "var_ersatz_anteil")]
        return not z.empty and np.isfinite(z["wert"].iloc[-1]) and z["wert"].iloc[-1] > rv.ERSATZ_SCHWELLE
    return False


def telegram(befunde: list[Befund], vorher: pd.DataFrame | None, aktiv) -> list[str]:
    """Zeilen für die Kurzfassung (Telegram): Bücher, aktive Schwellen, Wechsel unter → über. Keine Eurobeträge."""
    return [f"⚠️ Risiko {b.name}: {b.text}" for b in befunde
            if b.art == "buch" and b.schwelle in set(aktiv) and b.ueber and not war_ueber(vorher, b.name, b.schwelle)]


def fehler_telegram(vorher: pd.DataFrame | None, aktiv, fehler: BaseException) -> list[str]:
    """Ganze Übersicht fehlgeschlagen: „VaR nicht berechenbar“, nur wenn der letzte Stand nicht schon ein Fehler war."""
    if VAR_NB not in set(aktiv) or (vorher is not None and (vorher["kennzahl"] == FEHLER).any()):
        return []
    return [f"⚠️ Risiko: VaR nicht berechenbar – Risiko-Übersicht fehlgeschlagen ({type(fehler).__name__}); Tageslauf lief weiter"]


# --- Anzeige (Oberfläche und Bericht) -----------------------------------------------------------------------------------
def kontrolle_stand(ablage: pd.DataFrame | None, buch: str) -> str:
    """VaR-Kontrolle seit dem ersten Lauf: Überschreitungen, gezählte und ausgeschlossene Tage (nur Anzeige)."""
    if ablage is None or ablage.empty:
        return "noch keine Werte"
    z = ablage[(ablage["buch"] == buch) & (ablage["kennzahl"] == "kontrolle_ueberschreitung")]
    if z.empty:
        return "noch keine Werte"
    gezaehlt = z["wert"].notna()
    return (f"seit {pd.Timestamp(z['tag'].min()):%d.%m.%Y}: {int((z['wert'] == 1.0).sum())} Überschreitung(en) des VaR(1 T, 99 %) "
            f"an {int(gezaehlt.sum())} gezählten Tagen, {int((~gezaehlt).sum())} Tage ausgeschlossen")


def _zeilen_fuer(u, name: str, b, befunde: list[Befund], aktiv, ablage, buch: bool) -> list[tuple[str, str]]:
    """Anzeigezeilen eines Buchs oder Blocks. Besteht der Bestand nur aus breiten Aktien-ETFs (Index-Buch), steht ein
    überschrittener Stressverlust als Zusatz in der Stress-Zeile statt als Hinweis (Jakob 23.12.2026; nur Anzeige,
    Schwelle, Ablage und Telegram unverändert)."""
    from tradingbot.risiko import klumpen

    index = bool(b.posten) and all(klumpen.ist_breiter_aktien_etf(p) for p in b.posten)

    v = u.var.get(name)
    zeilen: list[tuple[str, str]] = []
    if v is None or v.status == rv.NICHT_BERECHENBAR or not v.kennzahlen:
        zeilen.append(("Risiko", "VaR nicht berechenbar (Details im Bericht)"))
    else:
        k1, k10 = v.kennzahlen[(1, 0.95)], v.kennzahlen[(10, 0.99)]
        anteil = k10["var"] / b.wert_eur if b.wert_eur else float("nan")
        ersatz = f" · Ersatz {_proz(v.ersatz_anteil)}" if v.ersatz_anteil > 0 else ""
        zeilen.append(("Risiko", f"VaR 1 T 95 % {_eur(k1['var'])} · VaR 10 T 99 % {_eur(k10['var'])} ({_proz(anteil)}, unsicher) · "
                                 f"ES 10 T 99 % {_eur(k10['es'])} (unsicher) · Status {v.status}{ersatz}"))
    if b.vollstaendig:
        k = klumpen.kennzahlen(b)
        g = f"{k['groesste'][0]} {_proz(k['groesste'][1])}" if k["groesste"] else "keine Position"
        eff = "–" if not np.isfinite(k["effektive_titel"]) else f"{k['effektive_titel']:.1f}".replace(".", ",")
        if index and len(b.posten) == 1:
            eff += " (1 ETF, breit gestreut)"
        zeilen.append(("Klumpen", f"größte Position {g} · Top 5 {_proz(k['top5_anteil'])} · effektive Titel {eff} · "
                                  f"Kasse {_proz(k['kasse_anteil'])}"))
    stress = []
    for e in u.stress.get(name, []):
        if e.status in (rs.NICHT_AUSSAGEKRAEFTIG, rs.NICHT_BERECHENBAR):
            stress.append(f"{e.szenario} {e.status}")
        else:
            stress.append(f"{e.szenario} {_proz(e.mdd_prozent)}" + ("" if e.status == rs.OK else f" ({e.status})"))
    zusatz_stress = None
    if stress:
        text = "max. Drawdown " + ", ".join(stress) + " (2008 nur US-Index-Näherung, USD-Sicht)"
        if index:
            zusatz_stress = next((f for f in befunde if f.name == name and f.schwelle == STRESS and f.ueber), None)
        if zusatz_stress:
            text += f" – über Grenze {zusatz_stress.grenze * 100:.0f} %, bei Aktien-Index normal"
        zeilen.append(("Stress", text))
    if buch:
        zeilen.append(("VaR-Kontrolle", kontrolle_stand(ablage, name)))
    for f in befunde:
        if f.name == name and f.ueber and f is not zusatz_stress:
            art = "Telegram beim Wechsel" if buch and f.schwelle in set(aktiv) else "nur Anzeige"
            zeilen.append(("Hinweis", f"{f.text} [{art}]"))
    return zeilen


def anzeige(u, befunde: list[Befund], ablage: pd.DataFrame | None, aktiv) -> dict:
    """Zeilen für die Oberfläche: je Buch und „gesamt“ als (Blockname, Zeilen) für real und Skalierung, nie
    zusammengezählt."""
    buecher = {n: _zeilen_fuer(u, n, b, befunde, aktiv, ablage, True) for n, b in u.basen.items()}
    gesamt = [(b.name, _zeilen_fuer(u, b.name, b, befunde, aktiv, ablage, False)) for b in u.bloecke.values()]
    return {"stichtag": f"{u.stichtag:%d.%m.%Y}", "buecher": buecher, "gesamt": gesamt}


def berichtszeilen(befunde: list[Befund], meldungen: list[str]) -> list[str]:
    """Ergänzung zum Bericht: überschrittene Schwellen und Telegram-Zeilen dieses Laufs."""
    ueber = [f"  Schwelle {b.name}: {b.text}" for b in befunde if b.ueber]
    zeilen = ["  Schwellen (Abschnitt 8, nur Hinweis): " + ("keine überschritten" if not ueber else f"{len(ueber)} überschritten")]
    zeilen += ueber
    zeilen += [f"  Telegram: {m}" for m in meldungen]
    return zeilen
