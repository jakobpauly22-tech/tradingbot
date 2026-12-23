"""Vorabrechnung für die Anzeige von Free Cash Flow, Gross Profitability und ROIC und DCF (docs/OBERFLAECHE.md, Teil 3).

Aufruf über tools/cashflow_anzeige.py. Marktwert, Kurs und SIC kommen aus der Fundamental-Bewertung des Betriebs, die Branchengruppe aus
derselben Rangliste wie der bisherige Industry Median. Je Firma ist immer nur eine SEC-Tabelle im Speicher. Kein Kursabruf."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import pandas as pd

from tradingbot.engines.fundamental import cashflow as cf
from tradingbot.engines.fundamental.multiples import sic_division

VERSION = 2
VERGLICHEN = ("fcf_yield", "fcf_margin", "gross_profitability", "roic")


def gruppe(sic, gruppen: set[str]) -> str:
    """Branchengruppe wie `gesamtscore.vergleichsgruppe`; Firmen außerhalb der Rangliste bekommen die Gruppe, die es dort gibt."""
    name = f"SIC {int(sic) // 100:02d}"
    return name if name in gruppen else f"Division {sic_division(int(sic))}"


def mediane(werte: pd.DataFrame, min_werte: int) -> dict[str, dict]:
    """Je Gruppe und Kennzahl der Median und die Zahl der Werte; None unter `min_werte`. `werte`: nur Firmen der Rangliste."""
    aus: dict[str, dict] = {}
    for g, z in werte.groupby("gruppe"):
        spalten = {s: z[s].astype(float).dropna() for s in VERGLICHEN}
        aus[g] = {s: {"median": float(x.median()) if len(x) >= min_werte else None, "n": len(x)} for s, x in spalten.items()}
    return aus


def dcf_firma(z: dict, t: pd.DataFrame, werte: dict, beta: float | None, rf: float, grund: dict, regeln: dict) -> dict:
    """DCF einer Firma aus derselben Tabelle wie die Kennzahlen; `t` mit bis zu `umsatz_jahre` + 1 Geschäftsjahren."""
    from tradingbot.engines.fundamental.dcf import spanne
    from tradingbot.engines.fundamental.scores import _w

    return spanne(fcf=werte["fcf"], umsatz=[_w(t, "umsatz", j) for j in range(regeln["umsatz_jahre"] + 1)], marktwert=werte["marktwert"], kurs=float(z["schluss_usd"]),
                  beta=beta, rf=rf, grund=grund, regeln=regeln)


def _sauber(x):
    """JSON kennt kein NaN: None. Zeitstempel als Datum."""
    if isinstance(x, dict):
        return {str(k): _sauber(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_sauber(v) for v in x]
    if isinstance(x, pd.Timestamp):
        return str(x.date())
    if x is None or x is pd.NaT or (isinstance(x, float) and not math.isfinite(x)):
        return None
    return x.item() if hasattr(x, "item") else x


def rechnen(bewertung: pd.DataFrame, rangliste: pd.DataFrame, abschluss_fn, begriffe: dict, stichtag, *, min_werte: int = 5, dcf_fn=None) -> dict:
    """Ablage für die Seite. `abschluss_fn(firma) -> (Tabelle, Info)`; `dcf_fn(zeile, Tabelle, Werte) -> dict` liefert die DCF."""
    gruppen, zeilen = set(rangliste["gruppe"]), {}
    for z in bewertung[bewertung["symbol"].notna()].to_dict("records"):
        mw = None if pd.isna(z["marktwert_usd"]) else float(z["marktwert_usd"])
        t, info = abschluss_fn(z["firma"])
        if t.empty or info["veraltet"]:
            continue
        zeilen[z["symbol"]] = {**cf.kennzahlen_firma(t, mw, begriffe), "marktwert": mw, "kurs": z["schluss_usd"], "kursdatum": pd.Timestamp(z["kursdatum"]),
                               "abschluss": info["ende_t"], "gruppe": gruppe(z["sic"], gruppen)}
        zeilen[z["symbol"]]["dcf"] = dcf_fn(z, t, zeilen[z["symbol"]]) if dcf_fn else None
    vergleich = pd.DataFrame.from_dict({s: zeilen[s] for s in rangliste["symbol"] if s in zeilen}, orient="index")
    med = mediane(vergleich, min_werte) if len(vergleich) else {}
    return _sauber({"version": VERSION, "stichtag": pd.Timestamp(stichtag), "firmen": zeilen, "mediane": med})


def ablegen(inhalt: dict, pfad: Path) -> None:
    """Atomar schreiben, damit die Seite nie eine halbe Datei liest."""
    pfad.parent.mkdir(parents=True, exist_ok=True)
    neu = pfad.with_suffix(".tmp")
    neu.write_text(json.dumps(inhalt, ensure_ascii=False, allow_nan=False, indent=1), encoding="utf-8")
    os.replace(neu, pfad)


def stichtag_mit_kursen(letzte: pd.Series, anteil: float) -> pd.Timestamp:
    """Letzter Tag, bis zu dem mindestens `anteil` der Firmen einen Kurs haben. `letzte`: letztes Kursdatum je Firma."""
    s = letzte.sort_values(ascending=False)
    return pd.Timestamp(s.iloc[max(0, math.ceil(anteil * len(s)) - 1)])
