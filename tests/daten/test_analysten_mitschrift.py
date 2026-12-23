"""Analysten-Schätzungen mitschreiben: Kontingent, Limit, Neustart, leere Antwort, Kette, Reihenfolge, Titelwechsel, Schlüssel (ohne Netz)."""
import importlib.util
import json
from contextlib import nullcontext
from datetime import date, datetime, timedelta, timezone

import pytest

from tradingbot.daten import analysten_mitschrift as am
from tradingbot.daten import nachrichten_mitschrift as nm
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration

spec = importlib.util.spec_from_file_location("werkzeug_analysten", PROJEKT_WURZEL / "tools" / "analysten_mitschreiben.py")
werkzeug = importlib.util.module_from_spec(spec)
spec.loader.exec_module(werkzeug)

GEHEIM = "GEHEIMERSCHLUESSEL"
KONFIG = lade_konfiguration("analysten_mitschrift")
START = datetime(2027, 1, 4, 13, 30, tzinfo=timezone.utc)             # 14:30 in Berlin


def gut(symbol):
    return json.dumps({"symbol": symbol, "estimates": [{"date": "2027-03-31", "x": "1.0"}]}, indent=4).encode()


class Uhr:
    def __init__(self, t=START):
        self.t = t

    def __call__(self):
        return self.t

    def schlafen(self, s):
        self.t += timedelta(seconds=s)


class Sitzung:
    """`antworten`: Symbol → Bytes, HTTP-Code oder Ausnahme; sonst eine gültige Antwort."""

    def __init__(self, **antworten):
        self.antworten, self.gefragt = antworten, []

    def get(self, url, params, timeout, allow_redirects):
        assert params["function"] == "EARNINGS_ESTIMATES" and params["apikey"] == GEHEIM and not allow_redirects
        self.gefragt.append(params["symbol"])
        a = self.antworten.get(params["symbol"], gut(params["symbol"]))
        if isinstance(a, BaseException):
            raise a
        return type("Antwort", (), {"status_code": a if isinstance(a, int) else 200, "content": a if isinstance(a, bytes) else b"x"})()


def liste(*symbole, ab=1):
    return {s: {"cik": i, "gruende": ["Top 40 B"], "name": s} for i, s in enumerate(symbole, ab)}


VIELE = liste(*(f"T{i:02d}" for i in range(20)))
LIMIT = json.dumps({"Information": f"We have detected your API key as {GEHEIM} and our limit is 25 requests per day."}).encode()


@pytest.fixture
def ort(tmp_path):
    return tmp_path / "m"


def lauf(ort, titel, sitzung=None, uhr=None, weitere=(), **kw):
    sitzung, uhr = sitzung or Sitzung(), uhr or Uhr()
    erg = am.mitschreiben(ort, titel, {**KONFIG, **kw.pop("konfig", {})}, sitzung=sitzung, schluessel=GEHEIM, zaehler=am.Zaehler(ort, weitere), uhr=uhr,
                          schlafen=uhr.schlafen, **kw)
    return erg, sitzung, uhr


def test_antwort_unveraendert_mit_stempel_symbol_und_cik(ort):
    erg, _, _ = lauf(ort, liste("AAA"))
    start, firma, z = nm.lesen(ort)
    assert (start["art"], firma["art"], firma["symbol"], firma["cik"], firma["grund"]) == ("start", "firma", "AAA", 1, "Top 40 B")
    assert (z["symbol"], z["cik"], z["status"], z["schaetzungen"], z["wertung"]) == ("AAA", 1, "ok", 1, "ja")
    assert z["eingang_utc"] == START.isoformat() and (ort / z["datei"]).read_bytes() == gut("AAA") and z["datei_sha256"] == nm.sha(gut("AAA"))
    assert am.gewertete(ort) == [z] and erg["ende"] == "alle fälligen Firmen abgerufen"


# --- Kontingent -------------------------------------------------------------------------------------------------------------------
def test_hoechstens_elf_am_tag_auch_nach_neustart(ort):
    erg, s, uhr = lauf(ort, VIELE)
    assert len(s.gefragt) == 11 and erg["ende"] == "Tageskontingent von 11 Abrufen erreicht"
    assert lauf(ort, VIELE, uhr=uhr)[1].gefragt == []
    (ort / am.ZAEHLER).unlink()                                         # Zähler verloren: die Zeilen zählen
    assert lauf(ort, VIELE, uhr=uhr)[1].gefragt == []
    assert len(lauf(ort, VIELE, uhr=Uhr(START + timedelta(days=1)))[1].gefragt) == 9


def test_abbruch_mitten_im_abruf_zaehlt_mit(ort):
    with pytest.raises(KeyboardInterrupt):
        lauf(ort, VIELE, Sitzung(T03=KeyboardInterrupt()))
    assert len([z for z in nm.lesen(ort) if z["art"] == "abruf"]) == 3
    s = lauf(ort, VIELE, uhr=Uhr(START + timedelta(minutes=5)))[1]
    assert s.gefragt[0] == "T03" and len(s.gefragt) == 7                # 4 verbraucht, darunter der abgebrochene


def test_tag_zaehlt_in_berlin_und_new_york(ort):
    lauf(ort, VIELE, uhr=Uhr(datetime(2027, 1, 4, 21, 30, tzinfo=timezone.utc)))
    nach_mitternacht = datetime(2027, 1, 5, 0, 30, tzinfo=timezone.utc)  # in Berlin schon der 5., in New York noch der 4.
    assert lauf(ort, VIELE, uhr=Uhr(nach_mitternacht))[1].gefragt == []


def test_probe_und_echter_lauf_teilen_das_kontingent(ort, tmp_path):
    probe = tmp_path / "p"
    lauf(probe, VIELE, probe=True, hoechstens=2, weitere=(ort,))
    assert len(lauf(ort, VIELE, weitere=(probe,))[1].gefragt) == 9
    assert {z["wertung"] for z in nm.lesen(probe) if z["art"] == "abruf"} == {"probe"} and am.gewertete(probe) == []


def test_kontingente_zusammen_nie_ueber_25():
    gegenprobe = lade_konfiguration("alphavantage")
    assert gegenprobe["max_abrufe_je_tag"] == 14 and KONFIG["max_abrufe_je_tag"] == 11
    am.kontingent_pruefen(KONFIG, gegenprobe)
    with pytest.raises(nm.MitschriftFehler, match="26"):
        am.kontingent_pruefen(KONFIG, {"max_abrufe_je_tag": 15})


def test_unlesbarer_zaehler_haelt_an(ort):
    lauf(ort, VIELE, hoechstens=1)
    (ort / am.ZAEHLER).write_text("{", encoding="utf-8")
    s = Sitzung()
    with pytest.raises(nm.MitschriftFehler, match="Kontingent unbekannt"):
        lauf(ort, VIELE, s)
    assert s.gefragt == []


# --- Limit, Fehler, leere Antwort -------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("antwort", [LIMIT, 429])
def test_limit_mitten_im_lauf_beendet_den_tag(ort, antwort):
    erg, s, uhr = lauf(ort, VIELE, Sitzung(T02=antwort))
    assert s.gefragt == ["T00", "T01", "T02"] and erg["abrufe"][-1]["status"] == "limit" and erg["abrufe"][-1]["datei"] is None
    assert lauf(ort, VIELE, uhr=uhr)[1].gefragt == []                   # auch nach einem Neustart
    assert lauf(ort, VIELE, uhr=Uhr(START + timedelta(days=1)))[1].gefragt[0] == "T02"


@pytest.mark.parametrize("antwort", [b"{}", b'{"symbol": "AAA", "estimates": []}'])
def test_leere_antwort_hat_eigene_zeile(ort, antwort):
    erg, _, _ = lauf(ort, liste("AAA", "BBB"), Sitzung(AAA=antwort))
    z = erg["abrufe"][0]
    assert (z["status"], z["schaetzungen"]) == ("leer", 0) and (ort / z["datei"]).read_bytes() == antwort
    assert erg["abrufe"][1]["status"] == "ok" and [x["symbol"] for x in am.gewertete(ort)] == ["BBB"]


@pytest.mark.parametrize("antwort", [ConnectionError(f"https://x/?apikey={GEHEIM}"), 500, b"<html>", b"[]", b'{"Error Message": "x"}', b'{"estimates": 3}', gut("ZZZ"),
                                     json.dumps({"symbol": "AAA", "estimates": [GEHEIM]}).encode()])
def test_fehler_hat_eigene_zeile_ohne_inhalt(ort, antwort):
    z = lauf(ort, liste("AAA"), Sitzung(AAA=antwort))[0]["abrufe"][0]
    assert z["status"] == "fehler" and z["grund"] and z["datei"] is None
    assert lauf(ort, liste("AAA"), uhr=Uhr(START + timedelta(hours=1)))[1].gefragt == []
    assert lauf(ort, liste("AAA"), uhr=Uhr(START + timedelta(days=1)))[1].gefragt == ["AAA"]


def test_drei_fehler_in_folge_beenden_den_lauf(ort):
    erg, s, _ = lauf(ort, VIELE, Sitzung(**{f"T{i:02d}": ConnectionError() for i in range(20)}))
    assert len(s.gefragt) == 3 and erg["abgebrochen"]


# --- Reihenfolge und Firmen -------------------------------------------------------------------------------------------------------
def test_am_laengsten_nicht_abgerufen_zuerst_und_einmal_pro_woche(ort):
    gefragt = []
    for tag in range(14):
        gefragt.append(lauf(ort, VIELE, uhr=Uhr(START + timedelta(days=tag)))[1].gefragt)
    namen = list(VIELE)
    assert gefragt[0] == namen[:11] and gefragt[1] == namen[11:] and gefragt[2:7] == [[]] * 5
    assert gefragt[7] == namen[:11] and gefragt[8] == namen[11:]
    lauf(ort, {**VIELE, **liste("NEU", ab=99)}, uhr=Uhr(START + timedelta(days=16)), hoechstens=1)
    assert nm.lesen(ort)[-1]["symbol"] == "NEU"        # neuer Titel zuerst


def test_weggefallener_titel_bleibt_und_neuer_kommt_dazu(ort):
    lauf(ort, liste("AAA", "BBB"))
    erg, s, _ = lauf(ort, liste("CCC", ab=3), uhr=Uhr(START + timedelta(days=7)))
    assert s.gefragt == ["CCC", "AAA", "BBB"] and [f["symbol"] for f in erg["neu"]] == ["CCC"]
    assert erg["neu"][0]["eingang_utc"].startswith("2027-01-11")
    assert lauf(ort, None, uhr=Uhr(START + timedelta(days=14)))[1].gefragt == ["CCC", "AAA", "BBB"]    # Zielliste nicht lesbar


def test_neues_symbol_derselben_firma_und_uebernommenes_symbol(ort):
    lauf(ort, {"ALT": {"cik": 1, "gruende": ["Bestand x"]}, "GOOG": {"cik": 2, "gruende": []}})
    neu = {"NEU": {"cik": 1, "gruende": ["Bestand x"]}, "GOOGL": {"cik": 2, "gruende": []}, "GOOG": {"cik": 2, "gruende": []}}
    erg, s, _ = lauf(ort, neu, uhr=Uhr(START + timedelta(days=7)))
    assert s.gefragt == ["NEU", "GOOG"] and [f["grund"] for f in erg["neu"]] == ["neues Symbol, vorher ALT; Bestand x"]
    s = lauf(ort, {"NEU": {"cik": 9, "gruende": []}}, uhr=Uhr(START + timedelta(days=14)))[1]
    assert s.gefragt == ["NEU", "GOOG"]                                 # Symbol gehört jetzt CIK 9, CIK 1 ruht


# --- Kette ------------------------------------------------------------------------------------------------------------------------
def test_nur_anhaengen(ort):
    lauf(ort, liste("AAA"))
    vorher = {p: p.read_bytes() for p in ort.rglob("*") if p.is_file()}
    lauf(ort, liste("AAA", "BBB"), uhr=Uhr(START + timedelta(days=1)))
    for p, alt in vorher.items():
        if p.name not in (am.ZAEHLER, nm.STAND):
            assert p.read_bytes().startswith(alt)


def test_veraenderte_zeile_oder_antwort_faellt_auf(ort):
    lauf(ort, liste("AAA"))
    z = nm.lesen(ort)[-1]
    antwort, kette = ort / z["datei"], next(ort.glob("*.jsonl"))
    alt = antwort.read_bytes()
    antwort.write_bytes(alt.replace(b"1.0", b"1.1"))
    with pytest.raises(nm.MitschriftFehler, match="Antwort wurde verändert"):
        lauf(ort, liste("AAA", "BBB"))
    antwort.write_bytes(alt)
    kette.write_bytes(kette.read_bytes().replace(b'"cik":1', b'"cik":2'))
    s = Sitzung()
    with pytest.raises(nm.MitschriftFehler, match="Prüfsumme"):
        lauf(ort, liste("AAA", "BBB"), s)
    assert s.gefragt == []


def test_abbruch_nach_der_ablage_laesst_die_kette_heil(ort, monkeypatch):
    lauf(ort, liste("AAA"))
    echt = am.Mitschrift.anhaengen
    monkeypatch.setattr(am.Mitschrift, "anhaengen", lambda self, art, *a: 1 / 0 if art == "abruf" else echt(self, art, *a))
    with pytest.raises(ZeroDivisionError):
        lauf(ort, liste("AAA", "BBB"))
    monkeypatch.undo()
    assert len(am.antworten_pruefen(ort, nm.lesen(ort))) == 1
    assert lauf(ort, liste("AAA", "BBB"), uhr=Uhr(START + timedelta(minutes=5)))[1].gefragt == ["BBB"]


def test_probe_vor_dem_4_januar_und_startwerte_fest(ort):
    lauf(ort, liste("AAA"), uhr=Uhr(datetime(2027, 1, 3, 13, 30, tzinfo=timezone.utc)))
    assert nm.lesen(ort)[-1]["wertung"] == "probe" and am.gewertete(ort) == []
    with pytest.raises(nm.MitschriftFehler, match="Startwerte"):
        lauf(ort, liste("AAA"), konfig={"gewertet_ab": date(2027, 1, 2)})
    with pytest.raises(nm.MitschriftFehler, match="Uhr"):
        lauf(ort, liste("AAA"), uhr=Uhr(datetime(2027, 1, 1, tzinfo=timezone.utc)))


# --- Werkzeug ---------------------------------------------------------------------------------------------------------------------
def test_konfiguration():
    assert KONFIG["gewertet_ab"] == date(2027, 1, 4) and KONFIG["mitschrift_ab"] == date(2026, 12, 24)
    assert "betrieb/analysten" in lade_konfiguration("datensicherung")["taeglich"]["bestaende"]


@pytest.fixture
def aufruf(tmp_path, monkeypatch, capsys):
    (tmp_path / "abspaltung").mkdir()
    (tmp_path / "abspaltung/ziele.json").write_text(json.dumps({"titel": liste("AAA", "BBB", "CCC")}), encoding="utf-8")
    monkeypatch.setattr(werkzeug, "betriebspfad", lambda r="": tmp_path / r)
    monkeypatch.setattr(werkzeug, "betriebsmodus", lambda zweck: nullcontext())
    monkeypatch.setattr(werkzeug, "geheimnis", lambda name: GEHEIM)          # die Testsperre entfernt echte Schlüssel aus der Umgebung

    def rufen(*a, sitzung=None, uhr=None):
        uhr = uhr or Uhr()
        code = werkzeug.main(list(a), sitzung=sitzung or Sitzung(), uhr=uhr, schlafen=uhr.schlafen)
        return code, capsys.readouterr().out
    return rufen


def test_werkzeug_probe_echt_und_pruefen(aufruf, tmp_path):
    assert aufruf("--pruefen")[0] == 1
    assert "2 Abrufe" in aufruf("--probe", "--hoechstens", "2")[1] and not (tmp_path / "analysten").exists()
    code, text = aufruf()
    assert code == 0 and "3 Abrufe" in text and "vor 0 Tagen" in text and not (tmp_path / "analysten/mitschrift.sperre").exists()
    assert "vor 9 Tagen" in aufruf("--pruefen", uhr=Uhr(START + timedelta(days=9, hours=1)))[1]
    (tmp_path / "abspaltung/ziele.json").unlink()
    code, text = aufruf(uhr=Uhr(START + timedelta(days=7)))
    assert code == 1 and "3 Abrufe" in text                              # Zielliste fehlt: bekannte Firmen laufen weiter
    (tmp_path / "analysten/stand.json").unlink()
    assert aufruf()[0] == 2


def test_schluessel_steht_nirgends(aufruf, tmp_path):
    ausgaben = "".join(aufruf(sitzung=Sitzung(AAA=a), uhr=Uhr(START + timedelta(days=i)))[1]
                       for i, a in enumerate((ConnectionError(f"apikey={GEHEIM}"), LIMIT, json.dumps({"symbol": "AAA", "estimates": [GEHEIM]}).encode())))
    aufruf("--protokoll", sitzung=Sitzung(AAA=ConnectionError(f"apikey={GEHEIM}")), uhr=Uhr(START + timedelta(days=20)))
    assert GEHEIM not in ausgaben and (tmp_path / "analysten_mitschrift.log").exists()
    assert not [p for p in tmp_path.rglob("*") if p.is_file() and GEHEIM.encode() in p.read_bytes()]


def test_unerwarteter_fehler_nur_mit_art(aufruf, monkeypatch):
    def kaputt(*a, **k):
        raise RuntimeError(GEHEIM)
    monkeypatch.setattr(werkzeug.am, "mitschreiben", kaputt)
    code, text = aufruf()
    assert code == 3 and "RuntimeError" in text and GEHEIM not in text


def test_ohne_schluessel_ruht_nur_die_mitschrift(aufruf, monkeypatch):
    monkeypatch.setattr(werkzeug, "geheimnis", lambda n: (_ for _ in ()).throw(werkzeug.KonfigurationsFehler("fehlt")))
    s = Sitzung()
    assert aufruf(sitzung=s)[0] == 0 and s.gefragt == []


def test_ruhe_nach_abruf_der_gegenprobe(tmp_path):
    p = tmp_path / "abrufe.json"
    assert werkzeug.ruhe_nach(p, 60) == 0
    p.write_text("{}")
    assert 50 < werkzeug.ruhe_nach(p, 60) <= 60
