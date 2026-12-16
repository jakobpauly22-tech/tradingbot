"""Quartals-Review, Sitzung 1: Kern mit Tests (docs/BETRIEB.md, Abschnitt „Quartals-Review“, Q1 bis Q7).

Künstliches Journal im Testordner (die Testsperre für daten/betrieb gilt). Geprüft: TWR mit Einzahlung und Lücke,
Werte nach Quartalsende ignoriert, Kostensummen, Umschlag nach der Q2-Formel, „fehlt“ statt Schätzung, Rumpfquartal,
volles Quartal mit Anker am Vorquartal, Benchmarks (SPYI, IUSA mit Wiederanlage, Zwilling), Einordnung gegen einen
Referenzlauf, fundamental_b ohne Perzentil, Ablage unveränderlich, Journal unverändert, Zwischenwerte für die Handrechnung.
"""
import json
import os
import stat
from datetime import date, datetime

import numpy as np
import pandas as pd
import pytest

from tradingbot.backtest.kosten import Kostenmodell
from tradingbot.betrieb import quartalsreview as qr
from tradingbot.betrieb.journal import Journal
from tradingbot.daten.cache import ParquetCache

KOSTEN = Kostenmodell(gebuehren={"EUR": {"minimum": 1.25, "satz": 0.0005}})
JETZT = datetime(2027, 1, 5, 21, 0)
GIT = {"commit": "abc123", "ungespeicherte_aenderungen": False}
BETRIEB = {"buecher": {
    "real": {"art": "real", "rolle": "core"},
    "fundamental_b": {"art": "skalierung", "rolle": "core"},
    "crossover": {"art": "skalierung", "rolle": "satellite"},
    "momentum": {"art": "skalierung", "rolle": "satellite"},
}}
ETFS = ["AAA.DE", "BBB.DE"]


def kurse_schreiben(wurzel, ticker, tage_close: dict, *, open_=None, dividende=None):
    idx = pd.DatetimeIndex([pd.Timestamp(t) for t in tage_close], name="datum")
    c = np.array(list(tage_close.values()), dtype=float)
    o = np.array([(open_ or {}).get(t, v) for t, v in tage_close.items()], dtype=float)
    d = np.array([(dividende or {}).get(t, 0.0) for t in tage_close], dtype=float)
    df = pd.DataFrame({"open": o, "high": c, "low": c, "close": c, "volume": 1.0, "dividende": d, "split": 0.0}, index=idx)
    ParquetCache(wurzel).schreiben("kurse", ticker, df, {"von": str(idx.min().date()), "bis": str(idx.max().date()), "waehrung": "EUR"})


def vorschlag(j, i, buch, signaltag, status, ticker="SPYI.DE"):
    j.db.execute("INSERT INTO vorschlaege (id, erstellt, signaltag, buch, ticker, art, waehrung, richtung, stueck, limit_preis, "
                 "letzter_kurs_eur, frei, status, freigabe_bis) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (i, signaltag + "T19:00:00", signaltag, buch, ticker, "etf", "EUR", 1, 1, 1.0, 1.0, 1, status, signaltag + "T23:59:59"))
    j.db.commit()


@pytest.fixture
def aufbau(tmp_path):
    """Journal mit Buch real (Rumpf ab 03.11.2026), fundamental_b (ab 04.11.), crossover (ab 01.12.), momentum ohne
    Messbeginn; Kurs-Cache und Risiko-Übersicht im Testordner."""
    j = Journal(tmp_path / "journal.sqlite")
    for b, k in (("real", 500.0), ("fundamental_b", 10000.0), ("crossover", 10000.0), ("momentum", 10000.0)):
        j.buch_anlegen(b, k)
    j.db.execute("UPDATE buecher SET messbeginn='2026-11-03' WHERE buch='real'")
    j.db.execute("UPDATE buecher SET messbeginn='2026-11-04' WHERE buch='fundamental_b'")
    j.db.execute("UPDATE buecher SET messbeginn='2026-12-01' WHERE buch='crossover'")
    j.db.commit()
    # real: Lücke am 05.11. (ausgefallener Lauf), Wert nach Quartalsende am 04.01.2027
    for tag, wert in (("2026-11-03", 500.0), ("2026-11-04", 505.0), ("2026-11-06", 510.0), ("2026-12-30", 520.0),
                      ("2027-01-04", 600.0)):
        j.buchwert_speichern("real", tag, wert, 0.0)
    for tag, wert in (("2026-11-04", 10000.0), ("2026-11-05", 9900.0), ("2026-12-30", 10100.0)):
        j.buchwert_speichern("fundamental_b", tag, wert, 0.0)
    for tag, wert in (("2026-12-01", 10000.0), ("2026-12-30", 10050.0)):
        j.buchwert_speichern("crossover", tag, wert, 0.0)
    # Ausführungen real: Kauf im Quartal, Verkauf und Kauf nach Quartalsende (ignoriert)
    j.ausfuehrung("e1", "real:v1", "SPYI.DE", 1, 4, 101.0, 1.25, "2026-11-04T09:05:00+01:00", boerse="IBIS2")
    j.ausfuehrung("e2", "real:v2", "SPYI.DE", -1, 1, 103.0, 1.25, "2026-12-15T09:05:00+01:00", boerse="GETTEX")
    j.ausfuehrung("e3", "real:v3", "SPYI.DE", 1, 2, 110.0, 3.00, "2027-01-04T09:05:00+01:00", boerse="IBIS2")
    # fundamental_b: US-Käufe und ein Verkauf, Tausch, Quellensteuer (nach Quartalsende gebucht), angenommene Gebühr
    j.ausfuehrung("f1", "fundamental_b:w1", "XYZ", 1, 50, 90.0, 1.00, "2026-11-05T15:31:00+00:00", waehrung="USD", preis=100.0,
                  boerse="NYSE")
    j.ausfuehrung("f2", "fundamental_b:w2", "XYZ", -1, 20, 95.0, 1.00, "2026-12-10T15:31:00+00:00", waehrung="USD", preis=105.0,
                  boerse="NYSE")
    j.db.execute("UPDATE ausfuehrungen SET gebuehr_angenommen=1 WHERE exec_id='f2'")
    j.tausch("t1", "fundamental_b:fx1", "EUR", "USD", 4600.0, 5000.0, 2.0, "2026-11-04T21:00:00+00:00")
    j.kassenbuchung(beleg_id="d1", buch="fundamental_b", art="dividende", ticker="XYZ", waehrung="USD", betrag=10.0, betrag_eur=9.0,
                    zahltag="2026-12-15", gebucht="2026-12-16T21:00:00")
    j.kassenbuchung(beleg_id="d2", buch="fundamental_b", art="quellensteuer", ticker="XYZ", waehrung="USD", betrag=-1.5,
                    betrag_eur=-1.35, zahltag="2026-12-15", gebucht="2027-01-05T21:00:00")
    j.kassenbuchung(beleg_id="d3", buch="fundamental_b", art="quellensteuer", ticker="XYZ", waehrung="USD", betrag=-9.0,
                    betrag_eur=-8.0, zahltag="2027-01-04", gebucht="2027-01-05T21:00:00")
    # Orders
    vorschlag(j, "v1", "real", "2026-11-03", "ausgefuehrt")
    vorschlag(j, "v2", "real", "2026-12-14", "ausgefuehrt")
    vorschlag(j, "v9", "real", "2026-12-01", "verfallen")
    vorschlag(j, "v8", "real", "2026-12-02", "veto")
    vorschlag(j, "v3", "real", "2027-01-04", "ausgefuehrt")
    # Ereignisse
    j.ereignis("haette_gesperrt", "hätte gesperrt am 10.12.", "crossover", jetzt=datetime(2026, 12, 10, 20))
    j.ereignis("ausstieg_verpasst", "Stop verpasst", "crossover", jetzt=datetime(2026, 12, 11, 20))
    j.ereignis("ausstieg_verpasst", "nach Quartalsende", "crossover", jetzt=datetime(2027, 1, 4, 20))
    j.ereignis("abgleich", "Abgleich mit IBKR weicht ab – Tageslauf gestoppt: x", None, jetzt=datetime(2026, 11, 20, 20))
    j.ereignis("abgleich", "Bestände stimmen mit IBKR überein außer in gestoppten Büchern: momentum", None, jetzt=datetime(2026, 11, 21, 20))
    j.ereignis("benachrichtigung", "Sofortmeldung", None, jetzt=datetime(2026, 11, 21, 20))
    j.zustand_speichern("_konto", {"dividende_vormerkungen": [{"waehrung": "USD", "betrag": 3.0, "von": "2026-12-20", "bis": "2026-12-29"}]})
    j.schliessen()

    kc = tmp_path / "kurscache"
    kurse_schreiben(kc, "SPYI.DE", {"2026-11-03": 100.0, "2026-11-04": 101.0, "2026-12-15": 103.0, "2026-12-30": 104.0,
                                    "2027-01-04": 110.0}, open_={"2026-11-04": 100.0, "2026-12-15": 103.5})
    kurse_schreiben(kc, "IUSA.DE", {"2026-11-04": 50.0, "2026-12-01": 48.0, "2026-12-30": 52.0}, dividende={"2026-12-01": 0.5})
    kurse_schreiben(kc, "XYZ", {"2026-11-05": 99.0, "2026-12-10": 105.0})
    for t, (a, b) in {"AAA.DE": (100.0, 110.0), "BBB.DE": (100.0, 90.0)}.items():
        kurse_schreiben(kc, t, {"2026-12-01": a, "2026-12-30": b})
    risiko = tmp_path / "risiko"
    risiko.mkdir()
    pd.DataFrame([
        {"tag": "2026-11-04", "buch": "real", "art": "buch", "kennzahl": "kontrolle_ueberschreitung", "wert": 0.0, "text": None},
        {"tag": "2026-11-06", "buch": "real", "art": "buch", "kennzahl": "kontrolle_ueberschreitung", "wert": 1.0, "text": None},
        {"tag": "2026-11-07", "buch": "real", "art": "buch", "kennzahl": "kontrolle_ueberschreitung", "wert": float("nan"),
         "text": "kein Tageslauf am Vortag"},
        {"tag": "2027-01-04", "buch": "real", "art": "buch", "kennzahl": "kontrolle_ueberschreitung", "wert": 1.0, "text": None},
        {"tag": "2026-12-30", "buch": "real", "art": "buch", "kennzahl": "groesste_position_anteil", "wert": 0.8, "text": "SPYI.DE"},
        {"tag": "2026-12-30", "buch": "real", "art": "buch", "kennzahl": "anteil:anlageklasse:Aktien", "wert": 0.8, "text": None},
    ]).to_parquet(risiko / "uebersicht.parquet", index=False)
    pd.DataFrame([{"tag": "2026-12-30", "buch": "real", "szenario": "2020", "sicht": "eur", "status": "ok", "kennzahl": "guv_anteil",
                   "wert": -0.3, "tief_tag": "2020-03-16"}]).to_parquet(risiko / "stress.parquet", index=False)
    return qr.Quellen(journal=tmp_path / "journal.sqlite", kurscache=kc, risiko_ordner=risiko)


def rechnen(quellen, quartal="2026q4"):
    return qr.berechnen(quartal, quellen, betrieb=BETRIEB, etfs=ETFS, kosten=KOSTEN, jetzt=JETZT, git=GIT)


# --- TWR -------------------------------------------------------------------------------------------------------------
def test_twr_mit_einzahlung_handrechnung():
    werte = pd.Series({pd.Timestamp("2026-11-04"): 1000.0, pd.Timestamp("2026-11-05"): 1600.0, pd.Timestamp("2026-11-06"): 1650.0})
    einz = pd.Series({pd.Timestamp("2026-11-03"): 1000.0, pd.Timestamp("2026-11-05"): 500.0})
    reihe, index = qr.twr_reihe(werte, "2026-11-03", 1000.0, "2026-11-06", einz)
    # r(04.11.) = 0; r(05.11.) = (1600 − 500) / 1000 − 1 = 10 %; r(06.11.) = 1650 / 1600 − 1 = 3,125 %
    assert index.iloc[-1] == pytest.approx(1.10 * 1.03125)
    tp = qr.teilperioden(reihe, index, einz)
    assert list(tp["e"]) == [0.0, 500.0, 0.0]
    assert tp["r"].tolist() == pytest.approx([0.0, 0.10, 0.03125])


def test_twr_rumpf_luecke_und_zwischenwerte_real(aufbau):
    r = rechnen(aufbau)
    real = r.buecher["real"]
    assert real.rumpf and real.beginn == date(2026, 11, 3) and real.stichtag == date(2026, 12, 30)
    # Anker Startkapital 500 am Messbeginn; 600 vom 04.01.2027 liegt nach dem Quartalsende
    assert real.wert("twr_zeitraum") == pytest.approx(520 / 500 - 1)
    assert real.wert("twr_seit_messbeginn") == pytest.approx(520 / 500 - 1)
    tp = real.teilperioden
    assert list(tp["bis"]) == [date(2026, 11, 4), date(2026, 11, 6), date(2026, 12, 30)]
    assert list(tp["luecke_handelstage"]) == [0, 1, len(qr.xetra_tage(date(2026, 11, 9), date(2026, 12, 29)))]   # 05.11. ohne Lauf
    assert tp["index"].iloc[-1] == pytest.approx(1.04)
    md = qr.review_md(r)
    assert "Zwischenwerte der TWR für die Handrechnung" in md and "| 04.11.2026 | 505,0000 | 06.11.2026 | 510,0000 |" in md
    assert any("nach dem Quartalsende nicht berücksichtigt" in h for h in real.hinweise)
    # Benchmark SPYI: Kauf zum Schluss am Messbeginn (100), Wert am S (104)
    assert real.wert("benchmark_twr:SPYI.DE") == pytest.approx(0.04)
    assert real.wert("differenz:SPYI.DE") == pytest.approx(0.0, abs=1e-9)
    assert real.zeile("volatilitaet").hinweis.startswith("zu kurz (3 Tagesrenditen")
    assert real.wert("max_drawdown") == pytest.approx(0.0)


def test_volles_quartal_anker_am_vorquartal(aufbau):
    r = rechnen(aufbau, "2027q1")
    real = r.buecher["real"]
    assert not real.rumpf and real.beginn == date(2027, 1, 1) and real.stichtag == date(2027, 1, 4)
    assert real.wert("twr_zeitraum") == pytest.approx(600 / 520 - 1)          # Anker V am 30.12.2026
    assert real.wert("twr_seit_messbeginn") == pytest.approx(600 / 500 - 1)
    assert real.wert("benchmark_twr:SPYI.DE") == pytest.approx(110 / 104 - 1)
    assert real.wert("kosten_ausfuehrungen") == pytest.approx(3.0)


# --- Abschneiden, Kosten, Umschlag, Orders --------------------------------------------------------------------------
def test_kostensummen_und_spaet_gebuchter_beleg(aufbau):
    b = rechnen(aufbau).buecher["fundamental_b"]
    assert b.wert("kosten_ausfuehrungen") == pytest.approx(2.0)
    assert b.wert("kosten_tausch") == pytest.approx(2.0)
    assert b.wert("kosten_quellensteuer") == pytest.approx(1.35)            # 04.01.2027 (8,00 €) liegt außerhalb
    assert b.wert("kosten_gesamt") == pytest.approx(5.35)
    assert "1 angenommen" in b.zeile("kosten_ausfuehrungen").hinweis
    assert any("nach Quartalsende gebucht" in h and "quellensteuer" in h for h in b.hinweise)
    vq = (10000 + 9900 + 10100) / 3
    assert b.wert("mittlerer_buchwert") == pytest.approx(vq)
    assert b.wert("kostenquote") == pytest.approx(5.35 / vq)


def test_umschlag_nach_q2_formel(aufbau):
    b = rechnen(aufbau).buecher["fundamental_b"]
    assert b.wert("summe_kaeufe") == pytest.approx(50 * 90.0)
    assert b.wert("summe_verkaeufe") == pytest.approx(20 * 95.0)
    assert b.wert("umschlag") == pytest.approx(min(4500.0, 1900.0) / ((10000 + 9900 + 10100) / 3))
    assert b.wert("ausfuehrungen") == 2


def test_werte_nach_quartalsende_ignoriert(aufbau):
    real = rechnen(aufbau).buecher["real"]
    assert real.wert("kosten_ausfuehrungen") == pytest.approx(2.5)          # 3,00 € vom 04.01.2027 nicht
    assert real.wert("summe_kaeufe") == pytest.approx(404.0)
    assert real.wert("orders:ausgefuehrt") == 2 and real.wert("orders:verfallen") == 1 and real.wert("orders:veto") == 1
    assert real.wert("verfallquote") == pytest.approx(1 / 3)
    assert real.wert("var_ueberschreitungen") == 1 and real.wert("var_tage_geprueft") == 2
    assert real.wert("var_tage_ausgeschlossen") == 1
    assert real.wert("abweichung:ausserhalb_xetra") == 1 and "GETTEX 1" in real.zeile("abweichung:ausserhalb_xetra").hinweis
    # Kauf 101 gegen Eröffnung 100 = +100 bp; Verkauf 103 gegen 103,5
    assert real.wert("abweichung:eroeffnung_kauf_mittel") == pytest.approx(100.0)
    assert real.wert("abweichung:eroeffnung_verkauf_median") == pytest.approx((103 / 103.5 - 1) * 1e4)
    assert real.wert("groesste_position_anteil") == pytest.approx(0.8)
    assert real.wert("stress:2020:eur:guv_anteil") == pytest.approx(-0.3)
    cross = rechnen(aufbau).buecher["crossover"]
    assert cross.wert("abweichung:ausstieg_verpasst") == 1 and cross.wert("limits:haette_gesperrt") == 1


def test_fehlt_statt_schaetzung(aufbau):
    r = rechnen(aufbau)
    fb = r.buecher["fundamental_b"]
    assert r.buecher["momentum"].fehlt == "kein Messbeginn"
    assert fb.zeile("perzentil:umschlag").hinweis.startswith("fehlt (kein Referenzlauf")
    # „fehlt“ nur, wenn es bis zum benötigten Tag gar keinen Kurs gibt (Nachtrag 16.12.2026): SPYI erst ab 10.11.
    kurse_schreiben(aufbau.kurscache, "SPYI.DE", {"2026-11-10": 101.0, "2026-12-30": 104.0})
    real = rechnen(aufbau).buecher["real"]
    z = real.zeile("benchmark_twr:SPYI.DE")
    assert z.wert is None and z.hinweis == "fehlt (kein Schlusskurs SPYI.DE bis 03.11.2026 im Kurs-Cache)"
    assert real.zeile("differenz:SPYI.DE").wert is None
    assert real.wert("twr_zeitraum") == pytest.approx(0.04)                 # Buch selbst bleibt
    assert "fehlt (kein Schlusskurs SPYI.DE bis 03.11.2026" in qr.review_md(rechnen(aufbau))


def test_benchmark_letzter_schluss_bis_s_und_kurstag_im_manifest(aufbau, tmp_path):
    """S = 31.12. (NYSE offen, Xetra zu): SPYI und IUSA mit dem Schluss vom 30.12., verwendeter Tag im Manifest."""
    j = Journal(aufbau.journal)
    j.buchwert_speichern("fundamental_b", "2026-12-31", 10200.0, 0.0)
    j.schliessen()
    r = rechnen(aufbau)
    fb = r.buecher["fundamental_b"]
    assert fb.stichtag == date(2026, 12, 31)
    assert fb.wert("benchmark_twr:SPYI.DE") == pytest.approx(104 / 101 - 1)
    assert fb.wert("benchmark_twr:IUSA.DE") == pytest.approx((1 + 0.5 / 48) * 52 / 50 - 1)
    assert "31.12. mit Schluss vom 30.12." in fb.zeile("benchmark_twr:SPYI.DE").hinweis
    m = qr.manifest(r)
    assert m["benchmark_kurstage"]["fundamental_b"]["SPYI.DE"] == {"2026-11-04": "2026-11-04", "2026-12-31": "2026-12-30"}
    assert m["benchmark_kurstage"]["real"]["SPYI.DE"]["2026-12-30"] == "2026-12-30"
    assert m["flusszeitraum"]["fundamental_b"] == {"von": "2026-11-04", "bis": "2026-12-31"}


def test_ein_schnitt_am_stichtag_rest_ins_naechste_quartal(aufbau):
    """Nachtrag 16.12.2026: Flüsse bis einschließlich S; was zwischen S (30.12.) und Quartalsende liegt, zählt im Folgequartal."""
    j = Journal(aufbau.journal)
    j.ausfuehrung("e4", "real:v4", "SPYI.DE", 1, 1, 104.0, 1.25, "2026-12-31T16:00:00+01:00", boerse="GETTEX")
    vorschlag(j, "v4", "real", "2026-12-31", "ausgefuehrt")
    j.ereignis("ausstieg_verpasst", "am 31.12.", "crossover", jetzt=datetime(2026, 12, 31, 20))
    j.schliessen()
    r4 = rechnen(aufbau)
    real, cross = r4.buecher["real"], r4.buecher["crossover"]
    assert (real.fluss_von, real.fluss_bis) == (date(2026, 11, 3), date(2026, 12, 30))
    assert real.wert("kosten_ausfuehrungen") == pytest.approx(2.5) and real.wert("orders:ausgefuehrt") == 2
    assert cross.wert("abweichung:ausstieg_verpasst") == 1
    r1 = rechnen(aufbau, "2027q1")
    real1 = r1.buecher["real"]
    assert (real1.fluss_von, real1.fluss_bis) == (date(2026, 12, 31), date(2027, 1, 4))
    assert real1.wert("kosten_ausfuehrungen") == pytest.approx(1.25 + 3.0)         # 31.12. und 04.01.
    assert real1.wert("orders:ausgefuehrt") == 2                                    # Signaltage 31.12. und 04.01.
    assert real1.wert("var_ueberschreitungen") == 1                                 # 04.01.2027


def test_fundamental_b_ohne_perzentil_aber_mit_zaehlung(aufbau):
    b = rechnen(aufbau).buecher["fundamental_b"]
    perz = [z for z in b.zeilen if z.kennzahl.startswith("perzentil:")]
    assert perz and all(z.wert is None and "kein Referenzlauf" in z.hinweis for z in perz)
    assert b.wert("abweichung:verfallen") == 0 and b.zeile("abweichung:eroeffnung_kauf_mittel").wert is not None
    # IUSA: Kauf zum Schluss am 04.11. (50), Ausschüttung 0,50 am 01.12. zum Schluss 48 wieder angelegt, S: 52
    assert b.wert("benchmark_twr:IUSA.DE") == pytest.approx((1 + 0.5 / 48) * 52 / 50 - 1)


def test_rumpfquartal_crossover_mit_zwilling(aufbau):
    c = rechnen(aufbau).buecher["crossover"]
    assert c.rumpf and c.beginn == date(2026, 12, 1)
    # Zwilling: je ETF 5.000 € abzüglich Gebühr f = 0,05 % · (5.000 − f) auf den gehandelten Betrag; kein Rebalancing
    f = 2.5 / 1.0005
    erwartet = ((5000 - f) / 100 * 110 + (5000 - f) / 100 * 90) / 10000 - 1
    assert c.wert("benchmark_twr:zwilling") == pytest.approx(erwartet)
    assert c.wert("differenz:zwilling") == pytest.approx((0.005 - erwartet) * 100)


def test_zwilling_rebalancing_mit_gebuehren():
    kurse = {t: pd.DataFrame({"close": [100.0, p1, p1], "dividende": [0.0, 0.0, 0.0]},
                             index=pd.to_datetime(["2026-12-01", "2027-01-04", "2027-01-05"]))
             for t, p1 in (("AAA.DE", 120.0), ("BBB.DE", 80.0))}
    einz = pd.Series({pd.Timestamp("2026-12-01"): 10000.0})
    s, info = qr.zwilling(kurse, ["2026-12-01", "2027-01-05"], einz, KOSTEN)
    assert s.iloc[0] == 10000.0 and info["rebalancings"] == 1
    # Start: Gebühr f = 0,05 % · (5.000 − f) je ETF; 04.01.: V = 10.000 − 2f, umgeschichtet je ≈ ±1.000 € zu je 1,25 €
    f = 2.5 / 1.0005
    assert s.iloc[-1] == pytest.approx(10000 - 2 * f - 2.5)
    assert info["gebuehren_eur"] == pytest.approx(2 * f + 2.5)


# --- Einordnung gegen einen Referenzlauf ---------------------------------------------------------------------------
def test_einordnung_rumpf_gegen_referenzlauf(aufbau, tmp_path, monkeypatch):
    lauf = tmp_path / "backtests" / "lauf_x"
    (lauf / "bm").mkdir(parents=True)
    tage = pd.DatetimeIndex([d for d in pd.bdate_range("2023-07-03", "2023-12-29") if qr.ist_handelstag("xetra", d.date())])
    werte = 500 * (1.0005 ** np.arange(len(tage)))
    pd.DataFrame({"datum": tage.strftime("%Y-%m-%d"), "wert": werte, "einzahlung": 0.0, "steuer": 0.0}).to_csv(lauf / "werte.csv", index=False)
    pd.DataFrame({"datum": tage.strftime("%Y-%m-%d"), "wert": 500.0, "einzahlung": 0.0, "steuer": 0.0}).to_csv(lauf / "bm" / "werte.csv", index=False)
    pd.DataFrame({"datum": ["2023-07-05", "2023-10-10"], "ticker": "SPYI.DE", "richtung": [1, 1], "stueck": 1, "kurswert": [100.0, 50.0],
                  "gebuehr": [1.25, 1.25]}).to_csv(lauf / "trades.csv", index=False)
    (lauf / "meta.json").write_text(json.dumps({"zeitraum": ["2023-07-03", "2023-12-29"]}), encoding="utf-8")
    monkeypatch.setitem(qr.REFERENZLAEUFE, "real", {"lauf": "lauf_x", "werte": "werte.csv", "trades": "trades.csv",
                                                     "benchmarks": {"SPYI.DE": {"werte": "bm/werte.csv"}}})
    aufbau.referenzlaeufe = tmp_path / "backtests"
    real = rechnen(aufbau).buecher["real"]
    n = len(qr.xetra_tage(date(2026, 11, 3), date(2026, 12, 30)))
    z = real.zeile("perzentil:diff:SPYI.DE")
    assert f"Fenster mit {n} Xetra-Handelstagen" in z.hinweis and "2 Fenster" in z.hinweis
    # Fenster: (1,0005^(n−1) − 1) · 100 pp ≈ 2 pp über dem Benchmark; Ist 0 pp → kein Fenster ≤ Ist
    assert z.wert == pytest.approx(0.0)
    assert real.wert("perzentil:kostenquote") is not None
    assert str(lauf / "werte.csv") in r_gelesen(aufbau)


def r_gelesen(quellen):
    return rechnen(quellen).gelesen


def test_fenster_kalenderquartale():
    tage = pd.DatetimeIndex([d for d in pd.bdate_range("2023-07-03", "2023-12-29") if qr.ist_handelstag("xetra", d.date())])
    ref = qr.Referenz(pd.Series(100.0, index=tage), pd.Series(0.0, index=tage), pd.Series(0.0, index=tage), pd.DataFrame(),
                      {}, tage[0], tage[-1])
    f = qr._fenster(ref, rumpf_tage=None)
    assert f == [(tage[0], pd.Timestamp("2023-09-29")), (pd.Timestamp("2023-09-29"), pd.Timestamp("2023-12-29"))]
    assert qr.perzentil(pd.Series([1.0, 2.0, 3.0, np.nan]), 2.0) == (pytest.approx(2 / 3), 3)
    # Lauf beginnt mitten im Quartal (wie regime_V1 am 31.10.2012): dieses Quartal ist kein Fenster, auch nicht im Rumpf
    spaet = qr.Referenz(ref.werte[tage >= "2023-07-20"], ref.einz, ref.aus, pd.DataFrame(), {}, pd.Timestamp("2023-07-20"), tage[-1])
    assert qr._fenster(spaet, rumpf_tage=None) == [(pd.Timestamp("2023-09-29"), pd.Timestamp("2023-12-29"))]
    assert [d0 for d0, _ in qr._fenster(spaet, rumpf_tage=10)] == [pd.Timestamp("2023-10-02")]


# --- Über alle Bücher, Ausgabe -----------------------------------------------------------------------------------
def test_gesamt_golive_und_betriebsqualitaet(aufbau):
    g = {z.kennzahl: z for z in rechnen(aufbau).gesamt}
    assert g["golive1:monate_seit_messbeginn_real"].wert == 1
    assert g["golive3:haette_gesperrt"].wert == 1
    assert g["golive4:crossover_minus_real"].wert == pytest.approx((0.005 - 0.04) * 100)
    assert g["golive4:momentum_minus_real"].wert is None
    assert g["betrieb:gestoppte_laeufe"].wert == 1 and g["betrieb:sofortmeldungen"].wert == 1
    assert g["betrieb:offene_vormerkungen"].wert == 1 and "USD 3.00" in g["betrieb:offene_vormerkungen"].hinweis
    assert g["betrieb:xetra_handelstage"].wert == len(qr.xetra_tage(date(2026, 11, 3), date(2026, 12, 31)))
    assert g["betrieb:handelstage_mit_buchwert_real"].wert == 4


def test_ablage_unveraenderlich_und_journal_unveraendert(aufbau, tmp_path):
    vorher = qr.sha256(aufbau.journal)
    r = rechnen(aufbau)
    assert qr.sha256(aufbau.journal) == vorher
    ziel = tmp_path / "review" / "2026q4"
    try:
        qr.schreiben(r, ziel)
        assert sorted(p.name for p in ziel.iterdir()) == sorted(qr.DATEIEN)
        m = json.loads((ziel / "manifest.json").read_text(encoding="utf-8"))
        assert m["quartal"] == "2026q4" and m["fassung"] == 1 and m["grund"] == qr.ERSTE_FASSUNG
        assert m["gelesen"][str(aufbau.journal)] == vorher
        assert m["zeitraum"]["real"] == {"messbeginn": "2026-11-03", "beginn": "2026-11-03", "stichtag": "2026-12-30",
                                         "rumpf": True, "fehlt": None}
        assert m["referenzlaeufe"]["fundamental_b"] is None
        csv = pd.read_csv(ziel / "kennzahlen.csv")
        assert list(csv.columns) == ["buch", "kennzahl", "wert", "einheit", "quelle", "hinweis"]
        assert (csv["kennzahl"] == "teilperiode:3:r").sum() == 1
        alt = (ziel / "review.md").read_bytes()
        with pytest.raises(qr.ReviewVorhanden):
            qr.schreiben(rechnen(aufbau), ziel)
        assert (ziel / "review.md").read_bytes() == alt
        assert not os.access(ziel / "review.md", os.W_OK)
    finally:
        for p in ziel.glob("*"):
            os.chmod(p, stat.S_IWRITE | stat.S_IREAD)


def test_ablage_in_leeren_vorhandenen_ordner(aufbau, tmp_path):
    ziel = tmp_path / "leer"
    ziel.mkdir()
    qr.schreiben(rechnen(aufbau), ziel, schreibschutz=False)
    assert (ziel / "review.md").read_text(encoding="utf-8").startswith("# Quartals-Review Q4/2026")


def test_quartal_text():
    q = qr.Quartal.aus_text("2026q4")
    assert (q.beginn, q.ende, q.vorquartalsende, q.name) == (date(2026, 10, 1), date(2026, 12, 31), date(2026, 9, 30), "Q4/2026")
    with pytest.raises(ValueError):
        qr.Quartal.aus_text("2026-4")
