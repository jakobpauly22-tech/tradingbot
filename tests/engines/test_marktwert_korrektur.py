"""Datenkorrektur Marktwert, Teil b (Jakob 13.11.2026): Abspaltungen nicht als Split in der Aktienzahl, Ersatz-Aktienzahl,
Kursreihe E. I. du Pont gekappt.

Nachgestellt: CMCSA (Deckblatt-Zahl von 2009, Split 2017, Abspaltung Versant 2026), Abspaltung nach dem Stichtag,
Split zwischen Messtag und Stichtag, kombiniert (LDOS 2013: Abspaltung und Reverse-Split 1:4), ungeklärtes Ereignis,
Ersatz-Aktienzahl und Ersatz zu alt, Index-Nachbau, DD-Kappung mit Delisting-Regel, Zuschaltung ab 04.01.2027."""
import pandas as pd
import pytest

from tradingbot.daten import kapitalmassnahmen_historie as kh
from tradingbot.daten.delisting import delisting_grund_mit_korrektur
from tradingbot.daten.index_nachbau import aktien_splitbereinigt, marktwerte_aus_streubesitz
from tradingbot.engines.fundamental import aktienzahl as az
from tradingbot.engines.fundamental.multiples import marktwert_am, marktwert_korrigiert

BASIC = "us-gaap:WeightedAverageNumberOfSharesOutstandingBasic"


@pytest.fixture
def ohne_tresor(monkeypatch):
    """Betriebsfälle mit Daten ab 2025 (wie im Betriebsmodus)."""
    from tradingbot.backtest import tresor
    monkeypatch.setattr(tresor, "datengrenze", lambda konfig=None: None)


def _kurse(von, bis, ereignisse=(), close=100.0):
    tage = pd.bdate_range(von, bis)
    k = pd.DataFrame({"close": close, "split": 0.0}, index=tage)
    for tag, f in ereignisse:
        k.loc[pd.Timestamp(tag), "split"] = f
    return k


def _liste(*zeilen):
    """zeilen: (datum, art, split_faktor, faktor_kursreihe)."""
    t = pd.DataFrame([{"datum": pd.Timestamp(d), "art": a, "split_faktor": s, "faktor_kursreihe": f, "geprueft": True, "quelle": "Test"}
                      for d, a, s, f in zeilen])
    return t.set_index("datum")


def _aktien(*zeilen):
    """zeilen: (Messtag, wert, filed)."""
    return pd.DataFrame({"wert": [w for _, w, _ in zeilen], "filed": [pd.Timestamp(f) for *_, f in zeilen]},
                        index=pd.DatetimeIndex([pd.Timestamp(m) for m, *_ in zeilen], name="ende"))


def _fakt(start, ende, wert, filed, rang=0, form="10-Q"):
    return {"konzept": BASIC if rang == 0 else "us-gaap:WeightedAverageNumberOfDilutedSharesOutstanding", "rang": rang,
            "start": pd.Timestamp(start), "ende": pd.Timestamp(ende), "wert": wert, "filed": pd.Timestamp(filed), "form": form, "accn": filed}


# --- Korrekturfaktor K(d, T) ----------------------------------------------------------------------------------------------
def test_korrektur_abspaltung_zwischen_messtag_und_stichtag():
    k = _kurse("2020-01-01", "2020-12-31", [("2020-06-01", 1.25)])
    faktor, offen = kh.korrektur(k["split"], _liste(("2020-06-01", "abspaltung", 1.0, 1.25)), "2020-03-01", "2020-09-01")
    assert faktor == pytest.approx(1 / 1.25) and offen == []


def test_korrektur_split_unveraendert_und_nach_stichtag_nicht_gezaehlt():
    k = _kurse("2020-01-01", "2020-12-31", [("2020-06-01", 3.0), ("2020-10-01", 1.25)])
    liste = _liste(("2020-06-01", "split", 3.0, 3.0), ("2020-10-01", "abspaltung", 1.0, 1.25))
    assert kh.korrektur(k["split"], liste, "2020-03-01", "2020-09-01") == (1.0, [])       # Abspaltung erst nach T
    assert kh.korrektur(k["split"], liste, "2020-07-01", "2020-12-31")[0] == pytest.approx(0.8)


def test_korrektur_kombiniert_ldos():
    """LDOS 30.09.2013: Kursfaktor 0,405, Aktienzahl 1:4 (Split-Faktor 0,25, von Jakob geprüft)."""
    k = _kurse("2013-01-01", "2013-12-31", [("2013-09-30", 0.405)])
    faktor, _ = kh.korrektur(k["split"], _liste(("2013-09-30", "kombiniert", 0.25, 0.405)), "2013-06-01", "2013-12-01")
    assert faktor == pytest.approx(0.25 / 0.405)


def test_korrektur_ungeklaert_behaelt_kursfaktor_und_meldet():
    k = _kurse("2020-01-01", "2020-12-31", [("2020-06-01", 2.0), ("2020-07-01", 1.1)])
    faktor, offen = kh.korrektur(k["split"], _liste(("2020-06-01", "unklar", None, 2.0)), "2020-01-01", "2020-12-31")
    assert faktor == 1.0
    assert [(o["art"], o["faktor_kursreihe"]) for o in offen] == [("unklar", 2.0), ("nicht in der Liste", 1.1)]


def test_korrektur_ordnet_neues_ereignis_automatisch_ein():
    """Betrieb: Ereignis nicht in der Liste, SEC zeigt dieselbe Periode davor und danach gleich → Abspaltung."""
    k = _kurse("2020-01-01", "2020-12-31", [("2020-06-01", 1.2)])
    fakten = pd.DataFrame([_fakt("2020-01-01", "2020-03-31", 100e6, "2020-05-01"),
                           _fakt("2020-01-01", "2020-03-31", 100e6, "2020-08-01")])
    faktor, offen = kh.korrektur(k["split"], None, "2020-01-01", "2020-12-31", fakten=fakten)
    assert faktor == pytest.approx(1 / 1.2) and offen == []


def test_korrektur_reihe_stufenweise():
    k = _kurse("2020-01-01", "2020-12-31", [("2020-06-01", 1.25)])
    reihe = kh.korrektur_reihe(k["split"], _liste(("2020-06-01", "abspaltung", 1.0, 1.25)), "2020-01-01", k.index)
    assert reihe.loc["2020-05-29"] == 1.0 and reihe.loc["2020-06-01"] == pytest.approx(0.8) and reihe.iloc[-1] == pytest.approx(0.8)


# --- Marktwert ------------------------------------------------------------------------------------------------------------
def test_ohne_ereignis_wie_bisher():
    k = _kurse("2019-01-01", "2020-12-31", [("2020-10-01", 2.0)], close=50.0)
    a = _aktien(("2020-01-31", 1e9, "2020-02-15"))
    alt, _ = marktwert_am("2020-06-01", k["close"], pd.Series(aktien_splitbereinigt(a["wert"], k["split"]).to_numpy(),
                                                              index=a["filed"] + pd.Timedelta(days=1)), None)
    neu = marktwert_korrigiert("2020-06-01", k, a, None, ereignisse=_liste(("2020-10-01", "split", 2.0, 2.0)))
    assert neu["marktwert"] == pytest.approx(alt) == pytest.approx(50 * 1e9 * 2)
    assert neu["quelle"] == "Deckblatt" and neu["korrektur"] == 1.0


def test_abspaltung_nach_stichtag_bleibt():
    """Kurs bei T ist um die spätere Abspaltung bereinigt: Faktor nach T gehört weiter in die Aktienzahl."""
    k = _kurse("2019-01-01", "2020-12-31", [("2020-10-01", 1.25)], close=80.0)
    neu = marktwert_korrigiert("2020-06-01", k, _aktien(("2020-01-31", 1e9, "2020-02-15")), None,
                               ereignisse=_liste(("2020-10-01", "abspaltung", 1.0, 1.25)))
    assert neu["marktwert"] == pytest.approx(80 * 1e9 * 1.25)


def test_cmcsa_nachgestellt(ohne_tresor):
    """CMCSA: Deckblatt-Zahl von 2009 (danach nur noch Gattungen einzeln), Split 2:1 2017, Abspaltung Versant 05.01.2026
    (Kursfaktor 1,067). Bisher: 2009-Zahl × 2 × 1,067. Korrigiert: Ersatz (Basic Q3 2026, nach dem Split und der Abspaltung
    gemeldet), ohne den Abspaltungsfaktor."""
    k = _kurse("2009-01-01", "2026-11-12", [("2017-02-21", 2.0), ("2026-01-05", 1.067)], close=27.0)
    liste = _liste(("2017-02-21", "split", 2.0, 2.0), ("2026-01-05", "abspaltung", 1.0, 1.067))
    deckblatt = _aktien(("2009-10-20", 2.8e9, "2009-10-29"))
    fakten = pd.DataFrame([_fakt("2026-07-01", "2026-09-30", 3.70e9, "2026-10-30"),
                           _fakt("2026-01-01", "2026-09-30", 3.72e9, "2026-10-30"),          # YTD: kürzere Periode gewinnt
                           _fakt("2026-07-01", "2026-09-30", 3.75e9, "2026-10-30", rang=1)])  # Diluted: nicht Basic
    tag = "2026-11-12"
    alt, _ = marktwert_am(tag, k["close"], pd.Series(aktien_splitbereinigt(deckblatt["wert"], k["split"]).to_numpy(),
                                                     index=deckblatt["filed"] + pd.Timedelta(days=1)), None)
    assert alt == pytest.approx(27 * 2.8e9 * 2 * 1.067)
    neu = marktwert_korrigiert(tag, k, deckblatt, None, ereignisse=liste, ersatz_fakten=fakten)
    assert neu["quelle"].startswith("Ersatz") and neu["aktien_filed"] == pd.Timestamp("2026-10-30")
    assert neu["marktwert"] == pytest.approx(27 * 3.70e9)
    # gleiche Deckblatt-Zahl, aber frisch: Abspaltung zwischen Messtag und T fällt heraus, Split nicht
    frisch = marktwert_korrigiert(tag, k, _aktien(("2025-10-20", 3.8e9, "2025-10-30")), None, ereignisse=liste)
    assert frisch["quelle"] == "Deckblatt" and frisch["marktwert"] == pytest.approx(27 * 3.8e9) and frisch["korrektur"] == pytest.approx(1 / 1.067)


def test_ersatz_zu_alt_kein_marktwert():
    k = _kurse("2018-01-01", "2020-12-31", close=10.0)
    fakten = pd.DataFrame([_fakt("2018-07-01", "2018-09-30", 1e9, "2018-10-30")])
    neu = marktwert_korrigiert("2020-06-01", k, _aktien(("2018-01-31", 1e9, "2018-02-15")), None, ersatz_fakten=fakten)
    assert neu["marktwert"] is None and "älter als 15 Monate" in neu["grund"]
    leer = marktwert_korrigiert("2020-06-01", k, None, None)
    assert leer["marktwert"] is None and leer["grund"] == "keine Aktienzahl bekannt"


def test_ersatz_wenn_deckblatt_fehlt_und_point_in_time():
    k = _kurse("2019-01-01", "2020-12-31", close=10.0)
    fakten = pd.DataFrame([_fakt("2020-01-01", "2020-03-31", 2e9, "2020-05-01"),
                           _fakt("2020-04-01", "2020-06-30", 2.1e9, "2020-08-01")])                # erst nach dem Stichtag bekannt
    neu = marktwert_korrigiert("2020-06-01", k, None, None, ersatz_fakten=fakten)
    assert neu["marktwert"] == pytest.approx(10 * 2e9) and "2020-03-31" in neu["quelle"]


def test_streubesitz_fortschreibung_ohne_abspaltung():
    """Plausibilität: Streubesitz F_e · C_T / C_e wird bei einer Abspaltung zwischen e und T ebenfalls korrigiert."""
    k = _kurse("2019-01-01", "2020-12-31", [("2020-06-01", 1.5)], close=100.0)
    sb = pd.DataFrame({"wert": [1.4e11], "filed": [pd.Timestamp("2020-02-15")]}, index=pd.DatetimeIndex([pd.Timestamp("2019-06-28")]))
    liste = _liste(("2020-06-01", "abspaltung", 1.0, 1.5))
    neu = marktwert_korrigiert("2020-09-01", k, _aktien(("2020-01-31", 1e9, "2020-02-15")), sb, ereignisse=liste)
    # Kurs bereinigt konstant 100 (echt 150 vor der Abspaltung): MW = 100 · 1e9 (bisher · 1,5). Streubesitz fortgeschrieben
    # 1,4e11 / 1,5 = 93 % des Marktwerts; ohne Korrektur der Fortschreibung wären es 140 % (verworfen)
    assert neu["marktwert"] == pytest.approx(100 * 1e9) and neu["grund"] is None


# --- Index-Nachbau ----------------------------------------------------------------------------------------------------------
def test_index_nachbau_streubesitz_mit_korrektur():
    k = _kurse("2020-01-01", "2020-12-31", [("2020-06-01", 1.25)])
    sb = {1: pd.DataFrame({"wert": [1e10], "filed": [pd.Timestamp("2020-02-01")]}, index=pd.DatetimeIndex([pd.Timestamp("2020-01-15")]))}
    schluss = pd.DataFrame({1: k["close"]})
    alt = marktwerte_aus_streubesitz(schluss, sb)
    neu = marktwerte_aus_streubesitz(schluss, sb, {1: (k["split"], _liste(("2020-06-01", "abspaltung", 1.0, 1.25)))})
    assert alt.loc["2020-05-29", 1] == neu.loc["2020-05-29", 1] == pytest.approx(1e10)
    assert neu.loc["2020-07-01", 1] == pytest.approx(1e10 / 1.25) and alt.loc["2020-07-01", 1] == pytest.approx(1e10)


# --- Liste, Flex, Zuschaltung ---------------------------------------------------------------------------------------------
def test_liste_aus_der_konfiguration():
    e = kh.lade_ereignisse()
    ldos = e[1336920].loc[pd.Timestamp("2013-09-30")]
    assert ldos["art"] == "kombiniert" and ldos["split_faktor"] == pytest.approx(0.25)
    assert (e[30554].loc[pd.Timestamp("2017-09-01"):, "art"] == "nicht_zugehoerig").all()


def test_flex_split_hat_vorrang():
    k = _kurse("2025-01-01", "2025-12-31", [("2025-06-10", 15.0)])
    e = kh.ereignisse_mit_flex(_liste(("2025-06-10", "unklar", None, 15.0)), k, [("2025-06-09", 15.0)])
    assert e.loc[pd.Timestamp("2025-06-10"), "art"] == "split" and e.loc[pd.Timestamp("2025-06-10"), "quelle"] == "Flex"
    assert len(e) == 1


def test_flex_abspaltung_als_abspaltung_mit_s_1():
    """Abspaltungen S4 (L1): Flex-Beleg SO ohne Listeneintrag → Abspaltung s = 1, Kursfaktor aus der Aktienzahl heraus."""
    k = _kurse("2025-10-01", "2026-02-27", [("2026-01-05", 1.067)])
    ohne, offen_ohne = kh.korrektur(k["split"], None, "2025-10-24", "2026-01-15")
    assert ohne == 1.0 and [u["art"] for u in offen_ohne] == ["nicht in der Liste"]      # ungeklärt: Kursfaktor bliebe
    e = kh.ereignisse_mit_flex(None, k, None, ["2026-01-02"])                              # Flex-Stichtag 2 Tage davor
    z = e.loc[pd.Timestamp("2026-01-05")]
    assert (z["art"], z["split_faktor"], z["faktor_kursreihe"], z["quelle"]) == ("abspaltung", 1.0, 1.067, "Flex")
    faktor, offen = kh.korrektur(k["split"], e, "2025-10-24", "2026-01-15")
    assert faktor == pytest.approx(1 / 1.067) and offen == []


def test_flex_abspaltung_ersetzt_ungepruefte_aber_nicht_gepruefte_liste():
    k = _kurse("2026-01-01", "2026-12-31", [("2026-06-29", 0.9535)])
    ungeprueft = _liste(("2026-06-29", "unklar", None, 0.9535)).assign(geprueft=False)
    assert kh.ereignisse_mit_flex(ungeprueft, k, None, ["2026-06-29"]).loc[pd.Timestamp("2026-06-29"), "art"] == "abspaltung"
    geprueft = _liste(("2026-06-29", "kombiniert", 0.5, 0.9535))                          # HON 29.06.2026 (Jakob 07.12.2026)
    e = kh.ereignisse_mit_flex(geprueft, k, None, ["2026-06-29"])
    assert e.loc[pd.Timestamp("2026-06-29"), "art"] == "kombiniert" and e.loc[pd.Timestamp("2026-06-29"), "split_faktor"] == 0.5


def test_flex_abspaltung_und_flex_split_am_selben_tag_ungeklaert():
    k = _kurse("2026-01-01", "2026-12-31", [("2026-06-29", 0.9535)])
    e = kh.ereignisse_mit_flex(None, k, [("2026-06-29", 0.5)], ["2026-06-29"])
    assert len(e) == 1 and e.loc[pd.Timestamp("2026-06-29"), "art"] == "kombiniert"
    faktor, offen = kh.korrektur(k["split"], e, "2026-03-31", "2026-07-15")
    assert faktor == 1.0 and [u["art"] for u in offen] == ["kombiniert"]                   # Kursfaktor bleibt, Meldung


def test_flex_abspaltung_ohne_ereignis_in_der_kursreihe_nichts():
    k = _kurse("2026-01-01", "2026-12-31")                                                  # APTV-Muster: Yahoo ohne Ereignis
    assert kh.ereignisse_mit_flex(None, k, None, ["2026-04-01"]) is None
    k2 = _kurse("2026-01-01", "2026-12-31", [("2026-04-10", 1.2)])                         # Ereignis weiter als 3 Handelstage
    assert kh.ereignisse_mit_flex(None, k2, None, ["2026-04-01"]) is None


def test_zuschaltung_ab_januar_2027():
    konfig = {"marktwert_korrektur": {"ab": "2027-01-04"}}
    assert not az.marktwert_korrektur_aktiv("2027-01-03", konfig)
    assert az.marktwert_korrektur_aktiv("2027-01-04", konfig)
    assert az.marktwert_korrektur_aktiv("2027-01-04")                   # config/fundamental.yaml


# --- Dritte Datenkorrektur: Kursreihe E. I. du Pont ------------------------------------------------------------------------
def test_dd_kappung_und_delisting_nach_cik():
    from tradingbot.daten.sp500_nachbau import kursreihen_ende
    from tradingbot.konfiguration import lade_konfiguration

    assert kursreihen_ende()[30554] == pd.Timestamp("2017-08-31")
    korrekturen = lade_konfiguration("universum_korrekturen")["delisting"]
    leer = pd.DataFrame(columns=["datum", "form", "items"]).astype({"datum": "datetime64[ns]"})
    grund, beleg = delisting_grund_mit_korrektur("DD", leer, "2017-08-31", None, korrekturen, cik=30554)
    assert grund == "uebernahme" and "8-K12B" in beleg
    assert delisting_grund_mit_korrektur("DD", leer, "2024-06-28", None, korrekturen, cik=1666700)[0] == "unbekannt"
    assert delisting_grund_mit_korrektur("TFCF", leer, "2019-03-19", None, korrekturen, cik=1308161)[0] == "uebernahme"


# --- Fünfte Datenkorrektur: Teilreihe DISCK am Fusionstag gekappt (Jakob 15.11.2026) ---------------------------------------
def test_disck_kappung_nur_fuer_diese_teilreihe():
    from tradingbot.daten.sp500_nachbau import kappe_reihe, kursreihen_ende, kursreihen_ende_je_ticker

    kappung, je_ticker = kursreihen_ende(), kursreihen_ende_je_ticker()
    assert 1437107 not in kappung                                       # nicht die ganze Firma
    assert je_ticker[(1437107, "DISCK")] == pd.Timestamp("2022-04-08")
    tage = pd.bdate_range("2022-04-06", "2022-04-20")
    reihe = pd.DataFrame({"close": range(len(tage))}, index=tage, dtype=float)
    assert kappe_reihe(reihe, 1437107, "DISCK", kappung, je_ticker).index.max() == pd.Timestamp("2022-04-08")
    assert kappe_reihe(reihe, 1437107, "WBD", kappung, je_ticker).index.max() == tage[-1]
    dd = pd.DataFrame({"close": 1.0}, index=pd.bdate_range("2017-08-28", "2017-09-05"))
    assert kappe_reihe(dd, 30554, "DD", kappung, je_ticker).index.max() == pd.Timestamp("2017-08-31")


def test_zusammengefuehrte_reihe_ohne_vermischung():
    """combine_first nach der Kappung: nach dem Fusionstag nur noch Werte der WBD-Reihe."""
    from tradingbot.daten.sp500_nachbau import kappe_reihe, kursreihen_ende, kursreihen_ende_je_ticker

    tage = pd.bdate_range("2022-04-06", "2022-04-20")
    disck = pd.DataFrame({"close": 24.42}, index=tage[[0, 1, 2, 6, 8]])          # eingefroren, mit Lücken
    wbd = pd.DataFrame({"close": 24.0 - 0.1 * pd.Series(range(len(tage))).to_numpy()}, index=tage)
    k = kappe_reihe(disck, 1437107, "DISCK", kursreihen_ende(), kursreihen_ende_je_ticker())
    zusammen = k.combine_first(wbd)
    assert (zusammen.loc["2022-04-11":, "close"] == wbd.loc["2022-04-11":, "close"]).all()


# --- Teil c1: CSC/CSRA als zusätzliche Ausschüttung, BMS gekappt (Jakob 15.11.2026) --------------------------------------
def test_csc_abspaltung_als_ausschuettung():
    from tradingbot.daten.sp500_nachbau import abspaltungen_tiingo, buche_abspaltungen
    from tradingbot.kennzahlen.rendite import simple_return

    eintraege = abspaltungen_tiingo()[(23082, "CSC")]
    assert len(eintraege) == 1 and float(eintraege[0]["kursfaktor"]) == 1.7412
    tage = pd.DatetimeIndex(["2015-11-27", "2015-11-30", "2015-12-01"])
    k = pd.DataFrame({"close": [68.62, 31.33, 31.33], "dividende": [0.0, 10.5, 0.0]}, index=tage)   # Tiingo-Werte
    neu = buche_abspaltungen(k, eintraege)
    assert list(neu["close"]) == list(k["close"])                                                   # Kurse unverändert
    assert neu.loc["2015-11-30", "dividende"] == pytest.approx(10.5 + 68.62 * (1 - 1 / 1.7412))   # + Wert CSRA ≈ 29,21
    r = simple_return(neu["close"].shift(1), neu["close"], neu["dividende"])
    assert r.loc["2015-11-30"] == pytest.approx(0.035, abs=0.001)                                  # statt −39 %
    assert buche_abspaltungen(k.loc[["2015-11-30"]], eintraege).loc["2015-11-30", "dividende"] == 10.5   # ohne Vortag: nichts


def test_csc_fehlender_ex_tag_bricht_laut_ab():
    """Befund 15 (Jakob 16.11.2026): Fehlt der Ex-Tag innerhalb der geladenen Reihe, Abbruch wie bei SIVB; außerhalb der
    Reihe (Vorlauf, Tresorgrenze, Kappung) bleibt sie unverändert."""
    from tradingbot.daten.sp500_nachbau import DatenkorrekturPasstNicht, abspaltungen_tiingo, buche_abspaltungen

    eintraege = abspaltungen_tiingo()[(23082, "CSC")]
    luecke = pd.DataFrame({"close": [68.62, 31.33], "dividende": 0.0}, index=pd.DatetimeIndex(["2015-11-27", "2015-12-01"]))
    with pytest.raises(DatenkorrekturPasstNicht, match="2015-11-30 fehlt"):
        buche_abspaltungen(luecke, eintraege)
    davor = pd.DataFrame({"close": [50.0, 51.0], "dividende": 0.0}, index=pd.DatetimeIndex(["2015-10-01", "2015-10-02"]))
    danach = pd.DataFrame({"close": [50.0, 51.0], "dividende": 0.0}, index=pd.DatetimeIndex(["2016-01-04", "2016-01-05"]))
    assert buche_abspaltungen(davor, eintraege)["dividende"].sum() == 0.0
    assert buche_abspaltungen(danach, eintraege)["dividende"].sum() == 0.0


def _bms_submissions_da() -> bool:
    from tradingbot.konfiguration import PROJEKT_WURZEL

    return (PROJEKT_WURZEL / "daten" / "cache" / "sec" / "submissions" / "CIK0000011199.json.gz").exists()


@pytest.mark.skipif(not _bms_submissions_da(), reason="lokaler SEC-Cache für Bemis (CIK 11199) fehlt")
def test_bms_delisting_grund_uebernahme_nach_der_kappung():
    """Delisting-Grund BMS (Prüfung 16.11.2026, „nicht geprüft“): Nach der Kappung auf den 10.06.2019 findet die Regel die
    8-K Item 2.01 vom 11.06.2019 (Übernahme durch Amcor), ohne manuellen Eintrag; ebenso mit dem alten Ende 28.06.2019."""
    import gzip
    import json

    from tradingbot.daten.delisting import delisting_grund_mit_korrektur, einreichungen
    from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration

    datei = PROJEKT_WURZEL / "daten" / "cache" / "sec" / "submissions" / "CIK0000011199.json.gz"
    with gzip.open(datei, "rt", encoding="utf-8") as f:
        subs = json.load(f)["daten"]                        # Cache-Hülle: url, abgerufen_um, daten
    korrekturen = lade_konfiguration("universum_korrekturen").get("delisting", [])
    assert not any(int(k.get("cik") or 0) == 11199 or k.get("ticker") == "BMS" for k in korrekturen)
    for letzter in ("2019-06-10", "2019-06-28"):
        grund, beleg = delisting_grund_mit_korrektur("BMS", einreichungen(subs), pd.Timestamp(letzter), None, korrekturen, cik=11199)
        assert grund == "uebernahme" and "2019-06-11" in beleg, (letzter, grund, beleg)


def test_bms_kappung_vor_der_uebernahme():
    from tradingbot.daten.sp500_nachbau import kappe_reihe, kursreihen_ende, kursreihen_ende_je_ticker

    reihe = pd.DataFrame({"close": 57.25}, index=pd.bdate_range("2019-06-05", "2019-06-28"))
    k = kappe_reihe(reihe, 11199, "BMS", kursreihen_ende(), kursreihen_ende_je_ticker())
    assert k.index.max() == pd.Timestamp("2019-06-10")


# --- Vierte Datenkorrektur: eingefrorene Kurse SIVB (Jakob 13.11.2026, umgesetzt 15.11.2026) ---------------------------
def _sivb_reihe(echt=0.40, eingefroren=True):
    tage = pd.bdate_range("2023-03-08", "2023-03-29")
    close = pd.Series(106.04, index=tage)
    close.loc["2023-03-08"] = 267.83
    if not eingefroren:
        close.loc["2023-03-15"] = 100.0
    close.loc["2023-03-28"], close.loc["2023-03-29"] = echt, 0.97
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "dividende": 0.0}, index=tage)


def test_sivb_eingefrorene_kurse_ersetzt():
    from tradingbot.daten.sp500_nachbau import eingefrorene_kurse, ersetze_eingefrorene
    from tradingbot.kennzahlen.rendite import simple_return

    eintraege = eingefrorene_kurse()[(719739, "SIVB")]
    k = ersetze_eingefrorene(_sivb_reihe(), eintraege)
    lauf = k.loc["2023-03-10":"2023-03-27"]
    assert (lauf[["open", "high", "low", "close"]] == 0.40).all().all()
    assert k.loc["2023-03-09", "close"] == 106.04 and k.loc["2023-03-29", "close"] == 0.97
    r = simple_return(k["close"].shift(1), k["close"], k["dividende"])
    assert r.loc["2023-03-10"] == pytest.approx(0.40 / 106.04 - 1)          # Verlust am ersten Tag des Stopps
    assert r.loc["2023-03-13":"2023-03-28"].abs().max() == 0


def test_sivb_korrektur_bricht_bei_abweichenden_daten_ab():
    from tradingbot.daten.sp500_nachbau import DatenkorrekturPasstNicht, eingefrorene_kurse, ersetze_eingefrorene

    eintraege = eingefrorene_kurse()[(719739, "SIVB")]
    with pytest.raises(DatenkorrekturPasstNicht, match="erster echter Kurs"):
        ersetze_eingefrorene(_sivb_reihe(echt=0.55), eintraege)
    with pytest.raises(DatenkorrekturPasstNicht, match="nicht eingefroren"):
        ersetze_eingefrorene(_sivb_reihe(eingefroren=False), eintraege)
    vorher = _sivb_reihe().loc[:"2023-03-09"]                                # z. B. Tresor-Grenze davor: unverändert
    assert ersetze_eingefrorene(vorher, eintraege).equals(vorher)
