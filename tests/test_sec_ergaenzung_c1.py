"""tools/sec_ergaenzung_c1.py (SEC-Lücke A2, Abnahme C1, Umsetzungsplan Schritt 4): Vergleich in beide Richtungen,
Auswahl der Einreichungen, Netzsperre außerhalb des SEC-Archivs. Ohne Netz."""
import importlib.util
from pathlib import Path

import pandas as pd
import pytest


def werkzeug():
    pfad = Path(__file__).parents[1] / "tools" / "sec_ergaenzung_c1.py"
    spec = importlib.util.spec_from_file_location("werkzeug_sec_ergaenzung_c1", pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


w = werkzeug()


def _t(zeilen):
    t = pd.DataFrame(zeilen, columns=["taxonomie", "konzept", "einheit", "start", "ende", "wert"])
    t["start"], t["ende"] = pd.to_datetime(t["start"]), pd.to_datetime(t["ende"])
    return t


def test_vergleich_in_beide_richtungen():
    cf = _t([("us-gaap", "Assets", "USD", None, "2026-03-31", 55108e6),
             ("us-gaap", "NetIncomeLoss", "USD", "2026-01-01", "2026-03-31", 247e6),
             ("dei", "EntityCommonStockSharesOutstanding", "shares", None, "2026-03-31", 208028313)])
    gleich = w.vergleiche(cf, cf.copy())
    assert gleich == {"cf": 3, "leser": 3, "gleich": 3, "abweichungen": []}
    leser = _t([("us-gaap", "Assets", "USD", None, "2026-03-31", 55109e6),                        # Wert anders
                ("us-gaap", "NetIncomeLoss", "USD", "2026-01-02", "2026-03-31", 247e6),            # Start anders
                ("dei", "EntityCommonStockSharesOutstanding", "shares", None, "2026-03-31", 208028313)])
    v = w.vergleiche(cf, leser)
    assert v["gleich"] == 1 and len(v["abweichungen"]) == 3
    assert any(a.startswith("Wert: us-gaap:Assets") for a in v["abweichungen"])
    assert any(a.startswith("nur companyfacts: us-gaap:NetIncomeLoss") for a in v["abweichungen"])
    assert any(a.startswith("nur Leser: us-gaap:NetIncomeLoss") for a in v["abweichungen"])
    einheit = w.vergleiche(cf.iloc[:1], cf.iloc[:1].assign(einheit="EUR"))                       # Einheit anders
    assert einheit["gleich"] == 0 and len(einheit["abweichungen"]) == 2


def test_auswahl_der_einreichungen():
    subs = {"filings": {"recent": {
        "accessionNumber": ["a1", "a2", "a3", "a4", "a5"],
        "filingDate": ["2026-02-17", "2026-04-30", "2026-07-30", "2026-03-01", "2025-10-31"],
        "form": ["10-K", "10-Q", "10-Q", "10-K/A", "10-K"],
        "reportDate": ["2025-12-31", "2026-03-31", "2026-06-30", "2025-12-31", "2025-09-27"],
        "primaryDocument": ["x.htm"] * 5, "isXBRL": [1] * 5}}}
    t = w.einreichungen(subs)
    versorger = w.waehle(t, 936340)
    assert versorger["10-K"]["accessionNumber"] == "a1" and versorger["10-Q"]["accessionNumber"] == "a2"
    apple = w.waehle(t, 320193)
    assert apple["10-K"]["accessionNumber"] == "a5" and apple["10-Q"]["accessionNumber"] == "a2"   # Quartalsende im März


def test_netz_nur_fuer_das_sec_archiv():
    with pytest.raises(RuntimeError, match="nur SEC-Archiv"):
        w.NurArchiv().get("https://data.sec.gov/api/xbrl/companyfacts/CIK0000936340.json")
