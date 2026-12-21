"""Gesamtscore-Ranglisten je Stichtag aus dem Score-Cache (tools/auswertung_scores.py).

Bis 21.12.2026 stand die Funktion in tools/backtest_fundamental.py; sie ist unverändert hierher gezogen, damit auch die
Prognose-Engine (docs/PROGNOSE.md, Phase 1) dasselbe Modell-Universum wie Buch A nutzt. Das Werkzeug importiert sie von
hier.
"""
from __future__ import annotations

import pandas as pd

from tradingbot.engines.fundamental.filter import anwenden as filter_anwenden
from tradingbot.engines.fundamental.filter import piotroski_fuer_filter
from tradingbot.engines.fundamental.gesamtscore import gesamtscore


def _nn(x):
    return None if pd.isna(x) else x


def ranglisten_aus_scores(scores: pd.DataFrame, konfig: dict) -> tuple[dict, pd.DataFrame]:
    """Wendet die Filter mit dem aktuellen Code an und bildet je Stichtag die Gesamtscore-Rangliste."""
    b = scores[~scores["veraltet"].astype(bool)].copy()
    filt = []
    for r in b.itertuples():
        p = {"wert": _nn(r.piotroski), "wert_hochgerechnet": _nn(r.piotroski_hochgerechnet),
             "hochgerechnet": not pd.isna(r.piotroski_hochgerechnet), "anzahl_signale": r.piotroski_n}
        a = None if pd.isna(r.altman) else {"wert": r.altman, "zone": r.altman_zone}
        e = filter_anwenden(sic=int(r.sic), piotroski=p, altman=a, beneish={"wert": _nn(r.beneish)}, cfo_t=_nn(r.cfo_t), konfig=konfig)
        filt.append((e.ausgeschlossen, piotroski_fuer_filter(p), p["hochgerechnet"], any("Warnhinweis" in h for h in e.hinweise)))
    b["ausgeschlossen"], b["piotroski_filter"], b["piotroski_hoch"], b["z2_warnhinweis"] = zip(*filt)
    b["piotroski_filter"] = b["piotroski_filter"].astype(float)
    ranglisten = {}
    for tag, g in b[~b["ausgeschlossen"]].groupby("stichtag"):
        r = gesamtscore(g[["firma", "sic", "piotroski_filter", "accruals", "ep", "ebit_ev", "piotroski_hoch", "z2_warnhinweis"]], konfig)
        r["ticker"] = "CIK" + r["firma"].astype(str)
        ranglisten[pd.Timestamp(tag)] = r
    return ranglisten, b
