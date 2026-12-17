"""SEC-Lücke A2, Schritt 3 (Jakob 03.12.2026): Ergänzungsdatei mit Index, gemischte Sicht nur im Betrieb, Prüfregel
P1/P2, Ergänzung einer CIK in einem Zug, „eigene companyfacts“ = alle CIKs der Firma, Schutz des Backtests."""
from __future__ import annotations

import gzip
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from tradingbot.backtest.tresor import betriebsmodus
from tradingbot.betrieb import secergaenzung as se
from tradingbot.betrieb.speicher import BetriebsbereichGesperrt
from tradingbot.daten.abruf import DatenFehler
from tradingbot.daten.cache import ParquetCache
from tradingbot.daten.sec import lade_erstmeldungen
from tradingbot.daten.xbrl_instanz import genutzte_begriffe
from tradingbot.konfiguration import lade_konfiguration
from tests.betrieb.test_secergaenzung import DTE_KANDIDAT, _client, _dte_sec, _jetzt

DTE = 936340
DTE_ACCN = DTE_KANDIDAT.accn
ABGERUFEN = datetime(2026, 12, 5, 8, 0, tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def begriffe():
    return genutzte_begriffe(lade_konfiguration("fundamental"))


def _fakt(accn, val, *, start="2023-01-01", end="2023-12-31", filed="2024-02-10", form="10-K"):
    return {"start": start, "end": end, "val": val, "filed": filed, "form": form, "accn": accn, "fy": 2023, "fp": "FY",
            "frame": None}


def _roh(*fakten, konzept="NetIncomeLoss"):
    return {"entityName": "Test", "facts": {"us-gaap": {konzept: {"units": {"USD": list(fakten)}}}}}


def _ergaenzung(*fakten, accn=("0000000001-24-000002",)):
    return {"cik": 1, "facts": _roh(*fakten)["facts"], "einreichungen": {a: {"quelle": se.QUELLE} for a in accn}}


# --- gemischte Sicht -----------------------------------------------------------------------------------------------
def test_gemischt_ergaenzung_gilt_fuer_ihre_accn_uebrige_begriffe_bleiben():
    b = frozenset({"us-gaap:NetIncomeLoss"})
    roh = {"facts": {"us-gaap": {
        "NetIncomeLoss": {"units": {"USD": [_fakt("A-1", 1), _fakt("E-1", 2)]}},
        "Goodwill": {"units": {"USD": [_fakt("E-1", 3)]}}}}}             # nicht genutzt: bleibt, auch mit accn E-1
    erg = _ergaenzung(_fakt("E-1", 5), accn=("E-1",))
    vorher = json.dumps(roh, sort_keys=True)
    sicht = se.gemischt(roh, erg, begriffe=b)
    werte = [(w["accn"], w["val"]) for w in sicht["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"]]
    assert werte == [("A-1", 1), ("E-1", 5)]                              # SEC-Zeile derselben accn nur verglichen, nicht gelesen
    assert sicht["facts"]["us-gaap"]["Goodwill"]["units"]["USD"][0]["val"] == 3
    assert json.dumps(roh, sort_keys=True) == vorher                      # Eingaben unverändert
    assert se.gemischt(roh, None) is roh and se.gemischt(None, erg, begriffe=b)["facts"]["us-gaap"]


def test_fakten_als_companyfacts_rundreise(begriffe, tmp_path):
    from tradingbot.daten.sec import fakten_tabelle
    from tradingbot.daten.xbrl_instanz import fakten_aus_instanz
    from tests.betrieb.test_secergaenzung import DTE_JULI

    t = fakten_aus_instanz(DTE_JULI, DTE, begriffe, filed="2026-07-28", form="10-Q", accn=DTE_ACCN).fakten
    with betriebsmodus("Test", protokoll=tmp_path / "log"):
        zurueck = fakten_tabelle({"facts": se.fakten_als_companyfacts(t)})
    schluessel = ["taxonomie", "konzept", "einheit", "start", "ende", "wert", "accn"]
    def norm(f):
        f = f[schluessel].copy()
        f["wert"] = f["wert"].astype(float)
        return f.astype(str).sort_values(schluessel).reset_index(drop=True)

    pd.testing.assert_frame_equal(norm(t), norm(zurueck))


# --- Ablage, Index, P1 ---------------------------------------------------------------------------------------------
def test_index_macht_sichtbar_und_prueft_sha(tmp_path):
    assert se.ergaenzung_lesen(1, tmp_path) is None and se.index_lesen(tmp_path) == {}
    (tmp_path / "CIK0000000001.json.gz").write_bytes(gzip.compress(b"{}"))          # Datei ohne Index: nicht sichtbar
    assert se.ergaenzung_lesen(1, tmp_path) is None
    erg = _ergaenzung(_fakt("0000000001-24-000002", 5))
    sha = se.ergaenzung_schreiben(1, erg, wurzel=tmp_path, jetzt=_jetzt)
    assert se.ergaenzung_sha(1, tmp_path) == sha and se.ergaenzung_lesen(1, tmp_path) == erg
    assert se.index_lesen(tmp_path)["0000000001"]["accn"] == ["0000000001-24-000002"]
    (tmp_path / "CIK0000000001.json.gz").write_bytes(gzip.compress(b'{"cik": 1}'))
    with pytest.raises(DatenFehler, match="Ablage verändert"):
        se.ergaenzung_lesen(1, tmp_path)


def test_ablage_ausserhalb_des_betriebsmodus_gesperrt():
    with pytest.raises(BetriebsbereichGesperrt):
        se.ergaenzung_wurzel()


def test_p1_nur_fortschreiben():
    alt = _ergaenzung(_fakt("E-1", 5), accn=("E-1",))
    neu = {**alt, "facts": se._anhaengen(alt["facts"], _roh(_fakt("E-2", 6))["facts"]),
           "einreichungen": {**alt["einreichungen"], "E-2": {"quelle": se.QUELLE}}}
    assert se.pruefe_p1(None, alt) == (True, "neu angelegt")
    assert se.pruefe_p1(alt, neu) == (True, "fortgeschrieben")
    geaendert = {**neu, "facts": _roh(_fakt("E-1", 7), _fakt("E-2", 6))["facts"]}
    assert se.pruefe_p1(alt, geaendert)[0] is False
    ohne = {**neu, "einreichungen": {"E-2": {"quelle": se.QUELLE}}}
    assert "E-1" in se.pruefe_p1(alt, ohne)[1]


# --- Ergänzung einer CIK in einem Zug ------------------------------------------------------------------------------
def _beleg(accn):
    return ("2026-07-28", "10-Q") if accn == DTE_ACCN else None


def _ergaenzen(tmp_path, roh, begriffe, sec=None, kandidaten=(DTE_KANDIDAT,)):
    with betriebsmodus("Test", protokoll=tmp_path / "log"):
        return se.ergaenze_cik(DTE, list(kandidaten), client=_client(sec or _dte_sec()), roh=roh, abgerufen=ABGERUFEN,
                               einreichung=_beleg, begriffe=begriffe, jetzt=_jetzt, wurzel=tmp_path / "erg",
                               instanzen=tmp_path / "inst")


def test_ergaenze_cik_dte_juli_und_zweiter_lauf_unveraendert(tmp_path, begriffe):
    roh = _roh(_fakt("0000936340-26-000010", 1_000, start="2025-01-01", end="2025-12-31", filed="2026-02-10"))
    e = _ergaenzen(tmp_path, roh, begriffe)
    assert e["ergaenzung"] == se.UEBERNOMMEN and e["ergaenzt"] == [DTE_ACCN] and "P2:" in e["text"]
    erg = se.ergaenzung_lesen(DTE, tmp_path / "erg")
    angaben = erg["einreichungen"][DTE_ACCN]
    assert angaben["quelle"] == "XBRL-Instanz" and angaben["filed"] == "2026-07-28" and len(angaben["instanz_sha256"]) == 64
    assert angaben["bestaetigung"] == {"sec_nachlieferung": None, "fsds": None}
    halbjahr = [w for w in erg["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"]
                if w.get("start") == "2026-01-01" and w["end"] == "2026-06-30"]
    assert [w["val"] for w in halbjahr] == [529_000_000]                 # Fixpunkt aus Schritt 1
    sec = _dte_sec()
    zweiter = _ergaenzen(tmp_path, roh, begriffe, sec=sec)
    assert zweiter["ergaenzung"] == se.UNVERAENDERT and sec.aufrufe == []    # schon ergänzt: nie neu gelesen (P1)
    assert se.ergaenzung_lesen(DTE, tmp_path / "erg") == erg


# --- Präzisierung P2 (Jakob 17.12.2026): nur Fakten, deren Schlüssel in companyfacts fehlt -------------------------
def test_nur_neue_fakten_schluessel_mit_start_und_ende():
    t = pd.DataFrame({"taxonomie": ["us-gaap", "us-gaap", "dei"], "konzept": ["NetIncomeLoss", "Assets", "EntityCommonStockSharesOutstanding"],
                      "einheit": ["USD", "USD", "shares"], "start": pd.to_datetime(["2026-01-01", None, None]),
                      "ende": pd.to_datetime(["2026-06-30", "2026-06-30", "2026-07-20"]), "wert": [1.0, 2.0, 3.0]})
    vorhanden = se.schluessel_der_companyfacts(_roh(_fakt("X", 9, start="2026-01-01", end="2026-06-30")))
    assert vorhanden == {("us-gaap", "NetIncomeLoss", "USD", "2026-01-01", "2026-06-30")}
    neu, weg = se.nur_neue_fakten(t, vorhanden)
    assert weg == 1 and list(neu["konzept"]) == ["Assets", "EntityCommonStockSharesOutstanding"]
    stichtag = {"us-gaap": {"Assets": {"units": {"USD": [{"end": "2026-06-30", "val": 5, "accn": "Y"}]}}}}
    assert se.schluessel_der_companyfacts({"facts": stichtag}) == {("us-gaap", "Assets", "USD", "", "2026-06-30")}


@pytest.mark.parametrize("form", ["10-Q", "DEF 14A"])
def test_spaetere_einreichung_schon_da_nur_neue_schluessel(tmp_path, begriffe, form):
    """Konfliktfall (ConEd/Edison) und Clorox-Muster (Schlüssel nur über DEF 14A): Die spätere Einreichung führt den
    Halbjahreswert schon. Ohne Präzisierung würde die frühere Ergänzung die Erstmeldung ändern (P2 verletzt); mit ihr wird
    genau dieser Fakt weggelassen, der Rest ergänzt, die vorhandene Erstmeldung bleibt."""
    from tradingbot.daten.sec import erstmeldungen, fakten_tabelle

    spaeter = "0000936340-26-000169"
    roh = _roh(_fakt(spaeter, 529_000_000, start="2026-01-01", end="2026-06-30", filed="2026-11-05", form=form))
    e = _ergaenzen(tmp_path, roh, begriffe)
    assert e["ergaenzung"] == se.UEBERNOMMEN and e["ergaenzt"] == [DTE_ACCN]
    erg = se.ergaenzung_lesen(DTE, tmp_path / "erg")
    halbjahr = [w for w in erg["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"]
                if w.get("start") == "2026-01-01" and w["end"] == "2026-06-30"]
    assert halbjahr == [] and erg["einreichungen"][DTE_ACCN]["zeilen_vorhanden"] == 1
    with betriebsmodus("Test", protokoll=tmp_path / "log"):              # außerhalb kappt fakten_tabelle bei 2024
        erst = erstmeldungen(fakten_tabelle(se.gemischt(roh, erg, begriffe=begriffe)))
    z = erst[(erst["konzept"] == "NetIncomeLoss") & (erst["start"] == "2026-01-01") & (erst["ende"] == "2026-06-30")]
    assert list(z["accn"]) == [spaeter]                                   # Erstmeldung unverändert, späteres filed


def test_keine_neuen_fakten_keine_ergaenzung(tmp_path, begriffe):
    erste = _ergaenzen(tmp_path / "a", _roh(), begriffe)
    assert erste["ergaenzung"] == se.UEBERNOMMEN
    alles = se.ergaenzung_lesen(DTE, tmp_path / "a" / "erg")["facts"]
    anders = {t: {k: {"units": {u: [{**w, "accn": "0000936340-26-000169", "filed": "2026-11-05"} for w in ws]
                                for u, ws in i["units"].items()}} for k, i in ks.items()} for t, ks in alles.items()}
    e = _ergaenzen(tmp_path / "b", {"entityName": "Test", "facts": anders}, begriffe)
    assert e["ergaenzung"] == se.UNVERAENDERT and any("keine neuen Fakten" in m for m in e["meldungen"])


def test_p2_verletzt_alter_stand_nichts_geschrieben(tmp_path, begriffe):
    """Liefert die SEC dieselbe accn mit anderem Wert, fiele die bisherige Erstmeldung aus der Sicht: P2 verletzt."""
    roh = _roh(_fakt(DTE_ACCN, 1, start="2026-01-01", end="2026-06-30", filed="2026-07-28", form="10-Q"))
    e = _ergaenzen(tmp_path, roh, begriffe)
    assert e["ergaenzung"] == se.ALTER_STAND and e["text"].startswith("P2 verletzt")
    assert not (tmp_path / "erg").exists() or se.index_lesen(tmp_path / "erg") == {}


def test_ohne_beleg_p2_verletzt(tmp_path, begriffe):
    """filed vor der Grenze (Abruf minus 3 Tage) ohne Beleg in den submissions: P2 verletzt."""
    with betriebsmodus("Test", protokoll=tmp_path / "log"):
        e = se.ergaenze_cik(DTE, [DTE_KANDIDAT], client=_client(_dte_sec()), roh=_roh(), abgerufen=ABGERUFEN,
                            einreichung=lambda accn: None, begriffe=begriffe, jetzt=_jetzt, wurzel=tmp_path / "erg",
                            instanzen=tmp_path / "inst")
    assert e["ergaenzung"] == se.ALTER_STAND and "ohne Beleg" in e["text"]


def test_vorpruefung_gescheitert_keine_ergaenzung(tmp_path, begriffe):
    from dataclasses import replace

    falsch = replace(DTE_KANDIDAT, cik=28385)                            # Tochter-CIK: Vorprüfung scheitert
    sec = _dte_sec(ordner="https://www.sec.gov/Archives/edgar/data/28385/000093634026000146")
    with betriebsmodus("Test", protokoll=tmp_path / "log"):
        e = se.ergaenze_cik(28385, [falsch], client=_client(sec), roh=_roh(), abgerufen=ABGERUFEN, einreichung=_beleg,
                            begriffe=begriffe, jetzt=_jetzt, wurzel=tmp_path / "erg", instanzen=tmp_path / "inst")
    assert e["ergaenzung"] == se.UNVERAENDERT and e["meldungen"]


# --- alle CIKs der Firma ---------------------------------------------------------------------------------------------
def test_ciks_der_firmen_und_accn_der_firma():
    u = pd.DataFrame({"cik": [100, 200], "vorgaenger_ciks": [[101, 102], []], "von": pd.to_datetime(["2020-01-01"] * 2),
                      "bis": [pd.NaT, pd.NaT]})
    gruppen = se.ciks_der_firmen(u, "2026-12-05")
    assert gruppen[101] == gruppen[100] == frozenset({100, 101, 102}) and gruppen[200] == frozenset({200})
    # aus Parquet kommen numpy-Arrays (auch leere) und None (Lauf C2 am 17.12.2026)
    import numpy as np
    u2 = u.assign(vorgaenger_ciks=[np.array([101, 102]), np.array([], dtype="int64")])
    u2 = pd.concat([u2, pd.DataFrame({"cik": [300], "vorgaenger_ciks": [None], "von": pd.to_datetime(["2020-01-01"]),
                                      "bis": [pd.NaT]})], ignore_index=True)
    assert se.ciks_der_firmen(u2, "2026-12-05") == {**gruppen, 300: frozenset({300})}

    class C:
        def companyfacts_aus_cache(self, cik):
            return ({100: _roh(_fakt("A", 1)), 101: _roh(_fakt("B", 1))}.get(cik), None)

    assert se.accn_der_firma({100, 101, 102}, C()) == {"A", "B"}


# --- Lader: gemischte Sicht nur im Betrieb (Schutz des Backtests) -----------------------------------------------------
class _CF:
    def __init__(self, roh):
        self.roh = roh

    def companyfacts(self, cik):
        return self.roh, ABGERUFEN

    def companyfacts_aus_cache(self, cik):
        return self.roh, ABGERUFEN


ROH = _roh(_fakt("0000000001-24-000001", 100))
ERG = _ergaenzung(_fakt("0000000001-24-000002", 50, start="2024-01-01", end="2024-06-30", filed="2024-08-01", form="10-Q"))


@pytest.fixture
def ergaenzung_da(monkeypatch):
    aufrufe = []
    monkeypatch.setattr(se, "ergaenzung_sha", lambda cik, wurzel=None: aufrufe.append(cik) or "a" * 64)
    monkeypatch.setattr(se, "ergaenzung_lesen", lambda cik, wurzel=None: ERG)
    monkeypatch.setattr(se, "sicht_offen", lambda wurzel=None: True)     # scharf (Schritt 9); Schatten: eigene Tests
    return aufrufe


def test_entwicklung_liest_keine_ergaenzung_und_schreibt_keine_meta(tmp_path, ergaenzung_da):
    cache = ParquetCache(tmp_path / "cache")
    t = lade_erstmeldungen(1, client=_CF(ROH), cache=cache)
    assert ergaenzung_da == []                                            # nicht einmal der Index wird gelesen
    assert set(t["accn"]) == {"0000000001-24-000001"}
    assert "ergaenzung_sha" not in cache.lesen("sec_erstmeldungen", "0000000001")[1]


def test_betrieb_gemischte_sicht_mit_meta_und_cache_je_stand(tmp_path, ergaenzung_da, monkeypatch):
    cache = ParquetCache(tmp_path / "cache")
    lade_erstmeldungen(1, client=_CF(ROH), cache=cache)                  # alter Cache ohne Schlüssel (vor Schritt 3)
    with betriebsmodus("Test", protokoll=tmp_path / "log"):
        t = lade_erstmeldungen(1, client=_CF(ROH), cache=cache)
    assert set(t["accn"]) == {"0000000001-24-000001", "0000000001-24-000002"}
    meta = cache.lesen("sec_erstmeldungen", "0000000001")[1]
    assert meta["ergaenzung_sha"] == "a" * 64 and "Ergänzung" in meta["quelle"]
    monkeypatch.setattr(se, "ergaenzung_sha", lambda cik, wurzel=None: None)    # ohne Ergänzung: wieder reine companyfacts
    with betriebsmodus("Test", protokoll=tmp_path / "log"):
        t = lade_erstmeldungen(1, client=_CF(ROH), cache=cache)
    assert set(t["accn"]) == {"0000000001-24-000001"} and "ergaenzung_sha" not in cache.lesen("sec_erstmeldungen", "0000000001")[1]


def test_bestehender_cache_ohne_ergaenzung_bleibt_gueltig(tmp_path, monkeypatch):
    """Fehlender Schlüssel `ergaenzung_sha` gilt als None: ohne Ergänzung wird nichts neu gebaut."""
    cache = ParquetCache(tmp_path / "cache")
    lade_erstmeldungen(1, client=_CF(ROH), cache=cache)
    monkeypatch.setattr("tradingbot.daten.sec.erstmeldungen", lambda *a: pytest.fail("neu gebaut"))
    with betriebsmodus("Test", protokoll=tmp_path / "log"):
        monkeypatch.setattr(se, "ergaenzung_sha", lambda cik, wurzel=None: None)
        lade_erstmeldungen(1, client=_CF(ROH), cache=cache)


def test_aktienfakten_gemischt_nur_im_betrieb(tmp_path, monkeypatch):
    from tradingbot.engines.fundamental.aktienzahl import lade_aktienfakten

    fakt = {"end": "2024-06-30", "val": 7, "filed": "2024-08-01", "form": "10-Q", "accn": "0000000001-24-000002", "fy": 2024,
            "fp": "Q2", "frame": None, "start": "2024-04-01"}
    erg = {"cik": 1, "facts": {"us-gaap": {"WeightedAverageNumberOfDilutedSharesOutstanding": {"units": {"shares": [fakt]}}}},
           "einreichungen": {"0000000001-24-000002": {"quelle": se.QUELLE}}}
    monkeypatch.setattr(se, "ergaenzung_sha", lambda cik, wurzel=None: "b" * 64)
    monkeypatch.setattr(se, "ergaenzung_lesen", lambda cik, wurzel=None: erg)
    monkeypatch.setattr(se, "sicht_offen", lambda wurzel=None: True)
    cache = ParquetCache(tmp_path / "cache")
    ohne = lade_aktienfakten([1], cache=cache, client=_CF(ROH), mit_quartalen=True)
    assert "ergaenzung_sha" not in cache.lesen("sec_aktienfakten_quartale", "0000000001")[1]
    with betriebsmodus("Test", protokoll=tmp_path / "log"):
        mit = lade_aktienfakten([1], cache=cache, client=_CF(ROH), mit_quartalen=True)
    assert cache.lesen("sec_aktienfakten_quartale", "0000000001")[1]["ergaenzung_sha"] == "b" * 64
    assert len(mit) >= len(ohne)


def test_tabellen_neu_bauen_alle_drei_tabellen_mit_ergaenzung(tmp_path, ergaenzung_da, monkeypatch):
    """Schritt 6 (17.12.2026): Erstmeldungen, Aktienfakten Jahr und Quartale – alle mit dem Stand der Ergänzung, über den
    übergebenen Client (ohne Netz, ohne fremden Cache)."""
    cache = ParquetCache(tmp_path / "cache")
    monkeypatch.setattr("tradingbot.daten.sec.sec_cache", lambda: cache)
    with betriebsmodus("Test", protokoll=tmp_path / "log"):
        se.tabellen_neu_bauen(1, _CF(ROH))
    for bereich in ("sec_erstmeldungen", "sec_aktienfakten", "sec_aktienfakten_quartale"):
        tabelle, meta = cache.lesen(bereich, "0000000001")
        assert tabelle is not None and meta["ergaenzung_sha"] == "a" * 64, bereich


# --- Vergleichswerkzeug ----------------------------------------------------------------------------------------------
def test_bewertung_vergleich_index_fehlte_bei_der_referenz(tmp_path):
    pfad = Path(__file__).resolve().parents[2] / "tools" / "bewertung_vergleich.py"
    spec = importlib.util.spec_from_file_location("werkzeug_bv_schritt3", pfad)
    bv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bv)
    assert bv.ERGAENZUNG_INDEX == "betrieb/cache/sec/ergaenzung/INDEX.json"
    assert bv.ergaenzung_fehlend(False, tmp_path) == [bv.ERGAENZUNG_INDEX]
    assert bv.ergaenzung_fehlend(True, tmp_path) == [bv.ERGAENZUNG_INDEX]          # echter Betrieb noch ohne Ergänzung
    (tmp_path / bv.ERGAENZUNG_INDEX).parent.mkdir(parents=True)
    (tmp_path / bv.ERGAENZUNG_INDEX).write_text("{}")
    assert bv.ergaenzung_fehlend(False, tmp_path) == [bv.ERGAENZUNG_INDEX]
    assert bv.ergaenzung_fehlend(True, tmp_path) == []
