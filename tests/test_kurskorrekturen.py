"""Versionierte Korrekturschicht für Kursreihen (Abspaltungen S8b, Jakob 21.12.2026)."""
import pandas as pd
import pytest

from tradingbot.daten.kurskorrekturen import buche_kurskorrekturen, lade_version, pruefsumme_version, soll_rendite
from tradingbot.daten.sp500_nachbau import DatenkorrekturPasstNicht

VERSION_1_SHA = "7343af241638182f6acd8cb6226e1cd4d4c17273092ac770924d2839f4fd57dc"


def test_version_1_unveraendert():
    """Eine veröffentlichte Version wird nie geändert; Ergänzungen kommen in eine neue Version."""
    assert pruefsumme_version(1) == VERSION_1_SHA


def test_handrechnung_der_vier_faelle():
    """Gesamtrendite am Ex-Tag wie im Bericht docs/berichte/2026-12-21_abspaltungen_s8b.md."""
    soll = {e["ticker"]: soll_rendite(e) for liste in lade_version(1).values() for e in liste}
    assert soll["RTX"] == pytest.approx((49.93 + 16.92 + 0.5 * 47.32) / 86.01 - 1) == pytest.approx(0.05232, abs=1e-5)
    assert soll["DD"] == pytest.approx((76.10 / 3 + 24.81 / 3) / 30.52 - 1) == pytest.approx(0.10212, abs=1e-5)
    assert soll["BIIB"] == pytest.approx((264.23 + 0.5 * 44.98) / 281.69 - 1)
    assert soll["K"] == pytest.approx((52.50 + 0.25 * 13.35) / 59.51 - 1)


def test_unbekannte_version():
    with pytest.raises(KeyError):
        lade_version(99)


def _eintrag(**kw):
    e = {"ticker": "X", "datum": "2023-01-04", "reihe_vortag": 100.0, "reihe_ex": 80.0, "reihe_dividende_ex": 0.0,
         "vortag_roh": 100.0, "mutter_roh": 80.0, "reverse_split": 1.0, "toechter": [{"verhaeltnis": 0.5, "kurs_roh": 44.0}]}
    return e | kw


def _reihe():
    tage = pd.bdate_range("2023-01-02", "2023-01-06")
    return pd.DataFrame({"close": [100.0, 100.0, 80.0, 81.0, 82.0], "dividende": 0.0}, index=tage)


def test_ausschuettung_ergibt_die_soll_rendite_und_laesst_kurse_unveraendert():
    k = _reihe()
    e = _eintrag()
    neu = buche_kurskorrekturen(k, [e])
    t = pd.Timestamp("2023-01-04")
    r = (neu.loc[t, "close"] + neu.loc[t, "dividende"]) / neu.loc[pd.Timestamp("2023-01-03"), "close"] - 1
    assert r == pytest.approx(soll_rendite(e)) == pytest.approx(0.02)
    assert (neu["close"] == k["close"]).all() and neu["dividende"].drop(t).eq(0).all()
    # negative Korrektur (Faktor zu groß): Reihe +17,8 %, soll +10,2 %
    k2 = _reihe()
    k2.loc[pd.Timestamp("2023-01-04"), "close"] = 117.8
    neu2 = buche_kurskorrekturen(k2, [_eintrag(reihe_ex=117.8, mutter_roh=91.8, toechter=[{"verhaeltnis": 1.0, "kurs_roh": 18.4}])])
    assert neu2.loc[t, "dividende"] == pytest.approx((0.102 - 0.178) * 100.0)


def test_schutz_bei_abweichender_reihe_und_ausserhalb():
    with pytest.raises(DatenkorrekturPasstNicht):
        buche_kurskorrekturen(_reihe(), [_eintrag(reihe_vortag=99.0)])
    lueckig = _reihe().drop(pd.Timestamp("2023-01-04"))
    with pytest.raises(DatenkorrekturPasstNicht):
        buche_kurskorrekturen(lueckig, [_eintrag()])
    for tag in ("2023-01-02", "2022-12-01", "2023-02-01"):                # erster Tag oder außerhalb: unverändert
        assert buche_kurskorrekturen(_reihe(), [_eintrag(datum=tag)]).equals(_reihe())
