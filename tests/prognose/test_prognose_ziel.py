"""Zieltabelle (docs/PROGNOSE.md 2.1, Präzisierung 21.12.2026): Eröffnung bis Eröffnung, Delisting, Median."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from tradingbot.backtest.tresor import TresorGesperrt
from tradingbot.prognose.ziel import label_faktor, zieltabelle, zusammenfassung

TAGE = pd.bdate_range("2024-09-30", "2024-10-11")   # Mo 30.09. bis Fr 11.10.


def _kurse(opens, closes, dividenden=None):
    n = len(opens)
    return pd.DataFrame({"open": opens, "close": closes, "dividende": dividenden or [0.0] * n}, index=TAGE[:n])


def test_eroeffnung_bis_eroeffnung_mit_dividende():
    # e = 01.10. (O 10, C 11), V = 03.10. (C 12, Dividende 1 am 03.10.), e' = 04.10. (O 13)
    k = _kurse([9, 10, 11, 12, 13, 14], [9, 11, 11, 12, 13, 14], [0, 0, 0, 1.0, 0, 0])
    f, art = label_faktor(k, TAGE[1], TAGE[4], "2024-12-31")
    # TRI: 02.10. ×1, 03.10. ×(12 + 1)/11 → TRI(V)/TRI(e) = 13/11; · C(e)/O(e) = 11/10; · O(e')/C(V) = 13/12
    assert art == "eroeffnung_naechste"
    assert f == pytest.approx(13 / 11 * 11 / 10 * 13 / 12)


def test_ohne_eroeffnung_an_e_kein_label():
    k = _kurse([9, 0, 11], [9, 10, 11])
    assert label_faktor(k, TAGE[1], TAGE[2], "2024-12-31") == (None, "ohne_eroeffnung")
    assert label_faktor(k, TAGE[5], None, "2024-12-31") == (None, "ohne_eroeffnung")


def test_ohne_eroeffnung_an_e_strich_endet_zum_schluss():
    k = _kurse([10, 10, 11, 0], [10, 10, 12, 13])          # e' = 03.10. ohne Eröffnung → Schluss V = 02.10.
    f, art = label_faktor(k, TAGE[1], TAGE[3], "2024-12-31")
    assert art == "schluss_ohne_eroeffnung" and f == pytest.approx(12 / 10)


def test_letzter_stichtag_endet_zum_schluss_am_ende():
    k = _kurse([10, 10, 11, 12, 13], [10, 10, 12, 13, 14])
    f, art = label_faktor(k, TAGE[1], None, TAGE[3])       # Ende 03.10.: Daten danach zählen nicht
    assert art == "schluss_ende" and f == pytest.approx(13 / 10)
    f2, art2 = label_faktor(k, TAGE[1], TAGE[4], TAGE[3])  # e' nach dem Ende wird wie „kein e'“ behandelt
    assert (f2, art2) == (f, art)


def test_delisting_vor_e_strich():
    k = _kurse([10, 10, 11], [10, 10, 12])                 # letzter Kurs 02.10.
    dl = SimpleNamespace(letzter_tag=TAGE[2], rendite=-0.3, grund="pleite")
    f, art = label_faktor(k, TAGE[1], TAGE[4], "2024-12-31", dl)
    assert art == "delisting" and f == pytest.approx(12 / 10 * 0.7)
    dl0 = SimpleNamespace(letzter_tag=TAGE[2], rendite=0.0, grund="uebernahme")
    assert label_faktor(k, TAGE[1], None, "2024-12-31", dl0)[0] == pytest.approx(1.2)


def test_delisting_nach_e_strich_wirkt_nicht():
    k = _kurse([10, 10, 11, 12, 13], [10, 10, 12, 13, 14])
    dl = SimpleNamespace(letzter_tag=TAGE[4], rendite=-0.3, grund="pleite")
    f, art = label_faktor(k, TAGE[1], TAGE[3], "2024-12-31", dl)
    assert art == "eroeffnung_naechste" and f == pytest.approx(12 / 10 * 12 / 12)


def test_zieltabelle_median_und_label():
    t1, t2 = TAGE[0], TAGE[5]
    plan = [(t1, t1, TAGE[1]), (t2, t2, TAGE[6])]
    flach = [10.0] * 10
    kurse = {"CIK1": _kurse(flach, [10, 10, 10, 10, 10, 10, 11, 11, 11, 11]),          # 0 % im ersten Quartal
             "CIK2": _kurse(flach, [10, 10, 10, 10, 10, 10, 10, 10, 10, 10]),
             "CIK3": _kurse([10, 10, 10, 10, 10, 10, 13, 10, 10, 10], [10, 10, 12, 12, 12, 12, 12, 12, 12, 12]),
             "CIK4": _kurse([10, 0] + [10] * 8, [10] * 10)}                             # ohne Eröffnung an e
    universum = {t1: pd.DataFrame({"firma": [1, 2, 3, 4], "ticker": ["A", "B", "C", "D"]}),
                 t2: pd.DataFrame({"firma": [1, 2], "ticker": ["A", "B"]})}
    z = zieltabelle(universum, kurse, {}, plan, TAGE[9], anlageklasse="aktie_us")
    a = z[z["datum"] == t1].set_index("firma")
    # Eröffnung 01.10. bis Eröffnung 08.10.: CIK1 1,0, CIK2 1,0 (beide = Median → y = 0), CIK3 12/10 · 13/12 = 1,3
    assert a.loc[[1, 2, 3], "faktor"].tolist() == pytest.approx([1.0, 1.0, 1.3])
    assert a.loc[[1, 2, 3], "y"].tolist() == [0.0, 0.0, 1.0] and a.loc[1, "median"] == 1.0
    assert np.isnan(a.loc[4, "y"]) and a.loc[4, "ende_art"] == "ohne_eroeffnung"
    assert a.loc[1, "ausfuehrung_naechste"] == TAGE[6]
    b = z[z["datum"] == t2].set_index("firma")
    assert b.loc[1, "ende_art"] == "schluss_ende"                       # letzter Stichtag: Schluss am Ende
    assert b.loc[1, "faktor"] == pytest.approx(11 / 10) and b.loc[2, "faktor"] == pytest.approx(1.0)
    assert b["y"].to_dict() == {1: 1.0, 2: 0.0}
    zs = zusammenfassung(z).set_index("datum")
    assert zs.loc[t1, "mit_label"] == 3 and zs.loc[t1, "ohne_eroeffnung"] == 1 and zs.loc[t2, "grundrate"] == 0.5


def test_zieltabelle_ohne_plan_fuer_stichtag_fehler():
    universum = {TAGE[0]: pd.DataFrame({"firma": [1], "ticker": ["A"]})}
    with pytest.raises(ValueError, match="kein Ausführungstag"):
        zieltabelle(universum, {}, {}, [], TAGE[9], anlageklasse="aktie_us")


def test_zieltabelle_tresor_bleibt_zu():
    with pytest.raises(TresorGesperrt):
        zieltabelle({}, {}, {}, [], "2025-01-03", anlageklasse="aktie_us")
