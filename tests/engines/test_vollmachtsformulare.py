"""K1 (Jakob 07.12.2026): Erstmeldungen aus Formularen der Schedule-14A- und 14C-Familie (auch Berichtigungen „/A“) gehen
nicht in die Jahreswerte ein. Anlass: Clorox, GJ 2026 nur aus dem DEF 14A vom 07.10.2026 bekannt
(docs/berichte/2026-12-01_def14a_befund.md)."""
import tempfile
from pathlib import Path

import pandas as pd
import pytest

from tradingbot.backtest.tresor import betriebsmodus
from tradingbot.daten.sec import erstmeldungen
from tradingbot.engines.fundamental.kennzahlen import abschluesse_am, ist_vollmachtsformular, jahreswerte_firma

DEFINITIONEN = {
    "umsatz": {"art": "dauer", "einheit": "USD", "konzepte": ["us-gaap:Revenues"]},
    "jahresueberschuss": {"art": "dauer", "einheit": "USD", "konzepte": ["us-gaap:NetIncomeLoss"]},
    "operativer_cashflow": {"art": "dauer", "einheit": "USD", "konzepte": ["us-gaap:NetCashProvidedByUsedInOperatingActivities"]},
}


def _fakt(konzept, start, ende, wert, filed, form, accn):
    return {"taxonomie": "us-gaap", "konzept": konzept, "einheit": "USD", "start": pd.Timestamp(start), "ende": pd.Timestamp(ende),
            "wert": float(wert), "filed": pd.Timestamp(filed), "form": form, "accn": accn}


def _clorox(form_vollmacht="DEF 14A"):
    """Nachbau des Clorox-Falls: 10-K für GJ 2025 (bis 30.06.2025) mit Umsatz, Jahresüberschuss und operativem Cashflow;
    das 10-K für GJ 2026 fehlt, GJ 2026 kommt nur als Jahresüberschuss aus der Vollmachtseinladung vom 07.10.2026."""
    f = [_fakt(k, "2024-07-01", "2025-06-30", w, "2025-08-11", "10-K", "k25")
         for k, w in (("Revenues", 7100), ("NetIncomeLoss", 810), ("NetCashProvidedByUsedInOperatingActivities", 980))]
    f += [_fakt(k, "2023-07-01", "2024-06-30", w, "2024-07-31", "10-K", "k24")
          for k, w in (("Revenues", 7090), ("NetIncomeLoss", 280), ("NetCashProvidedByUsedInOperatingActivities", 700))]
    f.append(_fakt("NetIncomeLoss", "2025-07-01", "2026-06-30", 640, "2026-10-07", form_vollmacht, "p26"))
    return erstmeldungen(pd.DataFrame(f))


@pytest.fixture
def betrieb():
    with betriebsmodus("Test K1 Vollmachtsformulare", protokoll=Path(tempfile.mkdtemp()) / "freigaben.log"):
        yield


def test_clorox_gj_2026_nicht_aus_def_14a(betrieb):
    werte = jahreswerte_firma(_clorox(), DEFINITIONEN)
    assert pd.Timestamp("2026-06-30") not in set(werte["ende"])
    t, info = abschluesse_am(werte, "2026-12-07")
    assert info["ende_t"] == pd.Timestamp("2025-06-30")
    assert info["veraltet"]                                         # älter als 15 Monate → nicht bewertbar
    assert t.loc[pd.Timestamp("2025-06-30"), "jahresueberschuss"] == 810
    assert abschluesse_am(werte, "2026-09-25")[1]["veraltet"] is False   # vor Ablauf der 15 Monate noch bewertbar


def test_ohne_k1_waere_gj_2026_bekannt(betrieb):
    """Gegenfall: Dieselbe Zeile aus einem 8-K macht das GJ 2026 bekannt (wie bisher, 8-K bleibt)."""
    werte = jahreswerte_firma(_clorox("8-K"), DEFINITIONEN)
    t, info = abschluesse_am(werte, "2026-12-07")
    assert info["ende_t"] == pd.Timestamp("2026-06-30") and not info["veraltet"]
    assert pd.isna(t.loc[pd.Timestamp("2026-06-30"), "umsatz"])      # das lückenhafte Jahr t aus dem Befund


@pytest.mark.parametrize("form", ["DEF 14A/A", "PRE 14A", "DEFA14A", "DEFM14A", "DEFR14A", "PREC14A", "PREM14A/A",
                                  "DEF 14C", "PRE 14C", "PX14A6G", "def 14a"])
def test_ganze_familie_und_berichtigungen_ausgeschlossen(betrieb, form):
    werte = jahreswerte_firma(_clorox(form), DEFINITIONEN)
    assert pd.Timestamp("2026-06-30") not in set(werte["ende"])


def test_maske_familie():
    formen = pd.Series(["DEF 14A", "DEF 14A/A", "DEFA14A", "DFAN14A", "PRRN14A", "DEFM14C", "PX14A6N", " DEF 14A ",
                        "10-K", "10-K/A", "10-Q", "8-K", "8-K/A", "20-F", "S-4", "SC 14D9", "SC TO-T", "424B5", None, ""])
    erwartet = [True] * 8 + [False] * 12
    assert ist_vollmachtsformular(formen).tolist() == erwartet


def test_frueheres_10k_bleibt_bei_def_14a_fuer_alte_jahre(betrieb):
    """„Pay versus Performance“ für Jahre, die das 10-K schon kannte: Jahreswerte gleich wie ohne diese Zeilen."""
    basis = _clorox("8-K").pipe(lambda e: e[e["accn"] != "p26"])
    alt = pd.DataFrame([_fakt("NetIncomeLoss", "2023-07-02", "2024-06-30", 281, "2025-10-01", "DEF 14A", "p25")])
    mit = jahreswerte_firma(erstmeldungen(pd.concat([basis.drop(columns="verfuegbar_ab"), alt], ignore_index=True)), DEFINITIONEN)
    assert mit.equals(jahreswerte_firma(basis, DEFINITIONEN))
