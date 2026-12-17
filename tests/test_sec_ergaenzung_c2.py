"""tools/sec_ergaenzung_c2.py (SEC-Lücke A2, Abnahme C2 Teil 1, Umsetzungsplan Schritt 5): Auswahl der Kandidaten,
Zählung mit dei getrennt (A7), Kriterium, Netzsperre. Ohne Netz."""
import importlib.util
from pathlib import Path

import pandas as pd
import pytest

from tradingbot.betrieb.secergaenzung import Kandidat


def werkzeug():
    pfad = Path(__file__).parents[1] / "tools" / "sec_ergaenzung_c2.py"
    spec = importlib.util.spec_from_file_location("werkzeug_sec_ergaenzung_c2", pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


w = werkzeug()


def _k(accn, form, filed, periode):
    return Kandidat(cik=1, accn=accn, form=form, filed=filed, berichtsdatum=periode, primaerdokument="x.htm")


def test_auswahl_juli():
    ks = [_k("a", "10-Q", "2026-07-28", "2026-06-30"), _k("b", "10-Q", "2026-08-07", "2026-06-30"),
          _k("c", "10-Q", "2026-10-29", "2026-09-30"), _k("d", "10-Q/A", "2026-08-10", "2026-06-30"),
          _k("e", "10-Q", "2026-10-02", "2026-06-30")]
    assert [k.accn for k in w.waehle_juli(ks)] == ["a", "b"]


def test_zusammenfassen_dei_getrennt():
    t = pd.DataFrame({"taxonomie": ["us-gaap", "us-gaap", "us-gaap", "dei"],
                      "ergebnis": ["gleich", "gleich", "fehlt in FSDS", "fehlt in FSDS"]})
    assert w.zusammenfassen(t) == {"gleich": 2, "abweichend": 0, "fehlt in FSDS": 1, "nicht eindeutig": 0,
                                   "dei": 1, "dei_in_fsds": 0}


def test_kriterium():
    gut = pd.DataFrame({"sub_ok": [True, True], "gleich": [40, 50], "abweichend": [0, 0]})
    assert w.bestanden(gut, 2)
    assert not w.bestanden(gut, 3)                                             # eine Einreichung fehlt
    assert not w.bestanden(gut.assign(abweichend=[0, 1]), 2)
    assert not w.bestanden(gut.assign(sub_ok=[True, False]), 2)
    assert not w.bestanden(gut.assign(gleich=[0, 0]), 2)                       # nichts geprüft


def test_netz_nur_archiv_und_fsds():
    with pytest.raises(RuntimeError, match="nur SEC-Archiv und FSDS"):
        w.NurArchivUndFsds().get("https://data.sec.gov/api/xbrl/companyfacts/CIK0000936340.json")
