"""Newsletter-Mitschrift: nur anhängen, Kette, Fassungen, Verspätung, Probe vor dem 04.01.2027 (docs/NEWS.md, 2.9)."""
import copy
import importlib.util
import json
import sys
from datetime import date, datetime, timezone

import pytest

from tradingbot.daten import nachrichten_mitschrift as nm
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration

TOOLS = PROJEKT_WURZEL / "tools"
sys.path.insert(0, str(TOOLS))
spec = importlib.util.spec_from_file_location("werkzeug_mitschrift", TOOLS / "nachrichten_mitschreiben.py")
werkzeug = importlib.util.module_from_spec(spec)
spec.loader.exec_module(werkzeug)

MELDUNG = {"titel": "Müller \u2028 „Bericht“", "anlage": "DAX", "ticker": None, "region": "Deutschland", "ereignistyp": "Politik", "richtung": "neutral", "staerke": 2,
           "wirkungsdauer": "Tage", "quelle": None, "quellen": ["Newsletter"], "block_id": "b", "item_key": "s0-i0", "story_id": None}


@pytest.fixture
def ort(tmp_path):
    (tmp_path / "q").mkdir()
    return tmp_path


def lege(ort, tag, titel="Beispiel", n=2, **kopf):
    d = {"schema_version": "1.1", "datum": tag, "erstellt_um": f"{tag}T21:43:00+01:00", "bloecke": ["b"], "makro_kalender": [], **kopf,
         "nachrichten": [{**copy.deepcopy(MELDUNG), "titel": f"{titel} {i}", "item_key": f"s0-i{i}"} for i in range(n)]}
    (ort / "q" / f"{tag}.json").write_text(json.dumps(d), encoding="utf-8")


def schreibe(ort, jetzt, ab="2027-01-04", gewertet="2027-01-04", **kw):
    return nm.mitschreiben(ort / "q", ort / "m", mitschrift_ab=date.fromisoformat(ab), gewertet_ab=date.fromisoformat(gewertet),
                           pruefer=werkzeug.anhang.pruefe_datei, uhr=lambda: datetime.fromisoformat(jetzt).astimezone(timezone.utc), **kw)


def bytes_von(ort):
    return {p.name: p.read_bytes() for p in (ort / "m").iterdir()}


def test_zeile_mit_eigenem_stempel_und_zweiter_lauf_schreibt_nichts(ort):
    lege(ort, "2027-01-04", MELDUNG["titel"])
    schreibe(ort, "2027-01-04T22:10:05+01:00")
    vorher = bytes_von(ort)
    z = nm.lesen(ort / "m")
    assert [x["art"] for x in z] == ["start", "datei", "meldung", "meldung"] and [x["nr"] for x in z] == [1, 2, 3, 4]
    m = z[2]
    assert m["eingang_utc"] == "2027-01-04T21:10:05+00:00" and m["erstellt_um"] == "2027-01-04T21:43:00+01:00"
    assert m["meldung"] == json.loads((ort / "q/2027-01-04.json").read_text())["nachrichten"][0]
    assert (m["modell"], m["prompt_version"], m["fassung"], m["wertung"]) == ("unbekannt", "unbekannt", 1, "ja")
    assert m["datei_sha256"] == nm.sha((ort / "q/2027-01-04.json").read_bytes()) and m["vorher_sha256"] == z[1]["sha256"]
    assert schreibe(ort, "2027-01-05T09:00:00+01:00")["neu"] == 0 and bytes_von(ort) == vorher
    assert sorted(vorher) == ["2027-01.jsonl", "stand.json"]


def test_anhaengen_laesst_alte_zeilen_unberuehrt(ort):
    lege(ort, "2027-01-04")
    schreibe(ort, "2027-01-04T22:10:00+01:00")
    alt = bytes_von(ort)["2027-01.jsonl"]
    lege(ort, "2027-01-05")
    schreibe(ort, "2027-01-05T22:10:00+01:00")
    neu = bytes_von(ort)["2027-01.jsonl"]
    assert neu.startswith(alt) and len(neu) > len(alt)


def test_vor_dem_start_nur_probe_und_nie_gewertet(ort):
    lege(ort, "2026-12-22")
    lege(ort, "2026-12-23")
    schreibe(ort, "2026-12-23T23:00:00+01:00", ab="2026-12-23")
    lege(ort, "2027-01-03")
    schreibe(ort, "2027-01-04T00:30:00+01:00", ab="2026-12-23")       # Datum davor, Eingang danach: Probe
    lege(ort, "2027-01-04")
    schreibe(ort, "2027-01-04T22:10:00+01:00", ab="2026-12-23")
    z = nm.lesen(ort / "m")
    assert {x["datum"]: x["wertung"] for x in z if x["art"] == "datei"} == {"2026-12-23": "probe", "2027-01-03": "probe", "2027-01-04": "ja"}   # 22.12. nicht nachgetragen
    assert {x["datum"] for x in nm.gewertete(ort / "m")} == {"2027-01-04"}
    assert [x.name for x in sorted((ort / "m").glob("*.jsonl"))] == ["2026-12.jsonl", "2027-01.jsonl"]


def test_probe_ordner_wertet_nie(ort):
    lege(ort, "2027-01-04")
    schreibe(ort, "2027-01-04T22:10:00+01:00", probe=True)
    assert nm.gewertete(ort / "m") == []


def test_zweite_fassung_zaehlt_nicht(ort):
    lege(ort, "2027-01-04", "erste")
    schreibe(ort, "2027-01-04T22:10:00+01:00")
    lege(ort, "2027-01-04", "zweite")
    schreibe(ort, "2027-01-05T09:00:00+01:00")
    assert [(x["fassung"], x["wertung"]) for x in nm.lesen(ort / "m") if x["art"] == "datei"] == [(1, "ja"), (2, "fassung")]
    assert {x["meldung"]["titel"] for x in nm.gewertete(ort / "m")} == {"erste 0", "erste 1"}


def test_ungueltige_datei_ohne_meldungen_danach_erste_gueltige_fassung(ort):
    (ort / "q/2027-01-04.json").write_text("{kaputt", encoding="utf-8")
    schreibe(ort, "2027-01-04T22:10:00+01:00")
    assert [(x["art"], x.get("wertung")) for x in nm.lesen(ort / "m")] == [("start", None), ("datei", "ungültig")]
    lege(ort, "2027-01-04")
    schreibe(ort, "2027-01-05T09:00:00+01:00")
    assert [(x["fassung"], x["wertung"]) for x in nm.gewertete(ort / "m")] == [(1, "ja")] * 2


def test_luecke_und_verspaetung(ort):
    lege(ort, "2027-01-04")
    schreibe(ort, "2027-01-04T22:10:00+01:00")
    assert schreibe(ort, "2027-01-06T23:59:00+01:00")["luecken"] == []       # der 05. wäre am 06. noch rechtzeitig
    lege(ort, "2027-01-06")
    e = schreibe(ort, "2027-01-07T00:01:00+01:00")
    assert e["luecken"] == ["2027-01-05"] and e["dateien"][0][-1] == "ja"
    lege(ort, "2027-01-05")
    e = schreibe(ort, "2027-01-07T00:02:00+01:00")
    assert e["luecken"] == [] and e["dateien"][0][-1] == "verspätet"
    assert {x["datum"] for x in nm.gewertete(ort / "m")} == {"2027-01-04", "2027-01-06"}


@pytest.mark.parametrize("jetzt,erwartet", [("2027-03-29T23:59:00+02:00", "ja"), ("2027-03-30T00:01:00+02:00", "verspätet"),
                                            ("2027-10-31T23:59:00+01:00", "ja")])
def test_zeitumstellung_zaehlt_kalendertage_in_berlin(jetzt, erwartet):
    tag = date(2027, 3, 28) if "-03-" in jetzt else date(2027, 10, 30)
    assert nm.wertung(tag, datetime.fromisoformat(jetzt), 1, date(2027, 1, 4), False) == erwartet


def voll(ort):
    lege(ort, "2027-01-04", n=3)
    schreibe(ort, "2027-01-04T22:10:00+01:00")
    return ort / "m/2027-01.jsonl"


@pytest.mark.parametrize("aendern", [
    lambda b: b.replace("Beispiel 1".encode(), "Beispiel 9".encode()),                 # Inhalt
    lambda b: b.replace(b'"richtung":"neutral"', b'"richtung": "neutral"', 1),         # nur Schreibweise
    lambda b: b"\n".join(b.split(b"\n")[:-2]) + b"\n",                                  # Ende abgeschnitten
    lambda b: b"\n".join(b.split(b"\n")[:2] + b.split(b"\n")[3:]),                      # Zeile entfernt
    lambda b: b[:-20], lambda b: b + b"{}\n", lambda b: b + b"\n", lambda b: b""])
def test_manipulation_faellt_auf_und_es_wird_nichts_geschrieben(ort, aendern):
    p = voll(ort)
    neu = aendern(p.read_bytes())
    assert neu != p.read_bytes()
    p.write_bytes(neu)
    vorher = bytes_von(ort)
    lege(ort, "2027-01-05")
    for f in (lambda: nm.lesen(ort / "m"), lambda: nm.gewertete(ort / "m"), lambda: schreibe(ort, "2027-01-05T22:10:00+01:00")):
        with pytest.raises(nm.MitschriftFehler):
            f()
    assert bytes_von(ort) == vorher


def test_geloeschte_datei_oder_fehlender_stand(ort):
    p = voll(ort)
    inhalt = p.read_bytes()
    p.unlink()
    with pytest.raises(nm.MitschriftFehler, match="Ende fehlt"):
        nm.lesen(ort / "m")
    p.write_bytes(inhalt)
    (ort / "m/stand.json").unlink()
    with pytest.raises(nm.MitschriftFehler, match="fehlt, obwohl"):
        nm.lesen(ort / "m")


def test_abbruch_beim_schreiben(ort, monkeypatch):
    p = voll(ort)
    vorher = bytes_von(ort)
    lege(ort, "2027-01-05")
    echt = nm.os.replace

    def kaputt(name):
        def f(a, b):
            if str(b).endswith(name):
                raise OSError("Strom weg")
            echt(a, b)
        return f
    monkeypatch.setattr(nm.os, "replace", kaputt(".jsonl"))
    with pytest.raises(OSError):
        schreibe(ort, "2027-01-05T22:10:00+01:00")
    assert bytes_von(ort) == vorher                                    # alte Fassung vollständig
    monkeypatch.setattr(nm.os, "replace", kaputt("stand.json"))
    with pytest.raises(OSError):
        schreibe(ort, "2027-01-05T22:10:00+01:00")
    monkeypatch.setattr(nm.os, "replace", echt)
    n = len(nm.lesen(ort / "m"))                                       # Zeilen da, Stand alt: lesbar
    assert p.read_bytes().startswith(vorher[p.name]) and json.loads((ort / "m/stand.json").read_text())["zeilen"] < n
    assert schreibe(ort, "2027-01-05T22:20:00+01:00")["neu"] == 0 and json.loads((ort / "m/stand.json").read_text())["zeilen"] == n


def test_uhr_zurueck_und_geaenderte_startwerte(ort):
    voll(ort)
    lege(ort, "2027-01-05")
    with pytest.raises(nm.MitschriftFehler, match="Uhr"):
        schreibe(ort, "2027-01-04T21:00:00+01:00")
    with pytest.raises(nm.MitschriftFehler, match="Startwerte"):
        schreibe(ort, "2027-01-05T22:10:00+01:00", gewertet="2027-01-03")


def test_unlesbare_datei_haelt_die_anderen_nicht_auf(ort, monkeypatch):
    lege(ort, "2027-01-04")
    lege(ort, "2027-01-05")
    echt = nm._datei_lesen

    def f(pfad, pruefer):
        if pfad.name == "2027-01-04.json":
            raise OSError("gesperrt")
        return echt(pfad, pruefer)
    monkeypatch.setattr(nm, "_datei_lesen", f)
    e = schreibe(ort, "2027-01-08T22:10:00+01:00")
    assert e["fehler"] == ["2027-01-04.json: nicht lesbar (OSError)"] and "2027-01-04" not in e["luecken"] and e["dateien"][0][0] == "2027-01-05.json"


def test_modell_nur_aus_der_datei(ort):
    lege(ort, "2027-01-04", modell="m-1", prompt_version="p-2")
    schreibe(ort, "2027-01-04T22:10:00+01:00")
    assert {(x["modell"], x["prompt_version"]) for x in nm.gewertete(ort / "m")} == {("m-1", "p-2")}


# --- Werkzeug ---------------------------------------------------------------------------------------------------------------------
def test_konfiguration():
    c = lade_konfiguration("nachrichten_mitschrift")
    assert c["gewertet_ab"] == date(2027, 1, 4) and c["mitschrift_ab"] == date(2026, 12, 23)
    assert c["bekannter_stand"][0]["eingestelltes_modell"] == "claude-sonnet-5-5" and c["bekannter_stand"][0]["was_geaendert_wurde"] == "nicht belegt"


@pytest.fixture
def aufruf(ort, monkeypatch):
    pings = []
    monkeypatch.setattr(werkzeug, "PROJEKT_WURZEL", ort)
    monkeypatch.setattr(werkzeug, "lade_konfiguration", lambda n: {**lade_konfiguration(n), **({"ablage": "q"} if n == "briefing" else {"ablage": "m", "probe": "p"})})
    monkeypatch.setattr(werkzeug, "lebenszeichen", lambda erfolg: pings.append(erfolg) or "Ping")
    return lambda *a: (werkzeug.main(list(a)), pings)


def test_ping_nur_im_echten_lauf(ort, aufruf, capsys):
    lege(ort, "2026-12-23", "Geheimer Newslettertext")
    assert aufruf("--probe") == (0, []) and aufruf("--probe", "--pruefen") == (0, []) and not (ort / "m").exists()
    assert aufruf("--pruefen") == (1, [])                              # noch keine Mitschrift
    assert aufruf() == (0, [True]) and aufruf("--pruefen") == (0, [True])
    p = next((ort / "m").glob("*.jsonl"))
    p.write_bytes(p.read_bytes()[:-5])
    assert aufruf() == (2, [True, False])
    assert "Geheimer" not in capsys.readouterr().out and not (ort / "m/mitschrift.sperre").exists()


def test_unerwarteter_fehler_meldet_fehlschlag(aufruf, monkeypatch):
    monkeypatch.setattr(werkzeug, "lauf", lambda *a: 1 / 0)
    assert aufruf() == (3, [False])


def test_lebenszeichen_ohne_adresse_im_text():
    adressen, geheim = [], "https://hc-ping.example/abcdef-geheim"

    class Antwort:
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def oeffnen(anfrage, timeout):
        adressen.append(anfrage.full_url)
        return Antwort()

    def kaputt(anfrage, timeout):
        raise OSError(anfrage.full_url)
    env = {werkzeug.VARIABLE: geheim}
    texte = [werkzeug.lebenszeichen(True, env, oeffnen=oeffnen), werkzeug.lebenszeichen(False, env, oeffnen=oeffnen), werkzeug.lebenszeichen(True, env, oeffnen=kaputt)]
    assert adressen == [geheim, geheim + "/fail"] and not any("geheim" in t for t in texte)
    assert "nicht eingerichtet" in werkzeug.lebenszeichen(True, {})


def test_warten_auf_die_uebernahme(ort):
    jetzt, geschlafen = datetime(2027, 1, 5, 9, 0), []

    def schlafen(s):
        geschlafen.append(s)
        lege(ort, "2027-01-04")
    werkzeug.warten(ort / "q", 5, "21:41", schlafen, lambda: jetzt)
    werkzeug.warten(ort / "q", 5, "21:41", schlafen, lambda: jetzt)
    assert geschlafen == [10]


def test_tageslauf_und_uebernahme_sehen_die_mitschrift_nicht():
    c = lade_konfiguration("nachrichten_mitschrift")
    assert c["ablage"] == "daten/briefings/mitschrift"
    assert "mitschrift" not in (TOOLS / "tageslauf.py").read_text(encoding="utf-8") and "mitschrift" not in (TOOLS / "briefing_uebernehmen.py").read_text(encoding="utf-8")
    assert "briefings" in lade_konfiguration("datensicherung")["taeglich"]["bestaende"]
