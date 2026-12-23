"""Universum von Prognose Version 2 (docs/PROGNOSE.md, Nachtrag 23.12.2026 (2)): Regeln ohne Netz, dazu der Schutz „nur zählen“."""
import subprocess
import sys
from datetime import date

import pandas as pd
import pytest

from tradingbot.konfiguration import lade_konfiguration
from tradingbot.prognose import v2_universum as v2
from tradingbot.prognose.nur_zaehlen import antwort_kurz, fehlerort


def test_stichtage_monatlich_und_vor_dem_tresor():
    r = lade_konfiguration("prognose_v2")["universum"]
    s = v2.stichtage(r["erster_stichtag"], r["letzter_stichtag"])
    assert (len(s), s[0], s[-1]) == (98, date(2016, 10, 3), date(2024, 11, 1))
    naechster = v2.stichtage(date(2024, 12, 1), date(2024, 12, 31))[0]
    assert naechster < date(2025, 1, 1)                                       # das letzte 1-Monats-Ergebnis endet vor dem Tresor
    assert date(2018, 1, 2) in s and date(2020, 9, 1) in s                    # Neujahr und Wochenenden übersprungen


def test_es_gilt_das_meldedatum_nicht_der_berichtsstichtag():
    m = pd.DataFrame([{"stand": date(2016, 6, 30), "gemeldet": date(2016, 8, 29), "accn": "a"},
                      {"stand": date(2016, 9, 30), "gemeldet": date(2016, 12, 8), "accn": "b"}])
    assert v2.letzte_meldung(m, date(2016, 12, 1))["accn"] == "a"
    assert v2.letzte_meldung(m, date(2016, 12, 8))["accn"] == "a"             # am Meldetag selbst noch nicht
    assert v2.letzte_meldung(m, date(2016, 12, 9))["accn"] == "b"
    with pytest.raises(ValueError):
        v2.letzte_meldung(m, date(2016, 8, 1))


def test_konfigurierte_meldungen_lueckenlos_und_vor_jedem_stichtag():
    k = lade_konfiguration("prognose_v2")
    gemeldet = [m["gemeldet"] for m in k["meldungen"]]
    assert gemeldet == sorted(gemeldet) and len({m["accn"] for m in k["meldungen"]}) == 32
    assert gemeldet[0] < k["universum"]["erster_stichtag"] and gemeldet[-1] < k["universum"]["letzter_stichtag"]
    assert max((b - a).days for a, b in zip(gemeldet, gemeldet[1:])) == 171   # Lücke Juni 2019 (07.06. bis 25.11.2019)


def test_rang_fasst_gattungen_zusammen_und_puffer_verhindert_rein_und_raus():
    r = v2.raenge(pd.DataFrame([("A", 5.0), ("B", 4.0), ("B", 4.0), ("C", 1.0)], columns=["firma", "wert"]))
    assert r.to_dict() == {"B": 1, "A": 2, "C": 3}
    rang = pd.Series({"X": 480, "Y": 500, "Z": 501, "W": 450})
    assert v2.band(set(), rang, 501, 451) == {"Z"}
    assert v2.band({"X", "W"}, rang, 501, 451) == {"X", "Z"}                  # X bleibt im Puffer, W ist zu groß geworden


SP = pd.DataFrame([
    {"von": pd.Timestamp("2010-01-01"), "bis": pd.Timestamp("2016-10-01"), "cik": 1, "vorgaenger_ciks": []},     # ging am ersten Tag
    {"von": pd.Timestamp("2010-01-01"), "bis": pd.Timestamp("2017-05-01"), "cik": 2, "vorgaenger_ciks": [22]},
    {"von": pd.Timestamp("2020-06-22"), "bis": pd.NaT, "cik": 3, "vorgaenger_ciks": []},
    {"von": pd.NaT, "bis": pd.NaT, "cik": None, "vorgaenger_ciks": None}])


def test_sp500_regel_ohne_vorausschau():
    b = "2016-10-01"
    assert v2.sp500_bis(SP, b, date(2020, 6, 1)) == {2, 22}                   # Aufsteiger 3 bleibt bis zum Aufstieg dabei
    assert v2.sp500_bis(SP, b, date(2020, 6, 22)) == {2, 22, 3}               # am Tag des Aufstiegs ausgeschlossen
    assert v2.sp500_bis(SP, date(2018, 1, 2), date(2018, 1, 2)) == set()      # Vergleich (b): frühere Mitglieder erlaubt
    assert v2.sp500_bis(SP, b) == {2, 22, 3}                                  # Vergleich (c): Vorausschau, nur gezählt
    assert v2.sp500_bis(SP, b, date(2020, 6, 1), {2: 99}) == {99, 22}         # Umgründung behält die Vergangenheit


@pytest.mark.parametrize("a, b", [
    ("Goodyear Tire & Rubber Co. (The)", "GOODYEAR TIRE & RUBBER CO /OH/"), ("U.S. Cellular Corp.", "US CELLULAR CORP"),
    ("PERRIGO COMPANY PUBLIC LIMITED COMPANY", "Perrigo Co plc"), ("Liberty Broadband Corp., Class C, NVS", "Liberty Broadband Corp"),
    ("CoreLogic Inc/United States", "CORELOGIC, INC."), ("A. O. SMITH CORPORATION", "AO Smith Corp")])
def test_namensschluessel_gleich(a, b):
    assert v2.namensschluessel(a) == v2.namensschluessel(b)


def test_fussnoten():
    assert v2.ohne_fussnote("U.S. Cellular Corp.a,b") == "U.S. Cellular Corp."
    assert v2.ohne_fussnote("Coherent Inc.(a)(b)") == "Coherent Inc."
    assert v2.ohne_fussnote("Match Group Inc") == "Match Group Inc"


def _tabelle(zeilen, summe):
    z = "".join(f"<tr><td>{n}</td></tr><tr><td></td><td>10</td><td>$</td><td>{w:,}</td></tr>" for n, w in zeilen)
    return ("<p>iSHARES&reg; RUSSELL 1000 ETF</p><p>June 30, 2016</p><p>COMMON STOCKS &#151; 99.7%</p>" + z +
            f"<p>TOTAL COMMON STOCKS</p><p>(Cost: $1)</p><tr><td></td><td></td><td>{summe:,}</td></tr>")


def test_bestandsliste_vollstaendig_statt_kurzfassung_und_summenpruefung():
    kurz = _tabelle([("Boeing Co. (The)", 5_000_000)], 9_000_000)
    voll = [("Boeing Co. (The)", 5_000_000), ("Charles River Laboratories</td></tr><tr><td>International Inc.a", 3_000_000), ("HEICO Corp.", 1_000_000)]
    t = v2.bestandsliste_lesen(kurz + _tabelle(voll, 9_000_000), mindestens=3)
    assert list(t["name"]) == ["Boeing Co. (The)", "Charles River Laboratories International Inc.a", "HEICO Corp."]
    assert t["wert"].sum() == 9_000_000
    with pytest.raises(v2.MeldungUnlesbar):
        v2.bestandsliste_lesen(_tabelle(voll, 9_500_000), mindestens=3)
    with pytest.raises(v2.MeldungUnlesbar):
        v2.bestandsliste_lesen(kurz, mindestens=3)


def test_handzuordnung_eindeutig_und_mit_beleg():
    k = lade_konfiguration("prognose_v2")
    assert all(h["beleg"] for h in [*k["zuordnung"], *k["nachfolger"], *k["ohne_handel"]])
    spannen: dict = {}
    for h in k["zuordnung"]:
        spannen.setdefault(v2.namensschluessel(h["name"]), []).append((h.get("ab", date(2000, 1, 1)), h.get("bis", date(2100, 1, 1)), h["cik"]))
    for s, g in spannen.items():
        g.sort()
        assert all(a[1] < b[0] or a[2] == b[2] for a, b in zip(g, g[1:])), s


def test_fehlerausgaben_zeigen_keine_werte(capsys):
    try:
        float("Schluss 123.45")
    except ValueError as f:
        assert fehlerort(f).startswith("ValueError (test_prognose_v2_universum.py:") and "123" not in fehlerort(f)
    antwort = type("A", (), {"status_code": 200, "content": b'[{"close": 123.45}]'})()
    assert antwort_kurz(antwort) == "HTTP 200, 19 Bytes"
    skript = ("from tradingbot.prognose.nur_zaehlen import fehlerausgabe_sperren as s\ns()\n"
              "raise ValueError('close 123.45')")
    r = subprocess.run([sys.executable, "-c", skript], capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 1 and "ValueError" in r.stderr and "123" not in r.stderr + r.stdout and "Traceback" not in r.stderr


@pytest.mark.parametrize("status, inhalt, erwartet", [
    (200, b'[{"date": "2020-01-02", "close": 123.45', "Antwort nicht lesbar"),            # abgeschnitten
    (500, b'[{"date": "2020-01-02", "close": 123.45}]', "ohne Meldung"),
    (400, b"close 123.45", "ohne Meldung"),
    (400, b'{"detail": "hourly request allocation"}', "hourly request allocation")])
def test_tiingo_fehler_zeigt_keine_kurse(tmp_path, status, inhalt, erwartet):
    import requests

    from tradingbot.daten.abruf import DatenFehler, VoruebergehenderFehler
    from tradingbot.daten.tiingo import TiingoClient

    antwort = requests.Response()
    antwort.status_code, antwort._content = status, inhalt
    client = object.__new__(TiingoClient)
    client._schluessel, client._limit_abwarten = "geheim", lambda: None
    client.sitzung = type("S", (), {"get": lambda self, *a, **k: antwort})()
    with pytest.raises((DatenFehler, VoruebergehenderFehler)) as f:
        client._holen("https://beispiel", {})
    assert erwartet in str(f.value) and "123" not in str(f.value)
