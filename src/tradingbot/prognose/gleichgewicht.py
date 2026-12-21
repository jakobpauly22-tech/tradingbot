"""Gleichgewichtung des Modell-Universums als Vergleichsmaßstab der Prognose-Berichte, nur zur Information
(docs/PROGNOSE.md, Nachtrag 21.12.2026 (2), V3). Geht in kein Kriterium ein und ändert kein Urteil.

Je Stichtag t das Mittel der Label-Faktoren F aller Titel mit Label (Eröffnung am Ausführungstag e bis Eröffnung am
nächsten Ausführungstag e', Dividenden reinvestiert, USD, vor Kosten; `prognose/ziel.py`), verkettet:
    W = Π_t Mittel_i F_i,t,    Rendite p.a. = W^(365,25 / Tage) − 1,   Tage = letztes Label-Ende − erste Ausführung
Hälften wie Kriterium (b): Stichtage vor der Grenze (01.10.2021) bilden Hälfte 1 (bis zur Ausführung zum Grenz-Stichtag),
die übrigen Hälfte 2. Stichtage vor dem 01.10.2016 werden verweigert (für Version 2 reserviert).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from tradingbot.prognose.vorwaerts import pruefe_nicht_reserviert


def je_stichtag(daten: pd.DataFrame) -> pd.DataFrame:
    """(datum, ausfuehrung, label_ende, titel, mittel_faktor) aus einer Tabelle mit datum, faktor, y, ausfuehrung, label_ende."""
    d = daten[daten["y"].notna() & daten["faktor"].notna()].copy()
    d["datum"] = pd.to_datetime(d["datum"])
    for t in d["datum"].unique():
        pruefe_nicht_reserviert(t)
    g = d.groupby("datum")
    return pd.DataFrame({"ausfuehrung": pd.to_datetime(g["ausfuehrung"].min()), "label_ende": pd.to_datetime(g["label_ende"].max()),
                         "titel": g.size(), "mittel_faktor": g["faktor"].mean()}).reset_index().sort_values("datum")


def _p_a(t: pd.DataFrame) -> dict:
    w = float(np.prod(t["mittel_faktor"]))
    tage = (t["label_ende"].iloc[-1] - t["ausfuehrung"].iloc[0]).days
    return {"verkettet": w - 1.0, "p_a": w ** (365.25 / tage) - 1.0, "von": t["ausfuehrung"].iloc[0], "bis": t["label_ende"].iloc[-1],
            "stichtage": int(len(t))}


def gleichgewicht_label(daten: pd.DataFrame, grenze) -> dict:
    """Rendite der Gleichgewichtung ganz und je Hälfte."""
    t = je_stichtag(daten)
    g = pd.Timestamp(grenze)
    return {"ganz": _p_a(t), "haelfte_1": _p_a(t[t["datum"] < g]), "haelfte_2": _p_a(t[t["datum"] >= g]), "je_stichtag": t}
