"""Kurse für Prognose Version 2: Ablage, Tiingo-Zähler und Quellenvergleich (ohne Netz)."""
from datetime import date

import pandas as pd
import pytest

from tradingbot.backtest.tresor import TresorGesperrt
from tradingbot.konfiguration import lade_konfiguration
from tradingbot.prognose.v2_kurse import Ablage, GrenzeErreicht, Zaehler, abschnitte, deckung, tagesumsatz_median, tiingo_zeile, vergleiche

VON, BIS = date(2015, 9, 1), date(2024, 12, 31)
REGEL = dict(toleranz_schluss=0.005, toleranz_dividende=0.01, anteil_auffaellig=0.01)


def _reihe(n=1000):
    i = pd.bdate_range("2020-01-01", periods=n)
    return pd.DataFrame({"close": 100.0, "split": 0.0, "dividende": 0.0}, index=i)


def test_konfiguration_endet_vor_dem_tresor():
    k = lade_konfiguration("prognose_v2")["kurse"]
    assert (k["von"], k["bis"]) == (VON, BIS)
    with pytest.raises(TresorGesperrt):
        Ablage("x", VON, date(2025, 1, 1))


def test_vergleich_gleich_und_spaeterer_split():
    r = vergleiche(_reihe(), _reihe(), **REGEL)
    assert not r["auffaellig"] and r["anteil"] == 0 and not r["umgerechnet"]
    r = vergleiche(_reihe().assign(close=25.0), _reihe(), **REGEL)          # Yahoo kennt einen 4:1-Split nach 2024
    assert r["umgerechnet"] and r["schluss"] == 0 and not r["auffaellig"]


def test_vergleich_arten_und_grenze():
    y, t = _reihe(), _reihe()
    y.iloc[5, 0] = 101.0                                                    # Schluss
    y.iloc[10, 2] = 0.5                                                     # Dividende nur bei Yahoo
    t = t.drop(t.index[20])
    r = vergleiche(y, t, **REGEL)
    assert (r["schluss"], r["dividende"], r["fehlt_tiingo"], r["fehlt_yahoo"], r["split"]) == (1, 1, 1, 0, 0)
    assert r["anteil"] == pytest.approx(0.003) and not r["auffaellig"]
    y = _reihe()
    y.iloc[:10, 0] = 101.0
    assert not vergleiche(y, _reihe(), **REGEL)["auffaellig"]               # genau 1 % ist noch nicht auffällig
    y.iloc[10, 0] = 101.0
    assert vergleiche(y, _reihe(), **REGEL)["auffaellig"]


def test_vergleich_split_nur_in_einer_quelle_wird_als_ursache_erkannt():
    y = _reihe()
    y.iloc[:500, 0] = 90.0                                                  # Abspaltung nur bei Yahoo als Split geführt
    y.iloc[500, 1] = 1.111
    r = vergleiche(y, _reihe(), **REGEL)
    assert r["auffaellig"] and (r["split"], r["schluss"], r["schluss_wegen_split"]) == (1, 500, 500)
    leer = _reihe().iloc[:0]
    assert vergleiche(_reihe(), leer, **REGEL)["ohne_quelle"] == "tiingo"


def test_zaehler_tag_und_monat(tmp_path):
    jetzt = [1_000_000_000.0]
    z = Zaehler(tmp_path / "z.jsonl", je_tag=3, titel_je_monat=2, uhr=lambda: jetzt[0])
    z.eintragen("ALT", zeit=jetzt[0] - 86400 * 5, vorher=True)
    z.eintragen("AAA")
    with pytest.raises(GrenzeErreicht, match="Monatsgrenze"):
        z.pruefen("BBB")
    z.pruefen("aaa")                                                        # bekannter Titel zählt nicht neu
    z.eintragen("AAA"), z.eintragen("AAA")
    with pytest.raises(GrenzeErreicht, match="Tagesgrenze"):
        z.pruefen("AAA")
    jetzt[0] += 86400 * 27
    z.pruefen("BBB")                                                        # ALT ist über 31 Tage her


def test_ablage_holt_einmal_und_nur_bis_2024(tmp_path):
    rufe = []

    class Client:
        def _holen(self, url, params):
            rufe.append(params)
            zeile = {"open": 1, "high": 1, "low": 1, "close": 1, "volume": 1, "divCash": 0, "splitFactor": 1}
            return [{**zeile, "date": "2024-12-31T00:00:00.000Z"}, {**zeile, "date": "2025-01-02T00:00:00.000Z"}]

    a, z = Ablage(tmp_path, VON, BIS), Zaehler(tmp_path / "z.jsonl", 10, 10)
    for _ in range(2):
        d = a.tiingo("ABC", Client(), z)
    assert len(rufe) == 1 and rufe[0]["endDate"] == "2024-12-31" and rufe[0]["startDate"] == "2015-09-01"
    assert list(d.index) == [pd.Timestamp("2024-12-31")] and z.stand()["abrufe_24h"] == 1
    a.tiingo("ABC", Client(), z, von=date(2018, 1, 1), bis=date(2019, 1, 1))       # anderer Zeitraum: eigene Datei
    assert len(rufe) == 2


def test_yahoo_ablage(tmp_path):
    rufe = []

    def abrufer(ticker, von, bis):
        rufe.append(bis)
        return pd.DataFrame({"Close": [1.0, None, 2.0, 3.0]}, index=pd.DatetimeIndex(["2024-12-27", "2024-12-30", "2024-12-31", "2025-01-02"])), "USD"

    a = Ablage(tmp_path, VON, BIS)
    a.yahoo("ABC", abrufer)
    d = a.yahoo("ABC", abrufer)
    assert rufe == [BIS] and [str(t.date()) for t in d.index] == ["2024-12-27", "2024-12-31"]


def test_wiederverwendeter_ticker_nur_mit_passendem_zeitraum():
    liste = pd.DataFrame([("S", "2021-06-30", "2026-10-30"), ("S", "1984-11-08", "2020-04-01"), ("FEIC", "1995-05-31", "2016-09-21"),
                          ("TWOU", "2026-02-06", "2026-10-30")], columns=["ticker", "startDate", "endDate"])
    liste[["startDate", "endDate"]] = liste[["startDate", "endDate"]].apply(pd.to_datetime)
    sprint = tiingo_zeile(["S"], liste, "2016-10-03", "2020-08-03", ["2020-04-01"])
    assert (sprint["status"], sprint["bis"]) == ("gefunden", date(2020, 4, 1))
    assert tiingo_zeile(["FEIC"], liste, "2016-10-03", "2016-12-01", ["2016-10-04"])["status"] == "vor_erstem_stichtag"
    assert tiingo_zeile(["TWOU"], liste, "2018-09-04", "2021-08-02", ["2024-09-06"])["status"] == "nicht_gefunden"


def test_deckung_zaehlt_nur():
    r = _reihe(10)
    s = [pd.Timestamp("2019-12-02"), r.index[0], r.index[4], pd.Timestamp("2021-01-04")]
    assert deckung(r.drop(r.index[4]), s) == {"stichtage": 4, "mit_kurs": 1, "davor": 1, "danach": 1, "luecke": 1}


def test_tagesumsatz_nur_vor_dem_stichtag_und_nur_mit_voller_laenge():
    r = _reihe(61).assign(close=2.0, volume=10.0)
    r.iloc[-1, r.columns.get_loc("volume")] = 1e9
    assert tagesumsatz_median(r, r.index[-1]) == 20.0
    assert tagesumsatz_median(r, r.index[-2]) is None


def test_neue_aktie_nach_insolvenz_ist_eine_eigene_reihe():
    s = ["2020-10-01", "2021-06-01", "2021-07-01", "2021-08-02"]
    alt, neu = abschnitte(s, ["2021-07-01"])
    assert (alt["reihe"], [str(x.date()) for x in alt["stichtage"]], alt["ende_vor"]) == (1, s[:2], date(2021, 7, 1))
    assert (neu["reihe"], [str(x.date()) for x in neu["stichtage"]], neu["ende_vor"]) == (2, s[2:], None)
    assert [a["reihe"] for a in abschnitte(s[2:], ["2021-07-01"])] == [2]
    assert len(abschnitte(s, [])) == 1
