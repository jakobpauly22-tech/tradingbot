"""Erwartete Dividende auf den Gutschriftstag (Jakob 17.12.2026): Kassenerhöhung über 10 € passt zu einer Teilmenge
erwarteter Dividenden → Vormerkung „Dividende, Flex-Beleg folgt“ statt Stopp; Bestätigung per Flex, Frist, Abweichung.

Echter Fall 16.12.2026: Kasse USD +14,36 = Ersatzzahlungen BBY 10 × 0,96 + DPZ 2 × 1,99 + HCA 1 × 0,78 (Ex-Tag 15.12.),
Bestände wie im Journal (fundamental_a/b hier als a/b), Sätze wie bei Yahoo, Flex-Beleg am Folgetag."""
from datetime import date

import pytest

from tradingbot.betrieb import benachrichtigung as bn
from tradingbot.betrieb import dividenden as dv
from tradingbot.betrieb.journal import Journal
from tradingbot.betrieb.tageslauf import kassenabgleich

FX = {"USD": 1.17}
TOL = 0.05
CONID = {"BBY": 101, "DPZ": 102, "HCA": 103, "DIS": 104}
YAHOO = {"BBY": [("2026-09-16", 0.95), ("2026-12-15", 0.96)], "DPZ": [("2026-12-15", 1.99)], "HCA": [("2026-12-15", 0.78)],
         "DIS": [("2026-07-08", 0.75), ("2026-12-16", 1.00)]}


def yahoo(ticker):
    return YAHOO.get(ticker, [])


def yahoo_satz(ticker, ex_tag):
    t = [s for e, s in YAHOO.get(ticker, []) if e == ex_tag]
    return (t[0], "") if len(t) == 1 else (None, "kein Satz")


@pytest.fixture
def journal(tmp_path):
    j = Journal(tmp_path / "journal.sqlite")
    for n in ("a", "b"):
        j.buch_anlegen(n, 10_000.0)
    for buch, ticker, stueck in (("a", "BBY", 5), ("b", "BBY", 5), ("a", "DPZ", 1), ("b", "DPZ", 1), ("a", "HCA", 1), ("a", "DIS", 4)):
        j.db.execute("INSERT INTO ausfuehrungen (exec_id, order_ref, buch, ticker, richtung, stueck, preis_eur, gebuehr_eur, zeit, "
                     "waehrung, preis) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                     (f"{buch}-{ticker}", f"{buch}:x", buch, ticker, 1, stueck, 0.0, 0.0, "2026-12-01T15:35:00", "USD", 0.0))
    j.db.commit()
    yield j
    j.schliessen()


class Konto:
    def __init__(self, kasse):
        self.kasse = kasse

    def kasse_je_waehrung(self):
        return dict(self.kasse)

    def aufgelaufene_zinsen(self):
        return {"USD": 0.0}

    def aufgelaufene_dividenden(self):
        return {}


def konfig(an=True):
    return {"sicherheit": {"abgleich_kasse_toleranz": TOL, "abgleich_buchung_ohne_buchbezug_max": 10.0},
            "dividenden": {"vormerkung": False, "accrued_dividend_ausweis": "unbekannt", "vormerkung_frist_handelstage": 3,
                           "erwartet_vormerkung": an, "erwartet_fenster_tage": 45, "quellensteuersaetze": [0.0, 0.15, 0.30]},
            "buecher": {"a": {}, "b": {}}}


def basis_und_zugang(j, b, zugang, quelle=yahoo):
    """15.12. Kassenbasis festhalten, 16.12. Kasse USD + zugang."""
    k0 = {"EUR": 1_000_000.0 + sum(j.kasse_je_waehrung(n)["EUR"] for n in "ab") - 20_000,
          "USD": 600.0 + sum(j.kasse_je_waehrung(n).get("USD", 0.0) for n in "ab")}
    kassenabgleich(j, ["a", "b"], Konto(k0), b, heute="2026-12-15", dividenden_quelle=quelle)
    k1 = {**k0, "USD": round(k0["USD"] + zugang, 2)}
    return kassenabgleich(j, ["a", "b"], Konto(k1), b, heute="2026-12-16", dividenden_quelle=quelle), k1


def flex(tid, sym, betrag, typ="Payment In Lieu Of Dividends", ex="20261215", gutschrift="20261216"):
    return {"transactionID": tid, "type": typ, "amount": str(betrag), "currency": "USD", "conid": str(CONID[sym]), "symbol": sym,
            "exDate": ex if typ != "Withholding Tax" else "", "dateTime": ex, "reportDate": gutschrift,
            "description": f"{sym}(US0000000000) PAYMENT IN LIEU OF DIVIDEND (Ordinary Dividend)", "actionID": f"A-{sym}",
            "levelOfDetail": "DETAIL"}


def buchen(j, zeilen):
    v = dv.verbuchen(j, ["a", "b"], dv.belege_aus_flex(zeilen), ticker_je_conid={c: t for t, c in CONID.items()}, fx=FX,
                     toleranz=TOL, quelle="Flex Test", satz_quelle=yahoo_satz)
    assert v.stopp == [], v.stopp


# --- Fall 16.12.2026 ---------------------------------------------------------------------------------------------------
def test_fall_16_12_bby_dpz_hca_ergeben_14_36_und_werden_vorgemerkt(journal):
    b = konfig()
    (diff, text), _ = basis_und_zugang(journal, b, 14.36)
    assert diff == [], diff
    v = journal.zustand("_konto")["dividende_erwartet"]
    assert len(v) == 1 and v[0]["betrag"] == 14.36 and v[0]["satz"] == 0.0 and v[0]["mehrdeutig"] == 1
    assert {t["ticker"]: t["betrag"] for t in v[0]["titel"]} == {"BBY": 9.60, "DPZ": 3.98, "HCA": 0.78}
    assert v[0]["titel"][0]["stueck"] == {"a": 5.0, "b": 5.0}
    assert "Dividende erwartet" in text and "BBY 9.60 (Ex-Tag 2026-12-15)" in text and "brutto" in text
    assert journal.kassenbuchungen() == []                                  # keine Buchung ohne Flex-Beleg
    assert "kassenbasis" in journal.zustand("_konto") and "buchungen_ohne_buchbezug" not in journal.zustand("_konto")


def test_fall_16_12_bestaetigung_durch_flex_am_folgetag_ohne_doppelzaehlung(journal):
    b = konfig()
    (_, _), kasse = basis_und_zugang(journal, b, 14.36)
    buchen(journal, [flex("T1", "BBY", 9.60), flex("T2", "DPZ", 3.98), flex("T3", "HCA", 0.78)])
    k = dv.vormerkungen_klaeren(journal, b, date(2026, 12, 17), TOL)
    assert k.stopp == {}
    assert any(m.startswith("Erwartete Dividende USD 14.36 vom 2026-12-16 durch Flex bestätigt") for m in k.meldungen), k.meldungen
    konto = journal.zustand("_konto")
    assert konto["dividende_erwartet"] == [] and set(konto["dividende_erwartet_belege"]) == {"T1", "T2", "T3"}
    # endgültige Buchung je Buch aus Flex: BBY 4,80/4,80, DPZ 1,99/1,99, HCA 0,78 in a
    assert round(sum(z["betrag"] for z in journal.kassenbuchungen("buch='a'")), 2) == 7.57
    assert round(sum(z["betrag"] for z in journal.kassenbuchungen("buch='b'")), 2) == 6.79
    diff, text = kassenabgleich(journal, ["a", "b"], Konto(kasse), b, heute="2026-12-17", dividenden_quelle=yahoo)
    assert diff == [] and "stimmt" in text and "erwartet" not in text
    assert dv.vormerkungen_klaeren(journal, b, date(2026, 12, 18), TOL).meldungen == []   # nichts doppelt


def test_ohne_schalter_stoppt_der_fall_16_12_wie_bisher(journal):
    (diff, _), _ = basis_und_zugang(journal, konfig(an=False), 14.36)
    assert len(diff) == 1 and "Abweichung +14.36" in diff[0] and "unerklärte Buchung" in diff[0]


# --- Gegenfälle --------------------------------------------------------------------------------------------------------
def test_ohne_passende_dividende_stoppt(journal):
    (diff, _), _ = basis_und_zugang(journal, konfig(), 14.36, quelle=lambda t: [])
    assert len(diff) == 1 and "unerklärte Buchung" in diff[0] and "keine erwartete Dividende in dieser Währung" in diff[0]
    assert "dividende_erwartet" not in journal.zustand("_konto")


def test_rest_ueber_der_grenze_stoppt(journal):
    (diff, _), _ = basis_und_zugang(journal, konfig(), 14.36 + 4.00 + 10.50)       # alle vier + 10,50 unerklärt
    assert len(diff) == 1 and "Abweichung +28.86" in diff[0] and "Rest über der Grenze" in diff[0]
    assert "dividende_erwartet" not in journal.zustand("_konto")


def test_rest_bis_zur_grenze_als_vermutet(journal):
    b = konfig()
    (diff, text), _ = basis_und_zugang(journal, b, 14.36 + 4.00 + 6.00)             # alle vier + 6,00 unerklärt
    assert diff == [], diff
    konto = journal.zustand("_konto")
    assert konto["dividende_erwartet"][0]["betrag"] == 18.36
    assert konto["buchungen_ohne_buchbezug"][0]["posten"] == [{"waehrung": "USD", "betrag": 6.0}]
    assert "Rest neben erwarteter Dividende 18.36" in text


def test_netto_mit_15_prozent_quellensteuer(journal):
    # BBY 9,60 − 1,44 = 8,16; DPZ 3,98 − 0,60 = 3,38 → 11,54 (keine brutto-Teilmenge trifft genau)
    (diff, _), _ = basis_und_zugang(journal, konfig(), 11.54)
    assert diff == []
    v = journal.zustand("_konto")["dividende_erwartet"][0]
    assert v["satz"] == 0.15 and {t["ticker"] for t in v["titel"]} == {"BBY", "DPZ"}
    assert "Quellensteuer 15 %" in dv.erwartet_text(v)


def test_kleine_erhoehung_bleibt_beim_bisherigen_weg(journal):
    (diff, text), _ = basis_und_zugang(journal, konfig(), 4.00, quelle=lambda t: pytest.fail("Yahoo nur über 10 €"))
    assert diff == [] and "Buchung ohne Buchbezug" in text


def test_yahoo_fehler_stoppt_mit_hinweis(journal):
    def kaputt(ticker):
        raise ConnectionError
    (diff, _), _ = basis_und_zugang(journal, konfig(), 14.36, quelle=kaputt)
    assert "unerklärte Buchung" in diff[0] and any("Yahoo ohne Antwort" in z and "BBY (ConnectionError)" in z for z in diff)


# --- Frist und Abweichung ---------------------------------------------------------------------------------------------
def test_ohne_flex_beleg_nach_drei_handelstagen_stopp(journal):
    b = konfig()
    basis_und_zugang(journal, b, 14.36)
    assert dv.vormerkungen_klaeren(journal, b, date(2026, 12, 21), TOL).stopp == {}   # Do, Fr, Mo: 3 Handelstage
    k = dv.vormerkungen_klaeren(journal, b, date(2026, 12, 22), TOL)
    text = dv.stopptext(k, [])
    assert text.startswith(dv.KAT_ERWARTET_FRIST) and "BBY, DPZ, HCA" in text
    assert bn.stopp_kurz(text) == "Erwartete Dividende ohne Flex-Beleg nach Frist; betroffen: Kasse USD"
    assert journal.zustand("_konto")["dividende_erwartet"]                          # bleibt offen bis zur Klärung


def test_teilweise_belegt_wartet_auf_den_rest(journal):
    b = konfig()
    basis_und_zugang(journal, b, 14.36)
    buchen(journal, [flex("T1", "BBY", 9.60), flex("T2", "DPZ", 3.98)])
    k = dv.vormerkungen_klaeren(journal, b, date(2026, 12, 17), TOL)
    assert k.stopp == {} and journal.zustand("_konto")["dividende_erwartet"]


def test_flex_weicht_ab_stoppt(journal):
    b = konfig()
    basis_und_zugang(journal, b, 14.36)
    YAHOO_ALT = dict(YAHOO)
    try:
        YAHOO["HCA"] = [("2026-12-15", 0.90)]                                      # Flex bucht 0,90 statt 0,78
        buchen(journal, [flex("T1", "BBY", 9.60), flex("T2", "DPZ", 3.98), flex("T3", "HCA", 0.90)])
    finally:
        YAHOO.update(YAHOO_ALT)
    text = dv.stopptext(dv.vormerkungen_klaeren(journal, b, date(2026, 12, 17), TOL), [])
    assert text.startswith(dv.KAT_ERWARTET_ABWEICHUNG) and "vorgemerkt 14.36" in text and "Flex netto 14.48" in text


# --- Bausteine ----------------------------------------------------------------------------------------------------------
def test_kandidaten_ohne_gebuchte_und_ohne_kauf_am_ex_tag(journal):
    journal.db.execute("INSERT INTO ausfuehrungen (exec_id, order_ref, buch, ticker, richtung, stueck, preis_eur, gebuehr_eur, zeit, "
                       "waehrung, preis) VALUES ('x','b:x','b','HCA',1,3,0,0,'2026-12-15T15:35:00','USD',0)")   # Kauf am Ex-Tag
    journal.db.commit()
    buchen(journal, [flex("T2", "DPZ", 3.98)])                                       # DPZ schon gebucht
    k = dv.erwartete_dividenden(journal, ["a", "b"], date(2026, 12, 16), fenster_tage=45, saetze=[0.0, 0.15], quelle=yahoo)
    assert [(x["ticker"], x["ex_tag"], x["brutto"]) for x in k] == [("BBY", "2026-12-15", 9.60), ("HCA", "2026-12-15", 0.78),
                                                                   ("DIS", "2026-12-16", 4.00)]
    assert k[0]["netto"] == {0.0: 9.60, 0.15: 8.16}


def test_toleranz_waechst_mit_der_zahl_der_titel():
    assert dv.erwartet_toleranz(1, TOL) == TOL and dv.erwartet_toleranz(5, TOL) == TOL and dv.erwartet_toleranz(8, TOL) == 0.08


def kand(ticker, brutto, ex="2026-12-15"):
    return {"ticker": ticker, "waehrung": "USD", "ex_tag": ex, "satz": brutto, "stueck": {"a": 1.0}, "brutto": brutto,
            "netto": {0.0: brutto}}


def test_mehrdeutig_wird_gemeldet():
    z = dv.erwartet_zuordnen([kand("X", 6.0), kand("Y", 6.0), kand("Z", 5.0)], 11.0, [0.0], TOL, 10.0)
    assert z["ok"] and z["betrag"] == 11.0 and z["mehrdeutig"] == 2


def test_mehr_als_zwoelf_kandidaten_keine_suche():
    z = dv.erwartet_zuordnen([kand(f"T{i}", 1.0 + i) for i in range(13)], 12.0, [0.0], TOL, 10.0)
    assert not z["ok"] and "mehr als 12" in z["grund"]


# --- Meldungen und Konfiguration ----------------------------------------------------------------------------------------
def test_kurzfassung_und_telegram_zeigen_erwartete_dividende(journal):
    basis_und_zugang(journal, konfig(), 14.36)
    mit = bn.kassenzeilen(journal, eurobetraege=True, seit="2099-01-01")
    assert "Dividende erwartet, Flex-Beleg folgt: USD 14,36 (BBY, DPZ, HCA; seit 2026-12-16)" in mit
    ohne = bn.kassenzeilen(journal, eurobetraege=False, seit="2099-01-01")
    assert ohne == ["Dividende erwartet, Flex-Beleg folgt (BBY, DPZ, HCA; seit 2026-12-16)"]


def test_konfiguration_erwartet_an():
    from tradingbot.konfiguration import lade_konfiguration

    cfg = dv.erwartet_einstellungen(lade_konfiguration("betrieb"))
    assert cfg == {"an": True, "fenster_tage": 45, "saetze": [0.0, 0.15, 0.30], "frist": 3}
