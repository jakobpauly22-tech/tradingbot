"""Prüfmaße der Prognose-Engine (prognose/auswertung.py) gegen Handrechnung."""
import numpy as np
import pandas as pd
import pytest

from tradingbot.prognose import auswertung as aw

T1, T2, T3 = pd.Timestamp("2018-10-01"), pd.Timestamp("2019-01-02"), pd.Timestamp("2019-04-01")


def test_log_loss_und_brier():
    y, p = [1, 0, 1], [0.8, 0.4, 0.5]
    assert aw.log_loss(y, p) == pytest.approx(-(np.log(0.8) + np.log(0.6) + np.log(0.5)) / 3)
    assert aw.brier(y, p) == pytest.approx((0.04 + 0.16 + 0.25) / 3)
    assert aw.log_loss([1, 0], [0.5, 0.5]) == pytest.approx(np.log(2))       # Grundrate: ln 2
    assert np.isfinite(aw.log_loss([1], [0.0]))                                # begrenzt


def test_spearman_handrechnung():
    # Ränge a: 1 2 3 4 5, b: 2 1 4 3 5 → ρ = 1 − 6 Σd²/(n(n²−1)) = 1 − 6·4/120 = 0,8
    assert aw.spearman([1, 2, 3, 4, 5], [20, 10, 40, 30, 50]) == pytest.approx(0.8)
    assert aw.spearman([1, 1, 1], [1, 2, 3]) != aw.spearman([1, 1, 1], [1, 2, 3])  # NaN


def test_kalibrierung_gleiche_besetzung():
    n = 23
    d = pd.DataFrame({"datum": T1, "firma": range(n), "p": np.linspace(0.1, 0.9, n), "y": [i % 2 for i in range(n)]})
    k = aw.kalibrierung(d, "p", klassen=10)
    assert k["n"].tolist() == [3, 3, 3, 2, 2, 2, 2, 2, 2, 2]
    erste = d.iloc[:3]
    assert k.loc[0, "abweichung_pp"] == pytest.approx(100 * (erste["y"].mean() - erste["p"].mean()))


def test_rang_ic_t_wert():
    zeilen = []
    for tag, faktoren in ((T1, [1, 2, 3]), (T2, [3, 2, 1]), (T3, [1, 3, 2])):
        for i, f in enumerate(faktoren):
            zeilen.append({"datum": tag, "firma": i, "p": i / 10, "faktor": f})
    ic, s = aw.rang_ic(pd.DataFrame(zeilen), "p")
    assert ic.tolist() == pytest.approx([1.0, -1.0, 0.5])
    m, sd = 0.5 / 3, np.std([1.0, -1.0, 0.5], ddof=1)
    assert s["mittel"] == pytest.approx(m) and s["t_wert"] == pytest.approx(m / (sd / np.sqrt(3)))
    assert s["anteil_positiv"] == pytest.approx(2 / 3)


def test_top_minus_flop_mit_kosten():
    zeilen = []
    for tag, top_firma in ((T1, 9), (T2, 8)):
        for f in range(10):
            zeilen.append({"datum": tag, "firma": f, "p": 1.0 if f == top_firma else f / 100, "faktor": 1.1 if f == top_firma else 1.0})
    t = aw.top_minus_flop(pd.DataFrame(zeilen), "p", kostensatz=0.001, gruppen=5)
    # 10 Titel → Quintile zu 2; T1: Top {9, 8} → Rendite (0,1 + 0)/2 = 0,05, Flop {0, 1} → 0
    assert t.loc[0, "rendite_top"] == pytest.approx(0.05) and t.loc[0, "rendite_flop"] == pytest.approx(0.0)
    assert t.loc[0, "umschlag_top"] == pytest.approx(1.0) and t.loc[0, "kosten_top"] == pytest.approx(0.002)
    assert t.loc[0, "differenz_nach_kosten"] == pytest.approx(0.05 - 0.002 + 0.002)
    # T2: Top {8, 9} wie vorher → Umschlag 0
    assert t.loc[1, "umschlag_top"] == pytest.approx(0.0) and t.loc[1, "umschlag_flop"] == pytest.approx(0.0)


def test_tilt_nach_2_10():
    d = pd.DataFrame({"datum": T1, "firma": [1, 2, 3], "p": [0.2, 0.5, 0.9], "faktor": [1.0, 1.1, 1.3]})
    t = aw.tilt(d, "p").iloc[0]
    w = np.array([1 / 3 * 0.5, 1 / 3 * 1.0, 1 / 3 * 1.5])
    assert t["summe_gewichte"] == pytest.approx(1.0)
    assert t["rendite_tilt"] == pytest.approx(w @ np.array([1.0, 1.1, 1.3]) - 1)
    assert t["rendite_gleich"] == pytest.approx(0.4 / 3)
    assert t["aktiver_anteil"] == pytest.approx(0.5 * (1 / 6 + 0 + 1 / 6))
    assert aw.verkettet([0.1, -0.1]) == pytest.approx(1.1 * 0.9 - 1)


def test_kriterium_a():
    rng = np.random.default_rng(3)
    n = 2000
    p = rng.uniform(0.3, 0.7, n)
    y = (rng.uniform(size=n) < p).astype(float)
    d = pd.DataFrame({"datum": T1, "firma": range(n), "y": y, "p_modell": p, "p_grundrate": 0.5, "p_kombination": 0.5})
    a = aw.kriterium_a(d)
    assert a["log_loss"]["p_modell"] < a["log_loss"]["p_grundrate"] and a["erfuellt"] == (a["max_abweichung_pp"] <= 5)
    d["p_modell"] = np.clip(p + 0.15, 0, 0.99)                                   # schlecht kalibriert
    assert not aw.kriterium_a(d)["erfuellt"]
