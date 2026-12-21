"""Kursmerkmale (docs/PROGNOSE.md 2.4, Merkmale 3, 4, 6) und Look-ahead-Test für alle sechs Merkmale.

Look-ahead: Alles nach dem Signaltag wird verfälscht (Kurse, Dividenden, spätere SEC-Meldungen, spätere Ranglisten);
jedes Merkmal muss gleich bleiben.
"""
import numpy as np
import pandas as pd
import pytest

from tradingbot.prognose import fundamental as fa
from tradingbot.prognose import kursmerkmale as km

TECHNIK = {"strategien": {"momentum": {"monate": 12, "ohne_letzte_monate": 1}, "crossover": {"schnell": 50, "langsam": 200}}}
KONFIG = {"modell_universum": {"anlageklasse": "aktie_us"}, "rang": {"fehlend": 0.5},
          "merkmale": {"qualitaet": {"engine": "fundamental", "quelle": "qualitaet"},
                       "bewertung": {"engine": "fundamental", "quelle": "bewertung"},
                       "momentum_12_1": {"engine": "technik", "quelle": "momentum_12_1"},
                       "crossover_abstand": {"engine": "technik", "quelle": "crossover_abstand"},
                       "groesse": {"engine": "fundamental", "quelle": "marktwert"},
                       "volatilitaet": {"engine": "markt", "quelle": "volatilitaet", "fenster": 252, "min_renditen": 200}}}
SIGNAL = pd.Timestamp("2018-10-01")


def _reihe(start="2016-06-01", ende="2019-06-28", seed=1):
    tage = pd.bdate_range(start, ende)
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, len(tage))))
    div = np.where(np.arange(len(tage)) % 63 == 0, 0.4, 0.0)
    return pd.DataFrame({"open": close * 0.999, "close": close, "dividende": div}, index=tage)


def _verfaelscht(k, signaltag, seed=7):
    k = k.copy()
    spaeter = k.index > signaltag
    rng = np.random.default_rng(seed)
    k.loc[spaeter, "close"] *= rng.uniform(0.2, 5.0, spaeter.sum())
    k.loc[spaeter, "open"] = 1.0
    k.loc[spaeter, "dividende"] = 50.0
    return pd.concat([k, pd.DataFrame({"open": 1.0, "close": 9999.0, "dividende": 0.0},
                                      index=pd.bdate_range("2019-07-01", periods=300))])


def test_momentum_formel():
    k = _reihe()
    schluss = k["close"]
    me = schluss.groupby(schluss.index.to_period("M")).last()
    # Signaltag 01.10.2018: M = 10/2018 → Ende 08/2018 (M−2) / Ende 09/2017 (M−13) − 1
    erwartet = me[pd.Period("2018-08")] / me[pd.Period("2017-09")] - 1
    assert km.momentum_am(k, SIGNAL) == pytest.approx(erwartet)
    # Titel ohne Kurs am Signaltag (Aussetzung ab 25.09.): Monat M bleibt Oktober
    assert km.momentum_am(k.drop(k.loc["2018-09-25":"2018-10-05"].index), SIGNAL) == pytest.approx(erwartet)


def test_momentum_fehlt_bei_kurzer_historie():
    k = _reihe(start="2017-09-15")                 # 09/2017 beginnt mitten im Monat, hat aber ein Monatsende
    assert np.isfinite(km.momentum_am(k, SIGNAL))  # genau 13 abgeschlossene Monatsenden 09/2017–09/2018
    assert np.isnan(km.momentum_am(_reihe(start="2017-10-02"), SIGNAL))


def test_crossover_formel_und_fehlt():
    k = _reihe()
    s = k["close"].loc[:SIGNAL]
    assert km.crossover_abstand_am(k, SIGNAL) == pytest.approx(s.iloc[-50:].mean() / s.iloc[-200:].mean() - 1)
    kurz = k.loc["2018-01-01":]
    assert len(kurz.loc[:SIGNAL]) < 200 and np.isnan(km.crossover_abstand_am(kurz, SIGNAL))


def test_volatilitaet_formel_mit_dividende_und_fehlt():
    k = _reihe()
    kk = k.loc[:SIGNAL]
    r = (kk["close"] + kk["dividende"]) / kk["close"].shift(1) - 1
    assert km.volatilitaet_am(k, SIGNAL) == pytest.approx(r.iloc[-252:].std(ddof=1))
    kurz = k.loc["2018-01-15":]                     # weniger als 200 Renditen bis zum Signaltag
    assert np.isnan(km.volatilitaet_am(kurz, SIGNAL))


@pytest.mark.parametrize("quelle", ["momentum_12_1", "crossover_abstand", "volatilitaet"])
def test_lookahead_kursmerkmale(quelle):
    param = km.parameter(quelle, KONFIG["merkmale"].get(quelle, {}), TECHNIK)
    for seed in (1, 2, 3):
        k = _reihe(seed=seed)
        for sig in (SIGNAL, pd.Timestamp("2018-07-02"), pd.Timestamp("2019-01-02")):
            vorher = km.RECHNER[quelle](k, sig, **param)
            nachher = km.RECHNER[quelle](_verfaelscht(k, sig), sig, **param)
            assert np.isfinite(vorher) and vorher == nachher


def _ranglisten():
    return {SIGNAL: pd.DataFrame({"firma": [1, 2], "qualitaet": [0.2, 0.7], "bewertung": [0.6, 0.3]}),
            pd.Timestamp("2019-01-02"): pd.DataFrame({"firma": [1, 2], "qualitaet": [0.9, 0.1], "bewertung": [0.1, 0.9]})}


def test_lookahead_fundamentalmerkmale():
    """Qualität, Bewertung, Größe: spätere Meldungen und spätere Stichtage ändern Werte und Schranke nicht."""
    bewertbar = pd.DataFrame({"stichtag": [SIGNAL, SIGNAL], "firma": [1, 2], "marktwert": [1e9, 2e9]})
    meldungen = {1: ["2018-08-01"], 2: ["2018-09-28"]}
    lesen = lambda f: pd.DataFrame({"verfuegbar_ab": pd.to_datetime(meldungen[f])})  # noqa: E731
    spaeter = {1: ["2018-08-01", "2018-10-02", "2019-02-01"], 2: ["2018-09-28", "2018-11-01"]}
    lesen_spaeter = lambda f: pd.DataFrame({"verfuegbar_ab": pd.to_datetime(spaeter[f])})  # noqa: E731
    nur_t1 = {SIGNAL: _ranglisten()[SIGNAL]}

    def berechne(ranglisten, bw, leser):
        u = fa.modell_universum(ranglisten)
        schranke, _ = fa.obere_schranke_verfuegbar(u, leser)
        t = fa.fundamental_merkmale(ranglisten, bw, KONFIG, schranke=schranke, engine_version="v")
        return {n: x[x["datum"] == SIGNAL].reset_index(drop=True) for n, x in t.items()}

    basis = berechne(nur_t1, bewertbar, lesen)
    mehr_bw = pd.concat([bewertbar, pd.DataFrame({"stichtag": [pd.Timestamp("2019-01-02")] * 2, "firma": [1, 2],
                                                  "marktwert": [9e12, 1.0]})])
    mit_zukunft = berechne(_ranglisten(), mehr_bw, lesen_spaeter)
    assert set(basis) == {"qualitaet", "bewertung", "groesse"}
    for name in basis:
        pd.testing.assert_frame_equal(basis[name], mit_zukunft[name])
        assert (basis[name]["verfuegbar_ab"] <= SIGNAL).all()


def test_kurs_merkmale_tabellen():
    u = {SIGNAL: pd.DataFrame({"firma": [1, 2, 3], "ticker": ["A", "B", "C"]})}
    kurse = {"CIK1": _reihe(seed=1), "CIK2": _reihe(seed=2), "CIK3": _reihe(start="2018-06-01", seed=3)}
    t = km.kurs_merkmale(u, kurse, {SIGNAL: SIGNAL}, KONFIG, TECHNIK, {"technik": "technik v1", "markt": "markt v1"})
    assert set(t) == {"momentum_12_1", "crossover_abstand", "volatilitaet"}
    for name, tab in t.items():
        a = tab.set_index("firma")
        assert a.loc[3, "fehlt"] and a.loc[3, "rang"] == 0.5                  # kurze Historie
        assert sorted(a.loc[[1, 2], "rang"]) == [0.0, 1.0]
        assert (tab["verfuegbar_ab"] == SIGNAL).all()
    assert t["volatilitaet"]["engine_version"].iloc[0] == "markt v1"
