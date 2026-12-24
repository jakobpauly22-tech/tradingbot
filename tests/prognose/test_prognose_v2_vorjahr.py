"""Zählung „Vergleichbares Vorjahr“ für Version 2: nur künstliche Zahlen (docs/PROGNOSE.md, E3)."""
from datetime import date

import pandas as pd
import pytest

from tradingbot.prognose import v2_vorjahr as vj

BEGRIFFE = {"umsatz": ["us-gaap:Revenues", "us-gaap:Sales"], "jahresueberschuss": ["us-gaap:NetIncomeLoss"], "bilanzsumme": ["us-gaap:Assets"]}
BIS, GRENZEN = date(2024, 12, 31), (0.01, 0.05, 0.10)


def _w(jahr, bericht, wert, *, dauer=True, form="10-K"):
    z = {"end": f"{jahr}-12-31", "filed": f"{bericht}-02-20", "accn": f"A{bericht}", "form": form, "val": wert}
    return {**z, "start": f"{jahr}-01-01"} if dauer else z


def _fakten(**begriffe):
    return [{"facts": {"us-gaap": {n: {"units": {"USD": w}} for n, w in begriffe.items()}}}]


def _lauf(fakten):
    e = vj.vergleiche(vj.zeilen(fakten, BEGRIFFE, BIS), GRENZEN)
    return e.set_index([e["ende"].dt.year, "posten"])


def test_angepasstes_vorjahr_wird_nur_als_ja_oder_nein_gezaehlt():
    e = _lauf(_fakten(Revenues=[_w(2020, 2021, 100.0), _w(2020, 2022, 107.0), _w(2021, 2022, 120.0), _w(2021, 2023, 120.0), _w(2022, 2023, 130.0)]))
    z = e.loc[(2021, "umsatz")]
    assert (z["status"], z["ueber_0.01"], z["ueber_0.05"], z["ueber_0.1"]) == ("verglichen", True, True, False)
    assert not e.loc[(2022, "umsatz")][["ueber_0.01", "ueber_0.05", "ueber_0.1"]].any()
    assert not {"wert", "abweichung"} & set(e.columns)


def test_richtung_spielt_keine_rolle():
    hoch, tief = (_lauf(_fakten(Revenues=[_w(2020, 2021, 100.0), _w(2020, 2022, w), _w(2021, 2022, 120.0)])).loc[(2021, "umsatz")] for w in (120.0, 80.0))
    assert hoch.equals(tief)


def test_status_gleicher_bericht_nicht_im_bericht_und_fehlt():
    e = _lauf(_fakten(Revenues=[_w(2020, 2022, 100.0), _w(2021, 2022, 120.0)], NetIncomeLoss=[_w(2020, 2021, 5.0), _w(2021, 2022, 6.0)]))
    assert e.loc[(2021, "umsatz"), "status"] == "gleicher Bericht"
    assert e.loc[(2021, "jahresueberschuss"), "status"] == "nicht im Bericht"
    assert e.loc[(2021, "bilanzsumme"), "status"] == "fehlt"
    assert 2020 not in e.index.get_level_values(0)                       # ohne Vorjahr kein Paar


def test_begriffswechsel_und_bilanzsumme_vor_zwei_jahren():
    e = _lauf(_fakten(Revenues=[_w(2021, 2022, 90.0)], Sales=[_w(2020, 2021, 80.0), _w(2021, 2022, 100.0), _w(2021, 2023, 100.0), _w(2022, 2023, 110.0)],
                      Assets=[_w(j, b, 1.0, dauer=False) for j, b in ((2020, 2021), (2021, 2022), (2021, 2023), (2022, 2023))]))
    z = e.loc[(2022, "umsatz")]
    assert z["anderer_begriff"] and z["ueber_0.1"]
    assert e.loc[(2022, "bilanzsumme_t2"), "status"] == "nicht im Bericht"


def test_quartalsberichte_und_tresor():
    assert vj.zeilen(_fakten(Revenues=[_w(2020, 2021, 1.0, form="10-Q"), _w(2024, 2025, 1.0)]), BEGRIFFE, BIS).empty
    with pytest.raises(Exception):
        vj.zeilen([], BEGRIFFE, date(2025, 6, 30))


def test_geltendes_jahr_erst_nach_dem_meldetag_und_hoechstens_15_monate_alt():
    j = pd.DataFrame({"ende": pd.to_datetime(["2020-12-31", "2021-12-31"]), "bericht": pd.to_datetime(["2021-02-20", "2022-02-20"])})
    assert vj.geltendes_jahr(j, "2022-02-20") == pd.Timestamp("2020-12-31")
    assert vj.geltendes_jahr(j, "2022-02-21") == pd.Timestamp("2021-12-31")
    assert vj.geltendes_jahr(j, "2023-06-30") is None

def test_firma_ohne_jahrespaar_hat_kein_geltendes_jahr():
    e = vj.vergleiche(vj.zeilen(_fakten(Revenues=[_w(2020, 2021, 100.0)]), BEGRIFFE, BIS), GRENZEN)
    assert e.empty and vj.geltendes_jahr(e[["ende", "bericht"]].drop_duplicates(), "2021-06-01") is None
