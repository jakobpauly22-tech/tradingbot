"""Briefing-Datei im Format 1.2 (docs/NEWS.md, 2.11): Prüfung, Übernahme, Mitschrift und Anzeige, neben 1.1."""
import copy
import json
from datetime import date, datetime, timedelta, timezone

import pytest

from test_briefing import GUELTIG, _schreibe, anhang, uebernahme
from tradingbot.daten import nachrichten_mitschrift as nm
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration
from tradingbot.oberflaeche import nachrichten as na

BEISPIEL = PROJEKT_WURZEL / "tests/beispiele/briefing_1_2/2027-01-04.json"
REGELN = lade_konfiguration("nachrichten_anzeige")["nachrichten"]


@pytest.fixture
def neu():
    return json.loads(BEISPIEL.read_text(encoding="utf-8"))


def alt(tag="2027-01-05"):
    d = copy.deepcopy(GUELTIG)
    d.update(datum=tag, erstellt_um=f"{tag}T21:43:00+01:00", bloecke=[f"{tag}_0700"])
    d["makro_kalender"][0]["datum"] = (date.fromisoformat(tag) + timedelta(days=2)).isoformat()
    d["nachrichten"][0].update(block_id=f"{tag}_0700")
    return d


def test_beispieldatei_ist_gueltig_ohne_warnung():
    assert anhang.pruefe_datei(BEISPIEL) == ("gültig", [])


@pytest.mark.parametrize("feld", ["modell", "prompt_version"])
@pytest.mark.parametrize("wert", [None, "", "  ", 5, "weg"])
def test_kopffelder_sind_pflicht(neu, feld, wert):
    neu[feld] = wert
    if wert == "weg":
        del neu[feld]
    assert anhang.pruefe(neu) == [f"{feld} fehlt oder ist kein Text"]


@pytest.mark.parametrize("feld", ["art", "firma", "boerse", "neuheit", "zuerst_block", "ueberraschung", "erwartung"])
def test_jedes_neue_feld_ist_pflicht(neu, feld):
    del neu["nachrichten"][3][feld]
    assert anhang.pruefe(neu) == [f"nachrichten[3]: Feld {feld} fehlt"]


# Meldung 0: Firma mit Kürzel, neu, mit Überraschung. 1: Fortsetzung vom 30.12. 3: ohne Firma.
@pytest.mark.parametrize("i, w, text", [
    (0, {"art": None}, "art = None"), (0, {"art": "Gerücht"}, "art = 'Gerücht'"),
    (0, {"boerse": "NYSE"}, "boerse = 'NYSE'"), (0, {"neuheit": None}, "neuheit = None"), (0, {"neuheit": "alt"}, "neuheit = 'alt'"),
    (0, {"ueberraschung": "viel besser"}, "ueberraschung = 'viel besser'"), (0, {"ereignistyp": "Quartalszahlen"}, "ereignistyp"),
    (0, {"boerse": None}, "ticker gesetzt"), (0, {"firma": None}, "ticker gesetzt"), (0, {"firma": None, "ticker": None}, "firma ist null"),
    (0, {"firma": ""}, "firma ist weder"), (0, {"firma": 7}, "firma ist weder"), (0, {"ticker": ""}, "ticker ist weder"),
    (3, {"ticker": "SPY"}, "firma ist null"), (3, {"boerse": "US"}, "firma ist null"),
    (0, {"zuerst_block": "2027-01-03_0700"}, "nicht in bloecke"), (0, {"zuerst_block": None}, "nicht in bloecke"),
    (1, {"zuerst_block": "2027-01-04_0700"}, "7 Tagen davor"), (1, {"zuerst_block": "2026-12-27_0700"}, "7 Tagen davor"),
    (1, {"zuerst_block": "2027-01-05_0700"}, "7 Tagen davor"), (1, {"zuerst_block": "gestern"}, "7 Tagen davor"),
    (1, {"zuerst_block": None}, "7 Tagen davor"),
    (0, {"erwartung": None}, "beide gesetzt"), (0, {"ueberraschung": None}, "beide gesetzt"),
    (0, {"erwartung": "x" * 121}, "121 Zeichen"), (0, {"erwartung": " "}, "erwartung ist weder")])
def test_jede_regel_verletzt(neu, tmp_path, i, w, text):
    neu["nachrichten"][i].update(w)
    status, gruende = anhang.pruefe_datei(_schreibe(tmp_path, neu))
    assert status == "ungültig" and any(f"nachrichten[{i}]" in g and text in g for g in gruende)


@pytest.mark.parametrize("i, w", [
    (0, {"ticker": None}), (0, {"ticker": None, "boerse": None}), (0, {"erwartung": "x" * 120}), (0, {"ueberraschung": "wie erwartet"}),
    (0, {"boerse": "Andere"}), (1, {"zuerst_block": "2026-12-28_2100"}), (1, {"zuerst_block": "2027-01-03_1000"})])
def test_erlaubte_grenzfaelle(neu, i, w):
    neu["nachrichten"][i].update(w)
    assert anhang.pruefe(neu) == []


def test_ereignistypen_je_version(neu):
    for typ in anhang.EREIGNISTYP_1_2:
        neu["nachrichten"][0]["ereignistyp"] = typ
        assert anhang.pruefe(neu) == []
        d = alt()
        d["nachrichten"][0]["ereignistyp"] = typ
        assert (anhang.pruefe(d) == []) is (typ in anhang.ENUM["ereignistyp"])


def test_1_1_braucht_die_neuen_felder_nicht_und_prueft_sie_nicht():
    d = alt()
    assert anhang.pruefe(d) == []
    d["nachrichten"][0].update(art="Unsinn", boerse="??")
    assert anhang.pruefe(d) == []


@pytest.mark.parametrize("version", ["1.0", "1.3", "2.0", 1.2, 1.1, None, "", ["1.2"]])
def test_unbekannte_version_ist_ungueltig(neu, tmp_path, version):
    neu["schema_version"] = version
    status, gruende = anhang.pruefe_datei(_schreibe(tmp_path, neu))
    assert status == "ungültig" and any("schema_version" in g for g in gruende)


def test_uebernahme_1_1_und_1_2_mit_dubletten(neu, tmp_path):
    q, a = tmp_path / "q", tmp_path / "a"
    q.mkdir()
    neu["nachrichten"].append(copy.deepcopy(neu["nachrichten"][0]))
    _schreibe(q, neu)
    _schreibe(q, alt())
    assert uebernahme.uebernehmen(q, a) == [("2027-01-04.json", "neu", "1 Schlüssel eindeutig gemacht"), ("2027-01-05.json", "neu", "")]
    assert (a / "2027-01-05.json").read_bytes() == (q / "2027-01-05.json").read_bytes()
    n = json.loads((a / "2027-01-04.json").read_text(encoding="utf-8"))["nachrichten"]
    assert n[-1] == {**n[0], "item_key": "e0-d1", "item_key_original": "e0"}
    assert [anhang.pruefe_datei(p) for p in sorted(a.iterdir())] == [("gültig", [])] * 2
    assert {x[1] for x in uebernahme.uebernehmen(q, a)} == {"unverändert"}


def test_mitschrift_nebeneinander(neu, tmp_path):
    q = tmp_path / "q"
    q.mkdir()
    _schreibe(q, neu)
    _schreibe(q, alt())
    _schreibe(q, {**neu, "schema_version": "1.3"}, "2027-01-06.json")
    nm.mitschreiben(q, tmp_path / "m", mitschrift_ab=date(2027, 1, 4), gewertet_ab=date(2027, 1, 4), pruefer=anhang.pruefe_datei,
                    uhr=lambda: datetime(2027, 1, 5, 21, 10, tzinfo=timezone.utc))
    z = nm.lesen(tmp_path / "m")
    dateien = {x["datum"]: x for x in z if x["art"] == "datei"}
    assert [(x["modell"], x["prompt_version"], x.get("schema_version"), x["wertung"]) for x in dateien.values()] == [
        ("beispiel-modell", "beispiel-1", "1.2", "ja"), ("unbekannt", "unbekannt", None, "ja"), ("unbekannt", "unbekannt", None, "ungültig")]
    neue = [x for x in nm.gewertete(tmp_path / "m") if x["datum"] == "2027-01-04"]
    assert [x["meldung"] for x in neue] == neu["nachrichten"] and {x["schema_version"] for x in neue} == {"1.2"}
    assert not [x for x in z if x.get("datum") == "2027-01-05" and "schema_version" in x]


# --- Anzeige ----------------------------------------------------------------------------------------------------------------------
def anzeige(tmp_path, d, ticker="MUSW", name="Muster Software"):
    _schreibe(tmp_path, d)
    return [z["text"] for z in na.titel(na.laden(tmp_path), ticker, datetime(2027, 1, 5, 22), REGELN, name=name)["zeilen"]]


def test_anzeige_ohne_kursbewegung(neu, tmp_path):
    assert anzeige(tmp_path, neu) == ["Erfundenes Beispiel: Muster Software verdient mehr als erwartet"]
    assert anzeige(tmp_path, neu, "IUSA.DE") == ["Erfundenes Beispiel: Kommentar hält US-Aktien für hoch bewertet"]
    for n in neu["nachrichten"]:
        n["art"] = "Kursbewegung"
    assert anzeige(tmp_path, neu) == [] == anzeige(tmp_path, neu, "IUSA.DE")


@pytest.mark.parametrize("boerse, ja", [("US", True), ("DE", False), ("Andere", False)])
def test_anzeige_prueft_die_boerse(neu, tmp_path, boerse, ja):
    neu["nachrichten"][0]["boerse"] = boerse
    assert bool(anzeige(tmp_path, neu)) is ja


def test_boerse_ersetzt_die_namenspruefung_nicht(neu, tmp_path):
    assert anzeige(tmp_path, neu, name="Andere Firma") == []


def test_anzeige_1_1_unveraendert(tmp_path):
    d = alt("2027-01-04")
    d["nachrichten"][0].update(ticker="MUSW", anlage="Aktie Muster Software", titel="alt", art="Kursbewegung", boerse="DE")
    assert anzeige(tmp_path, d) == ["alt"]
