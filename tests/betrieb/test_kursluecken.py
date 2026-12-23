"""Fehlende Schlusskurse (Jakob 22.12.2026; betrieb/kursluecken.py, daten/kurse.py): NaN am letzten Tag, Lücke mitten in der
Reihe, Nachlieferung, nur betroffene Bücher, Stop nach einem Kauf, pausierte Bücher, Monatsschluss, Meldung nur einmal."""
import importlib.util
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

import tradingbot.betrieb.speicher as speicher
import tradingbot.daten.cache as cache_modul
import tradingbot.daten.kurse as kurse
from tradingbot.backtest.tresor import betriebsmodus
from tradingbot.betrieb import kursluecken
from tradingbot.betrieb.ansicht import rendite_spyi
from tradingbot.betrieb.kalender import fehlende_handelstage, pruefe_tageskurse
from tradingbot.daten.cache import ParquetCache

from tests.betrieb.test_regimebuch import Makro, daten, kursreihe
from tests.betrieb.test_tageslauf import kurse_attrappe, lauf, umgebung  # noqa: F401 (Fixture)
from tests.betrieb.test_zustand_leeres_buch import _buch_durch_stops_leeren, _kaeufe, _senden

_spec = importlib.util.spec_from_file_location("daten_conftest_luecken", Path(__file__).resolve().parents[1] / "daten" / "conftest.py")
_hilfen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_hilfen)

BERLIN = ZoneInfo("Europe/Berlin")
T = pd.Timestamp


def _abend(tag: str) -> datetime:
    return datetime(*map(int, tag.split("-")), 23, 30, tzinfo=BERLIN)


def mit_luecke(basis, luecken: dict[str, list[str]], *, zeile_fehlt=False, ohne_eroeffnung=False):
    """Kurse der Attrappe mit Tagen ohne Schluss: Close NaN (wie Yahoo am 21.12.2026) oder die ganze Zeile fehlt."""
    def laden(ticker, bis, art):
        k = basis(ticker, bis, art)
        tage = [T(d) for d in luecken.get(ticker, []) if T(d) in k.index]
        if tage and zeile_fehlt:
            return k.drop(tage)
        if tage:
            k = k.copy()
            k.loc[tage, "close"] = np.nan
            if ohne_eroeffnung:
                k.loc[tage, "open"] = np.nan
        return k
    return laden


def _buecher(e):
    return {bv.vorschlag.buch for bv, _ in e.vorschlaege}


def _werte(j, tag):
    return {z["buch"]: z["wert"] for z in j.db.execute("SELECT buch, wert FROM buchwerte WHERE tag=?", (tag,))}


# --- Datenprüfung und Kalender -----------------------------------------------------------------------------------------
def test_tageskurse_nan_und_null_sind_ein_befund():
    k = pd.DataFrame({"close": [100.0, 101.0, np.nan]}, index=pd.to_datetime(["2026-12-17", "2026-12-18", "2026-12-21"]))
    assert "erwartet 21.12.2026" in pruefe_tageskurse(k, date(2026, 12, 21), 0.15)[0]
    assert "erwartet 21.12.2026" in pruefe_tageskurse(k.fillna(0.0), date(2026, 12, 21), 0.15)[0]
    assert pruefe_tageskurse(k.assign(close=np.nan), date(2026, 12, 21), 0.15) == ["kein gültiger Schlusskurs"]


def test_sprung_wird_gegen_den_letzten_gueltigen_schluss_geprueft():
    k = pd.DataFrame({"close": [100.0, np.nan, 80.0]}, index=pd.to_datetime(["2026-12-18", "2026-12-21", "2026-12-22"]))
    assert any("ohne Kapitalmaßnahme" in b for b in pruefe_tageskurse(k, date(2026, 12, 22), 0.15))


def test_fehlende_handelstage_kennt_feiertage_und_devisen():
    index = pd.to_datetime(["2026-12-18", "2026-12-22", "2026-12-23", "2026-12-28"])
    assert fehlende_handelstage(index, "SPYI.DE", "2026-12-01", "2026-12-28") == [date(2026, 12, 21)]          # 24./25.12. zu
    assert fehlende_handelstage(index, "AAPL", "2026-12-01", "2026-12-28") == [date(2026, 12, 21), date(2026, 12, 24)]
    assert fehlende_handelstage(index, "EURUSD=X", "2026-12-22", "2026-12-28") == [date(2026, 12, 24)]


def test_spyi_vergleich_ohne_schluss_des_stichtags():
    s = pd.Series([10.0, 11.0, np.nan], index=pd.to_datetime(["2026-12-17", "2026-12-18", "2026-12-21"]))
    einz = pd.Series({T("2026-12-17"): 500.0})
    assert rendite_spyi(s, einz, "2026-12-18") == pytest.approx(0.1)
    assert rendite_spyi(s, einz, "2026-12-21") is None


# --- Kurs-Cache ----------------------------------------------------------------------------------------------------------
@pytest.fixture
def betrieb(tmp_path, monkeypatch):
    standard = ParquetCache(tmp_path / "cache")
    monkeypatch.setattr(cache_modul, "standard_cache", lambda: standard)
    monkeypatch.setattr(kurse, "standard_cache", lambda: standard)

    def betriebspfad(relativ="", **kw):
        p = tmp_path / "betrieb" / relativ
        p.parent.mkdir(parents=True, exist_ok=True)
        return p
    monkeypatch.setattr(speicher, "betriebspfad", betriebspfad)
    monkeypatch.setattr(kurse, "LUECKE_NEU_NACH_MINUTEN", 0)
    monkeypatch.setattr(kurse, "_jetzt", lambda: UHR["jetzt"])
    with betriebsmodus("Test", protokoll=tmp_path / "log"):
        yield ParquetCache(tmp_path / "betrieb" / "cache")


def _roh(**nan):
    r = _hilfen.yahoo_rohdaten("2026-11-02", "2026-12-23")
    for tag, spalten in nan.items():
        r.loc[T(tag.replace("d", "2026-12-"), tz="Europe/Berlin"), spalten] = np.nan
    return r


ALLES = ["Open", "High", "Low", "Close"]


UHR = {}                                                     # Zeit des Abrufs; _laden stellt sie auf 22:30 Uhr am letzten Tag


def abends(bis):
    return datetime.fromisoformat(f"{bis}T21:30:00+00:00")


def _laden(roh, bis):
    UHR["jetzt"] = abends(bis)
    q = _hilfen.SimulierteQuelle(roh)
    return kurse.lade_kurse("SPYI.DE", "2026-11-02", bis, abrufer=q, heute=date.fromisoformat(bis) + pd.Timedelta(days=1)), q


def test_nan_wird_nie_gespeichert_und_ueberschreibt_keinen_gueltigen_wert(betrieb):
    gut, _ = _laden(_roh(), "2026-12-18")
    k, _ = _laden(_roh(d18=ALLES, d21=["Close"]), "2026-12-21")                   # Lage vom 22.12.2026: auch der 18.12. ist weg
    assert k.loc["2026-12-18", "close"] == gut.loc["2026-12-18", "close"]
    assert T("2026-12-21") not in k.index and k["close"].notna().all()
    assert k.attrs["ohne_schluss"]["2026-12-21"]["open"] == pytest.approx(_roh().loc[T("2026-12-21", tz="Europe/Berlin"), "Open"])
    gespeichert, meta = betrieb.lesen("kurse", "SPYI.DE")
    assert gespeichert["close"].notna().all() and T("2026-12-21") not in gespeichert.index
    assert list(meta["ohne_schluss"]) == ["2026-12-21"]


def test_luecke_wird_auch_nach_der_ueberlappung_neu_abgerufen_und_nachgeliefert(betrieb):
    _laden(_roh(d02=["Close"]), "2026-12-02")
    _laden(_roh(d02=ALLES), "2026-12-18")
    k, q = _laden(_roh(d02=ALLES), "2026-12-22")                                   # 7 Tage Überlappung reichten nicht zurück
    assert q.abrufe[0][0] == date(2026, 11, 25) and T("2026-12-02") not in k.index
    assert k.attrs["ohne_schluss"]["2026-12-02"]["open"] > 0                        # früher gelieferte Eröffnung bleibt vermerkt
    k, q = _laden(_roh(), "2026-12-22")                                            # derselbe Tag, neuer Lauf: Wert ist da
    assert len(q.abrufe) == 1 and k.loc["2026-12-02", "close"] > 0 and "ohne_schluss" not in k.attrs
    _, q = _laden(_roh(), "2026-12-22")
    assert q.abrufe == []                                                           # nichts mehr offen: kein Abruf


def test_offene_luecke_hoechstens_ein_abruf_je_lauf(betrieb, monkeypatch):
    monkeypatch.setattr(kurse, "LUECKE_NEU_NACH_MINUTEN", 5)
    _laden(_roh(d21=["Close"]), "2026-12-22")
    k, q = _laden(_roh(), "2026-12-22")
    assert q.abrufe == [] and k.attrs["ohne_schluss"] == {"2026-12-21": {}}          # am 22.12. geholt: Werte gehören nicht zum 21.12.


# --- Falsch beschriftete Yahoo-Werte (Befund und Freigabe Jakob 23.12.2026) --------------------------------------------------
@pytest.mark.parametrize("ticker, tag, letzter_gueltiger, erster_ungueltiger", [
    ("IUSA.DE", "2026-12-21", "2026-12-22T07:59:59+00:00", "2026-12-22T08:00:00+00:00"),   # 09:00 Uhr Frankfurt, Winterzeit
    ("IUSA.DE", "2026-12-23", "2026-12-28T07:59:59+00:00", "2026-12-28T08:00:00+00:00"),   # Heiligabend, Feiertage, Wochenende
    ("IUSA.DE", "2027-07-01", "2027-07-02T06:59:59+00:00", "2027-07-02T07:00:00+00:00"),   # Sommerzeit
    ("ABBV", "2026-12-24", "2026-12-28T14:29:59+00:00", "2026-12-28T14:30:00+00:00"),       # NYSE am 24. offen, dann bis Montag zu
    ("ABBV", "2027-03-19", "2027-03-22T13:29:59+00:00", "2027-03-22T13:30:00+00:00"),       # USA schon Sommerzeit, Europa noch nicht
])
def test_vermerk_gilt_nur_bis_zur_naechsten_eroeffnung(ticker, tag, letzter_gueltiger, erster_ungueltiger):
    assert kurse.vermerk_gehoert_zum_tag(ticker, tag, letzter_gueltiger)
    assert not kurse.vermerk_gehoert_zum_tag(ticker, tag, erster_ungueltiger)
    assert not kurse.vermerk_gehoert_zum_tag(ticker, tag, None) and not kurse.vermerk_gehoert_zum_tag("EURUSD=X", tag, letzter_gueltiger)


def test_spaeter_abruf_speichert_keine_werte_und_laesst_gueltige_stehen(betrieb):
    k, _ = _laden(_roh(d21=["Close"]), "2026-12-21")
    gut = k.attrs["ohne_schluss"]["2026-12-21"]
    falsch = _roh(d21=["Close"], d22=["Close"])
    falsch.loc[T("2026-12-21", tz="Europe/Berlin"), ["Open", "High", "Low"]] = [9.0, 9.0, 9.0]                # Werte des 22.12.
    k, _ = _laden(falsch, "2026-12-22")
    assert k.attrs["ohne_schluss"]["2026-12-21"] == gut and k.attrs["ohne_schluss"]["2026-12-22"]["open"] > 0


def test_gespeicherter_falscher_vermerk_wird_entfernt_ohne_neuen_abruf(betrieb, monkeypatch):
    """Lage vom 23.12.2026: alter Eintrag ohne eigene Abrufzeit, Datei am 22.12. um 22:10 Uhr geschrieben."""
    _laden(_roh(d21=ALLES), "2026-12-22")
    d, meta = betrieb.lesen("kurse", "SPYI.DE")
    meta = {x: w for x, w in meta.items() if x != "schluessel"} | {"ohne_schluss": {"2026-12-21": {"open": 68.2, "high": 68.3, "low": 67.7}}}
    betrieb.schreiben("kurse", "SPYI.DE", d, meta)
    monkeypatch.setattr(kurse, "LUECKE_NEU_NACH_MINUTEN", 5)
    k, q = _laden(_roh(), "2026-12-22")
    neu = betrieb.lesen("kurse", "SPYI.DE")[1]
    assert q.abrufe == [] and k.attrs["ohne_schluss"] == {"2026-12-21": {}} == neu["ohne_schluss"]
    assert neu["abgerufen_um"] == meta["abgerufen_um"]


def _av_ablage(ticker, k, um="2026-12-22T18:15:10", **werte):
    """Ablage von Alpha Vantage zur Reihe `k` (mit dem 21.12.), wie `AlphaVantage._ablegen`."""
    import json

    from tradingbot.betrieb import xetra_gegenprobe as gp
    zeilen = {str(t.date()): {s: float(z[s]) for s in ("open", "high", "low", "close", "volume")} for t, z in k.loc["2026-12-07":"2026-12-21"].iterrows()}
    zeilen["2026-12-21"] |= werte
    datei = gp.ablage() / "kurse" / f"{ticker}.json"
    datei.parent.mkdir(parents=True, exist_ok=True)
    datei.write_text(json.dumps({"abgerufen_um": um, "kurse": zeilen}), encoding="utf-8")
    return zeilen["2026-12-21"]


def _reihe(faktor=1.0):
    d = kurse.normalisieren(_roh()).copy()
    d[["open", "high", "low", "close"]] = d[["open", "high", "low", "close"]] * faktor
    d["open"] = d["close"] * 0.999
    d["low"], d["high"] = d["close"] * 0.99, d["close"] * 1.01
    return d


def test_reihenfolge_der_eroeffnung(betrieb):
    voll = _reihe()
    ohne = voll.drop(index=T("2026-12-21"))
    assert kursluecken.eroeffnung(ohne, "2026-12-21", "IUSA.DE") is None              # keine Quelle
    z = _av_ablage("IUSA.DE", voll)
    o = kursluecken.eroeffnung(ohne, "2026-12-21", "IUSA.DE")
    assert o == z["open"] and o.quelle == "Alpha Vantage, abgerufen 22.12.2026" and kursluecken.rang(o.quelle) == 1
    assert kursluecken.eroeffnung(ohne, "2026-12-21") is None                          # ohne Titel keine Ablage
    mit = ohne.copy()
    mit.attrs["ohne_schluss"] = {"2026-12-21": {"open": 5.0}}
    assert kursluecken.eroeffnung(mit, "2026-12-21", "IUSA.DE") == 5.0 and kursluecken.eroeffnung(mit, "2026-12-21", "IUSA.DE").quelle == "Yahoo"
    fremd = voll.copy()
    fremd.attrs["nachgetragen"] = {"2026-12-21": {"quelle": "Tiingo"}}
    assert kursluecken.eroeffnung(fremd, "2026-12-21").quelle == "Tiingo" and kursluecken.eroeffnung(voll, "2026-12-21").quelle == "Yahoo"


@pytest.mark.parametrize("ablage, faktor", [
    ({"um": "2026-12-21T18:15:00"}, 1.0),                                              # Abruf am selben Tag
    ({"low": 1e6}, 1.0),                                                                # Kerze nicht stimmig
    ({"open": 7.0, "high": 7.0, "low": 7.0, "close": 7.0}, 1.0),                       # fortgeschrieben
    ({}, 1.02),                                                                         # andere Reihe oder Splitbasis als Yahoo
])
def test_zweitquelle_wird_bei_zweifel_nicht_genutzt(betrieb, ablage, faktor):
    voll = _reihe()
    _av_ablage("IUSA.DE", voll, **ablage)
    ohne = _reihe(faktor).drop(index=T("2026-12-21"))
    assert kursluecken.eroeffnung(ohne, "2026-12-21", "IUSA.DE") is None


def test_ausserhalb_des_betriebs_keine_neuen_abrufe(tmp_path):
    c, q = ParquetCache(tmp_path), _hilfen.SimulierteQuelle(_roh(d02=["Close"]))
    for _ in range(2):
        k = kurse.lade_kurse("X.DE", "2026-11-02", "2026-12-18", cache=c, abrufer=q, heute=date(2026, 12, 19))
    assert len(q.abrufe) == 1 and k["close"].notna().all()


# --- Tageslauf: letzter Tag fehlt, nur betroffene Bücher ----------------------------------------------------------------
@pytest.mark.parametrize("zeile_fehlt", [False, True])
def test_spyi_ohne_letzten_schluss_sperrt_nur_real_und_regime(umgebung, zeile_fehlt):
    j, rm = umgebung
    k = mit_luecke(kurse_attrappe(), {"SPYI.DE": ["2026-12-21"]}, zeile_fehlt=zeile_fehlt)
    e = lauf(j, rm, jetzt=_abend("2026-12-21"), kurse=k, regime_daten=daten(kursreihe("2026-12-21"), Makro()))
    assert set(e.befunde) == {"real", "regime"}
    assert {"crossover", "momentum", "fundamental_a", "fundamental_b"} <= _buecher(e) and not {"real", "regime"} & _buecher(e)
    werte = _werte(j, "2026-12-21")
    assert not {"real", "regime"} & set(werte) and all(np.isfinite(w) for w in werte.values())
    assert "SPYI.DE" not in e.kurse_eur                                             # Risiko-Übersicht: nicht berechenbar, kein alter Kurs


def test_fehlender_technik_etf_sperrt_nur_die_technikbuecher(umgebung):
    j, rm = umgebung
    e = lauf(j, rm, jetzt=_abend("2026-12-21"), kurse=mit_luecke(kurse_attrappe(), {"EUNK.DE": ["2026-12-21"]}))
    assert set(e.befunde) == {"crossover", "momentum"} and {"real", "fundamental_a"} <= _buecher(e)


def test_ohne_eurusd_pausieren_nur_buecher_mit_usd(umgebung):
    j, rm = umgebung
    e = lauf(j, rm, jetzt=_abend("2026-12-21"), kurse=mit_luecke(kurse_attrappe(), {"EURUSD=X": ["2026-12-21"]}))
    assert set(e.befunde) == {"fundamental_a", "fundamental_b"} and {"real", "crossover"} <= _buecher(e) and e.fx == {}


def test_fundamentalbuch_ohne_bewertung_prueft_den_bestand(umgebung):
    j, rm = umgebung
    lauf(j, rm, jetzt=_abend("2026-12-17"))
    for buch, t in (("fundamental_a", "US1"), ("fundamental_b", "US2")):
        j.ausfuehrung(f"x{buch}", f"{buch}:x", t, 1, 5, 70.0, 1.0, "2026-12-18T15:00")
        j.db.execute("UPDATE vorschlaege SET status='abgelaufen' WHERE buch=?", (buch,))
    j.db.commit()
    e = lauf(j, rm, jetzt=_abend("2026-12-21"), kurse=mit_luecke(kurse_attrappe(), {"US1": ["2026-12-21"]}))
    werte = _werte(j, "2026-12-21")
    assert "fundamental_a" in e.befunde and "fundamental_a" not in werte
    assert "fundamental_b" not in e.befunde and np.isfinite(werte["fundamental_b"])


@pytest.mark.parametrize("faktor, spalte, hinweis", [(0.80, None, True), (1.20, None, True), (0.90, None, False),
                                                     (0.80, "split", False), (0.80, "dividende", False)])
def test_fundamentalbuch_ohne_bewertung_meldet_sprung_ohne_zu_sperren(umgebung, faktor, spalte, hinweis):
    """Jakob 22.12.2026: über 15 % ohne Kapitalmaßnahme nur ein Hinweis; Buchwert und übrige Bücher unverändert."""
    j, rm = umgebung
    lauf(j, rm, jetzt=_abend("2026-12-17"))
    for buch, t in (("fundamental_a", "US1"), ("fundamental_b", "US2")):
        j.ausfuehrung(f"x{buch}", f"{buch}:x", t, 1, 5, 70.0, 1.0, "2026-12-18T15:00")
        j.db.execute("UPDATE vorschlaege SET status='abgelaufen' WHERE buch=?", (buch,))
    j.db.commit()
    basis = kurse_attrappe()

    def k(ticker, bis, art):
        r = basis(ticker, bis, art).copy()
        if ticker == "US1":
            r.loc["2026-12-21", ["open", "high", "low", "close"]] *= faktor
            if spalte:
                r.loc["2026-12-21", spalte] = 1.25
        return r
    e = lauf(j, rm, jetzt=_abend("2026-12-21"), kurse=k)
    treffer = [m for m in e.meldungen if "ohne Kapitalmaßnahme" in m]
    assert len(treffer) == (1 if hinweis else 0) and all("fundamental_a: Hinweis US1" in m and "nichts gesperrt" in m for m in treffer)
    assert not e.befunde and not any("Kapitalmaßnahme" in s for s in e.sofort)
    werte = _werte(j, "2026-12-21")
    assert {"fundamental_a", "fundamental_b"} <= set(werte)
    kasse = j.kasse_bewertet("fundamental_a", {"USD": 1.10})
    assert werte["fundamental_a"] == pytest.approx(kasse + 5 * float(k("US1", "2026-12-21", "aktie_usd")["close"].iloc[-1]) / 1.10)


# --- Lücke mitten in der Reihe, Meldung nur einmal, Nachlieferung ---------------------------------------------------------
def test_luecke_mitten_in_der_reihe_einmal_laut_dann_eine_zeile_dann_nachgeliefert(umgebung):
    j, rm = umgebung
    k = mit_luecke(kurse_attrappe(), {"EUNK.DE": ["2026-12-16"]})
    e = lauf(j, rm, jetzt=_abend("2026-12-17"), kurse=k)
    assert not e.befunde and {"crossover", "momentum"} <= _buecher(e)
    assert sum("Kurslücke" in s for s in e.sofort) == 1
    assert any("EUNK.DE 1" in m and "20 Handelstagen" in m for m in e.meldungen)
    e = lauf(j, rm, jetzt=_abend("2026-12-18"), kurse=k)
    assert not any("Kurslücke" in s for s in e.sofort)
    assert sum("Kurslücke" in m for m in e.meldungen) == 1 and any("schon gemeldet" in m for m in e.meldungen)
    e = lauf(j, rm, jetzt=_abend("2026-12-21"))
    assert any("nachgeliefert" in m for m in e.meldungen) and not any("Kurslücke" in s for s in e.sofort)
    e = lauf(j, rm, jetzt=_abend("2026-12-22"))
    assert not any("Kurslücke" in m for m in e.meldungen)


@pytest.mark.parametrize("tage, pausiert", [(["2026-12-10", "2026-12-14"], False), (["2026-12-10", "2026-12-14", "2026-12-16"], True)])
def test_hoechstens_zwei_von_zwanzig_handelstagen(umgebung, tage, pausiert):
    j, rm = umgebung
    e = lauf(j, rm, jetzt=_abend("2026-12-18"), kurse=mit_luecke(kurse_attrappe(), {"EUNK.DE": tage}))
    assert ("crossover" in e.befunde and "momentum" in e.befunde) is pausiert
    assert ("crossover" in _buecher(e)) is not pausiert and "real" in _buecher(e)


# --- Stops ---------------------------------------------------------------------------------------------------------------
def _gekauft(j, rm, preis=None):
    """crossover: Aufbau am 18.12., ausgeführt am 21.12. (kein Lauf am 21.12.). Gibt einen Titel und seine ATR zurück."""
    k = kurse_attrappe()
    lauf(j, rm, jetzt=_abend("2026-12-18"), kurse=k)
    for i, z in enumerate(_senden(j, rm, "crossover", _abend("2026-12-18"), k, +1)):
        j.ausfuehrung(f"c{i}", f"crossover:{z['id']}", z["ticker"], 1, z["stueck"], preis or z["letzter_kurs_eur"], 1.25, "2026-12-21T09:00")
    t = sorted(j.bestand("crossover"))[0]
    return t, j.zustand("crossover")["nach"]["positionen"][t]["atr_signal"]


def _pos(j, t):
    return j.zustand("crossover")["nach"]["positionen"][t]


def test_stop_nach_kauf_aus_der_echten_eroeffnung_eines_tags_ohne_schluss(umgebung):
    j, rm = umgebung
    t, atr = _gekauft(j, rm)
    basis = kurse_attrappe()
    lauf(j, rm, jetzt=_abend("2026-12-22"), kurse=mit_luecke(basis, {t: ["2026-12-21"]}))
    o = float(basis(t, "2026-12-22", "etf").loc["2026-12-21", "open"])
    assert _pos(j, t)["kauf_tag"] == "2026-12-21" and _pos(j, t)["stop"] == pytest.approx(o - 2 * atr)
    assert "stops_vorlaeufig" not in j.zustand("crossover")["nach"]


def test_stop_vorlaeufig_aus_dem_journal_und_genau_einmal_umgestellt(umgebung):
    j, rm = umgebung
    t, atr = _gekauft(j, rm)
    basis = kurse_attrappe()
    fill = j.db.execute("SELECT preis_eur FROM ausfuehrungen WHERE buch='crossover' AND ticker=?", (t,)).fetchone()[0]
    e = lauf(j, rm, jetzt=_abend("2026-12-22"), kurse=mit_luecke(basis, {t: ["2026-12-21"]}, zeile_fehlt=True))
    assert _pos(j, t)["kauf_tag"] == "2026-12-21" and _pos(j, t)["stop"] == pytest.approx(fill - 2 * atr)
    assert any("VORLÄUFIG" in m and t in m for m in e.meldungen) and any("Stop vorläufig" in m for m in e.kurse)
    e = lauf(j, rm, jetzt=_abend("2026-12-23"), kurse=mit_luecke(basis, {t: ["2026-12-21"]}))   # Eröffnung da, Schluss weiter nicht
    o = float(basis(t, "2026-12-23", "etf").loc["2026-12-21", "open"])
    assert _pos(j, t)["stop"] == pytest.approx(o - 2 * atr) and any("nachgeliefert" in m and t in m for m in e.meldungen)
    e = lauf(j, rm, jetzt=_abend("2026-12-28"), kurse=basis)
    assert _pos(j, t)["stop"] == pytest.approx(o - 2 * atr) and not any("Stop endgültig" in m for m in e.meldungen)


def test_stop_aus_der_zweitquelle_und_genau_eine_umstellung(umgebung, monkeypatch):
    """Zweitquelle statt Ausführungskurs; Yahoo ersetzt sie einmal. Danach bleibt der Stop, auch bei einem dritten Wert."""
    j, rm = umgebung
    t, atr = _gekauft(j, rm)
    basis = kurse_attrappe()
    luecke = mit_luecke(basis, {t: ["2026-12-21"]}, zeile_fehlt=True)
    o = float(basis(t, "2026-12-22", "etf").loc["2026-12-21", "open"])
    ablage = {"wert": kursluecken.Eroeffnung(o * 1.01, "Alpha Vantage, abgerufen 22.12.2026")}
    monkeypatch.setattr(kursluecken, "eroeffnung_aus_ablage", lambda k, tag, ticker: ablage["wert"] if ticker == t else None)
    e = lauf(j, rm, jetzt=_abend("2026-12-22"), kurse=luecke)
    assert _pos(j, t)["stop"] == pytest.approx(o * 1.01 - 2 * atr) and any("Alpha Vantage" in m and "einmal neu gerechnet" in m for m in e.meldungen)
    ablage["wert"] = kursluecken.Eroeffnung(o * 1.02, "Alpha Vantage, abgerufen 23.12.2026")          # gleiche Güte: kein Wechsel
    lauf(j, rm, jetzt=_abend("2026-12-23"), kurse=luecke)
    assert _pos(j, t)["stop"] == pytest.approx(o * 1.01 - 2 * atr)
    e = lauf(j, rm, jetzt=_abend("2026-12-28"), kurse=mit_luecke(basis, {t: ["2026-12-21"]}))
    o = float(basis(t, "2026-12-28", "etf").loc["2026-12-21", "open"])               # die Attrappe hängt vom letzten Tag ab
    assert _pos(j, t)["stop"] == pytest.approx(o - 2 * atr) and "stops_vorlaeufig" not in j.zustand("crossover")["nach"]
    ereignisse = [z[0] for z in j.db.execute("SELECT text FROM ereignisse WHERE art='stop_umgestellt'")]
    assert len(ereignisse) == 1 and "Yahoo" in ereignisse[0] and "vorläufig war" in ereignisse[0] and "aus Alpha Vantage" in ereignisse[0]
    lauf(j, rm, jetzt=_abend("2026-12-28"), kurse=mit_luecke(basis, {t: ["2026-12-21"]}))              # zweiter Lauf: kein zweites Ereignis
    lauf(j, rm, jetzt=_abend("2026-12-29"), kurse=luecke)
    assert _pos(j, t)["stop"] == pytest.approx(o - 2 * atr)
    assert j.db.execute("SELECT COUNT(*) FROM ereignisse WHERE art='stop_umgestellt'").fetchone()[0] == 1


def test_gebuchte_eroeffnung_wird_nachgetragen_und_einmal_verbessert(umgebung):
    from tradingbot.betrieb.tageslauf import eroeffnung_nachholen

    j, rm = umgebung
    t, _ = _gekauft(j, rm)
    j.db.execute("DELETE FROM ausfuehrungen WHERE ticker!=?", (t,))
    j.db.execute("UPDATE ausfuehrungen SET preis=100.0, eroeffnung=NULL")
    j.db.commit()

    def stand():
        return tuple(j.db.execute("SELECT eroeffnung, eroeffnung_quelle FROM ausfuehrungen").fetchone())
    werte = [None, kursluecken.Eroeffnung(99.0, "Tiingo"), kursluecken.Eroeffnung(98.5, "Tiingo"), kursluecken.Eroeffnung(98.0, "Yahoo"),
             kursluecken.Eroeffnung(97.0, "Yahoo")]
    gesehen = []
    for w in werte:
        eroeffnung_nachholen(j, lambda ticker, tag, w=w: w, [])
        gesehen.append(stand())
    assert gesehen == [(None, None), (99.0, "Tiingo"), (99.0, "Tiingo"), (98.0, None), (98.0, None)]
    texte = [z[0] for z in j.db.execute("SELECT text FROM ereignisse WHERE art='eroeffnung_nachgetragen'")]
    assert len(texte) == 2 and "fehlte → 99.0000 (Tiingo)" in texte[0] and "99.0000 (Tiingo) → 98.0000" in texte[1]


def test_stop_ohne_eroeffnung_und_ohne_journal_pausiert_das_buch(umgebung):
    j, rm = umgebung
    t, _ = _gekauft(j, rm)
    j.db.execute("UPDATE ausfuehrungen SET zeit='2026-12-18T09:00' WHERE ticker=?", (t,))     # keine Ausführung nach dem Signal
    j.db.commit()
    e = lauf(j, rm, jetzt=_abend("2026-12-22"), kurse=mit_luecke(kurse_attrappe(), {t: ["2026-12-21"]}, zeile_fehlt=True))
    assert any("nicht bestimmbar" in b for b in e.befunde["crossover"]) and "momentum" not in e.befunde
    assert any("Stop nicht geprüft" in m and t in m for m in e.kurse)


def test_pausiertes_buch_meldet_gerissene_stops_und_ungepruefte_titel(umgebung):
    j, rm = umgebung
    _gekauft(j, rm)
    lauf(j, rm, jetzt=_abend("2026-12-21"))                                          # Kauftag und Stop übernommen
    gehalten = sorted(t for t, s in j.bestand("crossover").items() if s > 0)
    fehlt, faellt = gehalten[0], gehalten[1]
    basis = kurse_attrappe()

    def k(ticker, bis, art):
        r = basis(ticker, bis, art).copy()
        if ticker == faellt:
            r.loc["2026-12-22", ["open", "high", "low", "close"]] *= 0.9
        return r
    vorher = j.zustand("crossover")
    e = lauf(j, rm, jetzt=_abend("2026-12-22"), kurse=mit_luecke(k, {fehlt: ["2026-12-22"]}))
    assert any("Stop gerissen in pausiertem Buch" in s and faellt in s for s in e.sofort)
    assert any("Stop nicht geprüft" in m and fehlt in m and faellt not in m for m in e.kurse)
    assert "crossover" not in _buecher(e) and j.zustand("crossover") == vorher       # nur Meldung, Zustand unverändert


# --- Monatsschluss: aussetzen und nachholen ---------------------------------------------------------------------------------
def test_momentum_monatspruefung_wird_ausgesetzt_und_nachgeholt(umgebung):
    """12−1 im Februar 2027 braucht den Schluss vom 30.12.2026. Fehlt er, bleibt die Prüfung offen; ist er da, wird gekauft."""
    j, rm = umgebung
    _, k, _ = _buch_durch_stops_leeren(j, rm, "momentum", "2027-01-12")
    etfs = [e["ticker"] for e in lade_technik()]
    luecke = mit_luecke(k, {t: ["2026-12-30"] for t in etfs})
    e = lauf(j, rm, jetzt=_abend("2027-02-01"), kurse=luecke)
    z = j.zustand("momentum")["nach"]
    assert not _kaeufe(e, "momentum") and set(z["monatspruefung_offen"]) == set(etfs)
    assert all(m != "2027-02" for m in z["pruefmonat"].values()) and any("Monatsprüfung ausgesetzt" in m for m in e.meldungen)
    e = lauf(j, rm, jetzt=_abend("2027-02-02"), kurse=k)
    z = j.zustand("momentum")["nach"]
    assert _kaeufe(e, "momentum") and "monatspruefung_offen" not in z and set(z["pruefmonat"].values()) == {"2027-02"}
    assert any("Monatsprüfung nachgeholt" in m for m in e.meldungen)


def lade_technik():
    from tradingbot.konfiguration import lade_konfiguration
    return lade_konfiguration("technik")["universum"]["etfs"]


def test_ausgesetzte_pruefung_kein_ausstieg_aus_dem_signal_aber_aus_dem_stop():
    from tests.betrieb.test_buecher import GEB
    from tradingbot.betrieb.buecher import technikbuch
    from tradingbot.konfiguration import lade_konfiguration

    tage = pd.bdate_range(end="2027-02-01", periods=320)
    c = np.linspace(100, 60, len(tage))
    k = {"A.DE": pd.DataFrame({"open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 1.0, "dividende": 0.0, "split": 0.0}, index=tage)}

    def lauf_(stop, ohne):
        z = {"positionen": {"A.DE": {"regel": "momentum", "signal_tag": "2026-09-01", "kauf_tag": "2026-09-02", "stop": stop, "atr_signal": 1.0}},
             "pruefmonat": {"A.DE": "2027-01"}}
        v, n = technikbuch("momentum", "momentum", tage[-1], k, {"A.DE": 60.0}, {}, {}, 1000.0, {"A.DE": 5}, z, lade_konfiguration("technik"), 0.02,
                           GEB, ohne_pruefung=ohne)
        return [x.vorschlag.richtung for x in v], n["pruefmonat"]["A.DE"]
    assert lauf_(10.0, frozenset()) == ([-1], "2027-02")                             # Signal erloschen: Ausstieg
    assert lauf_(10.0, {"A.DE"}) == ([], "2027-01")                                  # ausgesetzt, auch kein Zeit-Stop; Prüfung bleibt offen
    assert lauf_(70.0, {"A.DE"}) == ([-1], "2027-01")                                # Kurs-Stop gilt weiter


def test_regime_monatsbewertung_wird_ausgesetzt_und_mit_echtem_monatsschluss_nachgeholt(umgebung):
    j, rm = umgebung
    c, m = kursreihe("2027-01-06").drop(T("2026-12-31")), Makro()                  # 31.12. ist kein Xetra-Handelstag
    ohne = c.drop(T("2026-12-30"))
    lauf(j, rm, jetzt=_abend("2026-12-22"), regime_daten=daten(c, m))
    k = mit_luecke(kurse_attrappe(), {"SPYI.DE": ["2026-12-30"]}, zeile_fehlt=True)
    e = lauf(j, rm, jetzt=_abend("2026-12-30"), kurse=k, regime_daten=daten(ohne, m))
    assert "regime" in e.befunde
    e = lauf(j, rm, jetzt=_abend("2027-01-04"), kurse=k, regime_daten=daten(ohne, m))
    assert "2026-12" not in j.zustand("regime")["protokoll"] and any("30.12.2026 fehlt" in s for s in e.sofort)
    e = lauf(j, rm, jetzt=_abend("2027-01-05"), kurse=k, regime_daten=daten(ohne, m))    # zweiter Abend: nicht erneut laut
    assert not any("30.12.2026 fehlt" in s for s in e.sofort) and any("30.12.2026 fehlt" in s for s in e.meldungen)
    e = lauf(j, rm, jetzt=_abend("2027-01-06"), regime_daten=daten(c, m))
    p = j.zustand("regime")["protokoll"]["2026-12"]
    assert p["monatsende"] == "2026-12-30" and p["art"] == "nachgeholt" and e.regime["neu"] == ["2026-12"]
    assert p["werte"]["schluss"] == pytest.approx(c[T("2026-12-30")], abs=1e-4)


def test_monatsschluss_fuer_zwoelf_minus_eins():
    k = {"SPYI.DE": pd.DataFrame({"close": 1.0}, index=pd.bdate_range("2025-01-01", "2027-02-01").drop(T("2026-12-30")))}
    assert kursluecken.ohne_monatsschluss(k, "2027-02-01", "2026-12-01") == {"SPYI.DE": date(2026, 12, 30)}
    assert kursluecken.ohne_monatsschluss(k, "2027-01-29", "2026-12-01") == {}       # Januar braucht Ende November und Dezember 2025
