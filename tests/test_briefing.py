"""Briefing-Archiv: Prüfprogramm (tools/pruefe_bot_anhang.py) und Übernahme (tools/briefing_uebernehmen.py)."""
import copy
import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"


def _werkzeug(name):
    sys.path.insert(0, str(TOOLS))
    spec = importlib.util.spec_from_file_location(f"werkzeug_{name}", TOOLS / f"{name}.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


anhang = _werkzeug("pruefe_bot_anhang")
uebernahme = _werkzeug("briefing_uebernehmen")

GUELTIG = {
    "schema_version": "1.1",
    "datum": "2026-11-10",
    "erstellt_um": "2026-11-10T21:44:00+01:00",
    "bloecke": ["2026-11-10_0700"],
    "nachrichten": [{
        "titel": "Beispiel", "anlage": "DAX", "ticker": None, "region": "Deutschland", "ereignistyp": "Politik",
        "richtung": "neutral", "staerke": 2, "wirkungsdauer": "Tage", "quelle": None, "quellen": ["Newsletter"],
        "block_id": "2026-11-10_0700", "item_key": "s0-i0", "story_id": None}],
    "makro_kalender": [{"datum": "2026-11-12", "ereignis": "EZB", "region": "Eurozone", "bedeutung": 3}],
}


def _schreibe(ordner, d, name=None):
    pfad = ordner / (name or f"{d['datum']}.json")
    pfad.write_text(json.dumps(d), encoding="utf-8")
    return pfad


# --- Prüfprogramm -------------------------------------------------------------------------------------------------
def test_pruefe_unveraendert_fuer_gueltige_datei():
    assert anhang.pruefe(copy.deepcopy(GUELTIG)) == []


def test_gueltige_datei(tmp_path):
    assert anhang.pruefe_datei(_schreibe(tmp_path, GUELTIG)) == ("gültig", [])


def test_dateiname_muss_zum_datum_passen(tmp_path):
    status, gruende = anhang.pruefe_datei(_schreibe(tmp_path, GUELTIG, "2026-11-11.json"))
    assert status == "ungültig" and "passt nicht zu datum" in gruende[0]


def test_falscher_dateiname_ist_ungueltig(tmp_path):
    status, gruende = anhang.pruefe_datei(_schreibe(tmp_path, GUELTIG, "briefing.json"))
    assert status == "ungültig" and "nicht JJJJ-MM-TT.json" in gruende[0]


@pytest.mark.parametrize("aendern, text", [
    (lambda d: d["nachrichten"][0].update(richtung="steigend"), "richtung"),
    (lambda d: d["nachrichten"][0].update(staerke=4), "staerke"),
    (lambda d: d["makro_kalender"][0].update(datum="2026-11-20"), "7 Folgetagen"),
    (lambda d: d["makro_kalender"][0].update(bedeutung=0), "bedeutung"),
    (lambda d: d.update(schema_version="1.0"), "schema_version"),
    (lambda d: d.update(erstellt_um="2026-11-09T21:00:00+01:00"), "vor dem Datum"),
    (lambda d: d.pop("bloecke"), "Feld fehlt"),
])
def test_ungueltige_inhalte(tmp_path, aendern, text):
    d = copy.deepcopy(GUELTIG)
    aendern(d)
    status, gruende = anhang.pruefe_datei(_schreibe(tmp_path, d))
    assert status == "ungültig" and any(text in g for g in gruende)


def test_kaputtes_json_und_falsches_datumsformat_sind_ungueltig_ohne_absturz(tmp_path):
    kaputt = tmp_path / "2026-11-10.json"
    kaputt.write_text("{nicht json", encoding="utf-8")
    assert anhang.pruefe_datei(kaputt)[0] == "ungültig"
    d = copy.deepcopy(GUELTIG)
    d["datum"] = "10.11.2026"
    assert anhang.pruefe_datei(_schreibe(tmp_path, d, "2026-11-10.json"))[0] == "ungültig"


def test_warnungen(tmp_path):
    spaet = copy.deepcopy(GUELTIG)
    spaet["erstellt_um"] = "2026-11-13T21:44:00+01:00"
    status, gruende = anhang.pruefe_datei(_schreibe(tmp_path, spaet))
    assert status == "Warnung" and "nachgeholt" in gruende[0]

    leer = copy.deepcopy(GUELTIG)
    leer["nachrichten"], leer["makro_kalender"] = [], []
    assert anhang.pruefe_datei(_schreibe(tmp_path, leer))[1] == ["keine Nachrichten", "kein Makro-Kalender"]

    doppelt = copy.deepcopy(GUELTIG)
    doppelt["nachrichten"].append(copy.deepcopy(doppelt["nachrichten"][0]))
    assert "doppelte item_key im selben Block: 2026-11-10_0700/s0-i0" in anhang.pruefe_datei(_schreibe(tmp_path, doppelt))[1]

    # gleicher item_key in einem anderen Block ist normal (Schlüssel gelten je Block)
    zwei_bloecke = copy.deepcopy(GUELTIG)
    zwei_bloecke["bloecke"].append("2026-11-10_1500")
    zwei_bloecke["nachrichten"].append({**zwei_bloecke["nachrichten"][0], "block_id": "2026-11-10_1500"})
    assert anhang.pruefe_datei(_schreibe(tmp_path, zwei_bloecke)) == ("gültig", [])


def test_bekannte_quelle_einschraenkung_nur_bis_30_10(tmp_path):
    alt = copy.deepcopy(GUELTIG)
    alt["datum"] = "2026-10-29"
    alt["erstellt_um"] = "2026-10-29T22:00:00+01:00"
    alt["makro_kalender"][0]["datum"] = "2026-10-31"
    alt["nachrichten"][0]["item_key"] = "s0-i0-b1"
    assert any("quelle bei Sammelmeldungen" in g for g in anhang.pruefe_datei(_schreibe(tmp_path, alt))[1])
    neu = copy.deepcopy(GUELTIG)
    neu["nachrichten"][0]["item_key"] = "s0-i0-b1"
    assert anhang.pruefe_datei(_schreibe(tmp_path, neu)) == ("gültig", [])


# --- Übernahme ----------------------------------------------------------------------------------------------------
def test_uebernehmen_neu_unveraendert_geaendert(tmp_path):
    quelle, ablage = tmp_path / "drive", tmp_path / "ablage"
    quelle.mkdir()
    _schreibe(quelle, GUELTIG)
    assert uebernahme.uebernehmen(quelle, ablage) == [("2026-11-10.json", "neu", "")]
    assert uebernahme.uebernehmen(quelle, ablage) == [("2026-11-10.json", "unverändert", "")]

    geaendert = copy.deepcopy(GUELTIG)
    geaendert["erstellt_um"] = "2026-11-10T22:00:00+01:00"
    _schreibe(quelle, geaendert)
    (name, aktion, detail), = uebernahme.uebernehmen(quelle, ablage)
    assert aktion == "geändert" and "21:44:00" in detail and "22:00:00" in detail
    assert json.loads((ablage / name).read_text(encoding="utf-8")) == geaendert


def test_uebernehmen_veraendert_die_quelle_nicht_und_kopiert_ungueltige_mit(tmp_path):
    quelle, ablage = tmp_path / "drive", tmp_path / "ablage"
    quelle.mkdir()
    (quelle / "2026-11-10.json").write_text("{kaputt", encoding="utf-8")
    (quelle / "notiz.txt").write_text("ignoriert", encoding="utf-8")
    vorher = sorted((p.name, p.read_bytes()) for p in quelle.iterdir())
    assert uebernahme.uebernehmen(quelle, ablage)[0][1] == "neu"
    assert sorted((p.name, p.read_bytes()) for p in quelle.iterdir()) == vorher
    assert [p.name for p in ablage.iterdir()] == ["2026-11-10.json"]   # kein .tmp zurückgeblieben


def test_nicht_lesbare_quelldatei_bricht_nicht_ab(tmp_path, monkeypatch):
    quelle, ablage = tmp_path / "drive", tmp_path / "ablage"
    quelle.mkdir()
    _schreibe(quelle, GUELTIG)
    original = Path.read_bytes

    def lesen(self):
        if self.parent == quelle:
            raise OSError("Platzhalter nicht geladen")
        return original(self)

    monkeypatch.setattr(Path, "read_bytes", lesen)
    assert uebernahme.uebernehmen(quelle, ablage) == [("2026-11-10.json", "nicht lesbar", "Platzhalter nicht geladen")]


# --- Korrekturfassungen (15.12.2026) ------------------------------------------------------------------------------
def _korrektur(titel="korrigiert", zeit="22:30:00"):
    d = copy.deepcopy(GUELTIG)
    d["nachrichten"][0]["titel"] = titel
    d["erstellt_um"] = f"2026-11-10T{zeit}+01:00"
    return d


def _ungueltig():
    d = copy.deepcopy(GUELTIG)
    d["schema_version"] = "9"
    return d


def _ordner(tmp_path):
    quelle, ablage = tmp_path / "drive", tmp_path / "ablage"
    quelle.mkdir()
    return quelle, ablage


def _abgelegt(ablage):
    assert [p.name for p in ablage.iterdir()] == ["2026-11-10.json"]
    return json.loads((ablage / "2026-11-10.json").read_text(encoding="utf-8"))


def test_nur_v1_gueltig_unveraendertes_verhalten(tmp_path):
    quelle, ablage = _ordner(tmp_path)
    _schreibe(quelle, GUELTIG)
    assert uebernahme.uebernehmen(quelle, ablage) == [("2026-11-10.json", "neu", "")]
    assert _abgelegt(ablage) == GUELTIG


def test_v1_ungueltig_v2_gueltig_v2_gilt_und_v1_wird_hinweis(tmp_path):
    quelle, ablage = _ordner(tmp_path)
    _schreibe(quelle, _ungueltig())
    _schreibe(quelle, _korrektur(), "2026-11-10.v2.json")
    assert uebernahme.uebernehmen(quelle, ablage) == [
        ("2026-11-10.json", "ersetzt", "ungültig, ersetzt durch v2"), ("2026-11-10.json", "neu", "Herkunft v2")]
    assert _abgelegt(ablage) == _korrektur()
    assert anhang.pruefe_datei(ablage / "2026-11-10.json")[0] == "gültig"


def test_v1_und_v2_ungueltig_v3_gueltig(tmp_path):
    quelle, ablage = _ordner(tmp_path)
    _schreibe(quelle, _ungueltig())
    _schreibe(quelle, _ungueltig(), "2026-11-10.v2.json")
    _schreibe(quelle, _korrektur("drei"), "2026-11-10.v3.json")
    erg = uebernahme.uebernehmen(quelle, ablage)
    assert ("2026-11-10.json", "neu", "Herkunft v3") in erg
    assert sorted(e for e in erg if e[1] == "ersetzt") == [
        ("2026-11-10.json", "ersetzt", "ungültig, ersetzt durch v3"),
        ("2026-11-10.v2.json", "ersetzt", "ungültig, ersetzt durch v3")]
    assert _abgelegt(ablage)["nachrichten"][0]["titel"] == "drei"


def test_alle_versionen_ungueltig_hoechste_wird_wie_bisher_als_ungueltig_abgelegt(tmp_path, monkeypatch):
    quelle, ablage = _ordner(tmp_path)
    _schreibe(quelle, _ungueltig())
    _schreibe(quelle, _ungueltig(), "2026-11-10.v2.json")
    assert uebernahme.uebernehmen(quelle, ablage) == [("2026-11-10.json", "neu", "Herkunft v2")]
    assert anhang.pruefe_datei(ablage / "2026-11-10.json")[0] == "ungültig"
    assert [p.name for p in ablage.iterdir()] == ["2026-11-10.json"]


def test_v2_kommt_einen_tag_spaeter_wird_als_geaendert_protokolliert(tmp_path):
    quelle, ablage = _ordner(tmp_path)
    _schreibe(quelle, _ungueltig())
    assert uebernahme.uebernehmen(quelle, ablage) == [("2026-11-10.json", "neu", "")]
    assert uebernahme.uebernehmen(quelle, ablage) == [("2026-11-10.json", "unverändert", "")]
    _schreibe(quelle, _korrektur(), "2026-11-10.v2.json")
    erg = uebernahme.uebernehmen(quelle, ablage)
    assert ("2026-11-10.json", "ersetzt", "ungültig, ersetzt durch v2") in erg
    (name, aktion, detail), = [e for e in erg if e[1] not in ("ersetzt", "überholt")]
    assert aktion == "geändert" and detail.endswith("Herkunft v2") and "22:30:00" in detail
    assert _abgelegt(ablage) == _korrektur()
    assert ("2026-11-10.json", "unverändert", "Herkunft v2") in uebernahme.uebernehmen(quelle, ablage)


def test_gueltige_v1_bleibt_wenn_v2_ungueltig_und_hoehere_gueltige_v2_ersetzt_sie(tmp_path):
    quelle, ablage = _ordner(tmp_path)
    _schreibe(quelle, GUELTIG)
    _schreibe(quelle, _ungueltig(), "2026-11-10.v2.json")
    assert ("2026-11-10.json", "neu", "") in uebernahme.uebernehmen(quelle, ablage)
    assert _abgelegt(ablage) == GUELTIG
    _schreibe(quelle, _korrektur(), "2026-11-10.v2.json")
    erg = uebernahme.uebernehmen(quelle, ablage)
    assert [e[1] for e in erg if e[1] not in ("ersetzt", "überholt")] == ["geändert"]
    assert _abgelegt(ablage) == _korrektur()


# --- Lücken -------------------------------------------------------------------------------------------------------
def _tage(*iso):
    return [dt.date.fromisoformat(t) for t in iso]


def test_luecken_zusammenhaengende_bereiche_und_ende():
    vorhanden = _tage("2026-11-01", "2026-11-02", "2026-11-03", "2026-11-09", "2026-11-19")
    assert uebernahme.luecken(vorhanden, dt.date(2026, 11, 22)) == [
        (dt.date(2026, 11, 4), dt.date(2026, 11, 8)),
        (dt.date(2026, 11, 10), dt.date(2026, 11, 18)),
        (dt.date(2026, 11, 20), dt.date(2026, 11, 22)),
    ]


def test_luecken_keine_und_leer():
    assert uebernahme.luecken(_tage("2026-11-01", "2026-11-02"), dt.date(2026, 11, 2)) == []
    assert uebernahme.luecken([], dt.date(2026, 11, 2)) == []


def test_tage_der_dateien_ignoriert_fremde_namen():
    assert uebernahme.tage_der_dateien(["2026-11-02.json", "notiz.json", "2026-13-40.json"]) == _tage("2026-11-02")


def test_heute_erst_ab_export_uhrzeit_faellig():
    assert uebernahme.letzter_faelliger_tag(dt.datetime(2026, 11, 23, 12, 0), "21:41") == dt.date(2026, 11, 22)
    assert uebernahme.letzter_faelliger_tag(dt.datetime(2026, 11, 23, 21, 41), "21:41") == dt.date(2026, 11, 23)


# --- Quelle nicht erreichbar: ein erneuter Versuch nach 5 s ---------------------------------------------------------
def _main_vorbereiten(tmp_path, monkeypatch):
    quelle = tmp_path / "drive"
    monkeypatch.setattr(uebernahme, "lade_konfiguration",
                        lambda name: {"quelle": str(quelle), "ablage": "ablage", "export_uhrzeit": "21:41"})
    monkeypatch.setattr(uebernahme, "PROJEKT_WURZEL", tmp_path)
    pausen = []
    monkeypatch.setattr(uebernahme.time, "sleep", pausen.append)
    return quelle, pausen


def test_quelle_dauerhaft_nicht_erreichbar_exit_2_nach_einem_wiederholversuch(tmp_path, monkeypatch, capsys):
    _, pausen = _main_vorbereiten(tmp_path, monkeypatch)
    assert uebernahme.main([]) == 2
    assert pausen == [5]
    assert "nicht erreichbar" in capsys.readouterr().out


def test_quelle_beim_zweiten_versuch_erreichbar(tmp_path, monkeypatch):
    quelle, pausen = _main_vorbereiten(tmp_path, monkeypatch)
    monkeypatch.setattr(uebernahme.time, "sleep", lambda s: (pausen.append(s), quelle.mkdir(), _schreibe(quelle, GUELTIG)))
    assert uebernahme.main([]) == 0
    assert pausen == [5] and (tmp_path / "ablage" / "2026-11-10.json").exists()


# --- Eindeutige item_keys (Jakob 30.11.2026) ---------------------------------------------------------------------------
def _nachricht(block, key, titel="x"):
    return {**GUELTIG["nachrichten"][0], "block_id": block, "item_key": key, "titel": titel}


def _mit_nachrichten(*nachrichten, bloecke=("2026-11-10_0700",)):
    d = copy.deepcopy(GUELTIG)
    d["bloecke"] = list(bloecke)
    d["nachrichten"] = list(nachrichten)
    return d


def test_mehrfachdubletten_bekommen_d1_d2_in_reihenfolge_und_original_bleibt_im_feld():
    b = "2026-11-10_0700"
    d = _mit_nachrichten(_nachricht(b, "s0-i0", "a"), _nachricht(b, "s0-i0", "b"), _nachricht(b, "s1-i0", "c"),
                         _nachricht(b, "s0-i0", "d"))
    neu, n = uebernahme.eindeutig_machen(json.dumps(d).encode("utf-8"))
    ergebnis = json.loads(neu)["nachrichten"]
    assert n == 2
    assert [x["item_key"] for x in ergebnis] == ["s0-i0", "s0-i0-d1", "s1-i0", "s0-i0-d2"]
    assert [x.get("item_key_original") for x in ergebnis] == [None, "s0-i0", None, "s0-i0"]
    assert [x["titel"] for x in ergebnis] == ["a", "b", "c", "d"]
    assert anhang.pruefe(json.loads(neu)) == []                       # neue Schlüssel sind gültig
    assert not any("doppelte" in w for w in anhang.warnungen(json.loads(neu)))


def test_dubletten_in_verschiedenen_bloecken_bleiben_unveraendert():
    d = _mit_nachrichten(_nachricht("2026-11-10_0700", "s0-i0"), _nachricht("2026-11-10_1500", "s0-i0"),
                         bloecke=("2026-11-10_0700", "2026-11-10_1500"))
    roh = json.dumps(d).encode("utf-8")
    assert uebernahme.eindeutig_machen(roh) == (roh, 0)


def test_ohne_dubletten_und_ungueltige_dateien_bleiben_byteidentisch():
    roh = json.dumps(GUELTIG, indent=4).encode("utf-8")
    assert uebernahme.eindeutig_machen(roh) == (roh, 0)
    kaputt = b"{kaputt"
    assert uebernahme.eindeutig_machen(kaputt) == (kaputt, 0)
    b = "2026-11-10_0700"
    ungueltig = _mit_nachrichten(_nachricht(b, "s1-i1-indonesia"), _nachricht(b, "s1-i1-indonesia"))   # Fall 2026-11-19
    roh = json.dumps(ungueltig).encode("utf-8")
    assert uebernahme.eindeutig_machen(roh) == (roh, 0)


def test_format_bleibt_erhalten():
    b = "2026-11-10_0700"
    d = _mit_nachrichten(_nachricht(b, "s0-i0"), _nachricht(b, "s0-i0"))
    kompakt = json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    assert b"\n" not in uebernahme.eindeutig_machen(kompakt)[0]
    eingerueckt = (json.dumps(d, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    neu = uebernahme.eindeutig_machen(eingerueckt)[0]
    assert neu.startswith(b'{\n "') and neu.endswith(b"\n")


def test_uebernehmen_macht_nur_die_kopie_eindeutig_und_zweiter_lauf_aendert_nichts(tmp_path):
    quelle, ablage = tmp_path / "drive", tmp_path / "ablage"
    quelle.mkdir()
    b = "2026-11-10_0700"
    _schreibe(quelle, _mit_nachrichten(_nachricht(b, "s0-i0"), _nachricht(b, "s0-i0")))
    original = (quelle / "2026-11-10.json").read_bytes()
    assert uebernahme.uebernehmen(quelle, ablage) == [("2026-11-10.json", "neu", "1 Schlüssel eindeutig gemacht")]
    assert (quelle / "2026-11-10.json").read_bytes() == original       # Drive unverändert
    kopie = (ablage / "2026-11-10.json").read_bytes()
    assert [x["item_key"] for x in json.loads(kopie)["nachrichten"]] == ["s0-i0", "s0-i0-d1"]
    assert anhang.pruefe_datei(ablage / "2026-11-10.json") == ("gültig", [])
    assert uebernahme.uebernehmen(quelle, ablage) == [("2026-11-10.json", "unverändert", "1 Schlüssel eindeutig gemacht")]
    assert (ablage / "2026-11-10.json").read_bytes() == kopie


def test_alte_kopie_wird_einmal_nachgezogen_ohne_geaendert_warnung(tmp_path):
    quelle, ablage = tmp_path / "drive", tmp_path / "ablage"
    quelle.mkdir()
    ablage.mkdir()
    b = "2026-11-10_0700"
    _schreibe(quelle, _mit_nachrichten(_nachricht(b, "s0-i0"), _nachricht(b, "s0-i0")))
    (ablage / "2026-11-10.json").write_bytes((quelle / "2026-11-10.json").read_bytes())      # Kopie von vor der Änderung
    assert uebernahme.uebernehmen(quelle, ablage) == [("2026-11-10.json", "nachgezogen", "1 Schlüssel eindeutig gemacht")]
    assert uebernahme.uebernehmen(quelle, ablage)[0][1] == "unverändert"


def test_echte_aenderung_der_quelle_bleibt_geaendert(tmp_path):
    quelle, ablage = tmp_path / "drive", tmp_path / "ablage"
    quelle.mkdir()
    b = "2026-11-10_0700"
    d = _mit_nachrichten(_nachricht(b, "s0-i0"), _nachricht(b, "s0-i0"))
    _schreibe(quelle, d)
    uebernahme.uebernehmen(quelle, ablage)
    d["erstellt_um"] = "2026-11-10T22:00:00+01:00"
    _schreibe(quelle, d)
    assert uebernahme.uebernehmen(quelle, ablage)[0][1] == "geändert"


# --- Quittierte ungültige Dateien, Protokoll --------------------------------------------------------------------------
def _main_mit_quittung(tmp_path, monkeypatch, quittiert):
    quelle = tmp_path / "drive"
    quelle.mkdir()
    (quelle / "2026-11-19.json").write_text("{kaputt", encoding="utf-8")
    monkeypatch.setattr(uebernahme, "lade_konfiguration", lambda name: {
        "quelle": str(quelle), "ablage": "ablage", "export_uhrzeit": "21:41", "quittiert": quittiert})
    monkeypatch.setattr(uebernahme, "PROJEKT_WURZEL", tmp_path)


QUITTUNG = [{"datei": "2026-11-19.json", "grund": "altes Format", "datum": "2026-11-30"}]


def test_quittierte_ungueltige_datei_bleibt_ungueltig_aber_kein_code_1(tmp_path, monkeypatch, capsys):
    _main_mit_quittung(tmp_path, monkeypatch, QUITTUNG)
    assert uebernahme.main([]) == 0
    aus = capsys.readouterr().out
    assert "QUITTIERT: 2026-11-19.json" in aus and "altes Format" in aus and "UNGÜLTIG" not in aus
    assert anhang.pruefe_datei(tmp_path / "ablage" / "2026-11-19.json")[0] == "ungültig"


def test_nicht_quittierte_ungueltige_datei_gibt_code_1(tmp_path, monkeypatch, capsys):
    _main_mit_quittung(tmp_path, monkeypatch, [])
    assert uebernahme.main([]) == 1
    assert "UNGÜLTIG: 2026-11-19.json" in capsys.readouterr().out


def test_quittung_gilt_nur_fuer_die_genannte_datei(tmp_path, monkeypatch):
    _main_mit_quittung(tmp_path, monkeypatch, [{"datei": "2026-11-18.json", "grund": "x", "datum": "2026-11-30"}])
    assert uebernahme.main([]) == 1


def test_protokoll_haengt_an_logdatei_an_und_faengt_fehler_ab(tmp_path, monkeypatch):
    _main_mit_quittung(tmp_path, monkeypatch, QUITTUNG)
    logdatei = tmp_path / "betrieb" / "briefing_uebernahme.log"
    monkeypatch.setattr(uebernahme, "PROTOKOLL", logdatei)
    assert uebernahme.main(["--protokoll"]) == 0
    assert uebernahme.main(["--protokoll"]) == 0
    log = logdatei.read_text(encoding="utf-8")
    assert log.count("=== Briefing-Übernahme") == 2 and "Ausgang 0" in log
    monkeypatch.setattr(uebernahme, "lauf", lambda ohne_kopie: 1 / 0)
    assert uebernahme.main(["--protokoll"]) == 3
    assert "ZeroDivisionError" in logdatei.read_text(encoding="utf-8")


# --- Briefing-Zeiten (Jakob 08.12.2026): Werktag 07/15/21, Wochenende nur 10:00 ---------------------------------------
def _tag_mit_bloecken(datum, uhrzeiten):
    bloecke = [f"{datum}_{u}" for u in uhrzeiten]
    d = copy.deepcopy(GUELTIG)
    d["datum"] = datum
    d["erstellt_um"] = f"{datum}T21:44:00+01:00"
    d["bloecke"] = bloecke
    d["nachrichten"] = [{**GUELTIG["nachrichten"][0], "block_id": b, "item_key": "s0-i0"} for b in bloecke]
    d["makro_kalender"][0]["datum"] = (dt.date.fromisoformat(datum) + dt.timedelta(days=2)).isoformat()
    return d


@pytest.mark.parametrize("datum, uhrzeiten", [
    ("2026-12-09", ["0700", "1500", "2100"]),   # Mittwoch: drei Blöcke
    ("2026-12-12", ["1000"]),                   # Samstag: ein Block um 10:00
    ("2026-12-13", ["1000"]),                   # Sonntag: ein Block um 10:00
])
def test_blockzahl_je_wochentag_ist_gueltig_und_ohne_warnung(tmp_path, datum, uhrzeiten):
    d = _tag_mit_bloecken(datum, uhrzeiten)
    assert anhang.pruefe(d) == []
    assert anhang.warnungen(d) == []
    assert anhang.pruefe_datei(_schreibe(tmp_path, d))[0] == "gültig"
