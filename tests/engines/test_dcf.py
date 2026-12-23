"""DCF der Anzeige: Gegenrechnung mit den Referenzformeln, Implied Growth rückwärts, jeder Ablehnungsgrund (docs/OBERFLAECHE.md, Teil 3)."""
import importlib.util

import numpy as np
import pandas as pd
import pytest

from tradingbot.engines.fundamental import dcf
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration

_spec = importlib.util.spec_from_file_location("referenz_dcf", PROJEKT_WURZEL / "tests" / "musterloesungen" / "referenz.py")
ref = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ref)

GRUND, REGELN = lade_konfiguration("fundamental")["dcf"], lade_konfiguration("cashflow_anzeige")["dcf"]


def eingabe(**w):
    return {"fcf": [10.0, 9.0, 8.0], "umsatz": [100.0, 95.0, 90.0, 86.0, 82.0, 78.0], "marktwert": 200.0, "kurs": 50.0, "beta": 1.0, "rf": 0.04, "grund": GRUND, "regeln": REGELN, **w}


def test_festgelegte_regeln():
    assert (GRUND["marktrisikopraemie"], GRUND["langfristiges_wachstum"], GRUND["wachstum_deckel"], GRUND["wachstum_jahre"]) == (0.05, 0.02, 0.10, 5)
    assert REGELN == {"auslauf_jahre": 5, "umsatz_jahre": 5, "wachstum_untergrenze": -0.05, "margen_verhaeltnis_max": 3.0, "abstand_min": 0.03, "spanne_wachstum": 0.03,
                      "spanne_diskontsatz": 0.01, "implied_unten": -0.10, "implied_oben": 0.30, "beta": {"markt": "SPY", "monate": 60, "mindestens": 36, "gewicht": 0.6666666667}}


def test_wachstumspfad_laeuft_gleichmaessig_aus():
    assert dcf.wachstumspfad(0.07, 0.02, 5, 5) == pytest.approx([0.07] * 5 + [0.06, 0.05, 0.04, 0.03, 0.02])


def test_eigenkapitalwert_gegen_die_referenzformeln():
    assert dcf.eigenkapitalwert(10, 0.09, 0.07, 0.02, jahre=5, auslauf=0) == pytest.approx(ref.two_stage_ddm(10, 0.07, 5, 0.02, 0.09))
    assert dcf.eigenkapitalwert(10, 0.09, 0.02, 0.02) == pytest.approx(ref.perpetuity_pv(10.2, 0.09, 0.02))      # überall 2 %: ewige Rente
    zahlungen, c = [], 10.0
    for g in [0.07] * 5 + [0.06, 0.05, 0.04, 0.03, 0.02]:
        c *= 1 + g
        zahlungen.append(c)
    von_hand = sum(x / 1.09 ** t for t, x in enumerate(zahlungen, 1)) + ref.gordon_price(c * 1.02, 0.09, 0.02) / 1.09 ** 10
    assert dcf.eigenkapitalwert(10, 0.09, 0.07, 0.02) == pytest.approx(von_hand)
    with pytest.raises(ValueError):
        dcf.eigenkapitalwert(10, 0.02, 0.05, 0.02)


@pytest.mark.parametrize("g", [-0.08, 0.0, 0.05, 0.17, 0.29])
def test_implied_growth_ist_die_umkehrung(g):
    e = dcf.eigenkapitalwert(10, 0.09, g, 0.02)
    assert dcf.implied_growth_mehrphasig(e, 10, 0.09, 0.02, unten=-0.1, oben=0.3) == (pytest.approx(g), "")


def test_implied_growth_ausserhalb_nur_als_grenze():
    assert dcf.implied_growth_mehrphasig(1e6, 10, 0.09, 0.02, unten=-0.1, oben=0.3) == (None, "ueber")
    assert dcf.implied_growth_mehrphasig(1.0, 10, 0.09, 0.02, unten=-0.1, oben=0.3) == (None, "unter")


def test_spanne_mit_capm_startwert_und_deckel():
    x = dcf.spanne(**eingabe())
    g, r = (100 / 78) ** (1 / 5) - 1, ref.capm_return(0.04, 1.0, 0.05)
    f0 = 100 * (10 / 100 + 9 / 95 + 8 / 90) / 3
    wert = lambda zins, w: dcf.eigenkapitalwert(f0, zins, w, 0.02) / 200 * 50  # noqa: E731
    assert x["grund"] is None and x["diskontsatz"] == pytest.approx(r) and x["wachstum"] == pytest.approx(g) and x["umsatz_jahre"] == 5
    assert (x["vorsichtig"], x["mittel"], x["optimistisch"]) == pytest.approx((wert(r + 0.01, g - 0.03), wert(r, g), wert(r - 0.01, g + 0.03)))
    assert x["vorsichtig"] < x["mittel"] < x["optimistisch"]
    schnell = dcf.spanne(**eingabe(umsatz=[100.0, 50.0, 40.0], fcf=[10.0, 5.0, 4.0]))
    assert schnell["wachstum"] == 0.10 and schnell["umsatzwachstum"] > 0.5 and schnell["optimistisch"] == pytest.approx(50 / 200 * dcf.eigenkapitalwert(10, 0.08, 0.10, 0.02))
    assert dcf.spanne(**eingabe(umsatz=[50.0, 80.0, 100.0], fcf=[5.0, 8.0, 10.0]))["wachstum"] == -0.05


def test_implied_growth_trifft_den_kurs():
    x = dcf.spanne(**eingabe())
    assert dcf.eigenkapitalwert(x["fcf_start"], x["diskontsatz"], x["implied"], 0.02) == pytest.approx(200.0)


@pytest.mark.parametrize("aenderung, grund", [
    ({"fcf": [10.0, None, 8.0]}, dcf.FCF_FEHLT), ({"fcf": [10.0, 0.0, 8.0]}, dcf.FCF_NEGATIV), ({"fcf": [10.0, 9.0, -1.0]}, dcf.FCF_NEGATIV),
    ({"fcf": [30.0, 9.0, 8.0]}, dcf.FCF_SCHWANKT), ({"umsatz": [100.0, 95.0, None, 80.0]}, dcf.UMSATZ_FEHLT), ({"umsatz": [None, 95.0, 90.0]}, dcf.UMSATZ_FEHLT),
    ({"marktwert": None}, dcf.MARKTWERT_FEHLT), ({"beta": None}, dcf.BETA_FEHLT), ({"beta": 0.3}, dcf.ZINS_ZU_NAH)])
def test_jeder_grund_ohne_dcf(aenderung, grund):
    assert dcf.spanne(**eingabe(**aenderung)) == {"grund": grund}


def kurse(monatlich, beginn="2021-01-01"):
    tage = pd.bdate_range(beginn, periods=21 * len(monatlich))
    r = pd.Series([monatlich[(t.year - tage[0].year) * 12 + t.month - tage[0].month] if t.month != v.month else 0.0
                   for v, t in zip([tage[0], *tage[:-1]], tage)], index=tage)
    return pd.DataFrame({"close": 100 * (1 + r).cumprod(), "dividende": 0.0})


def test_beta_aus_monatsrenditen():
    z = np.random.default_rng(1).normal(0.01, 0.04, 80)
    markt, aktie = kurse(z), kurse(1.5 * z)
    tag = markt.index[-1]
    m, a = dcf.monatsrenditen(markt, tag), dcf.monatsrenditen(aktie, tag)
    assert m.index[-1] < tag.to_period("M")                                      # nur abgeschlossene Monate
    b, n = dcf.beta_angepasst(a, m, monate=60, mindestens=36, gewicht=2 / 3)
    assert n == 60 and b == pytest.approx(2 / 3 * 1.5 + 1 / 3)
    assert dcf.beta_angepasst(a.tail(35), m, monate=60, mindestens=36, gewicht=2 / 3) == (None, 35)


def test_monatsrendite_enthaelt_dividenden_und_kennt_luecken():
    k = pd.DataFrame({"close": [100.0, 100.0, 99.0, 99.0], "dividende": [0.0, 0.0, 1.0, 0.0]}, index=pd.to_datetime(["2024-01-31", "2024-02-29", "2024-03-28", "2024-05-31"]))
    r = dcf.monatsrenditen(k, "2024-06-15")
    assert [str(p) for p in r.index] == ["2024-02", "2024-03"] and list(r) == pytest.approx([0.0, 0.0])      # April fehlt, also kein Mai
