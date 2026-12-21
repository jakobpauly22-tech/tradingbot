"""Fundamental-Adapter der Prognose-Engine (docs/PROGNOSE.md 2.4 Merkmale 1, 2, 5; verfuegbar_ab nach Frage a 21.12.2026)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tradingbot.prognose import fundamental as fa
from tradingbot.prognose.schnittstelle import pruefe_tabelle

T1, T2 = pd.Timestamp("2018-10-01"), pd.Timestamp("2019-01-02")
KONFIG = {"modell_universum": {"anlageklasse": "aktie_us"}, "rang": {"fehlend": 0.5},
          "merkmale": {"qualitaet": {"engine": "fundamental", "quelle": "qualitaet"},
                       "bewertung": {"engine": "fundamental", "quelle": "bewertung"},
                       "groesse": {"engine": "fundamental", "quelle": "marktwert"},
                       "momentum_12_1": {"engine": "technik"}}}


def _ranglisten():
    # Gruppenränge aus gesamtscore(): hier nur die Spalten, die der Adapter liest
    return {T1: pd.DataFrame({"firma": [10, 20, 30], "qualitaet": [0.9, 0.2, 0.5], "bewertung": [0.1, 0.1, 0.8]}),
            T2: pd.DataFrame({"firma": [10, 30], "qualitaet": [0.4, 0.6], "bewertung": [0.5, 0.5]})}


def _bewertbar():
    return pd.DataFrame({"stichtag": [T1, T1, T1, T1, T2, T2], "firma": [10, 20, 30, 40, 10, 30],
                         "marktwert": [5e9, np.nan, 1e11, 7e9, 6e9, 2e9]})


def _erstmeldungen(firma):
    tage = {10: ["2018-08-02", "2018-11-01", "2019-02-01"], 20: ["2018-09-28"], 30: []}[firma]
    return pd.DataFrame({"verfuegbar_ab": pd.to_datetime(tage)}) if tage else None


def test_obere_schranke_juengstes_bis_stichtag():
    u = fa.modell_universum(_ranglisten())
    schranke, ohne = fa.obere_schranke_verfuegbar(u, _erstmeldungen)
    assert schranke[(10, T1)] == pd.Timestamp("2018-08-02")      # 01.11.2018 liegt nach dem Stichtag
    assert schranke[(10, T2)] == pd.Timestamp("2018-11-01")
    assert schranke[(20, T1)] == pd.Timestamp("2018-09-28")
    assert schranke[(30, T1)] == T1 and ohne == 2                # ohne Erstmeldungen: Stichtag, gezählt


def test_obere_schranke_mit_vorgaenger_cik():
    # Firma 30 (neue CIK nach Holding-Umbau) ohne eigene Erstmeldung bis T1; Vorgänger 20 meldete bis 28.09.2018
    u = fa.modell_universum(_ranglisten())
    schranke, ohne = fa.obere_schranke_verfuegbar(u, _erstmeldungen, vorgaenger={30: [20]})
    assert schranke[(30, T1)] == pd.Timestamp("2018-09-28") and schranke[(30, T2)] == pd.Timestamp("2018-09-28")
    assert ohne == 0
    tabelle = pd.DataFrame({"cik": [30, 30, 10, None], "ticker": ["C", "C2", "A", "X"],
                            "vorgaenger_ciks": [[20], [20, 15], None, [7]]})
    assert fa.vorgaenger_aus_universum(tabelle) == {30: [20, 15]}
    assert fa.vorgaenger_aus_universum(None) == {}


def test_merkmale_rang_im_ganzen_universum_und_schnittstelle():
    u = fa.modell_universum(_ranglisten())
    schranke, _ = fa.obere_schranke_verfuegbar(u, _erstmeldungen)
    t = fa.fundamental_merkmale(_ranglisten(), _bewertbar(), KONFIG, schranke=schranke, engine_version="fundamental v1 test")
    assert set(t) == {"qualitaet", "bewertung", "groesse"}       # Kursmerkmale nicht vom Fundamental-Adapter
    for name, tab in t.items():
        pruefe_tabelle(tab, {T1: T1, T2: T2})
    q = t["qualitaet"].set_index(["datum", "firma"])["rang"]
    assert q[(T1, 20)] == 0.0 and q[(T1, 30)] == 0.5 and q[(T1, 10)] == 1.0
    b = t["bewertung"].set_index(["datum", "firma"])["rang"]
    assert b[(T1, 10)] == b[(T1, 20)] == pytest.approx(0.25) and b[(T1, 30)] == 1.0   # Gleichstand Durchschnittsrang
    g = t["groesse"].set_index(["datum", "firma"])
    assert 40 not in set(t["groesse"]["firma"])                   # nicht im gefilterten Universum
    assert g.loc[(T1, 20), "fehlt"] and g.loc[(T1, 20), "rang"] == 0.5
    assert g.loc[(T1, 10), "rang"] == 0.0 and g.loc[(T1, 30), "rang"] == 1.0
    assert (g["verfuegbar_ab"] == g.index.get_level_values("datum")).all()
    assert t["qualitaet"].set_index(["datum", "firma"]).loc[(T1, 10), "verfuegbar_ab"] == pd.Timestamp("2018-08-02")
    assert (t["qualitaet"]["anlageklasse"] == "aktie_us").all()


def test_unbekannte_quelle_abgelehnt():
    k = {**KONFIG, "merkmale": {"x": {"engine": "fundamental", "quelle": "umsatz"}}}
    with pytest.raises(ValueError, match="unbekannte Quelle"):
        fa.fundamental_merkmale(_ranglisten(), _bewertbar(), k, schranke={}, engine_version="v")


def test_ticker_am_stichtag():
    relevant = pd.DataFrame({"cik": [10, 10, 30], "ticker": ["ALT", "NEU", "C"],
                             "von": [None, "2018-12-01", "2019-06-01"], "bis": ["2018-12-01", None, None]})
    ticker = fa.ticker_aus_mitgliedschaften(relevant)
    assert ticker(10, T1) == "ALT" and ticker(10, T2) == "NEU"
    assert ticker(30, T1) == "CIK30" and ticker(99, T1) == "CIK99"
    assert fa.ticker_aus_mitgliedschaften(None)(5, T1) == "CIK5"


def test_ranglisten_aus_scores_im_paket_und_im_werkzeug():
    from tradingbot.engines.fundamental.ranglisten import ranglisten_aus_scores

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    try:
        import backtest_fundamental
    finally:
        sys.path.pop(0)
    assert backtest_fundamental.ranglisten_aus_scores is ranglisten_aus_scores


def test_kurslader_usd_ohne_umrechnung(monkeypatch):
    from tradingbot.engines.fundamental import backtest_daten as bd

    tage = pd.bdate_range("2020-01-01", periods=5)
    k = pd.DataFrame({"open": 1.0, "close": 2.0, "dividende": 0.0}, index=tage)
    daten = type("D", (), {"relevant": pd.DataFrame({"cik": [1], "ticker": ["X"], "von": [None]}), "kurse": {1: k}})()
    monkeypatch.setattr(bd, "lade_universum", lambda: (None, None))
    monkeypatch.setattr(bd, "lade_kursstatus", lambda u: None)
    monkeypatch.setattr(bd, "lade_sic_historien", lambda u: None)
    monkeypatch.setattr(bd, "lade_firmendaten", lambda *a, **kw: daten)
    monkeypatch.setattr(bd, "SecClient", lambda: None)
    geladen = []
    monkeypatch.setattr(bd, "lade_kurse", lambda *a, **kw: geladen.append(a) or pd.DataFrame({"close": [1.1] * 10}))
    monkeypatch.setattr(bd, "in_euro", lambda k, w, fx: k * 0.5)
    kurse, delistings, fx, namen = bd.lade_kurse_und_delistings([1], tage[0], tage[-1], {}, waehrung="USD")
    assert fx is None and not geladen and kurse["CIK1"]["close"].iloc[0] == 2.0 and namen == {1: "X"}
    kurse_eur, _, fx_eur, _ = bd.lade_kurse_und_delistings([1], tage[0], tage[-1], {})
    assert fx_eur is not None and kurse_eur["CIK1"]["close"].iloc[0] == 1.0
    with pytest.raises(ValueError):
        bd.lade_kurse_und_delistings([1], tage[0], tage[-1], {}, waehrung="CHF")
