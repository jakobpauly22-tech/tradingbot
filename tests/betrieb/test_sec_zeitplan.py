"""SEC-Aktualisierung Schritt 4 (Festlegung Jakob 23.11.2026): Zeitplan, Protokolldatei, Healthchecks-Ping.
Umstellung 07.12.2026: täglich 10:00 und bei Anmeldung, jeweils mit --wenn-faellig."""
import importlib.util
from datetime import datetime, timedelta, timezone

import pytest

from tradingbot.betrieb import benachrichtigung as bn
from tradingbot.konfiguration import PROJEKT_WURZEL

_spec = importlib.util.spec_from_file_location("sec_aktualisieren", PROJEKT_WURZEL / "tools" / "sec_aktualisieren.py")
werkzeug = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(werkzeug)

URL = "https://hc-ping.com/sec-test"


class Antwort:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@pytest.fixture
def pings(monkeypatch, tmp_path):
    gesendet = []

    def oeffnen(anfrage, timeout=None):
        gesendet.append(anfrage.full_url)
        return Antwort()

    monkeypatch.setattr(bn, "sec_melder_aus_env", lambda betrieb, umgebung=None: bn.Melder([], URL, oeffnen=oeffnen))
    monkeypatch.setattr(werkzeug, "PROTOKOLL", tmp_path / "sec_aktualisierung.log")
    monkeypatch.setattr(werkzeug, "load_dotenv", lambda *a, **k: None)   # nie die echte .env laden (Flex, Telegram)
    monkeypatch.setattr(werkzeug, "vorwarnung_faellig_aus_stand", lambda: (False, "test"))   # nie den echten Betriebsstand lesen
    monkeypatch.setattr(werkzeug, "umschaltung_faellig_aus_stand", lambda: (False, "test"))  # dito (SEC-Ergänzung, Schritt 9)
    return gesendet


@pytest.mark.parametrize("ausgang, url", [(0, URL), (1, URL + "/fail"), (3, URL + "/fail")])
def test_ping_nach_dem_lauf(pings, ausgang, url, capsys):
    assert werkzeug.main([], lauf=lambda probe: ausgang) == ausgang
    assert pings == [url]
    aus = capsys.readouterr().out
    assert "Lebenszeichen SEC an Healthchecks gesendet" in aus and URL not in aus


def test_unerwarteter_fehler_pingt_fail(pings):
    def kaputt(probe):
        raise RuntimeError("kaputt")
    assert werkzeug.main([], lauf=kaputt) == 2 and pings == [URL + "/fail"]


def test_probe_pingt_nie(pings):
    assert werkzeug.main(["--probe"], lauf=lambda probe: 0) == 0 and pings == []


def test_protokolldatei(pings, capsys):
    werkzeug.main(["--protokoll"], lauf=lambda probe: print("Lauf-Ausgabe") or 0)
    text = werkzeug.PROTOKOLL.read_text(encoding="utf-8")
    assert "=== SEC-Aktualisierung" in text and "Lauf-Ausgabe" in text and "Ausgang 0" in text
    assert capsys.readouterr().out == ""
    werkzeug.main(["--protokoll"], lauf=lambda probe: 1)              # angehängt, nicht überschrieben
    assert werkzeug.PROTOKOLL.read_text(encoding="utf-8").count("=== SEC-Aktualisierung") == 2


def test_sec_melder_eigene_url():
    betrieb = {"benachrichtigung": {"healthchecks": True, "telegram": False}}
    m = bn.sec_melder_aus_env(betrieb, {"HEALTHCHECKS_PING_URL": "https://hc-ping.com/tageslauf", "HEALTHCHECKS_SEC_PING_URL": URL})
    assert m.lebenszeichen_url == URL
    assert bn.sec_melder_aus_env(betrieb, {"HEALTHCHECKS_PING_URL": "https://hc-ping.com/tageslauf"}).lebenszeichen_url is None
    assert "nicht eingerichtet (HEALTHCHECKS_SEC_PING_URL" in bn.sec_lebenszeichen(bn.Melder([], None), True)


def test_einrichtungsskript_taeglich_und_anmeldung():
    text = (PROJEKT_WURZEL / "tools" / "sec_aktualisierung_einrichten.ps1").read_text(encoding="utf-8")
    assert "New-ScheduledTaskTrigger -Daily -At 10:00" in text
    assert "New-ScheduledTaskTrigger -AtLogOn" in text and '.Delay = "PT10M"' in text
    assert "--protokoll --wenn-faellig" in text and "-DaysOfWeek" not in text
    assert "-StartWhenAvailable" in text and "-AllowStartIfOnBatteries" in text and "-DontStopIfGoingOnBatteries" in text
    assert "-MultipleInstances IgnoreNew" in text and "pythonw.exe" in text


JETZT = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize("alter, faellig", [(timedelta(days=1), False), (timedelta(days=5, hours=23), False),
                                            (timedelta(days=6), True), (timedelta(days=9), True)])
def test_faelligkeit_grenze_6_tage(alter, faellig):
    assert werkzeug.faelligkeit(JETZT - alter, JETZT)[0] is faellig


def test_faelligkeit_ohne_oder_zukuenftigen_erfolg_ist_faellig():
    assert werkzeug.faelligkeit(None, JETZT)[0] is True
    assert werkzeug.faelligkeit(JETZT + timedelta(days=2), JETZT)[0] is True


def _nie_lauf(probe):
    raise AssertionError("darf nicht laufen")


def test_wenn_faellig_nicht_faellig_kein_lauf_kein_ping(pings, capsys):
    jung = datetime.now(timezone.utc) - timedelta(days=2)
    assert werkzeug.main(["--protokoll", "--wenn-faellig"], lauf=_nie_lauf, letzter_erfolg=lambda: jung) == 0
    assert pings == []
    text = werkzeug.PROTOKOLL.read_text(encoding="utf-8")
    assert "nicht fällig" in text and text.count(chr(10)) == 1 and "=== SEC-Aktualisierung" not in text
    assert capsys.readouterr().out == ""


def test_wenn_faellig_faellig_laeuft_normal_mit_ping(pings):
    alt = datetime.now(timezone.utc) - timedelta(days=8)
    assert werkzeug.main(["--protokoll", "--wenn-faellig"], lauf=lambda probe: 0, letzter_erfolg=lambda: alt) == 0
    assert pings == [URL]
    assert "fällig: letzter Erfolg" in werkzeug.PROTOKOLL.read_text(encoding="utf-8")


def test_wenn_faellig_fehlgeschlagener_lauf_bleibt_faellig(pings):
    """Fehlschlag setzt letzter_erfolg nicht neu (stand_schreiben): der nächste Start versucht es wieder."""
    alt = datetime.now(timezone.utc) - timedelta(days=8)
    assert werkzeug.main(["--wenn-faellig"], lauf=lambda probe: 1, letzter_erfolg=lambda: alt) == 1
    assert pings == [URL + "/fail"]


def test_vorwarnung_faellig_nur_vorwarnung_ohne_ping(pings, capsys):
    """Daten nicht fällig (2 Tage), Vorwarnung fällig: nur die Vorwarnung läuft, kein companyfacts-Lauf, kein Ping."""
    jung = datetime.now(timezone.utc) - timedelta(days=2)
    aufrufe = []
    code = werkzeug.main(["--protokoll", "--wenn-faellig"], lauf=_nie_lauf, letzter_erfolg=lambda: jung,
                         vorwarnung_faellig=lambda: (True, "letzter Abruf nicht erfolgreich"),
                         vorwarnung_lauf=lambda probe: aufrufe.append(probe) or 0)
    assert code == 0 and aufrufe == [False] and pings == []
    text = werkzeug.PROTOKOLL.read_text(encoding="utf-8")
    assert "Vorwarnung fällig" in text and "nur die Vorwarnung" in text and "=== Vorwarnung Abspaltung" in text


def test_vorwarnung_nicht_faellig_und_daten_nicht_faellig_kein_lauf(pings):
    jung = datetime.now(timezone.utc) - timedelta(days=2)
    assert werkzeug.main(["--protokoll", "--wenn-faellig"], lauf=_nie_lauf, letzter_erfolg=lambda: jung,
                         vorwarnung_faellig=lambda: (False, "ok"), vorwarnung_lauf=_nie_lauf) == 0
    assert pings == []


def test_daten_faellig_laeuft_voll_auch_wenn_vorwarnung_faellig(pings):
    alt = datetime.now(timezone.utc) - timedelta(days=8)
    assert werkzeug.main(["--wenn-faellig"], lauf=lambda probe: 0, letzter_erfolg=lambda: alt,
                         vorwarnung_faellig=lambda: (True, "x"), vorwarnung_lauf=_nie_lauf) == 0
    assert pings == [URL]                                    # voller Lauf (enthält die Vorwarnung) mit Ping


def test_nur_vorwarnung_von_hand_kein_ping(pings):
    aufrufe = []
    assert werkzeug.main(["--nur-vorwarnung"], lauf=_nie_lauf, vorwarnung_lauf=lambda probe: aufrufe.append(probe) or 0) == 0
    assert aufrufe == [False] and pings == []


def test_ohne_wenn_faellig_laeuft_immer(pings):
    jung = datetime.now(timezone.utc)
    assert werkzeug.main([], lauf=lambda probe: 0, letzter_erfolg=lambda: jung) == 0 and pings == [URL]


def test_stand_lesen(tmp_path, monkeypatch):
    import json

    from tradingbot.daten import sec

    monkeypatch.setattr(sec, "sec_rohwurzel", lambda: tmp_path)
    from functools import partial

    from tradingbot.backtest import tresor
    # Eintrag des Betriebsmodus nie ins echte Protokoll (Testsperre Betriebsbereich, Jakob 15.12.2026)
    monkeypatch.setattr(tresor, "betriebsmodus", partial(tresor.betriebsmodus, protokoll=tmp_path / "freigaben.log"))
    assert werkzeug.letzter_erfolg_aus_stand() is None                       # Datei fehlt
    (tmp_path / "STAND.json").write_text("kaputt", encoding="utf-8")
    assert werkzeug.letzter_erfolg_aus_stand() is None
    (tmp_path / "STAND.json").write_text(json.dumps({"letzter_erfolg": None}), encoding="utf-8")
    assert werkzeug.letzter_erfolg_aus_stand() is None
    (tmp_path / "STAND.json").write_text(json.dumps({"letzter_erfolg": "2026-12-07T09:00:00+00:00"}), encoding="utf-8")
    assert werkzeug.letzter_erfolg_aus_stand() == datetime(2026, 12, 7, 9, 0, tzinfo=timezone.utc)


# --- SEC-Ergänzung, Schritt 9 (E4, Jakob 17.12.2026): fällige Umschaltung macht den Lauf fällig -------------------------
def test_umschaltung_faellig_macht_normalen_lauf_mit_ping(pings, capsys):
    jung = datetime.now(timezone.utc) - timedelta(days=2)
    aufrufe = []
    code = werkzeug.main(["--protokoll", "--wenn-faellig"], lauf=lambda probe: aufrufe.append(probe) or 0, letzter_erfolg=lambda: jung,
                         umschaltung=lambda: (True, "Umschaltung der SEC-Ergänzung fällig: scharf"), vorwarnung_lauf=_nie_lauf)
    assert code == 0 and aufrufe == [False] and pings == [URL]
    assert "Umschaltung der SEC-Ergänzung fällig" in werkzeug.PROTOKOLL.read_text(encoding="utf-8")


def test_offline_nur_mit_probe():
    with pytest.raises(SystemExit):
        werkzeug.main(["--offline"], lauf=_nie_lauf)
    with pytest.raises(SystemExit):
        werkzeug.main(["--probe", "--instanzen-aus", "x"], lauf=_nie_lauf)
