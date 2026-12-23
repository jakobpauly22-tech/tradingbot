"""Vorschau der neuen Oberfläche: alle Zustände, sendet nie, Probedaten bleiben unverändert."""
import hashlib
import json
import subprocess
import sys

import pytest

from hilfen import Fenster, als_seite
from test_ansicht import journal  # noqa: F401
from test_oberflaeche_steuerung import seite
from tradingbot.betrieb.journal import Journal
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration

WERKZEUG = PROJEKT_WURZEL / "tools" / "oberflaeche_vorschau.py"
sys.path.insert(0, str(WERKZEUG.parent))
import oberflaeche_vorschau as ov  # noqa: E402


@pytest.fixture
def probe(tmp_path, monkeypatch):
    ordner = tmp_path / "probe"
    (ordner / "protokolle" / "stand").mkdir(parents=True)
    Journal(ordner / "kopie_2026-12-22_2210.sqlite").schliessen()
    buch = {"positionen": {}, "buchwert": 10_000.0, "ausfuehrungen": [], "kassenbuchungen": []}
    stand = {"xetra": "2026-12-22", "nyse": "2026-12-21", "fx": {"USD": 1.17}, "protokoll": "2026-12-22_221000.txt",
             "buecher": {b: dict(buch) for b in lade_konfiguration("betrieb")["buecher"]},
             "meldungen": [["hinweis", "Kurslücke: kein Schlusskurs von Yahoo am 22.12.2026: 2 Titel (ABBV, BF-B) – nichts geschätzt"]]}
    (ordner / "protokolle" / "stand" / "2026-12-22_221000.json").write_text(json.dumps(stand), encoding="utf-8")
    (ordner / "protokolle" / "2026-12-22_221000.txt").write_text("PROTOKOLL TAGESLAUF", encoding="utf-8")
    monkeypatch.setattr(ov, "PROBE", ordner)
    monkeypatch.setattr(ov, "ZIEL", ordner / "oberflaeche")
    return ordner


def abdruck(ordner):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in ordner.rglob("*") if p.is_file()}


def test_alle_zustaende_ohne_die_probe_zu_aendern(probe, tmp_path):
    vorher = abdruck(probe)
    arbeit = tmp_path / "arbeit"
    arbeit.mkdir()
    Fenster.alle = []
    s = ov.Vorschau(arbeit, "freigabebereit", Fenster)

    def spiel():
        c = seite()
        c.daten()
        aus = {}
        for z in ov.ZUSTAENDE:
            assert c.auftrag("vorschau", zustand=z)["ok"]
            aus[z] = c.daten()
        assert not c.auftrag("vorschau", zustand="echt")["ok"]
        return aus
    d = als_seite(s, spiel)[1]
    s.journal.schliessen()
    assert not d["freigabebereit"]["freigabe"]["gesperrt"] and d["gesperrt"]["freigabe"]["gesperrt"] and d["gestoppt"]["freigabe"]["gesperrt"]
    assert d["keine"]["vorschlaege"] == [] and d["gesendet"]["ergebnis"]["titel"] == "4 von 5 Orders gesendet"
    assert not any(v["einspruch"] or v["status"] for v in d["freigabebereit"]["vorschlaege"] if v["waehlbar"])
    kurse = next(p["text"] for p in d["freigabebereit"]["freigabe"]["pruefungen"] if p["name"] == "Kurse")
    assert "2 Titel" in kurse and "ABBV" not in kurse
    assert all(x["vorschau"]["zustand"] == z and str(probe) not in json.dumps(x) for z, x in d.items())
    assert abdruck(probe) == vorher


def test_vorschau_kennt_weder_gateway_noch_sendeweg():
    quelle = WERKZEUG.read_text(encoding="utf-8")
    assert "freigeben_und_senden" not in quelle and "broker" not in quelle.lower()
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", f"import sys; sys.path.insert(0, {str(WERKZEUG.parent)!r}); import oberflaeche_vorschau; print('ib_async' in sys.modules)"],
                       capture_output=True, text=True, timeout=60, check=True)
    assert r.stdout.strip() == "False"


def test_ohne_probe_verstaendliche_meldung(tmp_path, monkeypatch, capsys):
    gezeigt = []
    monkeypatch.setattr(ov, "PROBE", tmp_path / "leer")
    monkeypatch.setattr(ov, "ZIEL", tmp_path / "leer" / "oberflaeche")
    monkeypatch.setattr(ov, "meldung", gezeigt.append)
    monkeypatch.setattr(sys, "argv", ["vorschau"])
    assert ov.main() == 1 and len(gezeigt) == 1 and "Tageslauf_Probe_neu.bat" in gezeigt[0]
    monkeypatch.setattr(ov, "letzte_probe", lambda: 1 / 0)
    assert ov.main() == 1 and "ZeroDivisionError" in gezeigt[1]
    monkeypatch.undo()
    monkeypatch.setattr(ov, "PROBE", tmp_path / "leer")
    monkeypatch.setattr(ov, "ZIEL", tmp_path / "leer" / "oberflaeche")
    monkeypatch.setattr(sys, "argv", ["vorschau", "--bilder"])
    assert ov.main() == 1 and "Tageslauf_Probe_neu.bat" in capsys.readouterr().out
