"""SEC-Lücke A2, Schritte 7–9 (Plan Jakob 17.12.2026 mit E1–E5): Ergänzung im SEC-Lauf, Meldungen, Datumsschalter.

Geprüft: Schatten ändert nichts; der Schalter wirkt erst am Datum (und schaltet zurück); ein Fehler oder HTTP 403 in der
Ergänzung stoppt den SEC-Lauf nicht; Meldungen (Protokoll, Kurzfassung, Telegram-Sammelzeile, Nachlieferungen)."""
from __future__ import annotations

import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from tradingbot.backtest.tresor import betriebsmodus
from tradingbot.betrieb import secergaenzung as se
from tradingbot.betrieb import secergaenzung_lauf as sel
from tradingbot.betrieb import secmeldungen
from tradingbot.daten.cache import ParquetCache
from tradingbot.daten.sec import SecGesperrt, lade_erstmeldungen

CIK = 1
ALT = "0000000001-24-000001"          # in den companyfacts
NEU = "0000000001-25-000002"          # ergänzt (10-K GJ 2024)
ABGERUFEN = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)
KONFIG = {"sec_ergaenzung": {"scharf_ab": "2027-01-16"}}
STAND_JE_CIK = {"1": {"fakten": "übernommen", "firma": "Testfirma"}}


def _fakt(accn, val, *, start, end, filed, form="10-K"):
    return {"start": start, "end": end, "val": val, "filed": filed, "form": form, "accn": accn, "fy": None, "fp": None,
            "frame": None}


def _roh(*fakten):
    return {"entityName": "Testfirma", "facts": {"us-gaap": {"NetIncomeLoss": {"units": {"USD": list(fakten)}}}}}


ROH = _roh(_fakt(ALT, 100, start="2023-01-01", end="2023-12-31", filed="2024-02-10"))
ERG_FAKT = _fakt(NEU, 50, start="2024-01-01", end="2024-12-31", filed="2025-02-10")
ERG = {"cik": CIK, "facts": _roh(ERG_FAKT)["facts"], "einreichungen": {NEU: {"quelle": se.QUELLE, "filed": "2025-02-10"}}}


class Client:
    def __init__(self, roh=ROH):
        self.roh = roh

    def companyfacts(self, cik):
        return self.roh, ABGERUFEN

    def companyfacts_aus_cache(self, cik):
        return self.roh, ABGERUFEN

    def submissions(self, cik):
        return {"filings": {"recent": {}}}, ABGERUFEN

    def submissions_seite(self, name):
        raise AssertionError("keine Zusatzseiten")


@pytest.fixture
def ablage(tmp_path, monkeypatch):
    """Ergänzungsablage in tmp; Firma = eine CIK; Kandidat immer NEU; Betriebsmodus mit eigenem Protokoll."""
    wurzel = tmp_path / "ergaenzung"
    monkeypatch.setattr(se, "ergaenzung_wurzel", lambda: wurzel)
    monkeypatch.setattr(se, "ciks_der_firmen", lambda universum, tag: {CIK: frozenset({CIK})})
    kandidat = se.Kandidat(cik=CIK, accn=NEU, form="10-K", filed="2025-02-10", berichtsdatum="2024-12-31", primaerdokument="t.htm")
    monkeypatch.setattr(se, "erkenne_kandidaten",
                        lambda cik, subs, accn, tag, seite_laden=None: se.Erkennung(cik=cik, kandidaten=[] if NEU in accn else [kandidat]))
    with betriebsmodus("Test", protokoll=tmp_path / "log"):
        yield wurzel


def _uebernehmen(cik, kandidaten, **k):
    if se.ergaenzung_lesen(cik) is not None:
        return {"ergaenzung": se.UNVERAENDERT, "ergaenzt": [], "meldungen": [], "text": "keine offenen Kandidaten"}
    se.ergaenzung_schreiben(cik, ERG)
    return {"ergaenzung": se.UEBERNOMMEN, "ergaenzt": [NEU], "meldungen": ["Hinweis aus der Instanz"], "text": f"1 Einreichungen ergänzt ({NEU})"}


def _lauf(heute, client=None, konfig=KONFIG, gebaut=None):
    return sel.ergaenzung_im_lauf(ciks=[CIK], universum=None, client=client or Client(), stand_je_cik=STAND_JE_CIK, heute=heute,
                                  konfig_betrieb=konfig, tabellen_bauen=lambda cik, c: (gebaut if gebaut is not None else []).append(cik))


# --- Datumsschalter ------------------------------------------------------------------------------------------------
def test_schalter_wirkt_erst_am_datum():
    assert sel.scharf_ab(KONFIG) == pd.Timestamp("2027-01-16") and sel.scharf_ab({}) is None
    assert not sel.soll_scharf("2027-01-15", KONFIG) and sel.soll_scharf("2027-01-16", KONFIG)
    assert not sel.soll_scharf("2030-01-01", {})                                    # ohne Datum: immer Schatten
    assert sel.umschaltung_faellig("2027-01-15", KONFIG, {}) == (False, "keine Umschaltung fällig")
    assert sel.umschaltung_faellig("2027-01-16", KONFIG, {})[0]
    assert not sel.umschaltung_faellig("2027-01-16", KONFIG, {"scharf": True, "tabellen_vollstaendig": True})[0]
    assert sel.umschaltung_faellig("2027-01-16", KONFIG, {"scharf": True, "tabellen_vollstaendig": False})[0]
    verschoben = {"sec_ergaenzung": {"scharf_ab": "2027-03-01"}}                  # verschoben: zurück in den Schatten
    assert sel.umschaltung_faellig("2027-01-20", verschoben, {"scharf": True, "tabellen_vollstaendig": True})[0]


def test_schatten_aendert_nichts_erst_freischaltung_oeffnet_die_sicht(ablage, tmp_path):
    se.ergaenzung_schreiben(CIK, ERG)
    cache = ParquetCache(tmp_path / "cache")
    t = lade_erstmeldungen(CIK, client=Client(), cache=cache)
    assert set(t["accn"]) == {ALT} and "ergaenzung_sha" not in cache.lesen("sec_erstmeldungen", "0000000001")[1]
    se.sicht_schreiben({"scharf": False})
    assert set(lade_erstmeldungen(CIK, client=Client(), cache=cache)["accn"]) == {ALT}
    se.sicht_schreiben({"scharf": True, "tabellen_vollstaendig": True})
    t = lade_erstmeldungen(CIK, client=Client(), cache=cache)
    assert set(t["accn"]) == {ALT, NEU} and cache.lesen("sec_erstmeldungen", "0000000001")[1]["ergaenzung_sha"]


def test_lauf_schatten_dann_scharf_dann_zurueck(ablage, monkeypatch):
    monkeypatch.setattr(se, "ergaenze_cik", _uebernehmen)
    gebaut = []
    b = _lauf("2027-01-15", gebaut=gebaut)                                         # Schatten
    assert b["modus"] == sel.SCHATTEN and gebaut == [] and not se.sicht_offen() and b["umschaltung"] is None
    assert b["neu"] == [{"cik": CIK, "firma": "Testfirma", "accn": NEU}] and b["ergaenzte_ciks"] == {"1": "Testfirma"}
    (s,) = b["schatten"]
    u = {x["kennzahl"]: x for x in s["kennzahlen"]}["jahresueberschuss"]
    assert u["alt"] == ("2023-12-31", 100.0) and u["neu"] == ("2024-12-31", 50.0)
    assert "Schatten bis 16.01.2027" in b["zeile"] and "änderten sich 1 Firmen" in b["zeile"] and "keine Meldungen" in b["zeile"]
    assert any("SCHATTEN Testfirma" in z and "jahresueberschuss 2023-12-31 100 → 2024-12-31 50" in z for z in sel.protokoll_zeilen(b))
    b = _lauf("2027-01-16", gebaut=gebaut)                                         # Stichtag: scharf, Tabellen neu
    assert gebaut == [CIK] and se.sicht_offen() and se.sichtzustand()["tabellen_vollstaendig"] is True
    assert b["modus"] == sel.SCHARF and b["schatten"] == [] and b["umschaltung"]["nach"] == sel.SCHARF
    _lauf("2027-01-23", gebaut=gebaut)                                             # schon scharf: nichts neu gebaut
    assert gebaut == [CIK]
    b = _lauf("2027-01-30", gebaut=gebaut, konfig={"sec_ergaenzung": {"scharf_ab": "2027-03-01"}})
    assert gebaut == [CIK, CIK] and not se.sicht_offen() and b["modus"] == sel.SCHATTEN


def test_umschaltung_unvollstaendig_meldet_und_wiederholt(ablage, monkeypatch):
    monkeypatch.setattr(se, "ergaenze_cik", _uebernehmen)
    _lauf("2027-01-15")

    def kaputt(cik, client):
        raise OSError("Platte voll")

    b = sel.ergaenzung_im_lauf(ciks=[CIK], universum=None, client=Client(), stand_je_cik=STAND_JE_CIK, heute="2027-01-16",
                               konfig_betrieb=KONFIG, tabellen_bauen=kaputt)
    assert se.sichtzustand()["tabellen_vollstaendig"] is False and any("UNVOLLSTÄNDIG" in m for m in b["sofort"])
    assert sel.umschaltung_faellig("2027-01-17", KONFIG)[0]


def test_firma_ohne_frische_companyfacts_wird_ausgelassen(ablage, monkeypatch):
    monkeypatch.setattr(se, "ergaenze_cik", lambda *a, **k: pytest.fail("darf nicht ergänzen"))
    b = sel.ergaenzung_im_lauf(ciks=[CIK], universum=None, client=Client(), stand_je_cik={"1": {"fakten": "alter Stand"}},
                               heute="2027-01-15", konfig_betrieb=KONFIG)
    assert b["ausgelassen"] == [CIK]


# --- Fehler stoppen den SEC-Lauf nicht ----------------------------------------------------------------------------
def test_fehler_einer_cik_ist_meldung(ablage, monkeypatch):
    def kaputt(*a, **k):
        raise ValueError("Instanz kaputt")

    monkeypatch.setattr(se, "ergaenze_cik", kaputt)
    b = _lauf("2027-01-15")
    assert b["fehler"] == [CIK] and b["je_cik"]["1"]["ergaenzung"] == sel.FEHLER
    assert any("Instanz kaputt" in m for m in b["sofort"]) and "1 Meldungen" in b["zeile"]


def test_http_403_stoppt_nur_die_ergaenzung(ablage, monkeypatch):
    def gesperrt(*a, **k):
        raise SecGesperrt("HTTP 403")

    monkeypatch.setattr(se, "ergaenze_cik", gesperrt)
    b = _lauf("2027-01-15")
    assert b["abbruch"].startswith("HTTP 403") and any("SEC-Lauf selbst gültig" in m for m in b["sofort"])


def test_pruefregel_verletzt_sofortmeldung(ablage, monkeypatch):
    monkeypatch.setattr(se, "ergaenze_cik", lambda *a, **k: {"ergaenzung": se.ALTER_STAND, "ergaenzt": [], "meldungen": [],
                                                              "text": "P2 verletzt: 1 Erstmeldung geändert"})
    b = _lauf("2027-01-15")
    assert b["verletzungen"] == [CIK] and any("Prüfregel verletzt" in m and "P2 verletzt" in m for m in b["sofort"])


def _werkzeug():
    pfad = Path(__file__).resolve().parents[2] / "tools" / "sec_aktualisieren.py"
    spec = importlib.util.spec_from_file_location("sec_aktualisieren_test", pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def test_werkzeug_fehler_der_ergaenzung_laesst_stand_erfolgreich(tmp_path, monkeypatch):
    """Wirft die ganze Ergänzung, bleibt STAND.json erfolgreich (Ausgang, Lebenszeichen) und trägt nur die Meldung."""
    werkzeug = _werkzeug()
    (tmp_path / "STAND.json").write_text(json.dumps({"erfolgreich": True, "letzter_erfolg": "2027-01-16T10:00:00+00:00"}),
                                         encoding="utf-8")
    monkeypatch.setattr("tradingbot.daten.sec.sec_rohwurzel", lambda: tmp_path)

    def kaputt(**k):
        raise RuntimeError("unerwartet")

    monkeypatch.setattr(sel, "ergaenzung_im_lauf", kaputt)
    block = werkzeug._ergaenzung({"erfolgreich": True}, [CIK], None, Client(), {})
    stand = json.loads((tmp_path / "STAND.json").read_text(encoding="utf-8"))
    assert stand["erfolgreich"] is True and stand["letzter_erfolg"] == "2027-01-16T10:00:00+00:00"
    assert "unerwartet" in block["sofort"][0] and "unerwartet" in stand["ergaenzung"]["zeile"]
    monkeypatch.setattr(sel, "ergaenzung_im_lauf", lambda **k: pytest.fail("nach erfolglosem Update keine Ergänzung"))
    assert "ausgelassen" in werkzeug._ergaenzung({"erfolgreich": False}, [CIK], None, Client(), {})["zeile"]


# --- Nachlieferung durch die SEC (E3) -------------------------------------------------------------------------------
def test_nachlieferung_vergleichen():
    gleich = _roh(ERG_FAKT)
    assert sel.nachlieferung_vergleichen(ERG, [gleich], NEU)["ergebnis"] == "gleich"
    anders = _roh({**ERG_FAKT, "val": 51})
    v = sel.nachlieferung_vergleichen(ERG, [None, anders], NEU)
    assert v["ergebnis"] == "abweichend" and v["abweichend"] == 1 and "SEC [51.0]" in v["beispiele"][0]
    assert sel.nachlieferung_vergleichen(ERG, [ROH], NEU) == {"ergebnis": "gleich", "gleich": 0, "fehlt": 1, "abweichend": 0,
                                                             "beispiele": []}


@pytest.mark.parametrize("wert, ergebnis, sofort", [(50, "gleich", False), (51, "abweichend", True)])
def test_nachlieferung_im_lauf_einmal_vermerkt(ablage, monkeypatch, wert, ergebnis, sofort):
    monkeypatch.setattr(se, "ergaenze_cik", _uebernehmen)
    _lauf("2027-01-15")
    datei_vorher = (ablage / "CIK0000000001.json.gz").read_bytes()
    nachgeliefert = Client(_roh(ROH["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"][0], {**ERG_FAKT, "val": wert}))
    b = _lauf("2027-01-15", client=nachgeliefert)
    (n,) = b["nachlieferungen"]
    assert n["ergebnis"] == ergebnis and any("nachgeliefert" in z for z in b["protokoll"])
    assert any("nachgeliefert" in m for m in b["sofort"]) is sofort
    assert sel.bestaetigung_lesen()["0000000001"][NEU]["sec_nachlieferung"]["ergebnis"] == ergebnis
    assert (ablage / "CIK0000000001.json.gz").read_bytes() == datei_vorher               # P1: CIK-Datei unverändert
    assert _lauf("2027-01-15", client=nachgeliefert)["nachlieferungen"] == []          # nur einmal


# --- Meldungen im Tageslauf (Schritt 8) ------------------------------------------------------------------------------
def test_meldungen_tageslauf_zeile_und_gruppe_bekannt(tmp_path):
    (tmp_path / "STAND.json").write_text(json.dumps({"erfolgreich": True, "je_cik": {}}), encoding="utf-8")
    block = {"zeile": "SEC-Ergänzung (Schatten bis 16.01.2027); 2 Firmen ergänzt", "sofort": ["Fehler bei X"],
             "ergaenzte_ciks": {"936340": "DTE Energy", "21076": "Clorox"}, "modus": "Schatten", "protokoll": ["nur Protokoll"]}
    sel.stand_ergaenzen(tmp_path, block)
    stand = json.loads((tmp_path / "STAND.json").read_text(encoding="utf-8"))
    assert stand["erfolgreich"] is True and stand["je_cik"] == {} and "protokoll" not in stand["ergaenzung"]
    zeilen = secmeldungen.ergaenzung_zeilen(stand)
    assert zeilen[0] == block["zeile"] and "1 Meldung(en)" in zeilen[1] and "Fehler bei X" in zeilen[1]
    assert secmeldungen.ergaenzung_zeilen({"erfolgreich": True}) == []
    konfig = secmeldungen.bekannt_aus_stand(stand, {"bekannt": {1: "alt"}, "meldung_max_alter_tage": 120})
    assert konfig["bekannt"] == {936340: "DTE Energy", 21076: "Clorox"} and "Schatten" in konfig["bekannt_text"]
    assert secmeldungen.bekannt_aus_stand({}, {"bekannt": {1: "alt"}}) == {"bekannt": {1: "alt"}}   # Rückfall
    sec = {"firmen": [{"symbol": "DTE", "ciks": [936340], "neueste": "2026-02-10"}], "veraltet": []}
    (gruppe, _) = secmeldungen.firmen_meldungen(sec, "2026-12-17", konfig)
    assert gruppe.startswith("SEC ergänzt (Lücke A2, Schatten): 1 Firma(en)")


def test_kurzfassung_zeigt_sec_ergaenzung(tmp_path):
    from datetime import date

    from tradingbot.betrieb import benachrichtigung as bn
    from tradingbot.betrieb.journal import Journal
    from tradingbot.betrieb.tageslauf import Laufergebnis

    j = Journal(tmp_path / "journal.sqlite")
    j.buch_anlegen("real", 500.0)
    erg = Laufergebnis(datetime(2027, 1, 15, 18, 40), xetra=date(2027, 1, 15), nyse=date(2027, 1, 14))
    erg.abgleich = "ok"
    erg.sec_ergaenzung = ["SEC-Ergänzung (Schatten bis 16.01.2027); 29 Firmen ergänzt"]
    try:
        assert "SEC-Ergänzung (Schatten bis 16.01.2027); 29 Firmen ergänzt" in bn.kurzfassung(erg, j, {"buecher": {"real": {}}})
    finally:
        j.schliessen()
