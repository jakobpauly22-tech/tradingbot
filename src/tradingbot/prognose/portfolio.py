"""Portfolio-Teil der Prognose-Prüfung (docs/PROGNOSE.md 2.5, 2.6 Nr. 4, 2.8 b/c; Nachtrag 21.12.2026, B und C).

- Top-20-Portfolio: Auswahlregel von Buch A (`schatten.FundamentalSchatten`: 20 Titel, Puffer 30, Branchenobergrenze,
  Drift-Band) mit Rangliste nach p (absteigend, Gleichstand: kleinere Firma-ID zuerst), Simulator nach Kosten wie Buch A.
- Vergleichsportfolio (Zwilling): dieselbe Regel mit Rangliste nach der gleichgewichteten Kombination k (nicht nach der
  Platt-Wahrscheinlichkeit, die bei negativer Steigung die Reihenfolge umkehren würde).
- Rendite p.a. (`kennzahlen.performance.kennzahlen`, Spalte cagr) nach Kosten, vor Steuern; Hälften getrennt am Schluss
  des Ausführungstags zum Stichtag 01.10.2021 (Hälfte 1 bis einschließlich, Hälfte 2 ab diesem Tag).
- (b): Top 20 > Vergleichsportfolio in beiden Hälften; (c): Top 20 ≥ S&P 500 ohne Finanzwerte (EUR), ganzer Zeitraum.
"""
from __future__ import annotations

import pandas as pd

from tradingbot.kennzahlen.performance import kennzahlen


def ranglisten_nach(vorhersagen: pd.DataFrame, spalte: str, sic: dict) -> dict:
    """Stichtag → Rangliste (firma, ticker „CIK<nr>“, sic, score) nach `spalte` absteigend für `FundamentalSchatten`.
    `sic`: (Stichtag, firma) → SIC am Stichtag."""
    ergebnis = {}
    for tag, g in vorhersagen.groupby("datum"):
        tag = pd.Timestamp(tag)
        r = g[["firma", spalte]].rename(columns={spalte: "score"}).copy()
        r["firma"] = r["firma"].astype(int)
        r["sic"] = [int(sic[(tag, f)]) for f in r["firma"]]
        r["ticker"] = "CIK" + r["firma"].astype(str)
        ergebnis[tag] = r.sort_values(["score", "firma"], ascending=[False, True]).reset_index(drop=True)
    return ergebnis


def cagr(wert: pd.Series) -> float:
    return float(kennzahlen(wert.dropna())["cagr"])


def renditen_je_haelfte(wert: pd.Series, grenze) -> dict:
    """Rendite p.a. ganz, Hälfte 1 (bis einschließlich `grenze`) und Hälfte 2 (ab `grenze`)."""
    grenze = pd.Timestamp(grenze)
    wert = wert.dropna()
    return {"ganz": cagr(wert), "haelfte_1": cagr(wert.loc[:grenze]), "haelfte_2": cagr(wert.loc[grenze:])}


def kriterien_b_c(top: dict, vergleich: dict, index: dict) -> dict:
    """(b) Top > Vergleich in beiden Hälften; (c) Top ≥ Index über den ganzen Zeitraum."""
    b = top["haelfte_1"] > vergleich["haelfte_1"] and top["haelfte_2"] > vergleich["haelfte_2"]
    c = top["ganz"] >= index["ganz"]
    return {"b": bool(b), "c": bool(c)}
