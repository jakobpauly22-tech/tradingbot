"""Prognose-Engine Schritt S: Eingangs-Schnappschuss (docs/PROGNOSE.md 2.9, Plan Jakob 15.12.2026).

Geprüft: Stichtag wie Buch A und Fenster bis zum nächsten NYSE-Schluss, hartes Abschneiden auf den Stichtag (auch
nachgeholt am Folgetag mit Folgetag im Cache), Manifest und Prüfsummen, kein Überschreiben, Ausfall (nachgeholt,
entfallen), kein Teil-Schnappschuss, Fehler stoppt den Tageslauf nicht, Probe schreibt nur in die Schicht.
"""
import json
import os
import stat
from dataclasses import dataclass, field
from datetime import date, datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

from tradingbot.backtest.tresor import betriebsmodus
from tradingbot.betrieb import prognose_schnappschuss as ps
from tradingbot.betrieb.journal import Journal
from tradingbot.betrieb.kalender import letzte_abgeschlossene_sitzung
from tradingbot.daten.schicht import probe_schicht

BERLIN = ZoneInfo("Europe/Berlin")
STICHTAG = date(2027, 1, 4)
FOLGETAG = date(2027, 1, 5)
BETRIEB = {"prognose_schnappschuss": {"ab": date(2027, 1, 4), "kursfenster_monate": 24}}
GIT = {"commit": "abc123", "ungespeicherte_aenderungen": False}


@dataclass
class Erg:
    meldungen: list = field(default_factory=list)
    sofort: list = field(default_factory=list)
    prognose: list = field(default_factory=list)


@pytest.fixture
def journal(tmp_path):
    j = Journal(tmp_path / "journal.sqlite")
    yield j
    j.schliessen()


@pytest.fixture
def ablage(tmp_path, monkeypatch):
    """Ablage im Testordner statt im echten Betriebsbereich."""
    basis = tmp_path / "betrieb" / ps.ABLAGE
    monkeypatch.setattr(ps, "ablageordner", lambda tag: basis / str(pd.Timestamp(tag).date()))
    yield basis
    for p in basis.rglob("*"):                               # Schreibschutz für das Aufräumen lösen
        os.chmod(p, stat.S_IWRITE | stat.S_IREAD)


def kurse_mit_folgetag(symbol, start, ende):
    """Cache-Attrappe, die schon den Folgetag enthält (wie bei einem nachgeholten Lauf am 05.01.)."""
    tage = pd.bdate_range(pd.Timestamp(start), pd.Timestamp(FOLGETAG))
    c = 100 + np.arange(len(tage), dtype=float)
    return pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1.0, "dividende": 0.0, "split": 0.0}, index=tage)


def bewertung(tag=STICHTAG):
    t = pd.Timestamp(tag)
    return pd.DataFrame({
        "firma": [1, 2, 3, 4], "symbol": ["AAA", "BBB", "CCC", None], "sic": [2000, 3000, 4000, 5000],
        "schluss_usd": 10.0, "kursdatum": [t, t, pd.Timestamp(FOLGETAG), t],
        "bekannt_ab": [t - pd.Timedelta(days=40), pd.Timestamp(FOLGETAG), t - pd.Timedelta(days=10), None],
        "piotroski_filter": [7.0, 6.0, 5.0, np.nan], "accruals": 0.01, "ep": 0.05, "ebit_ev": 0.06, "marktwert_usd": 1e9,
        "ausgeschlossen": [False, False, True, False], "gruende": [[], [], ["Piotroski ≤ 3"], []],
        "piotroski_signale": [{"roa": 1}, {}, {}, {}]})


def universum():
    return pd.DataFrame({
        "ticker": ["AAA", "BBB", "CCC", "NEU", "ALT"], "name": list("abcde"),
        "von": pd.to_datetime(["2010-01-01", "2012-01-01", None, "2027-01-05", "2010-01-01"]),
        "bis": pd.to_datetime([None, "2027-01-05", None, None, "2026-12-01"]),
        "cik": pd.array([1, 2, 3, 9, 8], dtype="Int64"), "grund_abgang": [None, "Übernahme", None, None, "Abgang"],
        "vorgaenger_ciks": [[], [7], [], [], []]}), {"stand": "Wikipedia 2027-01-04"}


def schritt(journal, erg, nyse, jetzt, **kw):
    kw.setdefault("bewertung_fn", lambda t: (bewertung(), {}, []))
    kw.setdefault("kurse_quelle", kurse_mit_folgetag)
    kw.setdefault("universum_quelle", universum)
    with betriebsmodus("Test", protokoll=journal.datei.parent / "freigaben.log"):   # nie ins echte Protokoll
        ps.im_tageslauf(journal, erg, nyse, jetzt, betrieb=BETRIEB, git=GIT, **kw)


# --- Stichtag und Fenster --------------------------------------------------------------------------------------
def test_stichtag_monatlich_quartal_wie_buch_a():
    ab = date(2027, 1, 4)
    assert ps.faelliger_stichtag(date(2027, 1, 4), ab) == date(2027, 1, 4)     # erster NYSE-Handelstag 2027
    assert ps.faelliger_stichtag(date(2027, 1, 5), ab) is None
    assert ps.faelliger_stichtag(date(2026, 12, 1), ab) is None                # vor dem ersten Stichtag
    assert ps.faelliger_stichtag(date(2027, 2, 1), ab) == date(2027, 2, 1)     # monatlich (Nachtrag 15.12.2026)
    assert ps.faelliger_stichtag(date(2027, 5, 3), ab) == date(2027, 5, 3)     # 01./02.05.2027 Wochenende
    assert ps.monatsbeginn_stichtag(date(2027, 1, 20)) == date(2027, 1, 4)      # 01.01. Feiertag, 02./03.01. Wochenende
    assert ps.ist_quartalsstichtag(date(2027, 1, 4)) and ps.ist_quartalsstichtag(date(2027, 4, 1))
    assert not ps.ist_quartalsstichtag(date(2027, 2, 1)) and not ps.ist_quartalsstichtag(date(2027, 5, 3))


@pytest.mark.parametrize("jetzt, faellig", [
    (datetime(2027, 1, 4, 19, 0, tzinfo=BERLIN), None),               # NYSE noch offen → letzte Sitzung 31.12.2026
    (datetime(2027, 1, 4, 22, 30, tzinfo=BERLIN), STICHTAG),          # nach dem NYSE-Schluss am Stichtag
    (datetime(2027, 1, 5, 21, 0, tzinfo=BERLIN), STICHTAG),           # Folgetag vor dem NYSE-Schluss: noch im Fenster
    (datetime(2027, 1, 5, 22, 30, tzinfo=BERLIN), None),              # Fenster zu
])
def test_fenster_bis_zum_naechsten_nyse_schluss(jetzt, faellig):
    assert ps.faelliger_stichtag(letzte_abgeschlossene_sitzung("nyse", jetzt), date(2027, 1, 4)) == faellig


# --- Abschneiden, Manifest -------------------------------------------------------------------------------------
def test_nachgeholt_am_folgetag_cache_mit_folgetag_wird_hart_abgeschnitten(journal, ablage):
    journal.ereignis("tageslauf", "0 Vorschläge; Xetra 04.01.2027, NYSE 04.01.2027", jetzt=datetime(2027, 1, 4, 22, 40))
    erg = Erg()
    schritt(journal, erg, STICHTAG, datetime(2027, 1, 5, 21, 0, tzinfo=BERLIN))
    assert erg.sofort == [], erg.sofort
    manifest, teile = ps.lesen(ablage / "2027-01-04")
    assert manifest["vermerk"] == "nachgeholt"
    assert manifest["abschneidepunkt"]["stichtag"] == "2027-01-04"
    k = teile["kurse.parquet"]
    assert pd.to_datetime(k["datum"]).max() == pd.Timestamp(STICHTAG)           # kein Schluss vom 05.01.
    assert manifest["zaehlung"]["kurse"]["entfernt_nach_stichtag"] == 1          # nur AAA (BBB, CCC fallen aus der Bewertung)
    assert pd.to_datetime(k["datum"]).min() >= pd.Timestamp("2025-01-04")        # 24 Monate
    b = teile["bewertung.parquet"]
    assert sorted(b["firma"]) == [1, 4]                    # BBB: bekannt_ab 05.01., CCC: Kursdatum 05.01. → entfernt
    assert manifest["zaehlung"]["bewertung"]["entfernt_bekannt_ab_nach_stichtag"] == 1
    assert manifest["zaehlung"]["bewertung"]["entfernt_kursdatum_nach_stichtag"] == 1
    assert json.loads(b.loc[b["firma"] == 1, "piotroski_signale"].iloc[0]) == {"roa": 1}   # Dict als JSON-Text
    u = teile["universum.parquet"]
    assert sorted(u["ticker"]) == ["AAA", "BBB", "CCC"]    # NEU tritt erst am 05.01. ein, ALT ist schon draußen
    bbb = u[u["ticker"] == "BBB"].iloc[0]
    assert pd.isna(bbb["bis"]) and pd.isna(bbb["grund_abgang"])                   # Austritt am 05.01. war unbekannt
    assert manifest["zaehlung"]["universum"]["austritt_nach_stichtag_geleert"] == 1
    assert manifest["git"] == GIT and "sec" in manifest["quellen"]
    assert any("(nachgeholt)" in z for z in erg.prognose)


def test_regulaer_im_ersten_lauf_und_meldezeile(journal, ablage):
    erg = Erg()
    schritt(journal, erg, STICHTAG, datetime(2027, 1, 4, 22, 30, tzinfo=BERLIN))
    m = json.loads((ablage / "2027-01-04" / ps.MANIFEST).read_text(encoding="utf-8"))
    assert m["vermerk"] == "regulär" and m["quartalsstichtag"] is True
    assert erg.prognose and erg.prognose[0].startswith("Prognose-Schnappschuss 04.01.2027 (regulär): 2 Titel bewertet, 1 Kursreihen")
    assert set(m["dateien"]) == set(ps.DATEIEN) and all(len(d["sha256"]) == 64 for d in m["dateien"].values())


def test_nicht_quartalsmonat_rechnet_bewertung_selbst(journal, ablage):
    """Februar 2027: Monatsstichtag 01.02., kein Quartalsstichtag; ohne Bewertung der Bücher ruft der Schritt bewertung_am selbst."""
    feb = date(2027, 2, 1)
    gerufen = []

    def bewertung_am(t):
        gerufen.append(t)
        b = bewertung(feb)
        b["kursdatum"], b["bekannt_ab"] = pd.Timestamp(feb), pd.Timestamp("2026-11-01")
        return b, {}, []

    def kurse_feb(symbol, start, ende):
        tage = pd.bdate_range(pd.Timestamp(start), pd.Timestamp("2027-02-02"))           # Cache mit Folgetag
        c = 50 + np.arange(len(tage), dtype=float)
        return pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1.0, "dividende": 0.0, "split": 0.0}, index=tage)
    erg = Erg()
    schritt(journal, erg, feb, datetime(2027, 2, 1, 22, 30, tzinfo=BERLIN), bewertung_roh=None, bewertung_fn=bewertung_am,
            kurse_quelle=kurse_feb)
    assert erg.sofort == [], erg.sofort
    assert gerufen == [pd.Timestamp(feb)]
    manifest, teile = ps.lesen(ablage / "2027-02-01")
    assert manifest["quartalsstichtag"] is False and manifest["vermerk"] == "regulär"
    assert pd.to_datetime(teile["kurse.parquet"]["datum"]).max() == pd.Timestamp(feb)
    assert manifest["kursfenster"]["von"] == "2025-02-01"
    assert len(teile["bewertung.parquet"]) == 4
    assert any("Prognose-Schnappschuss 01.02.2027 (regulär)" in z for z in erg.prognose)


def test_schreibschutz_im_echten_betrieb(journal, ablage):
    schritt(journal, Erg(), STICHTAG, datetime(2027, 1, 4, 22, 30, tzinfo=BERLIN))
    for p in (ablage / "2027-01-04").iterdir():
        assert not os.access(p, os.W_OK)


# --- Unveränderlich, Prüfsummen --------------------------------------------------------------------------------
def test_zweiter_lauf_schreibt_nichts(journal, ablage):
    schritt(journal, Erg(), STICHTAG, datetime(2027, 1, 4, 22, 30, tzinfo=BERLIN))
    vorher = {p.name: (p.stat().st_mtime_ns, ps.sha256(p)) for p in (ablage / "2027-01-04").iterdir()}
    erg = Erg()
    schritt(journal, erg, STICHTAG, datetime(2027, 1, 5, 20, 0, tzinfo=BERLIN))
    assert erg.sofort == [] and "liegt bereits vor" in erg.prognose[0] and "Prüfsummen ok" in erg.prognose[0]
    assert {p.name: (p.stat().st_mtime_ns, ps.sha256(p)) for p in (ablage / "2027-01-04").iterdir()} == vorher
    with pytest.raises(ps.SchnappschussVorhanden):
        ps.schreiben(ablage / "2027-01-04", {"x.parquet": pd.DataFrame({"a": [1]})}, {}, schreibschutz=False)


def test_beschaedigter_schnappschuss_wird_laut_gemeldet(journal, ablage):
    schritt(journal, Erg(), STICHTAG, datetime(2027, 1, 4, 22, 30, tzinfo=BERLIN))
    p = ablage / "2027-01-04" / "kurse.parquet"
    os.chmod(p, stat.S_IWRITE | stat.S_IREAD)
    p.write_bytes(p.read_bytes() + b"x")
    assert ps.pruefen(ablage / "2027-01-04") == ["kurse.parquet: Prüfsumme weicht ab"]
    erg = Erg()
    schritt(journal, erg, STICHTAG, datetime(2027, 1, 5, 20, 0, tzinfo=BERLIN))
    assert erg.sofort and "beschädigt" in erg.sofort[0]
    with pytest.raises(ValueError, match="beschädigt"):
        ps.lesen(ablage / "2027-01-04")


# --- Ausfall -----------------------------------------------------------------------------------------------------
def test_fehler_meldet_sofort_und_neuer_versuch_ist_nachgeholt(journal, ablage):
    def kaputt(t):
        raise ConnectionError("SEC nicht erreichbar")
    erg = Erg()
    schritt(journal, erg, STICHTAG, datetime(2027, 1, 4, 22, 30, tzinfo=BERLIN), bewertung_fn=kaputt)
    assert erg.sofort and "fehlgeschlagen (ConnectionError" in erg.sofort[0] and "neuer Versuch" in erg.sofort[0]
    assert not (ablage / "2027-01-04").exists() and not list(ablage.glob("*unfertig*"))
    erg2 = Erg()
    schritt(journal, erg2, STICHTAG, datetime(2027, 1, 4, 23, 0, tzinfo=BERLIN))
    assert erg2.sofort == [] and json.loads((ablage / "2027-01-04" / ps.MANIFEST).read_text(encoding="utf-8"))["vermerk"] == "nachgeholt"


@pytest.mark.parametrize("bew, uni", [
    (pd.DataFrame(), None),                       # Bewertung leer
    (None, (pd.DataFrame(), {})),                 # Universum leer
])
def test_kein_teil_schnappschuss(journal, ablage, bew, uni):
    erg = Erg()
    kw = {}
    if bew is not None:
        kw["bewertung_fn"] = lambda t: (bew, {}, [])
    if uni is not None:
        kw["universum_quelle"] = lambda: uni
    schritt(journal, erg, STICHTAG, datetime(2027, 1, 4, 22, 30, tzinfo=BERLIN), **kw)
    assert erg.sofort and "kein Teil-Schnappschuss" in erg.sofort[0]
    assert not (ablage / "2027-01-04").exists()


def test_einzelner_titel_ohne_kurs_steht_in_der_fehlliste(journal, ablage):
    def quelle(symbol, start, ende):
        if symbol == "AAA":
            raise KeyError("kein Kurs")
        return kurse_mit_folgetag(symbol, start, ende)
    erg = Erg()
    b = bewertung()
    b["kursdatum"], b["bekannt_ab"] = pd.Timestamp(STICHTAG), pd.Timestamp("2026-06-01")
    schritt(journal, erg, STICHTAG, datetime(2027, 1, 4, 22, 30, tzinfo=BERLIN), bewertung_fn=lambda t: (b, {}, []), kurse_quelle=quelle)
    m = json.loads((ablage / "2027-01-04" / ps.MANIFEST).read_text(encoding="utf-8"))
    assert m["kurse_fehlliste"] == ["AAA: keine Kurse"] and m["quellen"]["kursfehler"] == {"AAA": "KeyError"}
    assert m["zaehlung"]["kurse"]["reihen"] == 2


def test_nach_dem_fenster_entfaellt_der_stichtag_einmal(journal, ablage):
    erg = Erg()
    schritt(journal, erg, FOLGETAG, datetime(2027, 1, 5, 22, 30, tzinfo=BERLIN))
    assert erg.sofort and "04.01.2027 entfallen" in erg.sofort[0]
    assert not (ablage / "2027-01-04").exists()
    erg2 = Erg()
    schritt(journal, erg2, date(2027, 1, 6), datetime(2027, 1, 6, 22, 30, tzinfo=BERLIN))
    assert erg2.sofort == [] and erg2.prognose == []                             # nur einmal gemeldet


def test_vor_dem_ersten_stichtag_nichts(journal, ablage):
    erg = Erg()
    schritt(journal, erg, date(2026, 12, 14), datetime(2026, 12, 15, 9, 0, tzinfo=BERLIN))
    assert erg == Erg() and not ablage.exists()


# --- Probe ---------------------------------------------------------------------------------------------------------
def test_simuliert_nur_in_der_schicht(journal, tmp_path):
    with betriebsmodus("Test", protokoll=tmp_path / "freigaben.log"):
        ziel_echt = ps.ablageordner(date(2026, 12, 14))                          # echter Betriebsbereich (nicht ersetzt)
    assert not ziel_echt.exists()
    eltern_vorher = ziel_echt.parent.exists()
    erg = Erg()
    with probe_schicht(tmp_path / "schicht"):
        schritt(journal, erg, date(2026, 12, 14), datetime(2026, 12, 15, 9, 0, tzinfo=BERLIN), simulieren=True)
    assert erg.sofort == [], erg.sofort
    assert "simuliert (Probe)" in erg.prognose[0]
    ordner = tmp_path / "schicht" / "betrieb" / ps.ABLAGE / "2026-12-14"
    assert ps.pruefen(ordner) == []
    assert all(os.access(p, os.W_OK) for p in ordner.iterdir())                  # Probe ohne Schreibschutz (Schicht wird geleert)
    assert not ziel_echt.exists() and ziel_echt.parent.exists() == eltern_vorher   # nichts im echten Betriebsbereich


def test_simulieren_ohne_schicht_wird_verweigert(journal, ablage):
    erg = Erg()
    schritt(journal, erg, date(2026, 12, 14), datetime(2026, 12, 15, 9, 0, tzinfo=BERLIN), simulieren=True)
    assert erg.sofort and "nur in der Probe" in erg.sofort[0]
    assert not ablage.exists()


# --- Tageslauf ----------------------------------------------------------------------------------------------------
def test_tageslauf_reicht_bewertung_weiter_auch_bei_stopp(tmp_path, monkeypatch):
    from tests.betrieb.test_tageslauf import BrokerAttrappe, lauf
    from tradingbot.broker.basis import Position
    from tradingbot.konfiguration import lade_konfiguration
    from tradingbot.risiko.manager import RiskManager
    from tests.betrieb.test_tageslauf import KOSTEN

    aufrufe = []
    monkeypatch.setattr(ps, "im_tageslauf", lambda journal, erg, nyse, jetzt, **kw: aufrufe.append(kw))
    j = Journal(tmp_path / "journal.sqlite")
    rm = RiskManager(lade_konfiguration("risiko"), lade_konfiguration("betrieb"), KOSTEN, tmp_path)
    try:
        e = lauf(j, rm, prognose_schnappschuss="simulieren")
        assert e.vorschlaege and len(aufrufe) == 1
        assert aufrufe[0]["bewertung_roh"] is not None and aufrufe[0]["simulieren"] is True   # Bewertung des Laufs wiederverwendet
        aufrufe.clear()
        e = lauf(j, rm, prognose_schnappschuss="simulieren", broker=BrokerAttrappe(positionen=[Position("DU1", "SPYI.DE", 3, 200.0)]))
        assert e.gestoppt and len(aufrufe) == 1 and aufrufe[0]["bewertung_roh"] is None      # auch bei gestopptem Abgleich
        aufrufe.clear()
        lauf(j, rm)                                                                        # „auto“ außerhalb des Betriebs: aus
        assert aufrufe == []
    finally:
        j.schliessen()


def test_fehler_im_schritt_stoppt_den_tageslauf_nicht(tmp_path):
    from tests.betrieb.test_tageslauf import KOSTEN, lauf
    from tradingbot.konfiguration import lade_konfiguration
    from tradingbot.risiko.manager import RiskManager

    j = Journal(tmp_path / "journal.sqlite")
    rm = RiskManager(lade_konfiguration("risiko"), lade_konfiguration("betrieb"), KOSTEN, tmp_path)
    try:
        e = lauf(j, rm, prognose_schnappschuss="simulieren")                              # ohne Schicht → Fehler im Schritt
        assert any("Prognose-Schnappschuss" in s and "fehlgeschlagen" in s for s in e.sofort)
        assert e.vorschlaege and not e.gestoppt                                            # Lauf vollständig
    finally:
        j.schliessen()


def test_kurzfassung_enthaelt_die_zeile(tmp_path):
    from tradingbot.betrieb import benachrichtigung
    from tradingbot.betrieb.tageslauf import Laufergebnis
    from tradingbot.konfiguration import lade_konfiguration

    j = Journal(tmp_path / "journal.sqlite")
    try:
        erg = Laufergebnis(datetime(2027, 1, 4, 22, 30, tzinfo=BERLIN))
        erg.prognose = ["Prognose-Schnappschuss 04.01.2027 (regulär): 2 Titel bewertet"]
        assert "Prognose-Schnappschuss 04.01.2027 (regulär)" in benachrichtigung.kurzfassung(erg, j, lade_konfiguration("betrieb"))
    finally:
        j.schliessen()
