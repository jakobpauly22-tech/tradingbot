"""A4 (Jakob 13.11.2026): Abspaltung (SO) nach Bestätigung buchen.

Nachgestellt mit Versant: 1 Versant (VSNT) je 25 Comcast (CMCSA), Bruchteile bar. Kurse und Barausgleich angenommen
(die echten stehen im Flex-Beleg und in den Kursreihen). Format der IBKR-Beschreibung am ersten echten Beleg prüfen."""
from datetime import datetime

import pandas as pd
import pytest

from tradingbot.betrieb import kapitalmassnahmen as km
from tradingbot.broker.basis import Position

from test_kapitalmassnahmen_a2 import FX, JETZT, erkennen_und_buchen, j, zeile  # noqa: F401
from test_kapitalmassnahmen_a3 import kauf_usd

SO = "SPINOFF  1 FOR 25"
TAB = {800: "CMCSA", 801: "VSNT"}
MUTTER = "CMCSA(US20030N1019)"


def versant(neu, erloes="0", conid="801"):
    return [{"type": "SO", "actionID": "66", "conid": conid, "symbol": "VSNT", "isin": "US92536B1052", "currency": "USD",
             "quantity": str(neu), "proceeds": erloes, "reportDate": "20261105",
             "description": f"{MUTTER} {SO} (VSNT, VERSANT MEDIA GROUP INC, US92536B1052)", "transactionID": f"966{neu}",
             "levelOfDetail": "DETAIL"}]


def kurse(mutter=(28.0, 28.5), tochter=(45.0, 46.0), ab="2026-11-05"):
    """Kursreihen wie der Tageslauf (close, split); Yahoo führt die Abspaltung als Ereignis am ersten Tag (Ex-Tag, S7)."""
    tage = pd.bdate_range(ab, periods=2)
    reihen = {"CMCSA": pd.DataFrame({"close": mutter, "split": [1.064, 0.0]}, index=tage),
              "VSNT": pd.DataFrame({"close": tochter, "split": [0.0, 0.0]}, index=tage)}
    return lambda t, tag: reihen[t]


def test_beschreibung_lesen():
    text = f"{MUTTER} {SO} (VSNT, VERSANT MEDIA GROUP INC, US92536B1052)"
    assert km.mutter_aus_beschreibung(text) == ("CMCSA", "US20030N1019")
    assert km.abspaltung_verhaeltnis(text) == pytest.approx(0.04)
    assert km.abspaltung_verhaeltnis("XYZ(US0000000001) SPIN-OFF 3 FOR 2 (…)") == pytest.approx(1.5)


def test_erkannt_mutter_betroffen_bestaetigung_noetig(j):
    kauf_usd(j, "fundamental_a", "CMCSA", 110, 30.0)
    erg, m = erkennen_und_buchen(j, versant(4, "14.00"), [Position("DU1", "VSNT", 4, 45.0)], ticker_je_conid=TAB)
    assert erg == [] and any("Abspaltung" in x and "betroffen: fundamental_a" in x and "Bestätigung in der Oberfläche" in x for x in m)
    offen = km.bestaetigung_offen(j, "fundamental_a")
    assert [o["bestaetigbar"] for o in offen] == [True] and "Mutter CMCSA, 0.04 Tochter-Aktien je Aktie" in offen[0]["text"]
    assert j.bestand("fundamental_a") == {"CMCSA": 110}


def test_versant_gebucht_einstand_nach_schlusskursen(j):
    kauf_usd(j, "fundamental_a", "CMCSA", 60, 30.0, nr="1")
    kauf_usd(j, "fundamental_a", "CMCSA", 50, 30.0, nr="2")                     # 110 Stück, Einstand 3.300 USD
    usd = j.kasse_je_waehrung("fundamental_a").get("USD", 0.0)
    pos = [Position("DU1", "CMCSA", 110, 28.0), Position("DU1", "VSNT", 4, 45.0)]
    # 110 / 25 = 4,4 → 4 VSNT, Spitze 0,4 bar zu 35 USD = 14 USD
    erkennen_und_buchen(j, versant(4, "14.00"), pos, ticker_je_conid=TAB)
    km.bestaetigen(j, "CA:66", datetime(2026, 1, 6, 21, 0))
    m = []
    erg = km.buchen(j, ["crossover", "momentum", "fundamental_a"], pos, m, fx=FX, ticker_je_conid=TAB, jetzt=JETZT, schlusskurse=kurse())
    assert [b.ok for b in erg] == [True], m
    assert j.bestand("fundamental_a") == {"CMCSA": 110, "VSNT": 4}
    anteil = 0.04 * 45.0 / (0.04 * 45.0 + 28.0)                                     # ≈ 6,04 %
    e = j.einstaende("fundamental_a")
    assert e["CMCSA"]["w"] == pytest.approx(3300.0 * (1 - anteil))
    assert e["VSNT"]["w"] == pytest.approx(3300.0 * anteil * 4 / 4.4)              # Spitze anteilig mit dem Barausgleich ab
    assert e["VSNT"]["erst"][:10] == "2026-10-01"                                 # Anschaffungsdatum der Mutter
    assert j.kasse_je_waehrung("fundamental_a")["USD"] == pytest.approx(usd + 14.0)
    text = next(x for x in m if "gebucht (fundamental_a)" in x)
    assert "Schlusskursen am 2026-11-05" in text and "Tochter 6.04%" in text and "Kaufposten der Mutter: 2026-10-01 110 St." in text
    assert "Sachausschüttung" in text and "Wert der Tochter am 2026-11-05: 180.00 USD" in text and "Form 8937 noch nicht eingetragen" in text
    assert km.buchen(j, ["fundamental_a"], pos, [], fx=FX, ticker_je_conid=TAB, schlusskurse=kurse()) == []     # nicht doppelt


def test_ohne_gemeinsamen_kurs_wartet_die_buchung(j):
    kauf_usd(j, "fundamental_a", "CMCSA", 100, 30.0)
    pos = [Position("DU1", "CMCSA", 100, 28.0), Position("DU1", "VSNT", 4, 45.0)]
    erkennen_und_buchen(j, versant(4), pos, ticker_je_conid=TAB)
    km.bestaetigen(j, "CA:66")
    m = []
    erg = km.buchen(j, ["fundamental_a"], pos, m, fx=FX, ticker_je_conid=TAB, schlusskurse=kurse(ab="2025-12-01"))
    assert not erg[0].ok and "Buchung wartet" in erg[0].text and j.bestand("fundamental_a") == {"CMCSA": 100}


@pytest.mark.parametrize("neu, erloes, grund", [(5, "0", "Probe: Bücher"), (4, "0", "ohne Barausgleich"), (4, "14.00", "Probe gegen IBKR")])
def test_probe_scheitert_nichts_gebucht(j, neu, erloes, grund):
    kauf_usd(j, "fundamental_a", "CMCSA", 110, 30.0)
    ibkr = 3 if grund == "Probe gegen IBKR" else neu
    pos = [Position("DU1", "CMCSA", 110, 28.0), Position("DU1", "VSNT", ibkr, 45.0)]
    erkennen_und_buchen(j, versant(neu, erloes), pos, ticker_je_conid=TAB)
    km.bestaetigen(j, "CA:66")
    erg = km.buchen(j, ["fundamental_a"], pos, [], fx=FX, ticker_je_conid=TAB, schlusskurse=kurse())
    assert not erg[0].ok and grund in erg[0].text and j.bestand("fundamental_a") == {"CMCSA": 110}


def test_abgelehnt_bleibt_gestoppt(j):
    kauf_usd(j, "fundamental_a", "CMCSA", 100, 30.0)
    erkennen_und_buchen(j, versant(4), [], ticker_je_conid=TAB)
    text = km.ablehnen(j, "CA:66", datetime(2026, 1, 6, 21, 0))
    assert "abgelehnt" in text and "bleiben gestoppt" in text
    assert km.buchen(j, ["fundamental_a"], [], [], fx=FX, ticker_je_conid=TAB, schlusskurse=kurse()) == []


def test_tochter_ohne_conid_nur_gemeldet_und_gekennzeichnet(j):
    kauf_usd(j, "fundamental_a", "CMCSA", 100, 30.0)
    pos = [Position("DU1", "CMCSA", 100, 28.0), Position("DU1", "VSNT", 4, 45.0)]
    tab = {800: "CMCSA"}                                                         # Conid 801 noch nicht in kontrakte.yaml
    erkennen_und_buchen(j, versant(4), pos, ticker_je_conid=tab)
    km.bestaetigen(j, "CA:66")
    m = []
    erg = km.buchen(j, ["fundamental_a"], pos, m, fx=FX, ticker_je_conid=tab, schlusskurse=kurse())
    assert erg[0].ok and any("noch nicht in config/kontrakte.yaml – Buch läuft weiter" in x for x in m)
    assert km.tochter_ohne_conid(j, "fundamental_a", tab) == {"VSNT"}
    assert km.tochter_ohne_conid(j, "fundamental_a", TAB) == set()


def test_form8937_vor_und_nach_der_buchung(j):
    kauf_usd(j, "fundamental_a", "CMCSA", 100, 30.0)
    pos = [Position("DU1", "CMCSA", 100, 28.0), Position("DU1", "VSNT", 4, 45.0)]
    erkennen_und_buchen(j, versant(4), pos, ticker_je_conid=TAB)
    assert [o["beleg_id"] for o in km.form8937_offen(j, "fundamental_a")] == ["CA:66"]
    with pytest.raises(ValueError):
        km.form8937_eintragen(j, "CA:66", "120", "x")
    text = km.form8937_eintragen(j, "CA:66", "93,5", "Comcast Form 8937 vom 15.01.2026")
    assert "Mutter 93.50 %, Tochter 6.50 %" in text and "noch nicht gebucht" in text and km.form8937_offen(j) == []
    km.bestaetigen(j, "CA:66")
    m = []
    km.buchen(j, ["fundamental_a"], pos, m, fx=FX, ticker_je_conid=TAB, schlusskurse=kurse())
    assert any("Form 8937 (Comcast Form 8937 vom 15.01.2026): Tochter 6.50 %" in x for x in m)
    text = km.form8937_eintragen(j, "CA:66", "94", "Korrektur")
    assert "gebucht nach Schlusskursen am 2026-11-05" in text and "Differenz Tochter" in text and "Buchung bleibt" in text


def test_vorschlag_der_mutter_bleibt_mit_hinweis(j):
    kauf_usd(j, "fundamental_a", "CMCSA", 100, 30.0)
    j.db.execute("INSERT INTO vorschlaege (id, erstellt, signaltag, buch, ticker, art, waehrung, richtung, stueck, limit_preis, "
                 "letzter_kurs_eur, frei, status, freigabe_bis) VALUES ('v1', '2026-11-02', '2026-11-02', 'fundamental_a', 'CMCSA', "
                 "'aktie', 'USD', -1, 100, 29.0, 26.0, 1, 'vorgeschlagen', '2026-11-02T23:59:59')")
    j.db.commit()
    pos = [Position("DU1", "CMCSA", 100, 28.0), Position("DU1", "VSNT", 4, 45.0)]
    erkennen_und_buchen(j, versant(4), pos, ticker_je_conid=TAB)
    km.bestaetigen(j, "CA:66")
    m = []
    km.buchen(j, ["fundamental_a"], pos, m, fx=FX, ticker_je_conid=TAB, schlusskurse=kurse())
    assert j.db.execute("SELECT status FROM vorschlaege WHERE id='v1'").fetchone()[0] == "vorgeschlagen"
    assert any("Vorschlag v1 (CMCSA, vorgeschlagen) stammt von vor der Abspaltung – Limit prüfen" in x for x in m)


# --- Tageslauf: Tochter ohne Conid (Entscheidung 3) ------------------------------------------------------------------------
def test_stichtag_sperrt_nur_den_verkauf_der_tochter():
    from tradingbot.betrieb.tageslauf import verkauf_gesperrt_merken
    z = {"ziel": {"AAA": 0.05}}
    assert verkauf_gesperrt_merken(z, {"VSNT"}, {"VSNT": 4, "AAA": 3}, "kein Quartalsstichtag") == z
    assert verkauf_gesperrt_merken(z, {"VSNT"}, {"VSNT": 4}, "Quartalsstichtag")["verkauf_gesperrt"] == ["VSNT"]
    assert "verkauf_gesperrt" not in verkauf_gesperrt_merken({"ziel": {"VSNT": 0.05}}, {"VSNT"}, {"VSNT": 4}, "Quartalsstichtag")


class _Erg:
    def __init__(self):
        self.meldungen, self.sofort = [], []


def _gebuchte_tochter(j, tab):
    kauf_usd(j, "fundamental_a", "CMCSA", 100, 30.0)
    pos = [Position("DU1", "CMCSA", 100, 28.0), Position("DU1", "VSNT", 4, 45.0)]
    erkennen_und_buchen(j, versant(4), pos, ticker_je_conid=tab)
    km.bestaetigen(j, "CA:66")
    assert km.buchen(j, ["fundamental_a"], pos, [], fx=FX, ticker_je_conid=tab, schlusskurse=kurse())[0].ok


def test_erinnerung_bis_zur_conid_dann_verkauf_nachgeholt(j, monkeypatch):
    from tradingbot.betrieb.tageslauf import _tochter_ohne_conid_pruefen
    _gebuchte_tochter(j, {800: "CMCSA"})
    j.zustand_speichern("fundamental_a", {"ziel": {}, "verkauf_gesperrt": ["VSNT"]})
    laden = lambda t, tag, art: pd.DataFrame({"close": [46.0]}, index=[pd.Timestamp("2026-11-12")])  # noqa: E731
    monkeypatch.setattr(km, "_ticker_je_conid", lambda: {800: "CMCSA"})
    erg = _Erg()
    assert _tochter_ohne_conid_pruefen(j, "fundamental_a", pd.Timestamp("2026-11-12"), laden, 1.10, erg) == []
    assert any("Verkauf der Tochter VSNT steht an" in x and "Erinnerung" in x for x in erg.sofort)
    assert any("ohne Conid in config/kontrakte.yaml" in x and "Buch läuft weiter" in x for x in erg.meldungen)
    monkeypatch.setattr(km, "_ticker_je_conid", lambda: TAB)                    # Jakob hat die Conid übernommen
    erg = _Erg()
    v = _tochter_ohne_conid_pruefen(j, "fundamental_a", pd.Timestamp("2026-11-13"), laden, 1.10, erg)
    assert len(v) == 1 and v[0].vorschlag.ticker == "VSNT" and v[0].vorschlag.richtung < 0 and v[0].vorschlag.stueck == 4
    assert erg.sofort == [] and "Verkauf nachgeholt" in v[0].vorschlag.these


def test_flex_abspaltungen_je_symbol_erkannt_und_gebucht_nicht_abgelehnt(j):
    """Abspaltungen S4 (L1): SO-Belege je Yahoo-Symbol der Mutter mit Stichtag, schon ab „erkannt“; abgelehnt zählt nicht."""
    kauf_usd(j, "fundamental_a", "CMCSA", 110, 30.0)
    assert km.flex_abspaltungen_je_symbol(j) == {}
    erkennen_und_buchen(j, versant(4, "14.00"), [Position("DU1", "VSNT", 4, 45.0)], ticker_je_conid=TAB)
    tag = j.massnahmen("beleg_id=?", ("CA:66",))[0]["tag"]
    assert km.flex_abspaltungen_je_symbol(j) == {"CMCSA": [tag]}
    km.ablehnen(j, "CA:66", datetime(2026, 1, 6, 21, 0))
    assert km.flex_abspaltungen_je_symbol(j) == {}


def test_tageslauf_reicht_flex_abspaltungen_an_die_bewertung(monkeypatch):
    from tradingbot.betrieb import tageslauf
    from tradingbot.engines.fundamental import aktuell

    gesehen = {}
    monkeypatch.setattr(aktuell, "bewertung_am", lambda tag, **kw: gesehen.update(kw) or ("b", {}, []))
    tageslauf._fundamental_bewertung(pd.Timestamp("2026-01-15"), None, {"CMCSA": ["2026-01-02"]})
    assert gesehen == {"splits_flex": None, "abspaltungen_flex": {"CMCSA": ["2026-01-02"]}}


# --- Abspaltungen S7 (Jakob 08.12.2026): Abnahme A4 mit CMCSA/Versant, 22 Stück wie in Buch A --------------------------------
# Handrechnung: 22 × 1/25 = 0,88 VSNT → 0 ganze Stück, Spitze 0,88 bar (angenommen 0,88 × 40,57 = 35,70 USD); Ex-Tag 05.01.2026
# (Yahoo-Ereignis 1,067), Schluss CMCSA 28,13, VSNT 40,57: Anteil Tochter 0,04·40,57 / (0,04·40,57 + 28,13) = 5,454 %.
ANTEIL_S7 = 0.04 * 40.57 / (0.04 * 40.57 + 28.13)
BAR_S7 = "35.70"


def kurse_s7(spaeterer_split=False):
    """Schlusskurse wie Yahoo (close splitbereinigt): CMCSA vor dem 05.01. um 1,067 bereinigt, VSNT mit Kursen schon vorher."""
    tage = pd.to_datetime(["2025-12-31", "2026-01-02", "2026-01-05", "2026-01-06", "2026-01-07"])
    cm = pd.DataFrame({"close": [28.013121, 27.685099, 28.13, 27.42, 27.90], "split": [0, 0, 1.067, 0, 0]}, index=tage)
    if spaeterer_split:                                   # späterer 2:1-Split: Yahoo halbiert alle Kurse davor
        cm.loc[cm.index < "2026-01-07", "close"] /= 2
        cm.loc["2026-01-07", "split"] = 2.0
    vs = pd.DataFrame({"close": [45.0, 46.65, 40.57, 36.26, 33.27], "split": 0.0}, index=tage)
    return lambda t, tag: {"CMCSA": cm, "VSNT": vs}[t]


def kauf_vor_ex(j, stueck=22, preis=24.48):
    j.ausfuehrung("s7kauf", "fundamental_a:s7", "CMCSA", 1, stueck, preis / FX["USD"], 1.10, "2025-12-30T15:30:00",
                  waehrung="USD", preis=preis, gebuehr=1.0, gebuehr_waehrung="USD")


def mutter_zeile(tag="20260105"):
    """Beleg ohne Tochter-Zeile: nur die Mutter mit 0 Stück (Format beim echten Beleg prüfen)."""
    return [{"type": "SO", "actionID": "67", "conid": "800", "symbol": "CMCSA", "isin": "US20030N1019", "currency": "USD",
             "quantity": "0", "proceeds": "0", "reportDate": tag, "transactionID": "9671", "levelOfDetail": "DETAIL",
             "description": f"{MUTTER} {SO} (VSNT, VERSANT MEDIA GROUP INC, US92536B1052)"}]


def flex_mit_bargeld(bargeld_zeilen):
    def laden():
        return [], "Flex Test"
    laden.bargeld = lambda: (list(bargeld_zeilen), "Flex Test")
    return laden


CIL = {"type": "Other Fees", "transactionID": "777", "currency": "USD", "amount": BAR_S7, "dateTime": "20260106;120000",
       "symbol": "VSNT", "conid": "801", "description": "VSNT(US92536B1052) CASH IN LIEU OF FRACTIONAL SHARES", "levelOfDetail": "DETAIL"}


def _s7_buchen(j, belege, beleg_id, *, flex=None, kurse_fn=None):
    pos = [Position("DU1", "CMCSA", 22, 28.13)]
    erkennen_und_buchen(j, belege, pos, ticker_je_conid=TAB)
    km.bestaetigen(j, beleg_id, datetime(2026, 1, 6, 21, 0))
    m = []
    erg = km.buchen(j, ["fundamental_a"], pos, m, fx=FX, ticker_je_conid=TAB, jetzt=JETZT, schlusskurse=kurse_fn or kurse_s7(), flex=flex)
    return erg, m


def _s7_pruefen(j, erg, m, usd_vorher):
    assert [b.ok for b in erg] == [True], m
    assert j.bestand("fundamental_a") == {"CMCSA": 22}
    e = j.einstaende("fundamental_a")
    assert e["CMCSA"]["w"] == pytest.approx(538.56 * (1 - ANTEIL_S7)) and "VSNT" not in e
    assert e["CMCSA"]["w"] == pytest.approx(509.19, abs=0.005)
    assert j.kasse_je_waehrung("fundamental_a")["USD"] == pytest.approx(usd_vorher + 35.70)
    text = next(x for x in m if "gebucht (fundamental_a)" in x)
    assert "VSNT +0 Stück" in text and "Schlusskursen am 2026-01-05 (Ex-Tag laut Yahoo-Ereignis, unbereinigt" in text and "Tochter 5.45%" in text
    assert "Spitze +0.8800 Stück" in text and not any("kontrakte.yaml" in x for x in m)
    return text


def test_s7_tochter_zeile_ohne_stueck_mit_barausgleich(j):
    kauf_vor_ex(j)
    usd = j.kasse_je_waehrung("fundamental_a").get("USD", 0.0)
    beleg = versant(0, BAR_S7)
    beleg[0]["reportDate"] = "20260105"
    erg, m = _s7_buchen(j, beleg, "CA:66")
    _s7_pruefen(j, erg, m, usd)


def test_s7_ohne_tochter_zeile_barausgleich_aus_flex_bargeld(j):
    kauf_vor_ex(j)
    usd = j.kasse_je_waehrung("fundamental_a").get("USD", 0.0)
    andere = [{**CIL, "transactionID": "778", "description": "VSNT PAYMENT IN LIEU OF DIVIDEND"},           # Dividende: nein
              {**CIL, "transactionID": "779", "symbol": "XYZ", "conid": "5", "description": "XYZ CASH IN LIEU"},  # kein Bezug
              {**CIL, "transactionID": "780", "dateTime": "20260201"}]                                     # außerhalb
    erg, m = _s7_buchen(j, mutter_zeile(), "CA:67", flex=flex_mit_bargeld([CIL, *andere]))
    text = _s7_pruefen(j, erg, m, usd)
    assert "Barausgleich aus Flex-Bargeld 777 vom 2026-01-06" in text
    assert j.zustand(km.ABSPALTUNGEN)["CA:67"]["barbuchung"] == "777"


@pytest.mark.parametrize("bargeld", [None, [], [{**CIL, "dateTime": "20260201"}]])
def test_s7_weder_tochter_zeile_noch_barbuchung_abbruch(j, bargeld):
    kauf_vor_ex(j)
    erg, m = _s7_buchen(j, mutter_zeile(), "CA:67", flex=None if bargeld is None else flex_mit_bargeld(bargeld))
    assert not erg[0].ok and "keine Tochter im Beleg" in erg[0].text and j.bestand("fundamental_a") == {"CMCSA": 22}
    assert j.einstaende("fundamental_a")["CMCSA"]["w"] == pytest.approx(538.56)


def test_s7_zwei_passende_barbuchungen_abbruch(j):
    kauf_vor_ex(j)
    erg, m = _s7_buchen(j, mutter_zeile(), "CA:67", flex=flex_mit_bargeld([CIL, {**CIL, "transactionID": "781"}]))
    assert not erg[0].ok and "mehrere Barbuchungen" in erg[0].text


def test_s7_stichtag_02_01_im_beleg_aufteilung_trotzdem_am_ex_tag(j):
    """Nebenbefund S7: Beleg mit Stichtag 02.01. → trotzdem Ex-Tag 05.01. (Yahoo-Ereignis), nicht 02.01. mit 6,31 %."""
    kauf_vor_ex(j)
    usd = j.kasse_je_waehrung("fundamental_a").get("USD", 0.0)
    beleg = versant(0, BAR_S7)
    beleg[0]["reportDate"] = "20260102"
    erg, m = _s7_buchen(j, beleg, "CA:66")
    _s7_pruefen(j, erg, m, usd)
    assert j.zustand(km.ABSPALTUNGEN)["CA:66"]["anteil_tochter"] == pytest.approx(0.054543, abs=5e-7)


def test_s7_mutter_mit_rohkurs_trotz_spaeterem_split(j):
    kauf_vor_ex(j)
    usd = j.kasse_je_waehrung("fundamental_a").get("USD", 0.0)
    beleg = versant(0, BAR_S7)
    beleg[0]["reportDate"] = "20260105"
    erg, m = _s7_buchen(j, beleg, "CA:66", kurse_fn=kurse_s7(spaeterer_split=True))
    _s7_pruefen(j, erg, m, usd)
    assert j.zustand(km.ABSPALTUNGEN)["CA:66"]["c_mutter"] == pytest.approx(28.13)


def test_s7_ohne_yahoo_ereignis_wartet(j):
    kauf_vor_ex(j)
    beleg = versant(0, BAR_S7)
    beleg[0]["reportDate"] = "20260105"
    ohne = kurse_s7()
    def kurse_fn(t, tag):
        k = ohne(t, tag).copy()
        k["split"] = 0.0
        return k
    erg, m = _s7_buchen(j, beleg, "CA:66", kurse_fn=kurse_fn)
    assert not erg[0].ok and "Ex-Tag nicht bestimmbar" in erg[0].text and "Buchung wartet" in erg[0].text


def test_rohkurs_und_tochter_aus_beschreibung():
    k = kurse_s7(spaeterer_split=True)("CMCSA", None)
    assert km.rohkurs(k, "2026-01-05") == pytest.approx(28.13) and km.rohkurs(k, "2026-01-07") == pytest.approx(27.90)
    assert km.tochter_aus_beschreibung(f"{MUTTER} {SO} (VSNT, VERSANT MEDIA GROUP INC, US92536B1052)") == ("VSNT", "US92536B1052")
    assert km.tochter_aus_beschreibung("CMCSA(US20030N1019) SPLIT 2 FOR 1") is None


# --- Ex-Tag-Rückfall über die S5-Vorwarnung (Jakob 08.12.2026) -------------------------------------------------------------
def vorwarnung_cmcsa(termin="2026-01-02"):
    return {"stand": "2026-01-03T10:00:00", "eintraege": [
        {"schluessel": "0001166691-25-000999", "cik": 1166691, "symbol": "CMCSA", "quelle": "8-K der Mutter", "form": "8-K",
         "filed": "2025-12-10", "termin": termin, "tochter": None, "ausschnitt": "", "url": ""}]}


def kurse_ohne_ereignis():
    mit = kurse_s7()
    def laden(t, tag):
        k = mit(t, tag).copy()
        k["split"] = 0.0
        return k
    return laden


def _aptv_buchen(j, vorwarnungen):
    kauf_vor_ex(j)
    beleg = versant(0, BAR_S7)
    beleg[0]["reportDate"] = "20260105"
    pos = [Position("DU1", "CMCSA", 22, 28.13)]
    erkennen_und_buchen(j, beleg, pos, ticker_je_conid=TAB)
    km.bestaetigen(j, "CA:66", datetime(2026, 1, 6, 21, 0))
    m = []
    erg = km.buchen(j, ["fundamental_a"], pos, m, fx=FX, ticker_je_conid=TAB, jetzt=JETZT, schlusskurse=kurse_ohne_ereignis(),
                    vorwarnungen=vorwarnungen)
    return erg, m


def test_aptv_muster_ex_tag_aus_vorwarnung(j):
    """Kein Yahoo-Ereignis, Vorwarnung mit Verteilungstag Fr 02.01.2026 → Ex-Tag Mo 05.01.2026 (erster NYSE-Handelstag danach)."""
    erg, m = _aptv_buchen(j, vorwarnung_cmcsa())
    assert [b.ok for b in erg] == [True], m
    text = next(x for x in m if "gebucht (fundamental_a)" in x)
    assert "Schlusskursen am 2026-01-05 (Ex-Tag laut Vorwarnung 0001166691-25-000999" in text and "Tochter 5.45%" in text
    z = j.zustand(km.ABSPALTUNGEN)["CA:66"]
    assert z["anteil_tochter"] == pytest.approx(ANTEIL_S7) and z["ex_quelle"].startswith("Vorwarnung 0001166691-25-000999")


@pytest.mark.parametrize("vorwarnungen", [None, {"stand": "2026-01-03T10:00:00", "eintraege": []}, vorwarnung_cmcsa("2025-12-01")])
def test_aptv_muster_ohne_passende_vorwarnung_wartet(j, vorwarnungen):
    erg, m = _aptv_buchen(j, vorwarnungen)
    assert not erg[0].ok and "Ex-Tag nicht bestimmbar" in erg[0].text and "keine Vorwarnung" in erg[0].text


def test_yahoo_ereignis_hat_vorrang_vor_vorwarnung(j):
    kauf_vor_ex(j)
    beleg = versant(0, BAR_S7)
    beleg[0]["reportDate"] = "20260105"
    erg, m = _s7_buchen(j, beleg, "CA:66")
    assert erg[0].ok and j.zustand(km.ABSPALTUNGEN)["CA:66"]["ex_quelle"] == "Yahoo-Ereignis"
