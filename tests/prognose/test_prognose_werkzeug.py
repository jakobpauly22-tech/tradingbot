"""tools/prognose_phase1.py: Zählung der Delisting-Grenzfälle und Look-ahead-Verfälschung."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import prognose_phase1 as werkzeug  # noqa: E402

sys.path.pop(0)

US = pd.bdate_range("2019-10-01", "2019-10-31")


def test_delisting_grenzfall_letzter_us_tag_vor_naechster_ausfuehrung():
    e2 = pd.Timestamp("2019-10-15")
    ziel = pd.DataFrame({"datum": [US[0]] * 3, "firma": [1, 2, 3], "ticker": ["A", "B", "C"],
                         "ausfuehrung_naechste": [e2, e2, pd.NaT], "ende_art": ["delisting", "delisting", "delisting"]})
    dl = {"CIK1": SimpleNamespace(letzter_tag=pd.Timestamp("2019-10-14"), grund="uebernahme", rendite=0.0),   # Grenzfall
          "CIK2": SimpleNamespace(letzter_tag=pd.Timestamp("2019-10-10"), grund="uebernahme", rendite=0.0),
          "CIK3": SimpleNamespace(letzter_tag=US[-1], grund="pleite", rendite=-0.3)}                          # letzter Stichtag
    g = werkzeug.delisting_grenzfaelle(ziel, dl, US).set_index("firma")["grenzfall"]
    assert g.to_dict() == {1: True, 2: False, 3: True}


def test_verfaelscht_aendert_nur_nach_dem_signaltag():
    k = pd.DataFrame({"open": 1.0, "close": 2.0, "dividende": 0.0}, index=US)
    v = werkzeug.verfaelscht(k, US[5])
    pd.testing.assert_frame_equal(v.loc[:US[5]], k.loc[:US[5]])
    assert (v.loc[US[6]:, "close"] != 2.0).all() and (v.loc[US[6]:, "dividende"] == 5.0).all()
