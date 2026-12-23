"""Meldungen zur Umschichtung der Fundamental-Bücher (Jakob 23.12.2026): zu früh, steht aus, nicht freigegeben, Warnung vor dem Ersetzen,
Wächter am Stichtag und am Tag danach. Nur Meldungen: Vorschläge bleiben unverändert."""
import importlib.util
import json
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from tradingbot import meldung as mld
from tradingbot.betrieb import benachrichtigung as bn
from tradingbot.betrieb import umschichtung as um
from tradingbot.betrieb.journal import Journal
from tradingbot.betrieb.tageslauf import Laufergebnis
from tradingbot.konfiguration import lade_konfiguration

B = {"buecher": {"real": {}, "fundamental_a": {}}, "umschichtung": {"ab": "2027-01-04", "frist_handelstage": 5}}
BERLIN = ZoneInfo("Europe/Berlin")


def zeit(tag, stunde, minute=0, monat=1):
    return datetime(2027, monat, tag, stunde, minute, tzinfo=BERLIN)


@pytest.fixture
def journal(tmp_path):
    j = Journal(tmp_path / "journal.sqlite")
    j.buch_anlegen("real", 500.0)
    j.buch_anlegen("fundamental_a", 10_000.0)
    j.zustand_speichern("fundamental_a", {"letzter_signaltag": "2026-11-06"})
    yield j
    j.schliessen()


def lauf(journal, z, nyse, vorschlaege=(), gerechnet=True):
    """Ein Lauf wie im Tageslauf: offene ersetzen, neue speichern, Zustand und Ereignis."""
    journal.offene_ersetzen(jetzt=z)
    if gerechnet:
        journal.zustand_speichern("fundamental_a", {"letzter_signaltag": str(nyse)})
    for ticker, richtung in vorschlaege:
        journal.db.execute("INSERT OR REPLACE INTO vorschlaege (id, erstellt, signaltag, buch, ticker, art, waehrung, richtung, stueck, "
                           "letzter_kurs_eur, frei, status, freigabe_bis, aktualisiert) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (f"f-{ticker}", "x", str(nyse), "fundamental_a", ticker, "aktie", "USD", richtung, 1, 50.0, 1, "vorgeschlagen",
                            f"{z.date()}T23:59:59", z.isoformat(timespec="seconds")))
    journal.ereignis("tageslauf", f"x; Xetra {z:%d.%m.%Y}, NYSE {nyse:%d.%m.%Y}", jetzt=z.replace(tzinfo=None))


def alle(journal):
    return [tuple(z) for z in journal.db.execute("SELECT * FROM vorschlaege ORDER BY id")]


# --- Termine ----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("jetzt, stichtag, beginn, ende, frist", [
    (zeit(4, 12), date(2027, 1, 4), datetime(2027, 1, 4, 22, 15), datetime(2027, 1, 5, 22, 15), date(2027, 1, 11)),
    (zeit(20, 12, monat=5), date(2027, 4, 1), datetime(2027, 4, 1, 22, 15), datetime(2027, 4, 2, 22, 15), date(2027, 4, 8)),
])
def test_termin(jetzt, stichtag, beginn, ende, frist):
    t = um.termin(jetzt, B)
    assert (t.stichtag, t.beginn, t.ende, t.frist) == (stichtag, beginn, ende, frist)


def test_termin_vor_dem_ersten_stichtag_und_ohne_konfiguration():
    assert um.termin(zeit(3, 23), B) is None and um.termin(datetime(2026, 12, 23, 22, 30), B) is None
    assert um.termin(zeit(4, 23), {"buecher": {}}) is None


def test_echte_konfiguration():
    k = lade_konfiguration("betrieb")
    assert um.termin(zeit(4, 23), k).frist == date(2027, 1, 11)
    assert um.buecher(k) == ["fundamental_a", "fundamental_b"]
    assert k["freigabe"]["ohne_freigabe"] == "verfaellt"          # gilt für alle anderen Bücher unverändert


def test_sommerzeitluecke_verschiebt_den_beginn():
    """Zwischen den Zeitumstellungen schließt die NYSE um 21 Uhr deutscher Zeit: Beginn 21:15 Uhr."""
    assert um._nyse_schluss(date(2027, 3, 22)) == datetime(2027, 3, 22, 21, 15)


# --- Meldungen nach dem Lauf --------------------------------------------------------------------------------------------------
def test_zu_frueh_am_stichtag(journal):
    m = um.meldungen(journal, B, zeit(4, 22, 14))
    assert len(m) == 1 and m[0].startswith("ZU FRÜH") and "ab 22:15 Uhr" in m[0] and mld.art(m[0]) == mld.FEHLER
    assert um.zu_frueh(zeit(4, 22, 15), B) is None and um.zu_frueh(zeit(5, 10), B) is None


def test_steht_aus_mit_befunden_im_rechenfenster(journal):
    m = um.meldungen(journal, B, zeit(4, 22, 20), befunde={"fundamental_a": ["CF: kein Schluss", "HCA: kein Schluss"]})
    assert "steht aus (Datenprüfung mit 2 Befunden)" in m[0] and "05.01.2027 22:15 Uhr" in m[0] and "Frist: 11.01.2027" in m[0]
    assert "Nachtrag" in m[0] and um.NICHT_EINGEBAUT not in m[0]


def test_steht_aus_nach_dem_rechenfenster_sagt_dass_nichts_nachgeholt_wird(journal):
    m = um.meldungen(journal, B, zeit(5, 22, 16))
    assert "nicht im Rechenfenster gerechnet" in m[0] and um.NICHT_EINGEBAUT in m[0]


def test_nicht_freigegeben_erst_offen_dann_abgelaufen(journal):
    lauf(journal, zeit(4, 22, 20), date(2027, 1, 4), [("CF", 1), ("BBY", -1)])
    heute = um.meldungen(journal, B, zeit(4, 22, 25))
    assert "noch nicht freigegeben: 2 Vorschläge (1 Verkäufe, 1 Käufe)" in heute[0] and mld.art(heute[0]) == mld.HINWEIS
    morgen = um.meldungen(journal, B, zeit(5, 22, 20))
    assert "aber nicht freigegeben" in morgen[0] and "abgelaufen oder ersetzt" in morgen[0] and mld.art(morgen[0]) == mld.FEHLER


def test_lauf_ohne_neurechnung_ersetzt_und_wird_gemeldet(journal):
    lauf(journal, zeit(4, 22, 20), date(2027, 1, 4), [("CF", 1)])
    lauf(journal, zeit(5, 22, 20), date(2027, 1, 5), gerechnet=False)          # ersetzt, rechnet aber nicht neu
    s = um.stand(journal.db, "fundamental_a", date(2027, 1, 4), zeit(5, 22, 21))
    assert s.kaeufe == 1 and s.freigebbar == 0 and not s.erledigt


def test_neue_rechnung_loest_alte_vorschlaege_ab(journal):
    lauf(journal, zeit(4, 22, 20), date(2027, 1, 4), [("CF", 1), ("DIS", 1)])
    lauf(journal, zeit(5, 22, 0), date(2027, 1, 4), [("CF", 1)])                # DIS nicht mehr dabei
    s = um.stand(journal.db, "fundamental_a", date(2027, 1, 4), zeit(5, 22, 5))
    assert s.kaeufe == 1 and s.freigebbar == 1


def test_erledigt_ist_still_und_gescheiterter_verkauf_nicht(journal):
    lauf(journal, zeit(4, 22, 20), date(2027, 1, 4), [("CF", 1), ("BBY", -1)])
    journal.db.execute("UPDATE vorschlaege SET status='ausgefuehrt'")
    assert um.meldungen(journal, B, zeit(6, 22, 20)) == []
    journal.db.execute("UPDATE vorschlaege SET status='verfallen'")              # Käufe übernimmt der Nachkauf
    m = um.meldungen(journal, B, zeit(6, 22, 20))
    assert len(m) == 1 and "1 Verkäufe von IBKR abgelehnt oder verfallen" in m[0]


def test_frist_vorbei_wird_genau_einmal_gemeldet(journal):
    assert "steht aus" in um.meldungen(journal, B, zeit(11, 22, 20))[0]
    assert "ist verfallen, Frist war der 11.01.2027: nie gerechnet" in um.meldungen(journal, B, zeit(12, 22, 20))[0]
    assert um.meldungen(journal, B, zeit(13, 22, 20)) == []


def test_meldungen_aendern_keine_vorschlaege(journal):
    lauf(journal, zeit(4, 22, 20), date(2027, 1, 4), [("CF", 1), ("BBY", -1)])
    vorher, zustand = alle(journal), journal.zustand("fundamental_a")
    for z in (zeit(4, 22, 25), zeit(5, 10), zeit(5, 22, 20), zeit(12, 22, 20)):
        um.meldungen(journal, B, z)
        um.warnung_vor_lauf(journal.datei, B, z)
        um.warnung_vor_schliessen(journal, B, z)
        um.erinnerung(journal.datei, B, z)
    assert alle(journal) == vorher and journal.zustand("fundamental_a") == zustand


# --- Warnungen ----------------------------------------------------------------------------------------------------------------
def test_warnung_vor_lauf_unterscheidet_ob_neu_gerechnet_wird(journal):
    assert um.warnung_vor_lauf(journal.datei, B, zeit(4, 22, 20)) is None
    lauf(journal, zeit(5, 22, 5), date(2027, 1, 4), [("CF", 1)])
    assert "rechnet sie neu" in um.warnung_vor_lauf(journal.datei, B, zeit(5, 22, 10))
    spaet = um.warnung_vor_lauf(journal.datei, B, zeit(5, 22, 16))
    assert "OHNE sie neu zu rechnen" in spaet
    assert "sind die Vorschläge verloren" in um.warnung_vor_schliessen(journal, B, zeit(5, 22, 16))
    journal.db.execute("UPDATE vorschlaege SET status='gesendet'")
    journal.db.commit()
    assert um.warnung_vor_lauf(journal.datei, B, zeit(5, 22, 16)) is None and um.warnung_vor_schliessen(journal, B, zeit(5, 22, 16)) is None


@pytest.fixture
def werkzeug():
    spec = importlib.util.spec_from_file_location("werkzeug_umschichtung", Path(__file__).parents[2] / "tools" / "tageslauf.py")
    w = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(w)
    return w


@pytest.mark.parametrize("antwort, gerechnet", [(False, False), (True, True)])
def test_fenster_fragt_vor_dem_ersetzen(werkzeug, monkeypatch, antwort, gerechnet):
    """Bei „Nein“ wird nichts gerechnet und kein Protokoll begonnen."""
    schritte = []

    class Halt(Exception):
        pass

    def beginnen(*a):
        schritte.append("begonnen")
        raise Halt
    monkeypatch.setattr(werkzeug, "umschichtung_warnung", lambda b: "offen")
    monkeypatch.setattr(werkzeug, "protokoll_beginnen", beginnen)
    box = SimpleNamespace(askyesno=lambda titel, text, **k: antwort)
    if gerechnet:
        with pytest.raises(Halt):
            werkzeug._fenster_neu(None, box, {}, None, False, False, [])
    else:
        assert werkzeug._fenster_neu(None, box, {}, None, False, False, []) == 0
    assert bool(schritte) is gerechnet


def test_konsole_bricht_ohne_trotzdem_ab(werkzeug, monkeypatch, capsys):
    monkeypatch.setattr(werkzeug, "umschichtung_warnung", lambda b: "offen")
    monkeypatch.setattr(werkzeug, "protokoll_beginnen", lambda *a: pytest.fail("darf nicht rechnen"))
    assert werkzeug._ohne_fenster(False) == 3
    assert "--trotzdem" in capsys.readouterr().out


# --- Telegram, Healthchecks und Wächter ---------------------------------------------------------------------------------------
class Melder:
    eurobetraege = False

    def __init__(self):
        self.texte, self.pings = [], []

    def melden(self, text):
        self.texte.append(text)
        return "gesendet"

    def lebenszeichen(self, fehler=False, *, nur_protokoll=False):
        self.pings.append("fail" if fehler else "log" if nur_protokoll else "ok")
        return "ping"


def test_zu_frueher_lauf_ist_kein_erfolg(journal):
    erg = Laufergebnis(zeit(4, 22, 10), umschichtung=um.meldungen(journal, B, zeit(4, 22, 10)))
    m = Melder()
    bn.nach_tageslauf(erg, journal, B, m)
    assert "ZU FRÜH für die Umschichtung" in m.texte[0].splitlines()[0] and "✅" not in m.texte[0] and m.pings == ["log"]
    erg.gestoppt = "Abgleich mit IBKR weicht ab – Tageslauf gestoppt: CF: x"
    bn.nach_tageslauf(erg, journal, B, m)
    assert "GESTOPPT" in m.texte[1].splitlines()[0] and m.pings[-1] == "fail"


def test_waechter_am_stichtag(journal):
    m = Melder()
    journal.ereignis("tageslauf", "x; Xetra 04.01.2027, NYSE 31.12.2026", jetzt=datetime(2027, 1, 4, 22, 10))
    bn.waechter(datetime(2027, 1, 4, 21, 30), journal.datei, m, B)
    assert m.texte == []
    bn.waechter(datetime(2027, 1, 4, 22, 25), journal.datei, m, B)
    assert len(m.texte) == 1 and "Ein früherer Lauf zählt heute nicht" in m.texte[0]
    lauf(journal, zeit(4, 22, 30), date(2027, 1, 4), [("CF", 1)])
    assert "lief heute" in bn.waechter(datetime(2027, 1, 4, 22, 40), journal.datei, m, B) and len(m.texte) == 1


def test_waechter_am_tag_danach_vor_der_frist(journal):
    m = Melder()
    bn.waechter(datetime(2027, 1, 5, 10, 0), journal.datei, m, B)
    assert "nicht gerechnet" in m.texte[0] and "vor 15:30 Uhr" in m.texte[0] and "Nach 22:15 Uhr" in m.texte[0]
    lauf(journal, zeit(4, 22, 20), date(2027, 1, 4), [("CF", 1)])
    bn.waechter(datetime(2027, 1, 5, 21, 30), journal.datei, m, B)
    assert "1 Vorschlag (0 Verkäufe, 1 Käufe) nicht freigegeben" in m.texte[1] and "vor 15:30 Uhr" not in m.texte[1]
    journal.db.execute("UPDATE vorschlaege SET status='gesendet'")
    journal.db.commit()
    bn.waechter(datetime(2027, 1, 5, 21, 30), journal.datei, m, B)
    assert len(m.texte) == 2


def test_waechter_an_gewoehnlichen_tagen_unveraendert(journal):
    m = Melder()
    assert bn.waechter(datetime(2027, 1, 7, 10, 0), journal.datei, m, B) == "vor 22:25 – nichts geprüft"
    bn.waechter(datetime(2027, 1, 7, 22, 25), journal.datei, m, B)
    assert "lief bis 22:25 kein Tageslauf" in m.texte[0]
