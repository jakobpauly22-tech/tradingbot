"""daten/fsds.py (SEC-Lücke A2, Umsetzungsplan Schritt 5): FSDS-Gegenprobe – Rundung von Periodenende und Dauer,
Zuordnung der Einheiten, Abgleich je Fakt, Prüfung der Einreichung in sub.txt, Auszug aus dem Zip. Ohne Netz."""
import gzip
import io
import json
import zipfile

import pandas as pd
import pytest

from tradingbot.daten import fsds


def test_quartal_und_url():
    assert fsds.quartal_der_einreichung("2026-07-30") == "2026q3"
    assert fsds.quartal_der_einreichung("2026-10-01") == "2026q4"
    assert fsds.fsds_url("2026q3") == "https://www.sec.gov/files/dera/data/financial-statement-data-sets/2026q3.zip"


@pytest.mark.parametrize("datum, erwartet", [
    ("2026-06-30", "2026-06-30"), ("2026-03-28", "2026-03-31"), ("2026-04-02", "2026-03-31"),
    ("2025-09-27", "2025-09-30"), ("2026-01-03", "2025-12-31"), ("2026-02-13", "2026-01-31"),
    ("2026-02-15", "2026-02-28"),                        # 15 Tage zurück, 13 vor: späteres Monatsende
    ("2026-04-15", "2026-04-30")])                       # gleicher Abstand (15/15): späteres Monatsende
def test_monatsende_runden(datum, erwartet):
    assert fsds.monatsende_runden(datum) == pd.Timestamp(erwartet)


def test_quartale():
    assert fsds.quartale(None, "2026-06-30") == 0
    assert fsds.quartale(pd.NaT, "2026-06-30") == 0
    assert fsds.quartale("2026-04-01", "2026-06-30") == 1
    assert fsds.quartale("2026-01-01", "2026-06-30") == 2
    assert fsds.quartale("2025-07-01", "2026-06-30") == 4
    assert fsds.quartale("2024-09-29", "2025-09-27") == 4     # 52-Wochen-Jahr
    assert fsds.quartale("2025-12-28", "2026-03-28") == 1     # 13 Wochen


def test_runden_4():
    assert str(fsds.runden_4(529e6)) == "529000000.0000"
    assert str(fsds.runden_4(1.23456)) == "1.2346"
    assert str(fsds.runden_4(155720000000.0)) == "155720000000.0000"


def test_zuordnung_der_einheiten():
    assert fsds.UOM_ZUORDNUNG["USD"] == "USD" and fsds.UOM_ZUORDNUNG["shares"] == "shares"
    assert "USD/shares" not in fsds.UOM_ZUORDNUNG and "pure" not in fsds.UOM_ZUORDNUNG


def _fakten(zeilen):
    t = pd.DataFrame(zeilen, columns=["taxonomie", "konzept", "einheit", "start", "ende", "wert"])
    t["start"], t["ende"] = pd.to_datetime(t["start"]), pd.to_datetime(t["ende"])
    return t.assign(accn="A", form="10-Q")


def _num(zeilen):
    return pd.DataFrame(zeilen, columns=fsds.NUM_SPALTEN)


def test_abgleich_je_fakt():
    fakten = _fakten([
        ("us-gaap", "NetIncomeLoss", "USD", "2026-01-01", "2026-06-30", 529e6),     # gleich (qtrs 2)
        ("us-gaap", "Assets", "USD", None, "2026-06-30", 56e9),                      # abweichend
        ("us-gaap", "Revenues", "USD", "2026-04-01", "2026-06-30", 3e9),             # fehlt (nur mit coreg)
        ("us-gaap", "Liabilities", "USD", None, "2026-06-30", 40e9),                 # nicht eindeutig
        ("us-gaap", "CommonStockSharesOutstanding", "shares", None, "2026-06-30", 208e6),  # gleich, shares
        ("dei", "EntityCommonStockSharesOutstanding", "shares", None, "2026-07-20", 208e6),  # fehlt (A7)
        ("us-gaap", "ProfitLoss", "EUR/shares", "2026-01-01", "2026-06-30", 1.0),    # Einheit ohne Zuordnung
    ])
    num = _num([
        ("A", "NetIncomeLoss", "us-gaap/2026", "20260630", "2", "USD", "", "", "529000000.0000"),
        ("A", "NetIncomeLoss", "us-gaap/2026", "20260630", "1", "USD", "", "", "282000000.0000"),   # anderes qtrs
        ("A", "Assets", "us-gaap/2025", "20260630", "0", "USD", "", "", "56100000000.0000"),
        ("A", "Revenues", "us-gaap/2026", "20260630", "1", "USD", "", "DTE Electric", "3000000000.0000"),
        ("A", "Revenues", "us-gaap/2026", "20260630", "1", "USD", "BusinessSegments=X;", "", "3000000000.0000"),
        ("A", "Liabilities", "us-gaap/2026", "20260630", "0", "USD", "", "", "40000000000.0000"),
        ("A", "Liabilities", "us-gaap/2026", "20260630", "0", "USD", "", "", "40000000001.0000"),
        ("A", "CommonStockSharesOutstanding", "us-gaap/2026", "20260630", "0", "shares", "", "", "208000000.0000"),
        ("B", "Assets", "us-gaap/2026", "20260630", "0", "USD", "", "", "56000000000.0000"),       # andere accn
    ])
    t = fsds.abgleich(fakten, num, "A").set_index("konzept")
    assert t.loc["NetIncomeLoss", "ergebnis"] == fsds.GLEICH and t.loc["NetIncomeLoss", "qtrs"] == "2"
    assert t.loc["Assets", "ergebnis"] == fsds.ABWEICHEND and t.loc["Assets", "fsds_wert"] == "56100000000.0000"
    assert t.loc["Revenues", "ergebnis"] == fsds.FEHLT
    assert t.loc["Liabilities", "ergebnis"] == fsds.NICHT_EINDEUTIG
    assert t.loc["CommonStockSharesOutstanding", "ergebnis"] == fsds.GLEICH
    assert t.loc["EntityCommonStockSharesOutstanding", "ergebnis"] == fsds.FEHLT
    assert t.loc["EntityCommonStockSharesOutstanding", "ddate"] == "20260731"
    assert t.loc["ProfitLoss", "ergebnis"] == fsds.FEHLT and "ohne Zuordnung" in t.loc["ProfitLoss", "hinweis"]


def test_abgleich_taxonomie_ueber_version():
    fakten = _fakten([("us-gaap", "Assets", "USD", None, "2026-06-30", 1e9)])
    num = _num([("A", "Assets", "0000000000-26-000001", "20260630", "0", "USD", "", "", "1000000000.0000")])  # eigener Begriff
    assert fsds.abgleich(fakten, num, "A")["ergebnis"].iloc[0] == fsds.FEHLT


def test_abgleich_rundung_auf_4_stellen():
    fakten = _fakten([("us-gaap", "Assets", "USD", None, "2026-06-30", 1.23456)])
    gleich = _num([("A", "Assets", "us-gaap/2026", "20260630", "0", "USD", "", "", "1.2346")])
    anders = _num([("A", "Assets", "us-gaap/2026", "20260630", "0", "USD", "", "", "1.2345")])
    assert fsds.abgleich(fakten, gleich, "A")["ergebnis"].iloc[0] == fsds.GLEICH
    assert fsds.abgleich(fakten, anders, "A")["ergebnis"].iloc[0] == fsds.ABWEICHEND


def _sub(zeilen):
    leer = {s: "" for s in fsds.SUB_SPALTEN}
    return pd.DataFrame([{**leer, **z} for z in zeilen], columns=fsds.SUB_SPALTEN)


def test_einreichung_pruefen():
    sub = _sub([{"adsh": "A", "cik": "936340", "aciks": "28385"}, {"adsh": "B", "cik": "28385"},
                {"adsh": "C", "cik": "1"}, {"adsh": "C", "cik": "1"}])
    assert fsds.einreichung_pruefen(sub, "A", 936340) == (True, "unter Mutter-CIK 936340; Mitanmelder (aciks): 28385")
    ok, text = fsds.einreichung_pruefen(sub, "B", 936340)
    assert not ok and "CIK 28385" in text
    assert fsds.einreichung_pruefen(sub, "X", 936340) == (False, "nicht in sub.txt")
    assert not fsds.einreichung_pruefen(sub, "C", 1)[0]


def test_auszug_und_ablage(tmp_path):
    sub = "\t".join(fsds.SUB_SPALTEN + ["detail"]) + "\n" + \
          "A\t936340\tDTE ENERGY CO\t10-Q\t20260630\t2026\tQ2\t20260728\t2\t28385\t0\n" + \
          "B\t1\tANDERE \"FIRMA\"\t10-Q\t20260630\t2026\tQ2\t20260728\t1\t\t0\n"
    num = "\t".join(fsds.NUM_SPALTEN + ["footnote"]) + "\n" + \
          "A\tNetIncomeLoss\tus-gaap/2026\t20260630\t2\tUSD\t\t\t529000000.0000\t\n" + \
          "B\tAssets\tus-gaap/2026\t20260630\t0\tUSD\t\t\t1.0000\t\n"
    pfad = tmp_path / "2026q3.zip"
    with zipfile.ZipFile(pfad, "w") as z:
        z.writestr("sub.txt", sub)
        z.writestr("num.txt", num)
    s, n = fsds.auszug(pfad, ["A"])
    assert list(s["adsh"]) == ["A"] and s["aciks"].iloc[0] == "28385"
    assert list(n["adsh"]) == ["A"] and n["segments"].iloc[0] == "" and n["value"].iloc[0] == "529000000.0000"
    kennung = fsds.zip_kennung(pfad)
    assert len(kennung["sha256"]) == 64 and kennung["groesse"] == pfad.stat().st_size
    ziel = fsds.auszug_ablegen(tmp_path / "fsds", "2026q3", s, n, kennung, url="u", abgerufen="t")
    meta = json.loads((ziel / "zip.json").read_text(encoding="utf-8"))
    assert meta["sha256"] == kennung["sha256"] and meta["quartal"] == "2026q3"
    zurueck = pd.read_csv(io.BytesIO(gzip.decompress((ziel / "num.tsv.gz").read_bytes())), sep="\t", dtype=str,
                          keep_default_na=False)
    assert zurueck.equals(n.reset_index(drop=True))
