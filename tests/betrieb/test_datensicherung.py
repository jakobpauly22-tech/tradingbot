"""Datensicherung (docs/BETRIEB.md, Abschnitt „Datensicherung“, Jakob 22.12.2026)."""
import copy
import gzip
import json
import lzma
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from test_tageslauf import ABEND, KOSTEN, bewertung_attrappe, kurse_attrappe
from tradingbot.betrieb import datensicherung as ds
from tradingbot.betrieb.tageslauf import Laufergebnis, tageslauf
from tradingbot.konfiguration import lade_konfiguration

JETZT = datetime(2026, 12, 23, 22, 0, tzinfo=ZoneInfo("Europe/Berlin"))


@pytest.fixture
def k():
    k = lade_konfiguration("datensicherung")
    k["taeglich"]["bestaende"] = ["wichtig", "logs/*.log", "stand.json"]
    return k


@pytest.fixture
def d(tmp_path):
    daten = tmp_path / "daten"
    for n, t in {"wichtig/a.json": "eins", "wichtig/tief/b.json": "zwei", "logs/x.log": "zeile 1\n", "logs/y.txt": "nein", "stand.json": "{}"}.items():
        (daten / n).parent.mkdir(parents=True, exist_ok=True)
        (daten / n).write_bytes(t.encode())
    return daten


def lauf(d, k, tage=0, **kw):
    return ds.sichern("taeglich", d, d.parent / "ziel", k, JETZT + timedelta(days=tage), **kw)


def zurueck(d, name="zurueck"):
    ds.ruecksichern(d.parent / "ziel", d.parent / name)
    return {f.relative_to(d.parent / name).as_posix(): f.read_bytes() for f in (d.parent / name).rglob("*") if f.is_file()}


# --- Schalter ------------------------------------------------------------------------------------------------------------
def test_schalter_freigegeben_am_23_12_2026():
    k = lade_konfiguration("datensicherung")
    assert [k[a]["eingeschaltet"] for a in ds.ARTEN] == [True, True, True]                # Freigabe Jakob 23.12.2026


def _tageslauf(tmp_path, monkeypatch, name, ein):
    """Tageslauf mit Sicherung (sichern=True) und gestelltem Schalter."""
    import tradingbot.betrieb.tageslauf as tl
    from tradingbot.betrieb.journal import Journal
    from tradingbot.risiko.manager import RiskManager

    monkeypatch.setenv("JOURNAL_BACKUP_DIR", str(tmp_path / name / "sicherung"))
    gerufen, echt, konfig = [], tl._datensicherung, lade_konfiguration("datensicherung")
    konfig["taeglich"]["eingeschaltet"] = ein

    def schritt(*a):                                          # Betriebsmodus nur für diesen Schritt vortäuschen
        with monkeypatch.context() as m:
            m.setattr("tradingbot.backtest.tresor.im_betriebsmodus", lambda: True)
            m.setattr("tradingbot.konfiguration.lade_konfiguration", lambda n: konfig)
            m.setattr(ds, "im_tageslauf", lambda erg, jetzt, k: gerufen.append(len(erg.meldungen)))
            echt(*a)
    monkeypatch.setattr(tl, "_datensicherung", (lambda *a: None) if ein is None else schritt)    # None = Stand davor
    j = Journal(tmp_path / name / "j.sqlite")
    try:
        e = tageslauf(ABEND, j, kurse_laden=kurse_attrappe(), fundamental_bewertung=bewertung_attrappe, sichern=True,
                      risk=RiskManager(lade_konfiguration("risiko"), lade_konfiguration("betrieb"), KOSTEN, tmp_path))
    finally:
        j.schliessen()
    zeilen = [m for m in e.meldungen if not m.startswith("Dauer je Abschnitt")]
    return SimpleNamespace(vor=[(repr(b), repr(u)) for b, u in e.vorschlaege], meldungen=zeilen, abschnitte=list(e.dauer), hinweise=e.datensicherung,
                           gerufen=gerufen, dateien=sorted(p.name for p in (tmp_path / name / "sicherung").rglob("*")))


@pytest.mark.parametrize("ein", [False, True])
def test_schalter_aus_tageslauf_wie_vorher(tmp_path, monkeypatch, ein):
    with monkeypatch.context() as m:
        vorher = _tageslauf(tmp_path, m, "vorher", None)
    with monkeypatch.context() as m:
        jetzt = _tageslauf(tmp_path, m, "jetzt", ein)
    assert vorher.vor and (jetzt.vor, jetzt.meldungen, jetzt.dateien, jetzt.hinweise) == (vorher.vor, vorher.meldungen, vorher.dateien, [])
    assert ("Datensicherung" in jetzt.abschnitte, len(jetzt.gerufen)) == (ein, int(ein))
    assert [a for a in jetzt.abschnitte if a != "Datensicherung"] == vorher.abschnitte


def test_fehler_im_schritt_stoppt_den_lauf_nicht(monkeypatch):
    from tradingbot.betrieb import tageslauf as tl
    monkeypatch.setattr("tradingbot.backtest.tresor.im_betriebsmodus", lambda: True)
    k = lade_konfiguration("datensicherung")
    k["taeglich"]["eingeschaltet"] = True
    monkeypatch.setattr("tradingbot.konfiguration.lade_konfiguration", lambda n: copy.deepcopy(k))

    def kaputt(*a):
        raise OSError("C:/geheimer/pfad")
    monkeypatch.setattr(ds, "im_tageslauf", kaputt)
    e = Laufergebnis(JETZT)
    tl._datensicherung(e, JETZT, SimpleNamespace(abschnitt=lambda n: None))
    assert e.datensicherung == ["Datensicherung nicht ausgeführt (OSError)"]            # ohne Pfad


# --- Sichern und Zurückholen --------------------------------------------------------------------------------------------------
def test_nur_neues_und_geaendertes_und_ruecksicherung_gleich(d, k):
    e = lauf(d, k)
    assert (e.geaendert, e.dateien, e.hinweise) == (4, 4, [])
    z = d.parent / "ziel"
    vorher = {f: f.read_bytes() for f in z.rglob("*") if f.is_file()}
    e = lauf(d, k, 1)
    assert (e.geaendert, e.bytes_neu) == (0, 0) and {f for f in z.rglob("*") if f.is_file()} == set(vorher)   # nichts Neues, kein Verzeichnis
    (d / "wichtig/a.json").write_bytes(b"anders")
    assert lauf(d, k, 2).geaendert == 1
    assert all(f.read_bytes() == b for f, b in vorher.items()) and not list(z.rglob("*.halb"))                 # nie etwas überschrieben
    assert zurueck(d) == {n: (d / n).read_bytes() for n in ("wichtig/a.json", "wichtig/tief/b.json", "logs/x.log", "stand.json")}


def test_angehaengtes_protokoll_nur_das_neue_ende_und_alte_fassung_lesbar(d, k):
    k["max_teile"] = 3
    a, log, fassungen = ds.Ablage(d.parent / "ziel"), d / "logs/x.log", []
    for tag in range(5):
        lauf(d, k, tag)
        fassungen.append(log.read_bytes())
        log.write_bytes(log.read_bytes() + f"zeile {tag + 2}\n".encode())
    v = [json.loads(lzma.decompress(p.read_bytes()))["dateien"]["logs/x.log"] for p in a.verzeichnisse("taeglich")]
    assert [len(e["teile"]) for e in v] == [1, 2, 3, 1, 2]                          # nach max_teile wieder eine volle Fassung
    assert [a.lesen(e) for e in v] == fassungen                                       # jede Fassung wiederherstellbar
    assert lzma.decompress(a.objekt(v[1]["teile"][1]).read_bytes()) == b"zeile 2\n"


def test_beschaedigtes_objekt_und_voller_ordner_fallen_auf(d, k):
    lauf(d, k)
    with pytest.raises(ds.SicherungsFehler, match="nicht leer"):
        ds.ruecksichern(d.parent / "ziel", d)
    e = ds.Ablage(d.parent / "ziel").neuestes("taeglich")["dateien"]["stand.json"]
    ds.Ablage(d.parent / "ziel").objekt(e["teile"][0]).write_bytes(lzma.compress(b"falsch"))
    with pytest.raises(ds.SicherungsFehler, match="beschädigt"):
        zurueck(d)


def test_verschwundene_datei_bleibt_gesichert_und_wird_einmal_gemeldet(d, k):
    lauf(d, k)
    (d / "wichtig/a.json").unlink()
    assert "verschwunden" in lauf(d, k, 1).hinweise[0]
    assert lauf(d, k, 2).hinweise == [] and zurueck(d)["wichtig/a.json"] == b"eins"


def test_kopie_wird_zurueckgelesen_fehler_haelt_die_uebrigen_nicht_auf(d, k, monkeypatch):
    original = Path.write_bytes
    kaputt = ds.sha(b"eins")
    monkeypatch.setattr(Path, "write_bytes", lambda self, b: original(self, b[:-1] if self.name.startswith(kaputt) else b))
    e = lauf(d, k)
    assert e.geaendert == 3 and "1 nicht gesichert: wichtig/a.json (SicherungsFehler)" in e.hinweise[0]
    assert not ds.Ablage(d.parent / "ziel").objekt(kaputt).exists() and not list((d.parent / "ziel").rglob("*.halb"))
    monkeypatch.undo()
    assert lauf(d, k, 1).geaendert == 1                                                # nächster Lauf holt sie nach


# --- Schlüssel ------------------------------------------------------------------------------------------------------------------
def test_env_und_schluesselwerte_nie(d, k):
    env = d.parent / ".env"
    env.write_text("API_KEY=abcdef123456\nFLEX_QUERY_ID=1234567\nTRADING_MODE=paper-modus\n", encoding="utf-8")
    geheim = ds.geheimnisse(env)
    for n, b in {"wichtig/.env": b"x", "wichtig/.env.alt": b"x", "wichtig/s.pem": b"x", "wichtig/klar.txt": b"key=abcdef123456",
                 "wichtig/pack.json.gz": gzip.compress(b"k abcdef123456"), "wichtig/id.txt": b"q=1234567&v=3",
                 "wichtig/kurse.json": b'"volume": 91234567, "open": 12.1234567, "x": 12345678 paper-modus'}.items():
        (d / n).write_bytes(b)
    e = lauf(d, k, geheim=geheim)
    da = set(ds.Ablage(d.parent / "ziel").neuestes("taeglich")["dateien"])
    assert "3 übersprungen, enthält einen Wert aus .env" in e.hinweise[0] and "abcdef" not in e.hinweise[0]
    assert "wichtig/kurse.json" in da and not {x for x in da if any(s in x for s in (".env", "pem", "klar", "pack", "id.txt"))}


# --- Platz, Zeit, Probe ---------------------------------------------------------------------------------------------------------
def test_platz_reicht_nicht_nur_meldung(d, k):
    e = lauf(d, k, frei=int(4e9))
    assert "zu wenig freier Speicherplatz" in e.hinweise[0] and not (d.parent / "ziel").exists()
    k["hoechstgroesse_gb"] = 0
    assert "Obergrenze" in lauf(d, k).hinweise[0] and not (d.parent / "ziel").exists()


def test_zeitgrenze_rest_beim_naechsten_lauf(d, k):
    e = lauf(d, k, zeitgrenze_s=-1)
    assert e.offen == 4 and "4 Dateien folgen" in e.hinweise[0]
    assert lauf(d, k, 1).geaendert == 4


def test_haengendes_ziel_haelt_den_tageslauf_nicht_auf(d, k, monkeypatch):
    k["taeglich"]["zeitgrenze_s"] = -1.8                                               # Wartezeit 0,2 s
    frei = threading.Event()
    monkeypatch.setattr(ds, "sichern", lambda *a, **kw: frei.wait(5))
    e, t = Laufergebnis(JETZT), time.monotonic()
    ds.im_tageslauf(e, JETZT, k, orte_=(d, d.parent / "s", []))
    frei.set()
    assert time.monotonic() - t < 2 and "abgebrochen" in e.datensicherung[0]


def test_probe_nur_in_der_schicht(d, k, tmp_path):
    from tradingbot.daten.schicht import probe_schicht
    with probe_schicht(tmp_path / "schicht"):
        with pytest.raises(ds.SicherungsFehler, match="Probe"):
            lauf(d, k)
        assert ds.sichern("taeglich", d, tmp_path / "schicht/ziel", k, JETZT).geaendert == 4


def test_erfolg_nur_im_protokoll_hinweise_in_der_kurzfassung(d, k, tmp_path):
    (d / "neu").mkdir()
    (d / "neu/x.csv").write_bytes(b"1")
    k["kurse"]["eingeschaltet"] = False
    e = Laufergebnis(JETZT)
    ds.im_tageslauf(e, JETZT, k, orte_=(d, d.parent / "s", []))
    assert e.datensicherung == [] and "4 neue oder geänderte von 4" in e.meldungen[0] and "neu" in e.meldungen[1]
    k["kurse"]["eingeschaltet"] = True
    ds.im_tageslauf(e, JETZT, k, orte_=(d, d.parent / "s", []))
    assert e.datensicherung == ["Datensicherung: monatliche Sicherung der Kurse noch nie gelaufen"]


# --- OneDrive --------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("antwort, erwartet", [((True, [2, 2]), None), ((True, [3, None]), None), ((None, []), None), ((False, [2]), "läuft nicht"),
                                               ((True, [2, 4]), "1 der letzten 2 Sicherungen nicht synchronisiert (wartet"), ("fehler", None)])
def test_onedrive_hinweis_nur_bei_eindeutigem_befund(tmp_path, k, monkeypatch, antwort, erwartet):
    monkeypatch.setenv("OneDrive", str(tmp_path / "od"))
    ordner = tmp_path / "od/sicherung"
    ordner.mkdir(parents=True)
    for n in ("a", "b"):
        (ordner / f"{n}.sqlite").write_bytes(b"x")

    def abfragen(dateien):
        if antwort == "fehler":
            raise OSError
        return antwort
    h = ds.onedrive_hinweis(ordner, datetime.now().astimezone() + timedelta(days=1), k, abfragen=abfragen)
    assert h is None if erwartet is None else erwartet in h
    assert ds.onedrive_hinweis(tmp_path / "woanders", JETZT, k, abfragen=abfragen) is None
