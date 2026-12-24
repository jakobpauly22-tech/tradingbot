"""Zählung für Prognose Version 2 (docs/PROGNOSE.md, E3, zweite Regel): Ist die ROIC am Stichtag berechenbar, und wenn nicht, warum?
Nur ein Wort je Firma-Stichtag, nie Beträge. Die ROIC selbst rechnet engines/fundamental/cashflow.py; ihr Wert wird sofort verworfen."""
from __future__ import annotations

import pandas as pd

from tradingbot.engines.fundamental import cashflow
from tradingbot.engines.fundamental.scores import _w

BERECHENBAR, KAPITAL, FEHLT, KEIN_ABSCHLUSS = "berechenbar", "Kapital nicht größer 0", "Angabe fehlt", "kein aktueller Abschluss"
PFLICHT = ("operatives_ergebnis", "eigenkapital", "langfristige_finanzschulden")


def lage(t: pd.DataFrame, info: dict, steuersatz: float) -> str:
    """Status der ROIC. `cashflow.roic` gibt None bei fehlender Angabe und bei investiertem Kapital nicht größer als 0; sind alle
    Pflichtangaben da, bleibt nur der zweite Grund."""
    if t.empty or info["veraltet"]:
        return KEIN_ABSCHLUSS
    if any(_w(t, n, 0) is None for n in PFLICHT):
        return FEHLT
    return KAPITAL if cashflow.roic(t, steuersatz) is None else BERECHENBAR


def quoten(zeilen: pd.DataFrame) -> pd.Series:
    """Anteil berechenbarer Firmen je Stichtag, Nenner alle Firmen des Stichtags (Spalten stichtag, lage)."""
    return zeilen["lage"].eq(BERECHENBAR).groupby(zeilen["stichtag"]).mean()
