"""Alpha Vantage als Gegenprobe und Nachtrag nur mit Freigabe (Jakob 22.12.2026; daten/alphavantage.py,
betrieb/xetra_gegenprobe.py, betrieb/xetra_nachtrag.py)."""
import importlib.util
import json
import logging
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import pytest

import tradingbot.daten.alphavantage as av
from tradingbot.betrieb import kursluecken, xetra_gegenprobe as gp, xetra_nachtrag as nt
from tradingbot.daten.schicht import probe_schicht
from tradingbot.konfiguration import lade_konfiguration

from tests.betrieb.test_kursluecken import _laden, _roh, betrieb  # noqa: F401 (Fixture)

GEHEIM = "STRENGGEHEIM123"
KONFIG = {**lade_konfiguration("alphavantage"), "min_abstand_s": 0}
JETZT = datetime(2026, 12, 22, 18, 15)


def _werkzeug(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parents[2] / "tools" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _kerze(o, h, t, c, v=1000):
    return dict(zip(av.FELDER, map(str, (o, h, t, c, v))))


def _json(**tage):
    return {"Time Series (Daily)": {f"2026-12-{t[1:]}": _kerze(*w) for t, w in tage.items()}}


STANDARD = _json(d17=(10, 11, 9, 10.5), d18=(10.5, 11, 10, 10.8), d21=(10.8, 11.2, 10.7, 11.0), d22=(11, 11.5, 10.9, 11.2))


class Sitzung:
    def __init__(self, antwort=STANDARD, status=200, fehler=None):
        self.antwort, self.status_code, self.fehler, self.aufrufe = antwort, status, fehler, []

    def get(self, adresse, params, timeout):
        self.aufrufe.append(params["symbol"])
        logging.getLogger("urllib3.connectionpool").error("GET /query?apikey=%s", params["apikey"])    # wie urllib3 auf Stufe DEBUG
        if self.fehler:
            raise self.fehler(f"{adresse}?apikey={params['apikey']}")
        return self

    def json(self):
        return self.antwort


def _client(sitzung, jetzt=JETZT, schluessel=GEHEIM):
    return av.AlphaVantageClient(gp.ablage(), KONFIG, sitzung=sitzung, schluessel=schluessel, jetzt=lambda: jetzt)


# --- Schlüssel und Kontingent --------------------------------------------------------------------------------------------
@pytest.mark.parametrize("sitzung", [Sitzung(fehler=ConnectionError), Sitzung(status=503), Sitzung({"Information": f"API key as {GEHEIM}"}),
                                     Sitzung({"Error Message": GEHEIM}), Sitzung({"x": GEHEIM}), Sitzung([GEHEIM])])
def test_schluessel_nie_in_fehlertext_log_oder_ablage(betrieb, caplog, sitzung):  # noqa: F811
    caplog.set_level(logging.DEBUG)
    with pytest.raises(av.AlphaVantageFehler) as f:
        _client(sitzung).holen("SPYI.DE")
    e = f.value
    while e is not None:                                     # auch die verketteten Ausnahmen (Traceback)
        assert GEHEIM not in str(e) and "apikey" not in str(e)
        e = e.__cause__ or e.__context__
    assert GEHEIM not in caplog.text
    assert not logging.getLogger("urllib3.connectionpool").disabled
    assert all(GEHEIM not in p.read_text(encoding="utf-8") for p in gp.ablage().rglob("*") if p.is_file())


def test_ohne_schluessel_laeuft_das_werkzeug_mit_code_0(betrieb, capsys):  # noqa: F811
    w, s = _werkzeug("alphavantage_gegenprobe"), Sitzung()
    for woche in (True, False):
        arg = type("A", (), {"woche": woche, "erneut": False})
        assert w.lauf(arg, client=_client(s, schluessel=None), jetzt=JETZT) == 0
    assert capsys.readouterr().out.count("übersprungen") == 2 and s.aufrufe == []


def test_eigenes_kontingent_liegt_unter_dem_gratis_limit_und_haelt(betrieb):  # noqa: F811
    assert KONFIG["max_abrufe_je_tag"] <= 25 and lade_konfiguration("alphavantage")["min_abstand_s"] >= 1
    s = Sitzung(status=500)
    c = _client(s)
    for _ in range(KONFIG["max_abrufe_je_tag"]):             # auch gescheiterte Abrufe zählen
        with pytest.raises(av.AlphaVantageFehler):
            c.holen("SPYI.DE")
    with pytest.raises(av.LimitErreicht):
        c.holen("SPYI.DE")
    assert len(s.aufrufe) == KONFIG["max_abrufe_je_tag"]


# --- Regel für fortgeschriebene Kurse -------------------------------------------------------------------------------------
def test_regel_erkennt_beide_abweichungen_vom_18_12():
    for kurs in (66.53, 110.40):                             # IUSA und 4GLD: O = H = T = S = Vortagesschluss
        k = dict(open=kurs, high=kurs, low=kurs, close=kurs)
        assert av.fortgeschrieben(k) and av.fortgeschrieben(k, kurs)
    assert av.fortgeschrieben(dict(open=1, high=3, low=1, close=2), 2) == "Schluss = Vortagesschluss"
    assert av.fortgeschrieben(dict(open=68.34, high=68.42, low=68.016, close=68.236), 66.53) is None


# --- Messung und Wochenvergleich ------------------------------------------------------------------------------------------
def test_messung_ein_abruf_je_start_und_beide_titel_zu_beiden_zeiten(betrieb):  # noqa: F811
    s = Sitzung()
    assert "da: 11.2" in gp.messen(_client(s), KONFIG, JETZT)
    gp.messen(_client(s), KONFIG, JETZT.replace(hour=22))
    assert "kein Abruf" in gp.messen(_client(s), KONFIG, JETZT.replace(hour=23))
    assert sorted(s.aufrufe) == ["4GLD.DEX", "IUSA.DEX"]
    paar = KONFIG["taeglich"]
    assert {gp.titel_der_messung(paar, date(2026, 12, d), set()) for d in (22, 23)} == set(paar)
    assert "kein Xetra-Handelstag" in gp.messen(_client(s), KONFIG, datetime(2026, 12, 25, 22)) and len(s.aufrufe) == 2


def test_messung_haelt_fehler_fest(betrieb):  # noqa: F811
    assert "HTTP 500" in gp.messen(_client(Sitzung(status=500)), KONFIG, JETZT)
    assert "fehler" in json.loads((gp.ablage() / "messung.jsonl").read_text(encoding="utf-8"))


def test_wochenvergleich_nur_abgeschlossene_tage_und_mindestabstand(betrieb):  # noqa: F811
    y = pd.DataFrame({"close": [10.5, 11.0]}, index=pd.to_datetime(["2026-12-17", "2026-12-18"]))
    s = Sitzung()
    zeilen = gp.wochenvergleich(_client(s), KONFIG, JETZT, yahoo=lambda t: y)
    assert len(s.aufrufe) == 12 and "24 gemeinsame Schlusskurse, 12 abweichend" in zeilen[0]
    assert any("SPYI.DE: bei Yahoo fehlt 2026-12-21" in z and "12-22" not in z for z in zeilen)
    assert "kein Abruf" in gp.wochenvergleich(_client(s), KONFIG, JETZT, yahoo=lambda t: y)[0] and len(s.aufrufe) == 12


def test_wochenvergleich_ein_fehler_haelt_die_anderen_nicht_auf_limit_schon(betrieb):  # noqa: F811
    s = Sitzung(status=500)
    gp.wochenvergleich(_client(s), KONFIG, JETZT, yahoo=lambda t: None)
    assert len(s.aufrufe) == 12
    s = Sitzung({"Note": "x"})
    zeilen = gp.wochenvergleich(_client(s, datetime(2026, 12, 23, 9)), KONFIG, datetime(2026, 12, 23, 9), yahoo=lambda t: None)
    assert len(s.aufrufe) == 1 and "nicht verglichen: SPYI.DE" in zeilen[-1]


# --- Nachtrag nur mit Freigabe ---------------------------------------------------------------------------------------------
def _luecke(betrieb, roh=None):  # noqa: F811
    _laden(roh if roh is not None else _roh(d21=["Close"]), "2026-12-21")
    return betrieb.lesen("kurse", "SPYI.DE")


def _pruefen(k, meta, zeile, tag=date(2026, 12, 21), abgerufen=JETZT, davor=None):
    reihe = pd.DataFrame([dict(open=1, high=2, low=1, close=davor or 1.5, volume=1), dict(zip(("open", "high", "low", "close", "volume"), zeile))],
                         index=[pd.Timestamp("2026-12-01"), pd.Timestamp(tag)])
    return nt.pruefen("SPYI.DE", tag, reihe, abgerufen, k, meta, heute=JETZT.date(), luecken_ab=date(2026, 12, 1), toleranz=0.005)


def _passend(meta, anteil=0.5):
    y = meta["ohne_schluss"]["2026-12-21"]
    return (y["open"], y["high"], y["low"], y["low"] + anteil * (y["high"] - y["low"]), 500)


def test_nachtrag_ablehnungen(betrieb):  # noqa: F811
    k, meta = _luecke(betrieb)
    gut = _passend(meta)
    assert _pruefen(k, meta, gut)["gruende"] == []
    assert "vorhanden" in _pruefen(k, meta, gut, tag=date(2026, 12, 18))["gruende"][0]
    assert any("abgeschlossen" in g for g in _pruefen(k, meta, gut, tag=JETZT.date())["gruende"])
    assert any("unberührt" in g for g in _pruefen(k, meta, gut, tag=date(2026, 11, 30))["gruende"])
    assert any("selben Tag" in g for g in _pruefen(k, meta, gut, abgerufen=datetime(2026, 12, 21, 23))["gruende"])
    assert any("fortgeschrieben" in g for g in _pruefen(k, meta, (gut[3],) * 4 + (0,))["gruende"])
    assert any("Vortagesschluss" in g for g in _pruefen(k, meta, gut, davor=gut[3])["gruende"])
    assert any("Hoch passt nicht" in g for g in _pruefen(k, meta, (gut[0], gut[1] * 1.02, *gut[2:]))["gruende"])
    assert any("stimmig" in g for g in _pruefen(k, meta, (*gut[:3], gut[1] * 2, 1))["gruende"])


def _eintragen(betrieb):  # noqa: F811
    k, meta = _luecke(betrieb)
    v = _pruefen(k, meta, _passend(meta))
    return v, nt.eintragen(date(2026, 12, 21), [v], "Test", JETZT)


def test_nachtrag_mit_quelle_sicherung_und_protokoll_dann_gilt_yahoo(betrieb):  # noqa: F811
    v, meldungen = _eintragen(betrieb)
    assert len(meldungen) == 1
    k, _ = _laden(_roh(d21=["Close"]), "2026-12-22")         # Yahoo liefert weiter keinen Schluss: der Eintrag bleibt
    assert k.loc["2026-12-21", "close"] == v["zeile"]["close"] and k.attrs["nachgetragen"]["2026-12-21"]["quelle"] == "Alpha Vantage"
    assert "ohne_schluss" not in k.attrs and k.index.is_monotonic_increasing
    assert json.loads((gp.ablage() / "nachtraege.jsonl").read_text(encoding="utf-8"))["freigabe"] == "Test"
    sicherung = pd.read_parquet(next((gp.ablage() / "sicherung").iterdir()))
    assert pd.Timestamp("2026-12-21") not in sicherung.index
    k, _ = _laden(_roh(), "2026-12-22")                      # Yahoo liefert nach: Yahoo gilt, der Vermerk entfällt
    assert k.loc["2026-12-21", "close"] == pytest.approx(_roh().loc["2026-12-21", "Close"].item())
    assert "nachgetragen" not in k.attrs


def test_nachtrag_nie_ueber_inzwischen_gelieferten_wert_und_nie_ohne_freigabe(betrieb):  # noqa: F811
    k, meta = _luecke(betrieb)
    v = _pruefen(k, meta, _passend(meta))
    with pytest.raises(ValueError):
        nt.eintragen(date(2026, 12, 21), [v], " ", JETZT)
    echt, _ = _laden(_roh(), "2026-12-21")
    assert "nichts eingetragen" in nt.eintragen(date(2026, 12, 21), [v], "Test", JETZT)[0]
    assert betrieb.lesen("kurse", "SPYI.DE")[0].loc["2026-12-21", "close"] == echt.loc["2026-12-21", "close"]


def test_freigabe_nur_getippt_und_nur_fuer_diesen_tag(monkeypatch):
    w = _werkzeug("xetra_nachtragen")
    monkeypatch.setattr("sys.stdin", type("S", (), {"isatty": lambda self: False})())
    assert w.freigabe_einholen(date(2026, 12, 21)) is None
    monkeypatch.setattr("sys.stdin", type("S", (), {"isatty": lambda self: True})())
    for text, erlaubt in (("ja", False), ("FREIGABE 2026-12-18", False), ("FREIGABE 2026-12-21", True)):
        monkeypatch.setattr("builtins.input", lambda _="", t=text: t)
        assert (w.freigabe_einholen(date(2026, 12, 21)) is not None) == erlaubt


class _Journal:
    def __init__(self):
        self.z = {}

    def zustand(self, n):
        return self.z.get(n, {})

    def zustand_speichern(self, n, z):
        self.z[n] = z

    def ereignis(self, *a):
        pass


def test_fremder_wert_steht_jeden_abend_im_bericht_und_heisst_nie_nachgeliefert(betrieb):  # noqa: F811
    j = _Journal()
    _laden(_roh(d21=["Close"]), "2026-12-21")                # am Abend des 21.12. geholt: Eröffnung, Hoch und Tief gelten

    def abend():
        lader = kursluecken.Lader(lambda t, bis, art: _laden(_roh(d21=["Close"]), "2026-12-22")[0])
        lader("SPYI.DE", pd.Timestamp("2026-12-22"), "etf")
        return kursluecken.lueckenmeldungen(j, lader.reihen, "2026-12-01", lader.nachgetragen)[0]
    assert "kein Schlusskurs" in abend()[0]
    k, meta = betrieb.lesen("kurse", "SPYI.DE")
    nt.eintragen(date(2026, 12, 21), [_pruefen(k, meta, _passend(meta), abgerufen=datetime(2026, 12, 23))], "Test", JETZT)
    for _ in range(2):
        zeilen = abend()
        assert len(zeilen) == 1 and "fremder Quelle (Alpha Vantage" in zeilen[0]


def test_probe_schreibt_nur_in_die_schicht(tmp_path, monkeypatch):
    import tradingbot.daten.schicht as schicht

    monkeypatch.setattr(schicht, "_daten", lambda: tmp_path.resolve())
    datei = tmp_path / "x" / "messung.jsonl"
    gp._anhaengen(datei, {"a": 1})
    vorher = datei.read_bytes()
    with probe_schicht(tmp_path / "schicht"):
        gp._anhaengen(datei, {"a": 2})
        assert [z["a"] for z in gp._zeilen(datei)] == [1, 2]
    assert datei.read_bytes() == vorher
