"""Whipsaw, Fehlausbruch und Limit-Messung (docs/BETRIEB.md, Quartals-Review, Nachtrag 22.12.2026, W1–W3, L1, L2)."""
import json
from datetime import date, datetime

import numpy as np
import pandas as pd
import pytest

from tradingbot.betrieb import ausfuehrung_messung as am, quartalsreview as qr
from tradingbot.betrieb.journal import Journal

from test_quartalsreview import GIT, KOSTEN, kurse_schreiben

T = pd.Timestamp


def _o(tag, richtung, stueck, preis, eroeffnung=float("nan"), gebuehr=3.0, ticker="IUSA.DE", buch="crossover", ref=None):
    return {"buch": buch, "ticker": ticker, "tag": T(tag), "richtung": richtung, "stueck": float(stueck), "preis": preis,
            "eroeffnung": eroeffnung, "gebuehr": gebuehr, "angenommen": False, "ref": ref}


def _orders(*o):
    return pd.DataFrame(list(o), columns=am.SPALTEN)


def _plus_handelstage(start, n):
    d, k = T(start).date(), 0
    while k < n:
        d = am.naechster_handelstag(d, "xetra")
        k += 1
    return T(d)


def test_handelstage_zwischen_xetra():
    assert am.handelstage_zwischen("2026-12-16", "2026-12-18") == 2
    assert am.handelstage_zwischen("2026-12-23", "2026-12-28") == 1              # 24.–26.12. geschlossen
    assert am.handelstage_zwischen("2026-11-25", "2026-12-02") == 5
    assert am.naechster_handelstag("2026-12-23", "xetra") == date(2026, 12, 28)


def test_whipsaw_grenze_20_und_21_handelstage():
    d20, d21 = _plus_handelstage("2026-11-02", 20), _plus_handelstage("2026-11-02", 21)
    f = am.faelle(_orders(_o("2026-10-01", 1, 10, 100), _o("2026-11-02", -1, 10, 100), _o(d20, 1, 10, 100),
                          _o("2026-10-01", 1, 10, 100, ticker="EUNN.DE"), _o("2026-11-02", -1, 10, 100, ticker="EUNN.DE"),
                          _o(d21, 1, 10, 100, ticker="EUNN.DE")))
    w = f["whipsaw"]
    assert list(w["ticker"]) == ["IUSA.DE"] and int(w["abstand"].iloc[0]) == 20
    assert sorted(f["abstaende"]["abstand"]) == [20, 21]


def test_teilverkauf_und_anderes_buch_zaehlen_nicht():
    f = am.faelle(_orders(_o("2026-11-02", 1, 10, 100), _o("2026-11-03", -1, 5, 100), _o("2026-11-04", 1, 5, 100),
                          _o("2026-11-02", 1, 10, 100, buch="momentum"), _o("2026-11-05", -1, 10, 100, buch="momentum"),
                          _o("2026-11-06", 1, 10, 100, buch="crossover", ticker="EUNK.DE")))
    assert f["whipsaw"].empty
    assert list(f["fehlausbruch"]["buch"]) == ["momentum"]                       # Einstieg → Ausstieg in 3 Tagen


def test_whipsaw_kosten_handrechnung():
    """Gebühren 3 + 3; implizit 10 · (100 − 99) + 8 · (105 − 104) = 18; verpasst 8 · (104 − 100) = 32; Summe 56 €,
    Kurswert 8 · 105 = 840 € → 666,67 bp."""
    f = am.faelle(_orders(_o("2026-11-02", 1, 10, 100, 100), _o("2026-11-25", -1, 10, 99, 100), _o("2026-12-02", 1, 8, 105, 104)))
    w = f["whipsaw"].iloc[0]
    assert (w["gebuehren"], w["implizit"], w["rendite"], w["kosten"]) == pytest.approx((6.0, 18.0, 32.0, 56.0))
    assert w["kosten_bp"] == pytest.approx(56 / 840 * 1e4) and not w["ohne_eroeffnung"] and w["abstand"] == 5


def test_whipsaw_ohne_eroeffnung_rechnet_mit_ausfuehrungspreisen():
    f = am.faelle(_orders(_o("2026-11-02", 1, 10, 100, 100), _o("2026-11-25", -1, 10, 99, 100), _o("2026-12-02", 1, 8, 105)))
    w = f["whipsaw"].iloc[0]
    assert w["ohne_eroeffnung"] and np.isnan(w["implizit"])
    assert w["rendite"] == pytest.approx(8 * (105 - 99)) and w["kosten"] == pytest.approx(6 + 48)


def test_fehlausbruch_kosten_handrechnung_mit_aufstockung():
    """Käufe 10 @ 101 (Eröffnung 100) und 5 @ 102 (101), Verkauf 15 @ 95 (96); Gebühren 9; implizit 10 + 5 + 15 = 30;
    realisiert 15 · 96 − (10 · 100 + 5 · 101) = −65; Kosten 9 + 30 + 65 = 104 €, Kurswert 1.520 €."""
    f = am.faelle(_orders(_o("2026-11-02", 1, 10, 101, 100), _o("2026-11-04", 1, 5, 102, 101), _o("2026-11-10", -1, 15, 95, 96)))
    x = f["fehlausbruch"].iloc[0]
    assert (x["gebuehren"], x["implizit"], x["rendite"], x["kosten"]) == pytest.approx((9.0, 30.0, -65.0, 104.0))
    assert x["kurswert"] == pytest.approx(1520.0) and x["abstand"] == 6 and x["stueck_ein"] == 15
    assert len(f["einstiege"]) == 1 and len(f["ausstiege"]) == 1


def test_offene_beobachtungen():
    f = am.faelle(_orders(_o("2026-11-02", 1, 10, 100), _o("2026-12-16", -1, 10, 100), _o("2026-12-20", 1, 3, 100, ticker="EUNN.DE")),
                  stichtag="2026-12-30")
    assert list(f["offen_whipsaw"]["ticker"]) == ["IUSA.DE"] and list(f["offen_fehlausbruch"]["ticker"]) == ["EUNN.DE"]


def test_orders_aus_journal_fasst_teilausfuehrungen_zusammen():
    a = pd.DataFrame([
        {"buch": "crossover", "order_ref": "crossover:v1", "ticker": "SXR1.DE", "richtung": -1, "stueck": 10.0, "preis_eur": 211.0,
         "preis": 211.0, "gebuehr_eur": 3.0, "gebuehr_angenommen": 0, "tag": date(2026, 11, 19)},
        {"buch": "crossover", "order_ref": "crossover:v1", "ticker": "SXR1.DE", "richtung": -1, "stueck": 1.0, "preis_eur": 222.0,
         "preis": None, "gebuehr_eur": 0.0, "gebuehr_angenommen": 1, "tag": date(2026, 11, 19)}])
    kurse = {"SXR1.DE": pd.DataFrame({"open": [212.0]}, index=[T("2026-11-19")])}
    o = am.orders_aus_journal(a, kurse.get).iloc[0]
    assert o["stueck"] == 11 and o["preis"] == pytest.approx((10 * 211 + 222) / 11) and o["gebuehr"] == 3.0
    assert o["angenommen"] and o["eroeffnung"] == 212.0


def test_orders_aus_backtest():
    t = pd.DataFrame({"datum": ["2013-01-03", "2013-01-07"], "ticker": ["EUNK.DE", "IBCI.DE"], "richtung": [1, 1], "stueck": [9, 0],
                      "eroeffnung": [32.5, 1.0], "ausfuehrungspreis": [32.56, 1.0], "kurswert": [293.0, 0.0], "gebuehr": [1.25, 0.0]})
    o = am.orders_aus_backtest(t)
    assert len(o) == 1 and o.iloc[0]["preis"] == 32.56 and o.iloc[0]["eroeffnung"] == 32.5


def _vorschlaege(*z):
    spalten = ["id", "buch", "ticker", "signaltag", "art", "richtung", "limit_preis", "status", "order_id", "tif"]
    return pd.DataFrame([dict(zip(spalten, x)) for x in z], columns=spalten)


def test_limit_kaeufe_und_gueltigkeit():
    kurse = {"IUSA.DE": pd.DataFrame({"open": [67.8, 70.0, 66.0], "low": [67.5, 69.0, 65.0], "close": [67.93, 69.5, 65.5]},
                                     index=[T("2026-12-01"), T("2026-12-02"), T("2026-11-26")])}
    v = _vorschlaege(("k1", "crossover", "IUSA.DE", "2026-12-01", "etf", 1, 69.29, "ausgefuehrt", "329", None),
                     ("k2", "momentum", "IUSA.DE", "2026-11-25", "etf", 1, 64.93, "verfallen", "298", None),
                     ("k3", "momentum", "IUSA.DE", "2026-11-26", "etf", 1, 67.02, "abgelaufen", None, None),
                     ("v1", "crossover", "IUSA.DE", "2026-12-15", "etf", -1, None, "ausgefuehrt", "363", "DAY"),
                     ("x1", "crossover", "USD", "2026-12-01", "fx", 1, 1.2, "ausgefuehrt", "1", None))
    orders = _orders(_o("2026-12-02", 1, 27, 68.39, 70.0, ref="crossover:k1"), _o("2026-12-16", -1, 27, 64.23, 64.45, ref="crossover:v1"))
    lk = am.limit_kaeufe(v, orders, kurse.get)
    assert list(lk["status"]) == ["ausgefuehrt", "verfallen", "abgelaufen"]
    k1, k2, k3 = (lk.iloc[i] for i in range(3))
    assert k1["abstand_bp"] == pytest.approx((69.29 / 68.39 - 1) * 1e4)
    assert k1["puffer_bp"] == pytest.approx((68.39 / 67.93 - 1) * 1e4) and k1["eroeffnung_ueber_limit"] is True
    assert k2["tag"] == T("2026-11-26") and k2["tief_bp"] == pytest.approx((65.0 / 64.93 - 1) * 1e4)
    assert k2["schluss_bp"] == pytest.approx((65.5 / 64.93 - 1) * 1e4)
    assert not k3["gesendet"] and pd.isna(k3["tag"])
    g = am.eroeffnung_nach_gueltigkeit(orders, v)
    assert list(g["tif"]) == ["OPG", "DAY"] and g["bp"].iloc[1] == pytest.approx((64.23 / 64.45 - 1) * 1e4)


# --- Im Quartals-Review -------------------------------------------------------------------------------------------------
@pytest.fixture
def review(tmp_path, monkeypatch):
    """crossover ab 03.11.2026: IUSA gekauft 04.11., verkauft 25.11., wieder gekauft 02.12. (Whipsaw, 5 Handelstage),
    verkauft 16.12.; EUNN gekauft 04.11., verkauft 11.11. (Fehlausbruch); Kauf EUNM verfallen; Referenzlauf mit einem
    Whipsaw unter zwei Ausstiegen."""
    j = Journal(tmp_path / "journal.sqlite")
    j.buch_anlegen("crossover", 10000.0)
    j.db.execute("UPDATE buecher SET messbeginn='2026-11-03' WHERE buch='crossover'")
    j.db.commit()
    for tag, wert in (("2026-11-03", 10000.0), ("2026-12-30", 9900.0)):
        j.buchwert_speichern("crossover", tag, wert, 0.0)
    auf = [("e1", "crossover:k1", "IUSA.DE", 1, 36, 67.39, "2026-11-04T09:00:00+01:00"),
           ("e2", "crossover:k2", "EUNN.DE", 1, 30, 70.86, "2026-11-04T09:05:00+01:00"),
           ("e3", "crossover:v2", "EUNN.DE", -1, 30, 71.20, "2026-11-11T09:04:00+01:00"),
           ("e4", "crossover:v1", "IUSA.DE", -1, 36, 64.96, "2026-11-25T09:00:00+01:00"),
           ("e5", "crossover:k3", "IUSA.DE", 1, 27, 68.39, "2026-12-02T09:00:00+01:00"),
           ("e6", "crossover:v3", "IUSA.DE", -1, 27, 64.23, "2026-12-16T09:00:00+01:00")]
    for e, ref, t, r, s, p, z in auf:
        j.ausfuehrung(e, ref, t, r, s, p, 3.0, z, preis=p, boerse="IBIS2")
    for i, (sig, t, r, lim, st, oid, tif) in {"k1": ("2026-11-03", "IUSA.DE", 1, 68.72, "ausgefuehrt", "33", None),
                                              "k2": ("2026-11-03", "EUNN.DE", 1, 73.21, "ausgefuehrt", "45", None),
                                              "k3": ("2026-12-01", "IUSA.DE", 1, 69.29, "ausgefuehrt", "329", None),
                                              "k4": ("2026-11-25", "EUNM.DE", 1, 48.82, "verfallen", "294", None),
                                              "v3": ("2026-12-15", "IUSA.DE", -1, None, "ausgefuehrt", "363", "DAY")}.items():
        j.db.execute("INSERT INTO vorschlaege (id, erstellt, signaltag, buch, ticker, art, waehrung, richtung, stueck, limit_preis, "
                     "letzter_kurs_eur, frei, status, freigabe_bis, order_id, tif) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (i, sig + "T19:00:00", sig, "crossover", t, "etf", "EUR", r, 1, lim, 1.0, 1, st, sig + "T23:59:59", oid, tif))
    j.db.commit()
    j.schliessen()
    kc = tmp_path / "kurscache"
    kurse_schreiben(kc, "IUSA.DE", {"2026-11-03": 67.38, "2026-11-04": 67.5, "2026-11-25": 65.0, "2026-11-30": 67.9, "2026-12-01": 67.93,
                                    "2026-12-02": 68.4, "2026-12-16": 64.3, "2026-12-30": 66.0},
                    open_={"2026-11-04": 67.05, "2026-11-25": 65.03, "2026-12-02": 67.81, "2026-12-16": 64.45})
    kurse_schreiben(kc, "EUNN.DE", {"2026-11-03": 71.78, "2026-11-04": 70.9, "2026-11-11": 71.2},
                    open_={"2026-11-04": 70.85, "2026-11-11": 71.08})
    kurse_schreiben(kc, "EUNM.DE", {"2026-11-25": 47.87, "2026-11-26": 49.5})
    # Referenzlauf: zwei Ausstiege, ein Wiedereinstieg nach 3 Handelstagen
    lauf = tmp_path / "backtests" / "lauf_c"
    (lauf / "bm").mkdir(parents=True)
    tage = pd.DatetimeIndex([d for d in pd.bdate_range("2023-07-03", "2023-12-29") if qr.ist_handelstag("xetra", d.date())])
    for f in (lauf / "werte.csv", lauf / "bm" / "werte.csv"):
        pd.DataFrame({"datum": tage.strftime("%Y-%m-%d"), "wert": 1250.0, "einzahlung": 0.0, "steuer": 0.0}).to_csv(f, index=False)
    pd.DataFrame({"datum": ["2023-07-05", "2023-08-01", "2023-08-04", "2023-09-01"], "ticker": "AAA.DE", "richtung": [1, -1, 1, -1],
                  "stueck": 10, "eroeffnung": [10.0, 11.0, 11.5, 12.0], "ausfuehrungspreis": [10.01, 10.99, 11.51, 11.99],
                  "kurswert": [100.1, 109.9, 115.1, 119.9], "gebuehr": 1.25}).to_csv(lauf / "trades.csv", index=False)
    (lauf / "meta.json").write_text(json.dumps({"zeitraum": ["2023-07-03", "2023-12-29"]}), encoding="utf-8")
    monkeypatch.setitem(qr.REFERENZLAEUFE, "crossover", {"lauf": "lauf_c", "werte": "werte.csv", "trades": "trades.csv",
                                                          "benchmarks": {"zwilling": {"werte": "bm/werte.csv"}}})
    quellen = qr.Quellen(journal=tmp_path / "journal.sqlite", kurscache=kc, referenzlaeufe=tmp_path / "backtests")
    return qr.berechnen("2026q4", quellen, betrieb={"buecher": {"crossover": {"art": "skalierung", "rolle": "satellite"}}},
                        etfs=["IUSA.DE"], kosten=KOSTEN, jetzt=datetime(2027, 1, 5, 21), git=GIT)


def test_review_whipsaw_fehlausbruch_und_limits(review):
    b = review.buecher["crossover"]
    assert b.wert("whipsaw:faelle") == 1 and b.wert("whipsaw:ausstiege") == 3 and b.wert("whipsaw:quote") == pytest.approx(1 / 3)
    # Handrechnung IUSA 25.11./02.12.: Gebühren 6; implizit 36 · (65,03 − 64,96) + 27 · (68,39 − 67,81); verpasst 27 · (67,81 − 65,03)
    implizit = 36 * (65.03 - 64.96) + 27 * (68.39 - 67.81)
    verpasst = 27 * (67.81 - 65.03)
    assert b.wert("whipsaw:implizit_eur") == pytest.approx(implizit) and b.wert("whipsaw:verpasst_eur") == pytest.approx(verpasst)
    assert b.wert("whipsaw:kosten_eur") == pytest.approx(6 + implizit + verpasst)
    assert b.wert("whipsaw:offen") == 1                                         # IUSA verkauft 16.12., bis S keine 20 Tage
    assert b.wert("whipsaw:abstand_bis_5") == 1
    # Fehlausbrüche: EUNN 04.11.→11.11. (5 Tage), IUSA 04.11.→25.11. (15) und 02.12.→16.12. (10); die IUSA-Runden zählen
    # zugleich als Whipsaw bzw. offene Beobachtung (beide Arten getrennt, Entscheidung (d))
    assert b.wert("fehlausbruch:faelle") == 3 and b.wert("fehlausbruch:einstiege") == 3
    realisiert = 30 * (71.08 - 70.85) + 36 * (65.03 - 67.05) + 27 * (64.45 - 67.81)
    assert b.wert("fehlausbruch:realisiert_eur") == pytest.approx(realisiert)
    assert b.wert("whipsaw:backtest_quote") == pytest.approx(0.5) and b.wert("whipsaw:backtest_faelle") == 1
    assert "zu wenige Fälle" in b.zeile("whipsaw:backtest_quote").hinweis
    assert b.zeile("whipsaw:perzentil_faelle") is not None
    assert b.wert("limitorder:gesendet") == 4 and b.wert("limitorder:ausfuehrungsquote") == pytest.approx(0.75)
    assert b.wert("limitorder:verfallen_tief_bp_mittel") is not None
    assert b.wert("eroeffnung_tif:verkauf_day_anzahl") == 1 and b.wert("eroeffnung_tif:kauf_opg_anzahl") == 3


def test_review_abschnitt_und_csv(review):
    md = qr.review_md(review)
    teil = md.split("## Ausführung und Whipsaw (nur Information)")[1].split("## Über alle Bücher")[0]
    assert "Fälle seit Messbeginn:" in teil and "| whipsaw | IUSA.DE | 25.11.2026 | 02.12.2026 | 5 |" in teil
    assert "| fehlausbruch | EUNN.DE | 04.11.2026 | 11.11.2026 | 5 |" in teil and "Verfallene Käufe" in teil and "| EUNM.DE | 2026-11-25 | 26.11.2026 |" in teil
    q4 = md.split("## Abweichungen zum Backtest")[1].split("## Ausführung und Whipsaw")[0]
    assert "whipsaw:" not in q4 and "limitorder:" not in q4
    assert "whipsaw:faelle" in qr.kennzahlen_csv(review)


def test_bucher_ohne_whipsaw_nur_limits(tmp_path):
    from test_quartalsreview import BETRIEB, ETFS, JETZT  # noqa: F401
    j = Journal(tmp_path / "j.sqlite")
    j.buch_anlegen("real", 500.0)
    j.db.execute("UPDATE buecher SET messbeginn='2026-11-03' WHERE buch='real'")
    j.db.commit()
    j.buchwert_speichern("real", "2026-12-30", 500.0, 0.0)
    j.schliessen()
    r = qr.berechnen("2026q4", qr.Quellen(journal=tmp_path / "j.sqlite", kurscache=tmp_path / "kc"),
                     betrieb={"buecher": {"real": {"art": "real", "rolle": "core"}}}, etfs=[], kosten=KOSTEN, jetzt=JETZT, git=GIT)
    b = r.buecher["real"]
    assert b.wert("limitorder:kaeufe") == 0 and b.zeile("whipsaw:faelle") is None and b.faelle is None
