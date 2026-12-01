"""SEC-Lücke A2, Schritt 2 (Jakob 01.12.2026): Kandidatenregel, Abruf über index.json, Ablage mit SHA-256
(betrieb/secergaenzung.py). Die SEC ist durch eine gefälschte Sitzung ersetzt; die Instanz ist die verkleinerte
Testdatei des DTE-10-Q vom Juli 2026 aus Schritt 1."""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

import pytest

from tradingbot.betrieb import secergaenzung as se
from tradingbot.betrieb.secaktualisierung import hoechste_rate
from tradingbot.betrieb.speicher import BetriebsbereichGesperrt
from tradingbot.daten import schicht
from tradingbot.daten.abruf import DatenFehler, Drossel
from tradingbot.daten.sec import SecClient, SecGesperrt

UA = "Test test@example.com"
XBRL_DATEIEN = Path(__file__).resolve().parents[1] / "daten" / "xbrl"
DTE_JULI = gzip.decompress((XBRL_DATEIEN / "0000936340-26-000146.xml.gz").read_bytes())
DTE_ORDNER = "https://www.sec.gov/Archives/edgar/data/936340/000093634026000146"


# --- Kandidatenregel ----------------------------------------------------------------------------------------------
def _subs(*zeilen, files=()):
    """submissions mit Zeilen (accn, filingDate, form, isXBRL[, primaryDocument])."""
    spalten = {"accessionNumber": [], "filingDate": [], "form": [], "isXBRL": [], "reportDate": [], "primaryDocument": []}
    for z in zeilen:
        a, d, f, x = z[:4]
        for s, w in zip(spalten, (a, d, f, x, "2026-06-30", z[4] if len(z) > 4 else "doc.htm")):
            spalten[s].append(w)
    return {"filings": {"recent": spalten, "files": list(files)}}


def _cf(*accns, dei=()):
    """companyfacts mit je einem us-gaap-Fakt je accn und dei-Fakten je accn in `dei`."""
    return {"facts": {"us-gaap": {"Assets": {"units": {"USD": [{"accn": a, "val": 1} for a in accns]}}},
                      "dei": {"EntityCommonStockSharesOutstanding": {"units": {"shares": [{"accn": a, "val": 1} for a in dei]}}}}}


def test_accn_der_companyfacts_alle_taxonomien_und_leer():
    assert se.accn_der_companyfacts(_cf("0000000001-26-000001", dei=["0000000001-26-000002"])) == {
        "0000000001-26-000001", "0000000001-26-000002"}
    assert se.accn_der_companyfacts(None) == frozenset()


def test_kandidatenregel_formular_xbrl_companyfacts_untergrenze_wartefrist():
    subs = _subs(
        ("0000000001-26-000010", "2026-07-28", "10-Q", 1),     # Kandidat
        ("0000000001-26-000011", "2026-07-28", "10-Q", 0),     # ohne XBRL
        ("0000000001-26-000012", "2026-07-28", "8-K", 1),      # Formular nicht nach den Regeln
        ("0000000001-26-000013", "2026-02-17", "10-K", 1),     # steht in den companyfacts
        ("0000000001-26-000014", "2026-03-01", "10-K/A", 1),   # nur dei-Fakt in den companyfacts (A10): kein Kandidat
        ("0000000001-26-000015", "2026-05-01", "10-Q/A", 1),
        ("0000000001-26-000016", "2026-04-01", "10-KT", 1),
        ("0000000001-26-000017", "2026-04-02", "10-K/A", 1),
        ("0000000001-26-000018", "2026-04-02", "S-4", 1),
        ("0000000001-25-000001", "2025-01-01", "10-K", 1),     # genau die Untergrenze (A1): Kandidat
        ("0000000001-24-000009", "2024-12-31", "10-K", 1),     # davor: nur gezählt
        ("0000000001-26-000020", "2026-12-02", "10-Q", 1),     # Lauf 05.12.: genau 3 Tage (A2) → Kandidat
        ("0000000001-26-000021", "2026-12-03", "10-Q", 1),     # 2 Tage → Wartefrist
    )
    e = se.erkenne_kandidaten(1, subs, se.accn_der_companyfacts(_cf("0000000001-26-000013", dei=["0000000001-26-000014"])),
                              "2026-12-05")
    assert [k.accn for k in e.kandidaten] == ["0000000001-25-000001", "0000000001-26-000016", "0000000001-26-000017",
                                              "0000000001-26-000015", "0000000001-26-000010", "0000000001-26-000020"]
    assert [k.accn for k in e.vor_untergrenze] == ["0000000001-24-000009"]
    assert [k.accn for k in e.in_wartefrist] == ["0000000001-26-000021"]
    assert e.seiten_fehlen == []
    k = e.kandidaten[-2]
    assert (k.cik, k.form, k.filed, k.berichtsdatum, k.primaerdokument) == (1, "10-Q", "2026-07-28", "2026-06-30", "doc.htm")


def test_lauftag_mit_uhrzeit_zaehlt_als_kalendertag():
    subs = _subs(("0000000001-26-000020", "2026-12-02", "10-Q", 1))
    assert len(se.erkenne_kandidaten(1, subs, frozenset(), "2026-12-05 23:59").kandidaten) == 1
    assert len(se.erkenne_kandidaten(1, subs, frozenset(), "2026-12-04 00:01").in_wartefrist) == 1


def test_zusatzseiten_nur_ab_untergrenze_geladen_und_fehlende_gemeldet():
    alt = {"name": "CIK0000000001-submissions-002.json", "filingFrom": "2001-01-01", "filingTo": "2024-12-30"}
    neu = {"name": "CIK0000000001-submissions-001.json", "filingFrom": "2024-06-01", "filingTo": "2025-03-01"}
    subs = _subs(("0000000001-26-000010", "2026-07-28", "10-Q", 1), files=[neu, alt])
    geladen = []

    def seite(name):
        geladen.append(name)
        return _subs(("0000000001-25-000002", "2025-02-20", "10-K", 1), ("0000000001-24-000003", "2024-11-01", "10-Q", 1),
                     ("0000000001-26-000010", "2026-07-28", "10-Q", 1))["filings"]["recent"]

    e = se.erkenne_kandidaten(1, subs, frozenset(), "2026-12-05", seite_laden=seite)
    assert geladen == [neu["name"]]                          # die Seite bis 2024 wird nicht geladen
    assert [k.accn for k in e.kandidaten] == ["0000000001-25-000002", "0000000001-26-000010"]   # accn nur einmal
    assert [k.accn for k in e.vor_untergrenze] == ["0000000001-24-000003"]

    def kaputt(name):
        raise DatenFehler("nicht gefunden")

    assert se.erkenne_kandidaten(1, subs, frozenset(), "2026-12-05", seite_laden=kaputt).seiten_fehlen == [
        f"{neu['name']} (nicht gefunden)"]
    assert se.erkenne_kandidaten(1, subs, frozenset(), "2026-12-05").seiten_fehlen == [neu["name"]]


# --- gefälschte SEC -----------------------------------------------------------------------------------------------
class _Uhr:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def schlafen(self, s):
        self.t += s


class _Antwort:
    def __init__(self, status, *, daten=None, inhalt=b""):
        self.status_code, self._daten = status, daten
        self.content = json.dumps(daten).encode() if daten is not None else inhalt
        self.text = self.content.decode("utf-8", "replace")
        self.headers = {}

    def json(self):
        return self._daten


def _index(*namen):
    return {"directory": {"name": "/Archives/edgar/data/936340/000093634026000146",
                          "item": [{"name": n, "type": "text.gif", "size": "1"} for n in
                                   ("0000936340-26-000146-index.htm", "dte-20260630.htm", *namen, "Financial_Report.xlsx")]}}


class _SEC:
    """Gefälschte Sitzung: `antworten[url]` ist eine Liste, die nacheinander abgegeben wird (letzte bleibt stehen)."""

    def __init__(self, antworten: dict, uhr: _Uhr | None = None):
        self.antworten, self.uhr, self.aufrufe = antworten, uhr, []

    def get(self, url, headers=None, timeout=None):
        assert headers["User-Agent"] == UA
        self.aufrufe.append((self.uhr() if self.uhr else None, url))
        liste = self.antworten[url]
        return liste.pop(0) if len(liste) > 1 else liste[0]


def _dte_sec(index=None, instanz=DTE_JULI, ordner=DTE_ORDNER, uhr=None):
    return _SEC({f"{ordner}/index.json": [_Antwort(200, daten=index or _index("dte-20260630_htm.xml"))],
                 f"{ordner}/dte-20260630_htm.xml": [_Antwort(200, inhalt=instanz)]}, uhr)


def _client(sec, drossel=None, schlafen=None):
    return SecClient(UA, sitzung=sec, drossel=drossel or Drossel(0.0), pausen=(1, 2), schlafen=schlafen or (lambda s: None),
                     cache_wurzel=Path("unbenutzt"))


DTE_KANDIDAT = se.Kandidat(cik=936340, accn="0000936340-26-000146", form="10-Q", filed="2026-07-28",
                           berichtsdatum="2026-06-30", primaerdokument="dte-20260630.htm")


def _jetzt():
    from datetime import datetime, timezone
    return datetime(2026, 12, 5, 9, 0, tzinfo=timezone.utc)


# --- Abruf und Ablage ---------------------------------------------------------------------------------------------
def test_abruf_index_dann_instanz_ablage_mit_sha_und_nie_neu_geladen(tmp_path):
    sec = _dte_sec()
    inst = se.instanz_holen(_client(sec), DTE_KANDIDAT, wurzel=tmp_path, jetzt=_jetzt)
    assert [u for _, u in sec.aufrufe] == [f"{DTE_ORDNER}/index.json", f"{DTE_ORDNER}/dte-20260630_htm.xml"]
    sha = hashlib.sha256(DTE_JULI).hexdigest()
    assert (inst.neu, inst.name, inst.sha256, inst.groesse) == (True, "dte-20260630_htm.xml", sha, len(DTE_JULI))
    assert gzip.decompress((tmp_path / "0000936340-26-000146.xml.gz").read_bytes()) == DTE_JULI   # Bytes unverändert
    meta = json.loads((tmp_path / "0000936340-26-000146.json").read_text(encoding="utf-8"))
    assert meta == {"cik": 936340, "accn": "0000936340-26-000146", "form": "10-Q", "filed": "2026-07-28",
                    "name": "dte-20260630_htm.xml", "url": f"{DTE_ORDNER}/dte-20260630_htm.xml", "groesse": len(DTE_JULI),
                    "sha256": sha, "abgerufen_um": "2026-12-05T09:00:00+00:00"}
    assert sorted(p.name for p in tmp_path.iterdir()) == ["0000936340-26-000146.json", "0000936340-26-000146.xml.gz"]

    zweite = se.instanz_holen(_client(sec), DTE_KANDIDAT, wurzel=tmp_path)
    assert len(sec.aufrufe) == 2 and zweite.neu is False and zweite.sha256 == sha
    assert se.instanz_lesen("0000936340-26-000146", tmp_path)[0] == DTE_JULI


def test_veraenderte_ablage_ist_fehler_und_wird_nicht_neu_geladen(tmp_path):
    sec = _dte_sec()
    se.instanz_holen(_client(sec), DTE_KANDIDAT, wurzel=tmp_path)
    datei = tmp_path / "0000936340-26-000146.xml.gz"
    datei.write_bytes(gzip.compress(DTE_JULI + b" ", mtime=0))
    with pytest.raises(DatenFehler, match="SHA-256"):
        se.instanz_holen(_client(sec), DTE_KANDIDAT, wurzel=tmp_path)
    assert len(sec.aufrufe) == 2


def test_abgebrochene_ablage_ohne_angaben_wird_neu_geladen(tmp_path):
    (tmp_path / "0000936340-26-000146.xml.gz").write_bytes(b"halb")
    sec = _dte_sec()
    assert se.instanz_holen(_client(sec), DTE_KANDIDAT, wurzel=tmp_path).neu is True
    assert len(sec.aufrufe) == 2


@pytest.mark.parametrize("index, text", [
    (_index(), "0 Dateien"),
    (_index("dte-20260630_htm.xml", "dte-20260630b_htm.xml"), "2 Dateien"),
    (_index("dte-20260331_htm.xml"), "passt nicht zu primaryDocument"),
    (_index("../dte-20260630_htm.xml"), "ungültiger Dateiname"),
])
def test_ordner_ohne_genau_eine_passende_instanz_keine_ergaenzung(tmp_path, index, text):
    sec = _dte_sec(index=index)
    with pytest.raises(se.ErgaenzungAbgelehnt, match=text):
        se.instanz_holen(_client(sec), DTE_KANDIDAT, wurzel=tmp_path)
    assert len(sec.aufrufe) == 1 and not list(tmp_path.iterdir())


@pytest.mark.parametrize("inhalt, text", [
    (b"<html><body>Fehlerseite</body></html>", "keine XBRL-Instanz"),
    (b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><xbrl/>', "nicht lesbar"),
    (b"<xbrl", "nicht lesbar"),
])
def test_inhalt_keine_xbrl_instanz_keine_ablage(tmp_path, inhalt, text):
    with pytest.raises(se.ErgaenzungAbgelehnt, match=text):
        se.instanz_holen(_client(_dte_sec(instanz=inhalt)), DTE_KANDIDAT, wurzel=tmp_path)
    assert not list(tmp_path.iterdir())


def test_429_wird_mit_pause_wiederholt_403_bricht_ab(tmp_path):
    pausen = []
    sec = _dte_sec()
    sec.antworten[f"{DTE_ORDNER}/dte-20260630_htm.xml"] = [_Antwort(429), _Antwort(503), _Antwort(200, inhalt=DTE_JULI)]
    assert se.instanz_holen(_client(sec, schlafen=pausen.append), DTE_KANDIDAT, wurzel=tmp_path).neu is True
    assert pausen == [1, 2] and len(sec.aufrufe) == 4

    gesperrt = _dte_sec()
    gesperrt.antworten[f"{DTE_ORDNER}/index.json"] = [_Antwort(403)]
    with pytest.raises(SecGesperrt):
        se.instanz_holen(_client(gesperrt, schlafen=pausen.append), DTE_KANDIDAT, wurzel=tmp_path / "b")
    assert len(gesperrt.aufrufe) == 1 and not (tmp_path / "b").exists()


def test_drossel_gilt_fuer_beide_anfragen_hoechstens_8_je_sekunde(tmp_path):
    """Drei Kandidaten, je zwei Anfragen, über eine Drossel mit dem Abstand aus der Konfiguration (8/s) und einer
    nachgestellten Uhr: jede Anfrage mindestens 1/8 s nach der vorigen, höchstens 8 in jeder Sekunde."""
    from tradingbot.konfiguration import lade_konfiguration

    je_sekunde = float(lade_konfiguration("fundamental")["sec"]["max_anfragen_pro_sekunde"])
    assert je_sekunde == 8
    uhr = _Uhr()
    drossel = Drossel(min_abstand_s=1.0 / je_sekunde, uhr=uhr, schlafen=uhr.schlafen)
    antworten, kandidaten = {}, []
    for nr in (146, 147, 148):
        accn, ordner = f"0000936340-26-000{nr}", f"https://www.sec.gov/Archives/edgar/data/936340/000093634026000{nr}"
        antworten |= _dte_sec(ordner=ordner).antworten
        kandidaten.append(se.Kandidat(936340, accn, "10-Q", "2026-07-28", "2026-06-30", "dte-20260630.htm"))
    sec = _SEC(antworten, uhr)
    client = _client(sec, drossel=drossel)
    for k in kandidaten:
        se.instanz_holen(client, k, wurzel=tmp_path)
    zeiten = [t for t, _ in sec.aufrufe]
    assert len(zeiten) == 6
    assert all(b - a >= 1 / 8 - 1e-9 for a, b in zip(zeiten, zeiten[1:]))
    assert hoechste_rate(zeiten) <= 8
    assert zeiten[-1] - zeiten[0] == pytest.approx(5 / 8)       # ohne Drossel lägen alle sechs auf demselben Zeitpunkt


def test_standardclient_nutzt_drossel_aus_konfiguration():
    assert SecClient(UA, cache_wurzel=Path("unbenutzt")).drossel.min_abstand_s == pytest.approx(1 / 8)


def test_bytes_holen_liefert_bytes_unveraendert():
    roh = b"\xef\xbb\xbf<?xml version='1.0'?>\r\n<x>\xc3\xa4</x>"
    sec = _SEC({"u": [_Antwort(200, inhalt=roh)]})
    assert _client(sec).bytes_holen("u") == roh


# --- Schutz: nur Betrieb, Probe nur in der Schicht ----------------------------------------------------------------
def test_ablage_ausserhalb_des_betriebsmodus_gesperrt():
    with pytest.raises(BetriebsbereichGesperrt):
        se.instanz_wurzel()
    with pytest.raises(BetriebsbereichGesperrt):
        se.instanz_holen(_client(_dte_sec()), DTE_KANDIDAT)


def test_probe_schreibt_nur_in_die_schicht(tmp_path, monkeypatch):
    daten = tmp_path / "daten"
    monkeypatch.setattr(schicht, "_daten", lambda: daten.resolve())
    wurzel = daten / "betrieb" / "cache" / "sec" / "instanzen"
    with schicht.probe_schicht(daten / "betrieb" / "probe" / "cache", leeren=True):
        inst = se.instanz_holen(_client(_dte_sec()), DTE_KANDIDAT, wurzel=wurzel)
        assert se.instanz_lesen(inst.accn, wurzel)[0] == DTE_JULI          # in der Probe aus der Schicht lesbar
    assert not wurzel.exists()
    assert (daten / "betrieb" / "probe" / "cache" / "betrieb" / "cache" / "sec" / "instanzen" / "0000936340-26-000146.json").exists()


def test_erwarteter_name_und_ungueltige_accn(tmp_path):
    assert se.erwarteter_name("dte-20260630.htm") == "dte-20260630_htm.xml"
    assert se.erwarteter_name("ohnepunkt") == ""
    with pytest.raises(se.ErgaenzungAbgelehnt, match="ungültige accn"):
        se.instanz_lesen("../../etc", tmp_path)
