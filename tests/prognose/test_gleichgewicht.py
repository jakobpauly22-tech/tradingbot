"""Gleichgewichtung als Information (engines/fundamental/gleichgewicht.py, prognose/gleichgewicht.py; Nachtrag 21.12.2026)."""
import numpy as np
import pandas as pd
import pytest

from tradingbot.engines.fundamental.gleichgewicht import gleichgewicht_zeitraum, ungefilterte_ranglisten
from tradingbot.prognose.gleichgewicht import gleichgewicht_label
from tradingbot.prognose.vorwaerts import ReserviertFuerVersion2


def test_ungefiltert_enthaelt_ausgeschlossene():
    b = pd.DataFrame({"stichtag": pd.Timestamp("2020-01-02"), "firma": [3, 1, 2], "ausgeschlossen": [True, False, True]})
    r = ungefilterte_ranglisten(b)[pd.Timestamp("2020-01-02")]
    assert r["ticker"].tolist() == ["CIK1", "CIK2", "CIK3"]


def test_zeitraum_von_hand():
    t = pd.bdate_range("2027-01-04", "2027-03-31")
    k = lambda a, b: pd.DataFrame({"close": np.linspace(a, b, len(t)), "dividende": 0.0}, index=t)  # noqa: E731
    kurse = {"A": k(100, 110), "B": k(50, 45), "C": k(10, 10).iloc[:20], "D": None}
    fx = pd.DataFrame({"close": np.linspace(1.10, 1.00, len(t))}, index=t)
    r, info = gleichgewicht_zeitraum(kurse, fx, t[0], t[-1], t[-1])
    assert r == pytest.approx((1.10 + 0.90) / 2 * 1.10 / 1.00 - 1)
    assert info["verwendet"] == 2 and info["kurs_endet_vor_s"] == ["C"] and info["ohne_kurs_am_anfang"] == ["D"]


def test_label_gleichgewicht_und_reservierung():
    d = pd.DataFrame({"datum": pd.to_datetime(["2018-10-01"] * 2 + ["2021-10-01"] * 2), "faktor": [1.1, 0.9, 1.2, np.nan],
                      "y": [1.0, 0.0, 1.0, np.nan], "ausfuehrung": pd.to_datetime(["2018-10-02"] * 2 + ["2021-10-04"] * 2),
                      "label_ende": pd.to_datetime(["2021-10-04"] * 2 + ["2022-01-03"] * 2)})
    g = gleichgewicht_label(d, "2021-10-01")
    assert g["ganz"]["verkettet"] == pytest.approx(1.0 * 1.2 - 1) and g["haelfte_2"]["stichtage"] == 1
    with pytest.raises(ReserviertFuerVersion2):
        gleichgewicht_label(d.assign(datum=pd.Timestamp("2015-01-02")), "2021-10-01")
