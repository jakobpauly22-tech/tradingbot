"""Protokolldatei je Lauf (Jakob 23.12.2026): Zeitpunkte, Absturz, gesperrte Datei, Geheimnisse, Kopierknopf.
Alle Schlüssel, Kontonummern und Beträge sind erfunden."""
import json
import os
import sys
import threading
import time
from datetime import datetime

import pytest

from test_ansicht import FREI, betrieb, erg_mit, journal, vorschlag  # noqa: F401
from test_oberflaeche_neu import dialoge, wurzel  # noqa: F401
from tradingbot.betrieb import datensicherung, laufprotokoll, protokolldatei, zwischenablage
from tradingbot.betrieb.laufprotokoll import Laufprotokoll
from tradingbot.betrieb.protokolldatei import Schreiber, ablegen, bereinigen, ersatzpfad, geheime_muster

ENV = {"TIINGO_API_KEY": "abcdef0123456789abcdef", "TELEGRAM_BOT_TOKEN": "987654321:AAErfundenerTokenXYZ", "TELEGRAM_CHAT_ID": "5550001234",
       "FLEX_QUERY_ID": "1234567", "FLEX_TOKEN": "111222333444555666777", "SEC_USER_AGENT": "Erika Muster erika@beispiel.de",
       "HEALTHCHECKS_PING_URL": "https://hc.beispiel/ping/11112222-3333-4444-5555-666677778888",
       "IB_HOST": "127.0.0.1", "IB_PORT": "4002", "IB_CLIENT_ID": "1", "TRADING_MODE": "paper", "JOURNAL_BACKUP_DIR": r"D:\Sicherung\bot",
       "NEU_SCHALTER": "false", "NEU_PFAD": r"C:\Daten\irgendwo", "NEU_KURZ": "abc"}
MUSTER = geheime_muster(ENV)
UHR = datetime(2026, 12, 28, 21, 0, 5)


def protokoll(ordner, **kw):
    kw.setdefault("betrieb", betrieb())
    return Laufprotokoll(ordner, muster=kw.pop("muster", MUSTER), jetzt_fn=kw.pop("jetzt_fn", lambda: UHR), git={"commit": "abc1234", "geaendert": []}, **kw)


def lesen(lp):
    assert lp._schreiber.warten(5)
    return lp.datei.read_text(encoding="utf-8")


# --- Geheimnisse ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("text", [
    "Token 987654321:AAErfundenerTokenXYZ abgelehnt",
    "https://api.telegram.org/bot987654321:AAErfundenerTokenXYZ/sendMessage",
    "https://api.beispiel/x?token=abcdef0123456789abcdef&a=1",
    "IBKR Flex-Abfrage 1234567: Fehler", "(1234567)", "q=1234567&v=3", "Chat 5550001234.",
    "https://hc.beispiel/ping/11112222-3333-4444-5555-666677778888", "Kennung 11112222-3333-4444-5555-666677778888",
    "Kontakt erika@beispiel.de", "Agent Erika Muster erika@beispiel.de"])
def test_ganze_geheime_werte_werden_entfernt(text):
    sauber = bereinigen(text, MUSTER)
    assert protokolldatei.ENTFERNT in sauber
    for wert in ("AAErfundener", "abcdef0123", "1234567", "5550001234", "66667777", "erika@"):
        assert wert not in sauber


@pytest.mark.parametrize("text", [
    "Buchwert 1234567,00 €", "Buchwert 1234567.00 EUR", "1,234,567.00", "Wert 1234567 €", "Kasse USD 1234567.89", "1234567 × SPYI.DE", "1234567 Stück",
    "Order 1234567, OPG", "real-1234567", "Order 41234567", "Order 12345678", "T1234567", "US1234567890", "0.1234567",
    "Port 4002, Client 1, paper, false", "127.0.0.1", r"D:\Sicherung\bot", r"C:\Daten\irgendwo", "abcdefabc"])
def test_betraege_stueckzahlen_ordernummern_und_einstellungen_bleiben(text):
    assert bereinigen(text, MUSTER) == text


def test_schluessel_der_wie_ein_pfad_beginnt_wird_entfernt():
    assert bereinigen("Schlüssel /ab+cd/ef0123==", geheime_muster({"NEU_API_KEY": "/ab+cd/ef0123=="})) == "Schlüssel [entfernt]"


def test_kontonummer_gekuerzt():
    assert bereinigen("Konto DUR345678 und DU1234567, live U7654321, ISIN US45678901", []) == "Konto DUR3… und DU12…, live U765…, ISIN US45678901"


def test_datei_und_vergleichsstand_ohne_geheimnisse_und_fuer_die_sicherung_zulaessig(tmp_path, journal):
    env = tmp_path / ".env"
    env.write_text("\n".join(f"{k}={v}" for k, v in ENV.items() if k not in ("SEC_USER_AGENT", "NEU_PFAD")) + '\nSEC_USER_AGENT="Erika Muster erika@beispiel.de"\n',
                   encoding="utf-8")
    muster = protokolldatei.muster_aus_env(env)
    lp = protokoll(tmp_path / "p", muster=muster)
    lp.beginnen()
    e = erg_mit([vorschlag(1, "real", "SPYI.DE")])
    e.meldungen = [f"{k}: {v}" for k, v in ENV.items()] + ["Gateway verbunden, Konto DUR345678", "Order 7654321 über 1234567,00 €"]
    lp.berechnet(e, journal)
    lp.aktion(["Fehler bei https://api.telegram.org/bot987654321:AAErfundenerTokenXYZ/x"])
    text = lesen(lp)
    stand = (tmp_path / "p" / "stand" / f"{lp.datei.stem}.json").read_text(encoding="utf-8")
    for inhalt in (text, stand, lp.text()):
        for name in ("TIINGO_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "FLEX_TOKEN", "SEC_USER_AGENT", "HEALTHCHECKS_PING_URL"):
            assert ENV[name] not in inhalt
        assert "DUR345678" not in inhalt and "Order 7654321 über 1234567,00 €" in inhalt
    geheim = datensicherung.geheimnisse(env)
    lp.berechnet(erg_mit([vorschlag(1, "real", "SPYI.DE")]), journal)
    e.meldungen = e.meldungen[:-1]                                    # ein Betrag gleich der Abfragenummer ist nur hier konstruiert
    lp.berechnet(e, journal)
    assert not [g for g in geheim if g.search(lesen(lp).encode())]             # die Datensicherung würde die Datei sonst auslassen


def test_protokolle_in_der_taeglichen_sicherung():
    from tradingbot.konfiguration import lade_konfiguration
    assert "betrieb/protokolle" in lade_konfiguration("datensicherung")["taeglich"]["bestaende"]


# --- Zeitpunkte und Inhalt --------------------------------------------------------------------------------------------------
def test_laeuft_noch_dann_berechnet_aktion_senden_schluss(tmp_path, journal):
    lp = protokoll(tmp_path)
    lp.beginnen()
    assert lp.datei.name == "2026-12-28_210005.txt" and "Abschluss: läuft noch" in lesen(lp)
    e = erg_mit([vorschlag(1, "real", "SPYI.DE"), vorschlag(2, "crossover"), vorschlag(3, "crossover", "IUSA.DE", frei=False)])
    e.risiko = ["Risiko-Übersicht", "Zeile"]
    lp.berechnet(e, journal)
    t = lesen(lp)
    assert laufprotokoll.bericht(e, journal, betrieb()) in t                # alle bisherigen Angaben vollständig
    assert "Letzter Schritt: Berechnung fertig" in t and "Programmstand: abc1234" in t
    lp.senden_beginnt(["real-1"])
    t = lesen(lp)
    assert "Letzter Schritt: Senden begonnen 21:00:05" in t and "1 ausgewählt: real-1" in t
    assert "2 nicht ausgewählt: crossover-2, crossover-3 (Veto)" in t
    lp.gesendet(["real-1: von IBKR angenommen (Order 7)"])
    assert "21:00:05 real-1: von IBKR angenommen (Order 7)" in lesen(lp) and "Senden abgeschlossen" in lesen(lp)
    lp.schliessen()
    assert "Abschluss: sauber beendet 28.12.2026 21:00:05" in lesen(lp) and lesen(lp) == lp.text()      # Datei = Kopiertext
    stand = json.loads((tmp_path / "stand" / f"{lp.datei.stem}.json").read_text(encoding="utf-8"))
    assert set(stand["buecher"]) == set(betrieb()["buecher"]) and stand["einstellungen"]["betrieb.yaml"]


def test_orderstatus_aus_dem_journal(tmp_path, journal):
    from tradingbot.risiko.manager import Urteil
    bv, _ = vorschlag(1, "real", "SPYI.DE")
    journal.vorschlag_speichern(bv.vorschlag, Urteil(True, []), waehrung="EUR", freigabe_bis="2026-12-29T00:00:00", limit_order=102.0, jetzt=UHR)
    journal.db.execute("UPDATE vorschlaege SET status='gesendet', order_id='77', tif='DAY'")
    lp = protokoll(tmp_path)
    lp.beginnen()
    lp.berechnet(erg_mit([(bv, Urteil(True, []))]), journal)
    assert "real-1: gesendet, Order 77, DAY" in lesen(lp)


def test_zwei_laeufe_in_derselben_sekunde(tmp_path):
    a, b = protokoll(tmp_path), protokoll(tmp_path)
    a.beginnen()
    lesen(a)
    b.beginnen()
    assert a.datei != b.datei


def test_letzter_lauf_nicht_sauber_beendet(tmp_path, journal):
    lp = protokoll(tmp_path)
    assert lp.vorlauf_meldung() is None                                     # noch kein Lauf
    lp.beginnen()
    lp.berechnet(erg_mit([vorschlag(1, "real")]), journal)
    lp.senden_beginnt(["real-1"])
    lesen(lp)                                                               # Prozess endet hier
    m = protokoll(tmp_path).vorlauf_meldung()
    assert m.startswith("Letzter Lauf nicht sauber beendet: 2026-12-28_210005.txt") and "Senden begonnen" in m and "Client Portal" in m
    lp.schliessen()
    lesen(lp)
    assert protokoll(tmp_path).vorlauf_meldung() is None


def test_abbruch_behaelt_meldungen(tmp_path):
    lp = protokoll(tmp_path)
    lp.beginnen()
    try:
        raise RuntimeError("Kurse weg, Schlüssel abcdef0123456789abcdef")
    except RuntimeError as f:
        lp.abgebrochen(f, ["Meldung vor dem Abbruch"])
        lp.abgebrochen(ValueError("zweiter"))                              # äußere Fehlerbehandlung: ohne Wirkung
    lp.schliessen()
    t = lesen(lp)
    assert "Abschluss: abgebrochen 28.12.2026" in t and "RuntimeError: Kurse weg, Schlüssel [entfernt]" in t
    assert "- Meldung vor dem Abbruch" in t and "test_laufprotokoll.py:" in t and "zweiter" not in t


def test_tageslauf_fuellt_das_uebergebene_ergebnis_auch_bei_abbruch(tmp_path):
    from test_tageslauf import ABEND, kurse_attrappe
    from tradingbot.betrieb.journal import Journal
    from tradingbot.betrieb.tageslauf import Laufergebnis, tageslauf

    def kaputt(tag):
        raise KeyboardInterrupt
    j, e = Journal(tmp_path / "j.sqlite"), Laufergebnis(ABEND)
    with pytest.raises(KeyboardInterrupt):
        tageslauf(ABEND, j, kurse_laden=kurse_attrappe(), fundamental_bewertung=kaputt, sichern=False, erg=e)
    j.schliessen()
    assert e.meldungen


def test_kaputtes_ergebnis_wirft_nie(tmp_path, journal):
    lp = protokoll(tmp_path)
    lp.beginnen()
    lp.berechnet(object(), journal)
    lp.senden_beginnt(["real-1"])
    lp.gesendet(["x"])
    lp.schliessen()
    assert any("Protokoll unvollständig" in p for p in lp.probleme_abholen()) and "1 ausgewählt: real-1" in lesen(lp)
    assert "Protokoll unvollständig (berechnet" in lesen(lp)


# --- Schreiben: gesperrt, voll, langsam ---------------------------------------------------------------------------------------
def test_gesperrte_datei_kurz_wiederholen_dann_ersatzname(tmp_path, monkeypatch):
    ziel, echt, versuche, pausen = tmp_path / "a.txt", os.replace, [], []
    ziel.write_text("alt", encoding="utf-8")

    def ersetzen(von, nach):
        versuche.append(nach)
        if nach == ziel and gesperrt["an"] > 0:
            gesperrt["an"] -= 1
            raise PermissionError(13, "gesperrt")
        return echt(von, nach)
    monkeypatch.setattr(protokolldatei.os, "replace", ersetzen)
    gesperrt = {"an": 2}
    assert ablegen(ziel, "neu", schlafen=pausen.append) is None and ziel.read_text(encoding="utf-8") == "neu" and len(pausen) == 2
    gesperrt["an"] = 99
    meldung = ablegen(ziel, "neuer", schlafen=pausen.append)
    assert "a_ersatz.txt" in meldung and ziel.read_text(encoding="utf-8") == "neu" and ersatzpfad(ziel).read_text(encoding="utf-8") == "neuer"
    gesperrt["an"] = 0
    assert ablegen(ziel, "frei", schlafen=pausen.append) is None and not ersatzpfad(ziel).exists()       # überholter Ersatz weg
    assert [p.name for p in tmp_path.iterdir()] == ["a.txt"]


@pytest.mark.skipif(sys.platform != "win32", reason="Dateisperre von Windows")
def test_wirklich_geoeffnete_datei_unter_windows(tmp_path, monkeypatch):
    monkeypatch.setattr(protokolldatei, "PAUSE_S", 0.01)
    ziel = tmp_path / "a.txt"
    ablegen(ziel, "alt")
    with ziel.open(encoding="utf-8"):
        assert "a_ersatz.txt" in ablegen(ziel, "neu")
    assert ziel.read_text(encoding="utf-8") == "alt" and ersatzpfad(ziel).read_text(encoding="utf-8") == "neu"


def test_platte_voll_behaelt_alten_stand_und_meldet_einmal(tmp_path, monkeypatch):
    s, ziel = Schreiber(), tmp_path / "a.txt"
    s.auftrag(ziel, "alt")
    assert s.warten(5)

    def voll(_):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(protokolldatei.os, "fsync", voll)
    for text in ("neu", "neuer"):
        s.auftrag(ziel, text)
        assert s.warten(5)
    probleme = s.probleme_abholen()
    assert len(probleme) == 1 and "nicht gespeichert: a.txt" in probleme[0] and s.probleme_abholen() == [] and s.problem()
    assert ziel.read_text(encoding="utf-8") == "alt" and [p.name for p in tmp_path.iterdir()] == ["a.txt"]


@pytest.mark.parametrize("art", ["haengt", "gesperrt", "voll"])
def test_sendeweg_nie_verzoegert_oder_abgebrochen(tmp_path, wurzel, journal, dialoge, art):
    """Datei antwortet nicht, ist gesperrt oder die Platte ist voll: gesendet wird sofort und genau einmal."""
    from tradingbot.betrieb.oberflaeche_neu import Tagesfenster

    frei = threading.Event()

    def stoerung(pfad, text):
        if art == "haengt":
            frei.wait(30)
            return None
        raise PermissionError(13, "gesperrt") if art == "gesperrt" else OSError(28, "Platte voll")
    e = erg_mit([vorschlag(1, "real", "SPYI.DE")])
    lp = protokoll(tmp_path, schreiber=Schreiber(stoerung))
    lp.beginnen()
    lp.berechnet(e, journal)
    zeiten, gesendet = {}, []

    def senden_fn(ids):
        zeiten["beginn"] = time.perf_counter()
        gesendet.append(ids)
        return ["real-1: von IBKR angenommen (Order 7)"]
    f = Tagesfenster(wurzel, e, journal, betrieb(), probe=False, senden_fn=senden_fn, gateway=FREI, jetzt_fn=lambda: datetime(2026, 11, 10, 22, 10),
                     laufprotokoll=lp)
    f.umschalten("real-1")
    echt = lp.senden_beginnt

    def gemessen(ids):
        zeiten["vorher"] = time.perf_counter()
        echt(ids)
        zeiten["nachher"] = time.perf_counter()
    lp.senden_beginnt = gemessen
    f.senden()
    assert gesendet == [["real-1"]] and zeiten["beginn"] >= zeiten["nachher"] and zeiten["nachher"] - zeiten["vorher"] < 1.0
    assert "angenommen (Order 7)" in f.protokoll.get("1.0", "end") and not dialoge
    if art == "haengt":
        assert "noch nicht gespeichert" in lp.warten(0.05)
        frei.set()
    else:
        assert lp._schreiber.warten(5)
        f._schreibprobleme_zeigen()
        assert "nicht gespeichert" in f.protokoll.get("1.0", "end")
        f.schliessen()
        assert dialoge[-1][0] == "showwarning"


def test_fehler_beim_senden_steht_in_der_datei(tmp_path, wurzel, journal, dialoge):
    from tradingbot.betrieb.oberflaeche_neu import Tagesfenster

    e = erg_mit([vorschlag(1, "real", "SPYI.DE")])
    lp = protokoll(tmp_path)
    lp.beginnen()
    lp.berechnet(e, journal)
    f = Tagesfenster(wurzel, e, journal, betrieb(), probe=False, senden_fn=lambda ids: (_ for _ in ()).throw(RuntimeError("Gateway weg")),
                     status_fn=lambda: FREI, gateway=FREI, jetzt_fn=lambda: datetime(2026, 11, 10, 22, 10), laufprotokoll=lp)
    f.status_pruefen()
    f.umschalten("real-1")
    f.senden()
    f.schliessen()
    t = lesen(lp)
    assert "Status geprüft" in t and "Gateway weg" in t and "Abschluss: sauber beendet" in t


# --- Kopierknopf ------------------------------------------------------------------------------------------------------------
def test_kopierknopf_nimmt_den_dateitext_und_sagt_ob_er_bleibt(tmp_path, wurzel, journal, monkeypatch):
    from tradingbot.betrieb.oberflaeche_neu import Tagesfenster

    e, kopiert = erg_mit(), []
    lp = protokoll(tmp_path)
    lp.beginnen()
    lp.berechnet(e, journal)
    f = Tagesfenster(wurzel, e, journal, betrieb(), probe=False, senden_fn=lambda ids: [], gateway=FREI, laufprotokoll=lp)
    monkeypatch.setattr(zwischenablage, "kopieren", lambda text: kopiert.append(text) or True)
    assert f.protokoll_kopieren() and kopiert == [lesen(lp)] and "auch nach dem Schließen" in f.kopier_text.get()
    monkeypatch.setattr(zwischenablage, "kopieren", lambda text: False)
    monkeypatch.setattr(wurzel, "clipboard_clear", lambda: None)            # die echte Zwischenablage bleibt unberührt
    monkeypatch.setattr(wurzel, "clipboard_append", lambda text: kopiert.append(text))
    assert not f.protokoll_kopieren() and kopiert[-1] == lp.text() and "erst einfügen, dann das Fenster schließen" in f.kopier_text.get()


# --- Werkzeug ----------------------------------------------------------------------------------------------------------------
@pytest.fixture
def werkzeug(tmp_path, monkeypatch, journal):
    import contextlib
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location("werkzeug_tageslauf_protokoll", Path(__file__).parents[2] / "tools" / "tageslauf.py")
    w = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(w)
    monkeypatch.setattr(w, "betriebsmodus", lambda zweck: contextlib.nullcontext())
    monkeypatch.setattr(w, "betriebspfad", lambda name: tmp_path / name)
    monkeypatch.setattr(w, "PROJEKT_WURZEL", tmp_path)
    monkeypatch.setattr(w, "melden_nach_lauf", lambda *a: None)
    monkeypatch.setattr(w, "fehler_melden", lambda *a: None)
    monkeypatch.setattr(w, "_rechnen", lambda *a: (erg_mit(), journal, None))
    return w


def test_ohne_fenster_probe_getrennt_abgelegt(werkzeug, tmp_path, capsys):
    assert werkzeug.ohne_fenster(True, True) == 0
    dateien = list((tmp_path / "probe" / "protokolle").glob("*.txt"))
    assert len(dateien) == 1 and not (tmp_path / "protokolle").exists() and not list(tmp_path.rglob("bericht_*"))
    t = dateien[0].read_text(encoding="utf-8")
    assert t.startswith("PROTOKOLL TAGESLAUF: PROBE auf einer Kopie") and "Abschluss: sauber beendet" in t
    assert str(dateien[0]) in capsys.readouterr().out


def test_absturz_im_werkzeug_und_meldung_beim_naechsten_lauf(werkzeug, tmp_path, monkeypatch):
    def absturz(probe, kopie, s, q, meldungen, erg):
        meldungen.append("Gateway verbunden")
        erg.meldungen.append("Kurse geladen")
        raise RuntimeError("Ende")
    monkeypatch.setattr(werkzeug, "_rechnen", absturz)
    with pytest.raises(RuntimeError):
        werkzeug.ohne_fenster(False)
    datei, = (tmp_path / "protokolle").glob("*.txt")
    t = datei.read_text(encoding="utf-8")
    assert "Abschluss: abgebrochen" in t and "- Gateway verbunden\n- Kurse geladen" in t and "echter Lauf" in t
    datei.write_text(t.replace("Abschluss: abgebrochen", "Abschluss: läuft noch"), encoding="utf-8")
    _, hinweise = werkzeug.protokoll_beginnen(False, False, betrieb())
    assert len(hinweise) == 1 and "Letzter Lauf nicht sauber beendet" in hinweise[0]


def test_ordner_nicht_anlegbar_lauf_geht_weiter(werkzeug, tmp_path, capsys):
    (tmp_path / "protokolle").write_text("im Weg", encoding="utf-8")
    assert werkzeug.ohne_fenster(False) == 0
    assert "nicht gespeichert" in capsys.readouterr().out
