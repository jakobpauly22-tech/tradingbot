"""Abspaltungen S5 + S6 (Jakob 07.12.2026, docs/ABSPALTUNGEN.md): Vorwarnung aus 8-K und Form 10, Regel 5 (IP-Fall),
Kursreihe der Mutter (APTV-Muster, unplausibler Faktor).

IP-Fall nachgestellt: International Paper verteilt 0,36 DS-Smith-ADS je IP-Aktie, Verteilung 07.12.2026 (Bericht S1); der
8-K-Text ist nachgebildet, nicht der echte."""
from datetime import date

import pandas as pd
import pytest

from tradingbot.betrieb import abspaltung_vorwarnung as av
from tradingbot.betrieb import kapitalmassnahmen as km
from tradingbot.broker.basis import Position

from test_kapitalmassnahmen_a2 import erkennen_und_buchen, j  # noqa: F401
from test_kapitalmassnahmen_a3 import kauf_usd
from test_kapitalmassnahmen_a4 import TAB, versant

IP_8K = ("International Paper Company (the Company) announced that its Board of Directors approved the pro rata distribution of "
         "DS Smith American Depositary Shares to holders of Company common stock. Shareholders of record as of the close of "
         "business on November 20, 2026, the record date, will receive 0.36 DS Smith ADS for each share. The distribution is "
         "expected to occur on December 7, 2026.")


def einreichung(*doks) -> str:
    return "".join(f"<DOCUMENT>\n<TYPE>{typ}\n<TEXT><html><p>{text}</p></html></TEXT></DOCUMENT>" for typ, text in doks)


# --- Termin und Texte -----------------------------------------------------------------------------------------------------
def test_termin_aus_text():
    assert av.termin_aus_text(IP_8K, ab=date(2026, 11, 10)) == date(2026, 12, 7)
    hon = ("Record date set for June 15, 2026 Distribution expected to occur on June 29, 2026, with shareowners of record "
           "expected to receive one share of Honeywell Aerospace common stock for every two shares")
    assert av.termin_aus_text(hon) == date(2026, 6, 29)
    ctva = ("The dividend is expected to occur prior to 9:30 a.m., New York City time, on October 1, 2026, the distribution date. "
            "Stockholders of record as of the close of business on September 24, 2026, the record date")
    assert av.termin_aus_text(ctva) == date(2026, 10, 1)
    assert av.termin_aus_text("The record date for the spin-off is March 3, 2026.") is None
    assert av.termin_aus_text(IP_8K, ab=date(2026, 12, 8)) is None                     # nur Daten ab der Einreichung


def test_sec_feiertage_und_ankuendigung():
    assert av.sec_feiertag(date(2026, 10, 12)) and av.sec_feiertag(date(2026, 11, 11)) and av.sec_feiertag(date(2026, 11, 26))
    assert not av.sec_feiertag(date(2026, 4, 3))                                        # Karfreitag: EDGAR offen
    assert av.ankuendigung(IP_8K) is not None
    assert av.ankuendigung("Results reflect the spin-off of Versant, completed on January 2, 2026, as discontinued operations.") is None


def test_name_kern_und_mutter_im_form10():
    assert av.name_kern("HONEYWELL INTERNATIONAL INC /DE/") == "HONEYWELL INTERNATIONAL"
    assert av.name_kern("International Paper") == "INTERNATIONAL PAPER"
    text = "Vylor Inc. is currently a wholly owned subsidiary of Corteva, Inc. The distribution of Vylor shares to Corteva stockholders"
    assert av.nennt_mutter(text, "CORTEVA") is not None
    assert av.nennt_mutter("Corteva is a customer of ours.", "CORTEVA") is None
    assert av.nennt_mutter("Our capacity and the separation of duties", "APA") is None           # nur ganze Wörter
    assert av.nennt_mutter("The Trust makes monthly distributions to holders; Aptiv is a tenant.", "APTIV") is None


# --- Abruf im SEC-Lauf ----------------------------------------------------------------------------------------------------
class SecFake:
    def __init__(self):
        self.abgerufen = []

    def submissions(self, cik):
        if cik == 51434:                                                                # IP
            return {"filings": {"recent": {"form": ["8-K", "10-Q", "8-K"], "filingDate": ["2026-11-12", "2026-11-05", "2026-09-01"],
                                           "accessionNumber": ["0000051434-26-000100", "0000051434-26-000090", "0000051434-26-000050"]}}}, None
        return {"filings": {"recent": {"form": ["8-K"], "filingDate": ["2026-11-20"], "accessionNumber": ["0000000001-26-000001"]}}}, None

    def text_holen(self, url):
        self.abgerufen.append(url)
        if url.endswith("0000051434-26-000100.txt"):
            return einreichung(("8-K", "Item 8.01 Other Events. See press release."), ("EX-99.1", IP_8K))
        if url.endswith("0000000001-26-000001.txt"):
            return einreichung(("8-K", "Quarterly results and a stock repurchase program."))
        if "daily-index" in url:
            if url.endswith("form.20261116.idx"):
                return ("Form Type   Company Name   CIK   Date Filed   File Name\n-----\n"
                        "10-12B      Vylor Inc.      2090001      2026-11-16      edgar/data/2090001/0002090001-26-000001.txt\n"
                        "8-K         Irgendwer       123          2026-11-16      edgar/data/123/x.txt\n")
            assert not av.sec_feiertag(date.fromisoformat(f"{url[-12:-8]}-{url[-8:-6]}-{url[-6:-4]}"))   # Feiertage nie abgefragt
            return "Form Type   Company Name   CIK   Date Filed   File Name\n-----\n"
        if url.endswith("0002090001-26-000001.txt"):
            return einreichung(("10-12B", "Vylor is a subsidiary of Corteva. Corteva will complete the separation by a pro rata "
                                          "distribution, expected to occur on October 1, 2027."))
        raise AssertionError(url)


@pytest.fixture
def ablage(monkeypatch):
    speicher = {}
    monkeypatch.setattr(av, "lies", lambda rel: speicher.get(rel))
    monkeypatch.setattr(av, "schreibe", lambda rel, inhalt: speicher.__setitem__(rel, inhalt))
    return speicher


def test_abrufen_8k_und_form10(ablage):
    ablage[av.ZIELE] = av.ziele_bilden({"fundamental_a": {"IP": 50, "SPYI.DE": 3}}, {"A": ["CTVA", "IP"], "B": ["ABC"]},
                                       {"IP": 51434, "CTVA": 1755672, "ABC": 1}, {51434: "International Paper", 1755672: "Corteva",
                                                                                 1: "ABC Holdings"}, "2026-11-30")
    assert ablage[av.ZIELE]["titel"]["IP"]["gruende"] == ["Bestand fundamental_a", "Top 40 A"]
    stand, zeilen = av.abrufen(SecFake(), heute=date(2026, 11, 30))
    e = {x["symbol"]: x for x in stand["eintraege"]}
    assert set(e) == {"IP", "CTVA"}
    assert (e["IP"]["quelle"], e["IP"]["schluessel"], e["IP"]["termin"]) == ("8-K der Mutter", "0000051434-26-000100", "2026-12-07")
    assert (e["CTVA"]["quelle"], e["CTVA"]["tochter"], e["CTVA"]["termin"]) == ("Form 10 der Tochter", "Vylor Inc.", "2027-10-01")
    assert stand["seit"] == "2026-10-01" and stand["fehler"] == []                     # erster Abruf: 60 Tage
    assert any("VORWARNUNG: IP" in z and "07.12.2026" in z for z in zeilen)
    # zweiter Abruf: Fenster ab dem letzten minus 3 Tage, alte Einträge bleiben
    stand2, _ = av.abrufen(SecFake(), heute=date(2026, 12, 7))
    assert stand2["seit"] == "2026-11-27" and {x["symbol"] for x in stand2["eintraege"]} == {"IP", "CTVA"}


def test_abrufen_ohne_ziele(ablage):
    stand, zeilen = av.abrufen(SecFake(), heute=date(2026, 11, 30))
    assert stand == {} and "keine Ziele" in zeilen[0]


# --- Tageslauf: Meldung und Regel 5 (IP-Fall) -----------------------------------------------------------------------------
def ip_stand(stand_tag="2026-12-05"):
    e = {"schluessel": "0000051434-26-000100", "cik": 51434, "symbol": "IP", "quelle": "8-K der Mutter", "form": "8-K",
         "filed": "2026-11-12", "termin": "2026-12-07", "tochter": None, "ausschnitt": "", "url": ""}
    ziele = {"stand": "2026-12-04", "titel": {"IP": {"cik": 51434, "gruende": ["Bestand fundamental_a"], "name": "International Paper"}}}
    return {"stand": f"{stand_tag}T10:00:00", "eintraege": [e]}, ziele


def test_meldung_mit_termin_und_veraltet():
    stand, ziele = ip_stand()
    m = av.meldungen(stand, ziele, date(2026, 12, 7), [])
    assert m == ["Vorwarnung Abspaltung: IP – 8-K der Mutter 8-K vom 12.11.2026 (0000051434-26-000100); erwarteter Verteilungstag "
                 "07.12.2026; Bestand fundamental_a"]
    m = av.meldungen(*ip_stand("2026-11-20"), date(2026, 12, 7), [])
    assert m[0].startswith("Vorwarnung Abspaltung veraltet: letzter Abruf 20.11.2026")
    assert [x for x in av.meldungen(stand, ziele, date(2026, 12, 18), []) if "veraltet" not in x] == []   # > 10 Tage nach Termin
    assert av.meldungen(None, ziele, date(2026, 12, 7), []) == ["Vorwarnung Abspaltung: noch kein Abruf im SEC-Lauf"]


def test_regel5_ip(j):  # noqa: F811
    kauf_usd(j, "fundamental_a", "IP", 50, 40.0)                                         # gekauft 01.10.2026
    stand, ziele = ip_stand()
    buecher = ["crossover", "momentum", "fundamental_a"]
    assert av.ex_tag("2026-12-07") == date(2026, 12, 8)
    assert av.regel5(j, buecher, stand, ziele, date(2026, 12, 10), [], {}) == []          # erst 2 Xetra-Tage nach dem Ex-Tag
    stopp = av.regel5(j, buecher, stand, ziele, date(2026, 12, 11), [], {})
    assert [(b, t) for b, t, _ in stopp] == [("fundamental_a", "IP")]
    assert "Ex-Tag 08.12.2026, 3 Xetra-Handelstage danach kein Flex-Beleg SO" in stopp[0][2]
    assert av.regel5(j, buecher, stand, ziele, date(2026, 12, 11), [], {"IP": ["2026-12-08"]}) == []     # Flex-Beleg da
    assert av.regel5(j, buecher, stand, ziele, date(2026, 12, 11), [{"schluessel": "0000051434-26-000100"}], {}) == []
    assert av.regel5(j, ["crossover"], stand, ziele, date(2026, 12, 11), [], {}) == []   # Buch ohne IP


def test_regel5_stoppt_buch_ueber_buchstopp(j):  # noqa: F811
    from datetime import datetime

    from tradingbot.betrieb import buchstopp
    kauf_usd(j, "fundamental_a", "IP", 50, 40.0)
    je_buch = {}
    for b, t, text in av.regel5(j, ["fundamental_a"], *ip_stand(), date(2026, 12, 11), [], {}):
        buchstopp.eintragen(je_buch, b, t, [], text)
    buchstopp.aktualisieren(j, je_buch, datetime(2026, 12, 11, 21, 0))
    assert buchstopp.gestoppt(j)["fundamental_a"]["kategorie"] == buchstopp.KAT_OHNE


# --- S6: Kursreihe der Mutter ---------------------------------------------------------------------------------------------
def laden(mutter_split: dict, mutter=28.0, tochter=46.0):
    tage = pd.bdate_range("2026-10-20", "2026-11-13")
    m = pd.DataFrame({"close": mutter, "split": 0.0}, index=tage)
    for d, f in mutter_split.items():
        m.loc[pd.Timestamp(d), "split"] = f
    t = pd.DataFrame({"close": tochter, "split": 0.0}, index=tage[tage >= "2026-11-05"])
    return lambda ticker, bis, art: {"CMCSA": m, "VSNT": t}[ticker]


def test_s6_aptv_muster_und_plausibilitaet(j):  # noqa: F811
    kauf_usd(j, "fundamental_a", "CMCSA", 110, 30.0)
    erkennen_und_buchen(j, versant(4, "14.00"), [Position("DU1", "VSNT", 4, 45.0)], ticker_je_conid=TAB)   # SO am 05.11.2026
    heute = date(2026, 11, 10)
    m = av.kursreihe_mutter_pruefen(j, laden({}), heute, 0.05)
    assert len(m) == 1 and "ohne Yahoo-Ereignis" in m[0] and "APTV-Muster" in m[0] and "CMCSA" in m[0]
    erwartet = (28.0 + 0.04 * 46.0) / 28.0                                                   # 1,0657
    assert av.kursreihe_mutter_pruefen(j, laden({"2026-11-05": 1.067}), heute, 0.05) == []
    m = av.kursreihe_mutter_pruefen(j, laden({"2026-11-05": 1.25}), heute, 0.05)
    assert len(m) == 1 and "unplausibel" in m[0] and f"erwartet {erwartet:.4g}" in m[0]
    assert av.kursreihe_mutter_pruefen(j, laden({}), date(2026, 12, 10), 0.05) == []        # Stichtag älter als 30 Tage
    km.ablehnen(j, "CA:66")
    assert av.kursreihe_mutter_pruefen(j, laden({}), heute, 0.05) == []                     # abgelehnt: nicht geprüft


def test_rueckblick_mit_plaenen_ist_keine_ankuendigung():
    text = ("These Non-GAAP metrics do not include corporate overhead previously allocated to the EDS segment in periods prior to "
            "the spin-off. Management has implemented plans to substantially eliminate these costs following the spin-off.")
    assert av.ankuendigung(text) is None                                                # APTV, 8-K 03.11.2026 (Probe)


def test_s6_ex_tag_und_rohkurs_wie_einstandsaufteilung(j):  # noqa: F811
    """S6 seit 08.12.2026: Schlusskurse am Ex-Tag selbst (nicht der erste gemeinsame Tag danach), Mutter unbereinigt."""
    kauf_usd(j, "fundamental_a", "CMCSA", 110, 30.0)
    erkennen_und_buchen(j, versant(4, "14.00"), [Position("DU1", "VSNT", 4, 45.0)], ticker_je_conid=TAB)   # SO am 05.11.2026
    tage = pd.bdate_range("2026-10-20", "2026-11-13")
    m = pd.DataFrame({"close": 28.0, "split": 0.0}, index=tage)
    m.loc[pd.Timestamp("2026-11-05"), "split"] = 1.0657
    m.loc[pd.Timestamp("2026-11-10"), "split"] = 2.0                  # späterer Split: Yahoo halbiert alles davor
    m.loc[m.index < "2026-11-10", "close"] = 14.0
    t = pd.DataFrame({"close": 46.0, "split": 0.0}, index=tage[tage >= "2026-11-04"])   # Tochter schon vor dem Ex-Tag (when issued)
    t.loc[pd.Timestamp("2026-11-04"), "close"] = 99.0
    laden_ = lambda ticker, bis, art: {"CMCSA": m, "VSNT": t}[ticker]  # noqa: E731
    assert av.kursreihe_mutter_pruefen(j, laden_, date(2026, 11, 12), 0.03) == []           # 28,00 roh: erwartet 1,0657
    m.loc[pd.Timestamp("2026-11-05"), "split"] = 1.15
    msg = av.kursreihe_mutter_pruefen(j, laden_, date(2026, 11, 12), 0.03)
    assert len(msg) == 1 and "CMCSA 28.00 und VSNT 46.00 am Ex-Tag 05.11.2026 (unbereinigt)" in msg[0]


def test_s6_aptv_muster_nennt_ex_tag_der_vorwarnung(j):  # noqa: F811
    kauf_usd(j, "fundamental_a", "CMCSA", 110, 30.0)
    erkennen_und_buchen(j, versant(4, "14.00"), [Position("DU1", "VSNT", 4, 45.0)], ticker_je_conid=TAB)   # SO am 05.11.2026
    stand = {"stand": "2026-11-04T10:00:00", "eintraege": [
        {"schluessel": "X-1", "cik": 1, "symbol": "CMCSA", "quelle": "8-K der Mutter", "form": "8-K", "filed": "2026-10-20",
         "termin": "2026-11-04", "tochter": None, "ausschnitt": "", "url": ""}]}
    msg = av.kursreihe_mutter_pruefen(j, laden({}), date(2026, 11, 10), 0.05, vorwarnungen=stand)
    assert len(msg) == 1 and "APTV-Muster" in msg[0] and "Ex-Tag 05.11.2026 (Vorwarnung X-1" in msg[0]
    assert av.ex_tag_aus_vorwarnung(stand, "CMCSA", "2026-11-05")[0] == date(2026, 11, 5)
    assert av.ex_tag_aus_vorwarnung(stand, "CMCSA", "2026-12-05") is None and av.ex_tag_aus_vorwarnung(stand, "IP", "2026-11-05") is None


# --- Fehlende daily-index-Dateien, Schutzgrenze, Fälligkeit (Jakob 14.12.2026) ----------------------------------------------
from tradingbot.daten.abruf import DatenFehler  # noqa: E402
from tradingbot.daten.sec import SecGesperrt  # noqa: E402


class SecOhneIndex(SecFake):
    """Wie SecFake, aber die daily-index-Dateien der Tage in `fehlt` antworten 403 (SEC: AccessDenied für fehlende Objekte)."""

    def __init__(self, fehlt=(), status=403, submissions_403=False):
        super().__init__()
        self.fehlt, self.status, self.submissions_403 = set(fehlt), status, submissions_403

    def submissions(self, cik):
        if self.submissions_403:
            raise SecGesperrt("SEC HTTP 403 für submissions")
        return super().submissions(cik)

    def text_holen(self, url):
        if "daily-index" in url and url[-12:-4] in self.fehlt:
            if self.status == 403:
                raise SecGesperrt(f"SEC HTTP 403 für {url}")
            raise DatenFehler(f"SEC HTTP 404 für {url}")
        return super().text_holen(url)


def _ziele(ablage):
    ablage[av.ZIELE] = av.ziele_bilden({"fundamental_a": {"IP": 50}}, {"A": ["CTVA", "IP"]}, {"IP": 51434, "CTVA": 1755672},
                                       {51434: "International Paper", 1755672: "Corteva"}, "2026-11-30")


@pytest.mark.parametrize("status", [403, 404])
def test_fehlender_einzeltag_wird_uebersprungen(ablage, status):
    _ziele(ablage)
    stand, zeilen = av.abrufen(SecOhneIndex({"20261117"}, status), heute=date(2026, 11, 30))
    assert stand["fehlende_indextage"] == ["2026-11-17"] and stand["erfolgreich"] is True and stand["fehler"] == []
    assert {x["symbol"] for x in stand["eintraege"]} == {"IP", "CTVA"}                  # andere Tage liefen weiter
    assert any("daily-index fehlt für 17.11.2026" in z for z in zeilen) and av.meldungen_aus_zeilen(zeilen) == []
    assert stand["bis"] == "2026-11-30"


def test_schutzgrenze_mehr_als_zwei_werktage_am_stueck(ablage):
    _ziele(ablage)
    stand, zeilen = av.abrufen(SecOhneIndex({"20261119", "20261120", "20261123"}), heute=date(2026, 11, 30))
    m = av.meldungen_aus_zeilen(zeilen)
    assert len(m) == 1 and "daily-index fehlt seit 19.11.2026" in m[0]
    assert stand["erfolgreich"] is False and av.ist_faellig(stand)[0] is True
    assert stand["bis"] == "2026-11-18"                       # der nächste Lauf beginnt vor der Lücke (minus Überlappung)
    assert stand["letzter_erfolg"] is None


def test_schutzgrenze_zwei_fehlende_am_stueck_ohne_meldung(ablage):
    _ziele(ablage)
    stand, zeilen = av.abrufen(SecOhneIndex({"20261119", "20261120"}), heute=date(2026, 11, 30))
    assert av.meldungen_aus_zeilen(zeilen) == [] and stand["erfolgreich"] is True


def test_schutzgrenze_juengster_index_zu_alt():
    d = date
    tage = {d(2026, 12, 1): True, d(2026, 12, 2): True, d(2026, 12, 3): True, d(2026, 12, 4): True}
    assert av.index_schutzgrenze(tage) == ([], None)
    tage.update({d(2026, 12, 7): False, d(2026, 12, 8): False})
    assert av.index_schutzgrenze(tage)[0] == []                         # 2 Werktage ohne Index: noch ok
    tage[d(2026, 12, 9)] = False
    meldung, ab = av.index_schutzgrenze(tage)
    assert ab == d(2026, 12, 7) and "daily-index fehlt seit 07.12.2026" in meldung[0] and "04.12.2026" in meldung[0]
    assert meldung[0].startswith(av.MELDUNG)


def test_schutzgrenze_kein_index_im_fenster():
    meldung, ab = av.index_schutzgrenze({date(2026, 12, 7): False, date(2026, 12, 8): False, date(2026, 12, 9): False})
    assert ab == date(2026, 12, 7) and "kein Index im Fenster" in meldung[0]


def test_403_auf_submissions_bleibt_abbruch_mit_meldung(ablage):
    _ziele(ablage)
    stand, zeilen = av.abrufen(SecOhneIndex(submissions_403=True), heute=date(2026, 11, 30))
    assert av.meldungen_aus_zeilen(zeilen) and "abgebrochen" in zeilen[0] and zeilen[0].startswith(av.MELDUNG)
    gespeichert = ablage[av.VORWARNUNGEN]
    assert gespeichert["erfolgreich"] is False and av.ist_faellig(gespeichert)[0] is True and gespeichert["eintraege"] == []


def test_ist_faellig():
    assert av.ist_faellig(None)[0] is True
    assert av.ist_faellig({"erfolgreich": False, "letzter_versuch": "2026-12-13T12:00:00"})[0] is True
    assert av.ist_faellig({"erfolgreich": True})[0] is False
    assert av.ist_faellig({"stand": "2026-12-07T10:00:00", "eintraege": []})[0] is False      # Stand aus der Zeit vor dem Feld


def test_fehlschlag_vermerken_erhaelt_eintraege(ablage):
    ablage[av.VORWARNUNGEN] = {"stand": "2026-12-01T10:00:00", "bis": "2026-12-01", "eintraege": [{"x": 1}], "erfolgreich": True}
    av.fehlschlag_vermerken("kaputt")
    s = ablage[av.VORWARNUNGEN]
    assert s["erfolgreich"] is False and s["eintraege"] == [{"x": 1}] and s["bis"] == "2026-12-01" and s["abbruch"] == "kaputt"


# --- Top 40 je Rangliste getrennt übernehmen (Fehler vom 07.12.2026, behoben 23.12.2026) ----------------------------------
class JournalFake:
    def bestand(self, buch):
        return {"HELD": 3} if buch == "fundamental_a" else {}


CIK = {"HELD": 1, "ALTA": 2, "ALTB": 3, "NEUA": 4, "NEUB": 5}


@pytest.fixture
def ziele_ablegen(ablage, monkeypatch):
    from tradingbot.betrieb import tageslauf as tl
    from tradingbot.daten import universum

    u = pd.DataFrame({"ticker": list(CIK), "cik": list(CIK.values()), "name": [f"{t} Inc." for t in CIK], "bis": pd.NaT})
    monkeypatch.setattr(universum, "lade_universum", lambda **k: (u, {}))
    ablage[av.ZIELE] = av.ziele_bilden({"fundamental_a": {"HELD": 3}}, {"A": ["ALTA", "HELD"], "B": ["ALTB"]}, CIK, {}, "2026-12-01")
    return lambda top: (tl._vorwarnung_ziele_ablegen(JournalFake(), ["fundamental_a", "fundamental_b"], top, None, date(2026, 12, 7)), ablage[av.ZIELE])


@pytest.mark.parametrize("top, a, b, stand", [
    ({"A": ["NEUA"]}, ["NEUA"], ["ALTB"], {"A": "2026-12-07", "B": "2026-12-01"}),                       # nur A bewertet
    ({"B": ["NEUB"]}, ["HELD", "ALTA"], ["NEUB"], {"A": "2026-12-01", "B": "2026-12-07"}),               # nur B bewertet (der Fehler)
    ({}, ["HELD", "ALTA"], ["ALTB"], {"A": "2026-12-01", "B": "2026-12-01"}),                            # keine
    ({"A": ["NEUA"], "B": ["NEUB"]}, ["NEUA"], ["NEUB"], {"A": "2026-12-07", "B": "2026-12-07"})])       # beide
def test_top_40_werden_je_rangliste_getrennt_uebernommen(ziele_ablegen, top, a, b, stand):
    vorher = {k: list(v) for k, v in top.items()}
    meldungen, ziele = ziele_ablegen(top)
    assert (av.top_aus(ziele, "A"), av.top_aus(ziele, "B"), ziele["top_stand"], ziele["stand"]) == (a, b, stand, "2026-12-07")
    assert "Bestand fundamental_a" in ziele["titel"]["HELD"]["gruende"] and top == vorher
    if len(top) == 2:
        assert meldungen == []
    else:
        assert len(meldungen) == 1 and "01.12.2026" in meldungen[0] and "übernommen" in meldungen[0]


def test_alter_bleibt_ueber_mehrere_laeufe_und_fehlende_liste_wird_gemeldet(ziele_ablegen, ablage):
    for _ in range(3):
        meldungen, ziele = ziele_ablegen({})
    assert ziele["top_stand"] == {"A": "2026-12-01", "B": "2026-12-01"}
    ablage[av.ZIELE] = {"stand": "2026-12-21", "titel": {"ALTB": {"cik": 3, "gruende": ["Top 40 B"]}}}    # Datei wie am 21.12.2026
    meldungen, ziele = ziele_ablegen({})
    assert ziele["top_stand"] == {"A": None, "B": None}
    assert "A fehlt, B mit unbekanntem Alter (1 Titel)" in meldungen[0]


def test_top_ergaenzen_aendert_nur_die_eine_rangliste():
    alt = {"stand": "2026-12-21", "titel": {"HELD": {"cik": 1, "gruende": ["Bestand fundamental_a"], "name": "H"},
                                            "ALTB": {"cik": 3, "gruende": ["Top 40 B"], "name": "B"}}}
    neu = av.top_ergaenzen(alt, "A", {"HELD": {"cik": 1, "name": "H"}, "NEUA": {"cik": 4, "name": "N"}}, "2026-12-21")
    assert av.top_aus(neu, "A") == ["HELD", "NEUA"] and av.top_aus(neu, "B") == ["ALTB"] and neu["stand"] == "2026-12-21"
    assert neu["top_stand"] == {"A": "2026-12-21", "B": None} and alt["titel"]["HELD"]["gruende"] == ["Bestand fundamental_a"]
    ersetzt = av.top_ergaenzen(neu, "B", {"NEUA": {"cik": 4, "name": "N"}}, "2026-12-21")
    assert av.top_aus(ersetzt, "B") == ["NEUA"] and "ALTB" not in ersetzt["titel"]
    with pytest.raises(ValueError):
        av.top_ergaenzen(neu, "A", {"NEUA": {"cik": 4, "name": "N"}}, "2026-12-18")


def test_zielliste_aendert_keine_vorschlaege(tmp_path, monkeypatch):
    from test_tageslauf import KOSTEN, lauf
    from tradingbot.betrieb.journal import Journal
    from tradingbot.konfiguration import lade_konfiguration
    from tradingbot.daten import universum
    from tradingbot.risiko.manager import RiskManager

    u = pd.DataFrame({"ticker": list(CIK), "cik": list(CIK.values()), "name": list(CIK), "bis": pd.NaT})
    monkeypatch.setattr(universum, "lade_universum", lambda **k: (u, {}))
    aus = {}
    for name, alt in (("leer", None), ("alt", {"stand": "2026-12-21", "titel": {"ALTB": {"cik": 3, "gruende": ["Top 40 B"]}}})):
        speicher = {av.ZIELE: alt}
        monkeypatch.setattr(av, "lies", speicher.get)
        monkeypatch.setattr(av, "schreibe", speicher.__setitem__)
        j2 = Journal(tmp_path / f"{name}.sqlite")
        lauf(j2, RiskManager(lade_konfiguration("risiko"), lade_konfiguration("betrieb"), KOSTEN, tmp_path / name), vorwarnung=True)
        aus[name] = j2.db.execute("SELECT buch, ticker, richtung, stueck, limit_preis, stop, frei, status FROM vorschlaege ORDER BY 1, 2, 3").fetchall()
        assert set(speicher[av.ZIELE]["top_stand"]) == {"A", "B"}
        j2.schliessen()
    assert aus["leer"] and [tuple(z) for z in aus["leer"]] == [tuple(z) for z in aus["alt"]]
