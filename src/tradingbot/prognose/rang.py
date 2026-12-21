"""Standardisierung der Merkmale als Rang 0–1 je Stichtag (docs/PROGNOSE.md, Abschnitt 2.4) und Bau der Score-Tabelle.

    r = (Rang − 1) / (N − 1) ∈ [0, 1]

aufsteigend mit dem Wert, Gleichstand Durchschnittsrang, N = Titel des Modell-Universums mit Wert. Fehlender Wert:
r = 0,5 (neutral, wie im Gesamtscore). Bei N = 1 erhält der einzige Wert ebenfalls 0,5.
Annahmen: Der Rang ist rein ordinal, Ausreißer wirken daher nicht stärker als ihr Rangplatz.
Quelle: docs/PROGNOSE.md 2.4 (Vorab-Festlegung 15.12.2026); Perzentilrang wie in `gesamtscore` (wissen/01, Multiples).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from tradingbot.prognose.schnittstelle import SPALTEN


def rang_0_1(werte: pd.Series) -> pd.Series:
    """Rang (r − 1)/(N − 1) der vorhandenen Werte; fehlende bleiben NaN. N = 1 → 0,5."""
    vorhanden = werte.dropna()
    n = len(vorhanden)
    ergebnis = pd.Series(np.nan, index=werte.index, dtype=float)
    if n == 1:
        ergebnis.loc[vorhanden.index] = 0.5
    elif n > 1:
        ergebnis.loc[vorhanden.index] = (vorhanden.astype(float).rank(method="average") - 1.0) / (n - 1.0)
    return ergebnis


def score_tabelle(universum: dict, rohwerte: pd.DataFrame, *, merkmal: str, anlageklasse: str, engine_version: str,
                  fehlend: float = 0.5, verfuegbar_fehlend: dict | None = None) -> pd.DataFrame:
    """Baut die Tabelle der Schnittstelle (2.3) für ein Merkmal.

    `universum`: Stichtag → DataFrame mit Spalten `firma`, `ticker` (Modell-Universum des Stichtags; Ränge nur darin).
    `rohwerte`: Spalten `datum`, `firma`, `score`, `verfuegbar_ab`; Zeilen außerhalb des Universums werden ignoriert,
    NaN-Scores gelten als fehlend.
    `verfuegbar_fehlend`: Stichtag → `verfuegbar_ab` für Titel ohne Rohwert (Standard: der Stichtag selbst; ein
    fehlender Wert nutzt nichts nach dem Stichtag).
    """
    teile = []
    roh = rohwerte.copy()
    roh["datum"] = pd.to_datetime(roh["datum"])
    for tag, u in sorted(universum.items()):
        tag = pd.Timestamp(tag)
        t = u[["firma", "ticker"]].drop_duplicates("firma").copy()
        r = roh[roh["datum"] == tag].drop_duplicates("firma").set_index("firma")
        t["score"] = t["firma"].map(r["score"]).astype(float)
        t["verfuegbar_ab"] = pd.to_datetime(t["firma"].map(r["verfuegbar_ab"]))
        t["fehlt"] = t["score"].isna()
        t.loc[t["fehlt"], "verfuegbar_ab"] = pd.Timestamp((verfuegbar_fehlend or {}).get(tag, tag))
        t["rang"] = rang_0_1(t["score"]).fillna(fehlend)
        t["datum"] = tag
        teile.append(t)
    if not teile:
        return pd.DataFrame(columns=SPALTEN)
    tabelle = pd.concat(teile, ignore_index=True)
    tabelle["anlageklasse"] = anlageklasse
    tabelle["merkmal"] = merkmal
    tabelle["engine_version"] = engine_version
    return tabelle[SPALTEN]


def fehlend_je_stichtag(tabelle: pd.DataFrame) -> pd.DataFrame:
    """Abdeckung je Merkmal und Stichtag: Titel, davon fehlend, Anteil fehlend."""
    g = tabelle.groupby(["merkmal", "datum"])["fehlt"]
    return pd.DataFrame({"titel": g.size(), "fehlend": g.sum().astype(int), "anteil_fehlend": g.mean()}).reset_index()
