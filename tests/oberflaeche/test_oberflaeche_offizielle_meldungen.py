"""Offizielle Meldungen (SEC 8-K): amtliche Bezeichnungen, keine Bewertung, sparsamer Abruf, reine Anzeige."""
import json
import re
from datetime import datetime, timezone

import pytest

from hilfen import als_seite
from test_ansicht import erg_mit, journal, vorschlag  # noqa: F401
from test_oberflaeche_steuerung import ABEND, baue, seite
from tradingbot.daten.sec import SecGesperrt
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration
from tradingbot.oberflaeche import offizielle_meldungen as om

REGELN = lade_konfiguration("nachrichten_anzeige")["offizielle_meldungen"]
JETZT = datetime(2026, 12, 23, 22, 10)


def subs(*zeilen):
    return {"filings": {"recent": {"filingDate": [z[0] for z in zeilen], "form": [z[1] for z in zeilen], "items": [z[2] for z in zeilen]}}}


LISTE = subs(("2026-12-22", "8-K", "2.02,9.01"), ("2026-12-20", "10-Q", ""), ("2026-12-01", "8-K/A", "4.02"), ("2026-11-20", "8-K", "9.99"), ("2026-11-15", "8-K12B", "1.01"),
             ("2026-10-24", "8-K", "5.02"), ("2026-10-23", "8-K", "1.03"), ("2024-01-01", "8-K", "8.01"))


class Client:
    def __init__(self, fehler=None):
        self.fehler, self.gefragt = fehler or {}, []

    def submissions(self, cik):
        self.gefragt.append(cik)
        if cik in self.fehler:
            raise self.fehler[cik]
        return LISTE, datetime(2026, 12, 23, 20, 0, tzinfo=timezone.utc)


def ablage(**kw):
    return om.abrufen({"ADBE": {"cik": 1}}, Client(**kw), JETZT, REGELN)[0]


def test_block_mit_bezeichnung_und_datenstand():
    x = om.firma(ablage(), "ADBE", JETZT, REGELN)
    assert [(z["tag"], z["zusatz"], z["punkte"]) for z in x["zeilen"]] == [
        ("22. Dez.", "", [["2.02", "Geschäftszahlen"], ["9.01", "Abschlüsse und Anlagen"]]), ("1. Dez.", "Berichtigung", [["4.02", "Auf frühere Abschlüsse ist kein Verlass mehr"]]),
        ("20. Nov.", "", [["9.99", ""]]), ("24. Okt.", "", [["5.02", "Wechsel oder Vergütung in Vorstand und Verwaltungsrat"]])]       # 60 Tage, Unbekanntes nur mit Nummer
    assert re.fullmatch(r"Stand 2\d\. Dez\. 2026, \d\d:00 Uhr\.", x["stand"]) and x["leer"] == ""


def test_nur_was_am_tag_der_anzeige_eingereicht_war():
    assert om.firma(ablage(), "ADBE", datetime(2026, 12, 2, 22), REGELN)["zeilen"][0]["tag"] == "1. Dez."
    assert om.firma(ablage(), "ADBE", datetime(2027, 6, 1), REGELN)["leer"] == "Keine Meldung in den letzten 60 Tagen."


def test_ohne_ablage_oder_firma_nur_ein_satz(tmp_path):
    p = tmp_path / "x.json"
    for inhalt in (None, "{kaputt", "[]", json.dumps({"version": 99, "firmen": {}})):
        if inhalt is not None:
            p.write_text(inhalt, encoding="utf-8")
        assert om.laden(p) is None
    om.ablegen(ablage(), p)
    assert om.laden(p) == ablage() and [x.name for x in tmp_path.iterdir()] == ["x.json"]
    assert om.firma(None, "ADBE", JETZT, REGELN)["fehlt"] == om.NICHT_DA and om.firma(ablage(), "KO", JETZT, REGELN)["fehlt"] == om.KEINE_FIRMA


def test_eine_anfrage_je_firma_und_alter_stand_bei_fehler():
    ziele = {"A": {"cik": 1}, "B": {"cik": 2}, "C": {"cik": 3}}
    c = Client({2: OSError("weg"), 3: OSError("weg")})
    neu, fehler = om.abrufen(ziele, c, JETZT, REGELN, {"firmen": {"B": {"stand": "2026-12-01T10:00", "meldungen": []}}})
    assert c.gefragt == [1, 2, 3] and fehler == ["B: OSError", "C: OSError"]
    assert neu["firmen"]["B"]["stand"] == "2026-12-01T10:00" and "C" not in neu["firmen"]
    with pytest.raises(SecGesperrt):
        om.abrufen(ziele, Client({1: SecGesperrt("403")}), JETZT, REGELN)


def test_amtliche_liste_vollstaendig():
    amtlich = ("1.01 1.02 1.03 1.04 1.05 2.01 2.02 2.03 2.04 2.05 2.06 3.01 3.02 3.03 4.01 4.02 5.01 5.02 5.03 5.04 5.05 5.06 5.07 5.08 "
               "6.01 6.02 6.03 6.04 6.05 6.06 7.01 8.01 9.01").split()
    assert list(REGELN["punkte"]) == amtlich and all(REGELN["punkte"].values())
    assert REGELN["abstand_s"] >= 1 and REGELN["max_alter_stunden"] >= 12


def test_seite_zeigt_firmen_aber_keine_etfs(journal):  # noqa: F811
    e = erg_mit([vorschlag(1, "fundamental_a", "ADBE"), vorschlag(2, "crossover", "IUSA.DE")])
    a = {"version": 1, "firmen": {"ADBE": {"stand": "2026-11-10T20:00", "meldungen": [{"tag": "2026-11-09", "form": "8-K", "punkte": ["2.02"]}]}}}
    v = als_seite(baue(journal, e, offizielle=a, jetzt_fn=lambda: ABEND), lambda: seite().daten())[1]["vorschlaege"]
    assert v[0]["meldungen"]["offiziell"]["zeilen"][0]["punkte"] == [["2.02", "Geschäftszahlen"]] and v[1]["meldungen"]["offiziell"] is None
    kaputt = als_seite(baue(journal, e, offizielle={"firmen": {"ADBE": {}}}), lambda: seite().daten())[1]
    assert kaputt["vorschlaege"][0]["meldungen"]["offiziell"]["fehlt"] == om.NICHT_DA and kaputt["fehler"] == []


def test_nur_das_werkzeug_ruft_ab():
    for datei in ("tools/tageslauf.py", "tools/oberflaeche_vorschau.py", "src/tradingbot/oberflaeche/steuerung.py"):
        assert "SecClient" not in (PROJEKT_WURZEL / datei).read_text(encoding="utf-8")
    assert "offizielle_meldungen" not in (PROJEKT_WURZEL / "tools/tageslauf.py").read_text(encoding="utf-8")
