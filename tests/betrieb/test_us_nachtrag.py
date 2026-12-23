"""Nachtrag fehlender US-Schlusskurse aus Tiingo, nur mit Freigabe je Tag (Jakob 23.12.2026; betrieb/us_nachtrag.py)."""
import importlib.util
import json
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import pytest

from tradingbot.betrieb import kursluecken, us_nachtrag as un
from tradingbot.betrieb.kalender import pruefe_tageskurse
from tradingbot.daten import kurse
from tradingbot.daten.schicht import probe_schicht
from tradingbot.daten.tiingo import TiingoLimitErreicht, normalisieren
from tradingbot.daten.tiingo_zaehler import Zaehler
from tradingbot.konfiguration import lade_konfiguration

from tests.betrieb.test_kursluecken import UHR, _hilfen, _roh, abends, betrieb  # noqa: F401 (Fixture)

TAG = date(2026, 12, 22)
JETZT = datetime(2026, 12, 23, 10)
KONFIG = lade_konfiguration("us_nachtrag")


def _laden(ticker="ABBV", roh=None, bis="2026-12-22"):
    roh = _roh(d22=["Close"]) if roh is None else roh
    UHR["jetzt"] = abends(bis)
    return kurse.lade_kurse(ticker, "2026-11-02", bis, abrufer=_hilfen.SimulierteQuelle(roh), heute=date.fromisoformat(bis) + pd.Timedelta(days=1))


def _tiingo(split=1.0, dividende=0.0, faktor=1.0, bis="2026-12-22", **werte):
    """Tiingo-Antwort zur selben Reihe wie Yahoo; `werte` überschreibt Felder des 22.12."""
    aus = []
    for t, z in _roh().loc["2026-12-14":bis].iterrows():
        k = {"date": f"{t.date()}T00:00:00.000Z", **{s: float(z[s.capitalize()]) * faktor for s in ("open", "high", "low", "close")}, "volume": 1000,
             "divCash": 0.0, "splitFactor": 1.0}
        aus.append(k)
    aus[-1] |= {"splitFactor": split, "divCash": dividende, **werte}
    return aus


class Client:
    """Antwortet je Titel; ab `limit` Abrufen Stundengrenze."""
    def __init__(self, antwort=None, limit=99, fehler=None):
        self.antwort, self.limit, self.fehler, self.titel = antwort or _tiingo(), limit, fehler, []

    def _holen(self, url, params):
        if len(self.titel) >= self.limit:
            raise TiingoLimitErreicht("Tiingo-Stundenlimit (50) erreicht, frei in 600 s")
        self.titel.append(url.split("/")[-2])
        if self.fehler:
            raise self.fehler
        return self.antwort


def _zaehler(tmp_path, monat=500):
    return Zaehler(tmp_path / "abrufe.jsonl", 1000, monat)


def _abgerufen(betrieb, zeit, ticker="ABBV"):                                        # noqa: F811
    """Zeitpunkt des letzten Yahoo-Abrufs setzen (UTC)."""
    k, meta = betrieb.lesen("kurse", ticker)
    betrieb.schreiben("kurse", ticker, k, {**{x: w for x, w in meta.items() if x != "schluessel"}, "abgerufen_um": zeit,
                                          "ohne_schluss": {t: {**w, "geholt_um": zeit} for t, w in meta["ohne_schluss"].items()}})


def _vorschlaege(tmp_path, client=None, titel=("ABBV",), jetzt=JETZT, monat=500):
    return un.vorschlaege(TAG, list(titel), client or Client(), _zaehler(tmp_path, monat), KONFIG, jetzt)


def _gruende(tmp_path, antwort, **kw):
    import shutil

    shutil.rmtree(un.ablage() / "antworten", ignore_errors=True)
    (un.ablage() / "ablehnungen.jsonl").unlink(missing_ok=True)
    return " | ".join(_vorschlaege(tmp_path, Client(antwort), **kw)[0]["gruende"])


def test_passender_wert_ist_eintragbar_und_vorhandene_tage_werden_nicht_abgefragt(betrieb, tmp_path):  # noqa: F811
    _laden()
    _laden("KO", _roh())
    c = Client()
    v = _vorschlaege(tmp_path, c, ("ABBV", "KO"))
    assert [(x["ticker"], x["gruende"]) for x in v] == [("ABBV", [])] and c.titel == ["abbv"]
    a = un.anzeige(TAG, v, 2, "2026-12-22")
    assert "bestätigt 1, abgelehnt 0, ungeprüft 0, offen 0" in a[0] and "bestätigt, eintragbar" in a[2]


def test_ablehnungen(betrieb, tmp_path):  # noqa: F811
    _laden()
    _abgerufen(betrieb, "2026-12-23T14:29:00+00:00")         # 09:29 New York, vor der nächsten Eröffnung
    assert "Split" in _gruende(tmp_path, _tiingo(split=2.0))
    assert "weicht um" in _gruende(tmp_path, _tiingo(faktor=1.002))
    assert "Hoch passt nicht" in _gruende(tmp_path, _tiingo(high=1e6))
    assert "hat keinen Wert" in _gruende(tmp_path, _tiingo(bis="2026-12-21"))
    assert "fortgeschrieben" in _gruende(tmp_path, _tiingo(close=_tiingo(bis="2026-12-21")[-1]["close"], high=1e6, low=0.1))
    nur_der_tag = _tiingo()[-1:]
    assert "kein gemeinsamer Tag" in _gruende(tmp_path, nur_der_tag)


def test_vermerk_nach_der_naechsten_eroeffnung_zaehlt_nicht(betrieb, tmp_path):  # noqa: F811
    """Befund 23.12.2026: Ab 15:30 Uhr stehen unter dem Vortag die Werte des laufenden Tages."""
    _laden()
    _abgerufen(betrieb, "2026-12-23T14:30:00+00:00")
    v = _vorschlaege(tmp_path, Client(_tiingo(high=1e6)))[0]
    assert v["gruende"] == [] and v["vermerk"] == {} and any("Gegenprobe" in h and "entfällt" in h for h in v["hinweise"])


def test_ungeprueft_ist_nicht_bestaetigt_und_wird_nie_eingetragen(betrieb, tmp_path):  # noqa: F811
    _laden()
    _abgerufen(betrieb, "2026-12-23T14:30:00+00:00")
    v = _vorschlaege(tmp_path)
    assert v[0]["gruende"] == [] and un.eintragbar(v) == [] and un.eintragen(TAG, v, "Test", JETZT) == []
    a = un.anzeige(TAG, v, 1, "x")
    assert "ungeprüft 1" in a[0] and "ungeprüft, NICHT eintragbar: zweite Bestätigung" in a[2]
    assert pd.Timestamp(TAG) not in betrieb.lesen("kurse", "ABBV")[0].index


def test_fruehere_ablehnung_bleibt_auch_ohne_gegenprobe(betrieb, tmp_path):  # noqa: F811
    """BF-B am 23.12.2026: 14:43 Uhr abgelehnt (Hoch), 17:05 Uhr entfiel die Gegenprobe."""
    _laden()
    hoch = _tiingo()[-1]["high"] * 1.0073
    v = _vorschlaege(tmp_path, Client(_tiingo(high=hoch)))[0]
    assert v["arten"] == {"spanne"} and "+0.73%" in v["gruende"][0]
    _abgerufen(betrieb, "2026-12-23T14:30:00+00:00")
    v = _vorschlaege(tmp_path, jetzt=datetime(2026, 12, 23, 17, 5))
    assert un.eintragbar(v) == [] and "schon am 23.12.2026 10:00 abgelehnt: Hoch passt nicht" in v[0]["gruende"][0] and v[0]["arten"] == {"spanne"}
    zeilen = (un.ablage() / "ablehnungen.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(zeilen) == 1                                  # nur die erste Ablehnung, der spätere Aufruf wiederholt sie nicht


def test_ablauf_gruende_gelten_nicht_als_ablehnung_der_werte(betrieb, tmp_path):  # noqa: F811
    _laden()
    v = _vorschlaege(tmp_path, Client(_tiingo(bis="2026-12-21")))
    assert v[0]["arten"] == {"ablauf"} and not (un.ablage() / "ablehnungen.jsonl").exists()
    import shutil
    shutil.rmtree(un.ablage() / "antworten")                 # später liefert Tiingo den Tag
    assert len(un.eintragbar(_vorschlaege(tmp_path))) == 1


def test_erst_nach_der_korrekturzeit_und_erst_wenn_yahoo_gefragt_wurde(betrieb, tmp_path):  # noqa: F811
    assert un.endgueltig_ab(TAG) == datetime(2026, 12, 23, 2)
    _laden()
    c = Client()
    v = _vorschlaege(tmp_path, c, jetzt=datetime(2026, 12, 23, 1, 59))
    assert "korrigiert bis 23.12.2026 02:00" in v[0]["gruende"][0] and v[0]["offen"] and c.titel == []
    k, meta = betrieb.lesen("kurse", "ABBV")
    v = un.pruefen("ABBV", TAG, normalisieren(_tiingo()), datetime(2026, 12, 22, 23), k, {**meta, "bis": "2026-12-21"}, jetzt=JETZT,
                   luecken_ab=date(2026, 12, 1), toleranz=0.005, toleranz_vortag=0.0005)
    assert any("Abruf erst danach" in g for g in v["gruende"]) and any("zuerst den Tageslauf" in g for g in v["gruende"])


def test_stundengrenze_laesst_den_rest_offen_und_derselbe_aufruf_setzt_fort(betrieb, tmp_path):  # noqa: F811
    for t in ("ABBV", "KO", "PEP"):
        _laden(t)
    v = _vorschlaege(tmp_path, Client(limit=1), ("ABBV", "KO", "PEP"))
    assert [bool(x.get("offen")) for x in v] == [False, True, True]
    assert _zaehler(tmp_path).stand()["titel"] == {"abbv"}   # nicht gesendete Abrufe zählen nicht
    c = Client()
    v = _vorschlaege(tmp_path, c, ("ABBV", "KO", "PEP"))
    assert c.titel == ["ko", "pep"] and all(not x["gruende"] for x in v)
    _laden("AAA")                                            # neuer Titel vorn, Grenze erreicht: Abgelegtes bleibt nutzbar
    v = _vorschlaege(tmp_path, Client(limit=0), ("AAA", "ABBV", "KO"))
    assert [bool(x.get("offen")) for x in v] == [True, False, False]


def test_monatsgrenze_und_fehler_eines_titels(betrieb, tmp_path):  # noqa: F811
    from tradingbot.daten.abruf import DatenFehler

    for t in ("ABBV", "KO"):
        _laden(t)
    v = _vorschlaege(tmp_path, Client(), ("ABBV", "KO"), monat=1)
    assert not v[0]["gruende"] and "Monatsgrenze" in v[1]["gruende"][0]
    c = Client(fehler=DatenFehler("Tiingo HTTP 500: 10 Bytes ohne Meldung"))
    v = un.vorschlaege(TAG, ["KO"], c, _zaehler(tmp_path / "neu"), KONFIG, JETZT)
    assert v[0]["offen"] and "fehlgeschlagen" in v[0]["gruende"][0]
    assert _zaehler(tmp_path / "neu").stand()["titel"] == {"ko"}


def test_eintrag_mit_quelle_schliesst_die_luecke_bis_yahoo_liefert(betrieb, tmp_path):  # noqa: F811
    k = _laden()
    assert pruefe_tageskurse(k, TAG, 0.15) and not kursluecken.hat_schluss(k, TAG)
    v = _vorschlaege(tmp_path, Client(_tiingo(dividende=0.5)))
    assert "0.5 USD" in " ".join(v[0]["hinweise"])
    assert "eingetragen (Quelle Tiingo)" in un.eintragen(TAG, v, "Test", JETZT)[0]
    k = _laden()                                             # Yahoo liefert weiter nichts: der Eintrag bleibt
    assert pruefe_tageskurse(k, TAG, 0.15) == [] and k.loc["2026-12-22", "dividende"] == 0.5
    assert k.attrs["nachgetragen"]["2026-12-22"]["quelle"] == "Tiingo"
    assert json.loads((un.ablage() / "nachtraege.jsonl").read_text(encoding="utf-8"))["freigabe"] == "Test"
    k = _laden(roh=_roh())                                   # Yahoo liefert nach: Yahoo gilt
    assert "nachgetragen" not in k.attrs and k.loc["2026-12-22", "dividende"] == 0


def test_titel_aus_dem_letzten_tageslauf_ohne_xetra(betrieb):  # noqa: F811
    from tradingbot.betrieb import abspaltung_vorwarnung as av

    av.schreibe(av.ZIELE, {"stand": "2026-12-22", "titel": {"AAA": {"gruende": ["Top 40 A"]}, "ZZZ": {"gruende": ["Bestand fundamental_a"]},
                                                              "IUSA.DE": {"gruende": ["Bestand crossover"]}}})
    assert un.titel(["ko", ""]) == (["ZZZ", "AAA", "KO"], "2026-12-22; Top 40 A mit unbekanntem Alter (1 Titel), B fehlt")


def test_zaehler_schreibt_in_der_probe_nur_in_die_schicht(tmp_path, monkeypatch):
    import tradingbot.daten.schicht as schicht

    monkeypatch.setattr(schicht, "_daten", lambda: tmp_path.resolve())
    z = _zaehler(tmp_path)
    z.eintragen("ABBV")
    with probe_schicht(tmp_path / "schicht"):
        z.eintragen("KO")
        assert z.stand()["titel"] == {"abbv", "ko"}
    assert z.stand()["titel"] == {"abbv"}


def test_werkzeug_traegt_ohne_konsole_nie_ein(betrieb, tmp_path, monkeypatch, capsys):  # noqa: F811
    spec = importlib.util.spec_from_file_location("us_nachtragen", Path(__file__).resolve().parents[2] / "tools" / "us_nachtragen.py")
    w = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(w)
    _laden()
    import contextlib
    monkeypatch.setattr(w, "betriebsmodus", lambda *_: contextlib.nullcontext())
    monkeypatch.setattr(w, "TiingoClient", lambda **_: Client())
    monkeypatch.setattr(w, "gemeinsame_datei", lambda: tmp_path / "abrufe.jsonl")
    monkeypatch.setattr(w, "datetime", type("D", (), {"now": staticmethod(lambda: JETZT)}))
    monkeypatch.setattr("sys.stdin", type("S", (), {"isatty": lambda self: False})())
    assert w.main(["--tag", "2026-12-22", "--titel", "ABBV", "--eintragen"]) == 1
    assert "Nichts eingetragen" in capsys.readouterr().out
    assert pd.Timestamp(TAG) not in betrieb.lesen("kurse", "ABBV")[0].index
