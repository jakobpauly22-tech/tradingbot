"""Gleichgewichtung des Universums als Vergleichsmaßstab, nur zur Information (docs/PROGNOSE.md, Nachtrag 21.12.2026 (2),
V3; docs/BETRIEB.md, Quartals-Review, Nachtrag 21.12.2026). Geht in kein Kriterium ein.

1. Fundamental-Backtest: alle bewertbaren Titel (nicht veraltet, **vor** Piotroski-, Altman- und Beneish-Filter) je
   Stichtag, gerechnet mit dem Rechenweg des Kontrollportfolios (`schatten.kontrollportfolio`).
2. Quartals-Review: Kauf und Halten gleicher Gewichte vom Schluss am Anfang A bis zum Schluss am Stichtag S, ohne Kosten,
   Dividenden zum Schluss des Ex-Tags wieder angelegt (Total-Return-Index), in EUR:
       R = Mittel_i [TRI_i(S) / TRI_i(A)] · FX(A) / FX(S) − 1,   FX = USD je EUR (EURUSD=X)
   Je Titel gilt der letzte Kurs bis einschließlich des Tags. Ohne Kurs bis A oder mit letztem Kurs vor dem letzten
   NYSE-Handelstag bis S: ausgelassen und gezählt; nichts wird geschätzt.
Quelle: wissen/02 (Rendite, Total Return); wissen/06, Abschnitt „Naive Diversifikation (1/n-Regel)“ (DeMiguel et al. 2009).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from tradingbot.kennzahlen.rendite import total_return_index


def ungefilterte_ranglisten(bewertbar: pd.DataFrame) -> dict[pd.Timestamp, pd.DataFrame]:
    """Stichtag → alle bewertbaren Titel (Spalten firma, ticker „CIK<nr>“), unabhängig vom Filter.

    `bewertbar`: zweiter Rückgabewert von `ranglisten_aus_scores` (nicht veraltet, mit Spalte `ausgeschlossen`)."""
    ergebnis = {}
    for tag, g in bewertbar.groupby("stichtag"):
        firmen = sorted({int(f) for f in g["firma"]})
        ergebnis[pd.Timestamp(tag)] = pd.DataFrame({"firma": firmen, "ticker": [f"CIK{f}" for f in firmen]})
    return ergebnis


def _bis(k: pd.DataFrame, tag) -> pd.DataFrame:
    return k[k.index <= pd.Timestamp(tag)]


def gleichgewicht_zeitraum(kurse: dict[str, pd.DataFrame | None], fx: pd.DataFrame | None, von, bis, letzter_handelstag) -> tuple[float, dict]:
    """(R, Zählung) der Gleichgewichtung von A = `von` bis S = `bis` (Formel im Modulkopf). Kurse in USD."""
    von, bis, letzter_handelstag = pd.Timestamp(von), pd.Timestamp(bis), pd.Timestamp(letzter_handelstag)
    if fx is None or _bis(fx, von).empty or _bis(fx, bis).empty:
        raise ValueError("Wechselkurs EURUSD=X fehlt am Anfang oder am Stichtag")
    faktoren, ohne_anfang, endet = [], [], []
    for s in sorted(kurse):
        k = kurse[s]
        k = None if k is None or len(k) == 0 else _bis(k.sort_index(), bis)
        if k is None or _bis(k, von).empty:
            ohne_anfang.append(s)
            continue
        if k.index.max() < letzter_handelstag:
            endet.append(s)
            continue
        tri = total_return_index(k.assign(dividende=k["dividende"].fillna(0.0)) if "dividende" in k.columns else k.assign(dividende=0.0))
        faktoren.append(float(tri.iloc[-1] / tri.loc[_bis(k, von).index.max()]))
    if not faktoren:
        raise ValueError("kein Titel mit Kursen am Anfang und am Stichtag")
    fx_a, fx_s = float(_bis(fx, von)["close"].iloc[-1]), float(_bis(fx, bis)["close"].iloc[-1])
    r = float(np.mean(faktoren)) * fx_a / fx_s - 1.0
    return r, {"titel": len(kurse), "verwendet": len(faktoren), "ohne_kurs_am_anfang": ohne_anfang, "kurs_endet_vor_s": endet,
               "fx_anfang": fx_a, "fx_stichtag": fx_s}
