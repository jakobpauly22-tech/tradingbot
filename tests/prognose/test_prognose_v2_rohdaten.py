"""Rohdaten für Prognose Version 2 (ohne Netz, künstliche Beispiele)."""
import importlib.util
import io
import zipfile
from datetime import date, datetime

import numpy as np
import pandas as pd
import pytest

from tradingbot.backtest.tresor import TresorGesperrt
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration
from tradingbot.prognose import v2_rohdaten as v2

AB, BIS = date(2015, 9, 1), date(2024, 12, 31)


def _werkzeug():
    s = importlib.util.spec_from_file_location("v2_rohdaten_werkzeug", PROJEKT_WURZEL / "tools" / "prognose_v2_rohdaten.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def test_fakten_enden_vor_dem_tresor():
    w = lambda ende, gemeldet: {"end": ende, "filed": gemeldet, "val": 1, "form": "10-K"}  # noqa: E731
    f = {"cik": 1, "entityName": "X", "facts": {"us-gaap": {"Assets": {"label": "A", "units": {"USD": [
        w("2011-12-31", "2016-02-01"), w("2023-12-31", "2024-12-31"), w("2023-12-31", "2025-01-02")]}},
        "Nur2025": {"label": "B", "units": {"USD": [w("2024-12-31", "2025-02-01")]}}}}}
    neu, n = v2.fakten_zuschneiden(f, date(2012, 1, 1), BIS)
    assert n == 1 and list(neu["facts"]["us-gaap"]) == ["Assets"]
    assert neu["facts"]["us-gaap"]["Assets"]["units"]["USD"][0]["filed"] == "2024-12-31"
    with pytest.raises(TresorGesperrt):
        v2.fakten_zuschneiden(f, AB, date(2025, 1, 1))


def _seite(zeilen):
    s = ["accessionNumber", "form", "items", "acceptanceDateTime", "filingDate", "reportDate"]
    return {n: [z[i] for z in zeilen] for i, n in enumerate(s)}


def test_meldungen_rechnen_weltzeit_in_new_yorker_zeit_um():
    t = v2.meldungen(7, [_seite([
        ("a", "8-K", "2.02,9.01", "2020-08-07T20:49:26.000Z", "2020-08-07", "2020-08-07"),       # Sommerzeit: 16:49
        ("b", "8-K", "2.02", "2020-01-31T21:05:00.000Z", "2020-01-31", "2020-01-31"),             # Winterzeit: 16:05
        ("c", "8-K", "5.02", "2020-02-01T21:05:00.000Z", "2020-02-01", "2020-02-01"),             # anderer Punkt
        ("d", "10-Q/A", "", "2020-05-01T01:30:00.000Z", "2020-05-01", "2020-03-31"),              # Vorabend in New York
        ("e", "8-K", "2.02", "2025-01-02T21:05:00.000Z", "2025-01-02", "2025-01-02")]),           # Tresor
        _seite([("a", "8-K", "2.02,9.01", "2020-08-07T20:49:26.000Z", "2020-08-07", "2020-08-07")])], AB, BIS)
    assert dict(zip(t["accn"], t["annahme_ny"])) == {"a": "2020-08-07 16:49:26", "b": "2020-01-31 16:05:00", "d": "2020-04-30 21:30:00"}


def _datensatz():
    tabellen = {
        "SUBMISSION.tsv": "ACCESSION_NUMBER\tFILING_DATE\tPERIOD_OF_REPORT\tDOCUMENT_TYPE\tISSUERCIK\nx1\t02-JAN-2020\t01-JAN-2020\t4\t0000000007\n"
                          "x2\t02-JAN-2020\t01-JAN-2020\t4\t8\nx3\t02-JAN-2025\t01-JAN-2025\t4\t7\n",
        "NONDERIV_TRANS.tsv": "\t".join(v2.KAUF_SPALTEN) + "\n" + "\n".join("\t".join([a, "1", 'Aktie "A', "01-JAN-2020", "P", "0", "10", "5.0", "A", "20", "D"])
                                                                           for a in ("x1", "x2", "x3")) + "\n",
        "REPORTINGOWNER.tsv": "\t".join(v2.MELDER_SPALTEN) + "\nx1\t99\tDirector\tNA\nx2\t98\tOfficer\tCEO\n"}
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as z:
        for n, t in tabellen.items():
            z.writestr(n, t)
    return puffer.getvalue()


def test_form4_nur_eigene_firmen_und_vor_dem_tresor():
    t = v2.form4_auszug(_datensatz(), {7}, date(2014, 10, 1), BIS)
    assert t["einreichungen"]["ACCESSION_NUMBER"].tolist() == ["x1"] and t["einreichungen"]["FILING_DATE"].tolist() == ["2020-01-02"]
    assert t["geschaefte"]["SECURITY_TITLE"].tolist() == ['Aktie "A'] and t["melder"]["RPTOWNER_TITLE"].tolist() == ["NA"]


def test_verzoegerung_in_handelstagen():
    tage = pd.bdate_range("2020-01-01", "2020-12-31").to_numpy(dtype="datetime64[ns]")
    z = lambda form, items, annahme, meldung, q: (7, "x", form, items, annahme, meldung, q)  # noqa: E731
    m = pd.DataFrame([z("8-K", "2.02", "2020-04-24 16:05:00", "2020-04-24", "2020-04-24"), z("8-K", "2.02", "2020-04-28 08:00:00", "2020-04-28", "2020-04-28"),
                      z("10-Q", "", "2020-05-01 17:00:00", "2020-05-01", "2020-03-31"), z("10-Q", "", "2020-08-03 17:00:00", "2020-08-03", "2020-06-30"),
                      z("8-K", "2.02", "2020-08-04 08:00:00", "2020-08-04", "2020-08-04"), z("10-Q/A", "", "2020-09-01 17:00:00", "2020-09-01", "2020-06-30")],
                     columns=v2.MELDUNG_SPALTEN)
    v = v2.verzoegerung(m, tage)
    assert v["tage"].iloc[0] == 5 and np.isnan(v["tage"].iloc[1]) and len(v) == 2


def test_quartale_sperrzeit_und_fortsetzen(tmp_path, monkeypatch):
    w, r = _werkzeug(), lade_konfiguration("prognose_v2")["rohdaten"]
    q = w.quartale(r)
    assert (q[0], q[-1], len(q)) == ("2014q4", "2024q4", 41)
    assert w.in_sperrzeit(r, datetime(2026, 12, 24, 10, 0)) and not w.in_sperrzeit(r, datetime(2026, 12, 24, 1, 0))
    monkeypatch.setattr(w, "ABLAGE", tmp_path)
    abrufe = []

    class Client:
        def bytes_holen(self, url):
            abrufe.append(url)
            return b'{"cik": 7, "entityName": "X", "facts": {}}'

    r = {**r, "sperrzeit": ["99:00", "99:00"]}
    w.fakten_ablegen([7], r, Client())
    w.fakten_ablegen([7], r, Client())
    assert len(abrufe) == 1 and abrufe[0].endswith("CIK0000000007.json")
