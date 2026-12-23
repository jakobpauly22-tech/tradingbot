"""Seitendaten und Buchtexte der neuen Oberfläche (Jakob 23.12.2026, Schritt 1)."""
import json
import re
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import pytest

from test_ansicht import betrieb, erg_mit, journal, vorschlag  # noqa: F401
from tradingbot import meldung as mld
from tradingbot.betrieb import ansicht, umschichtung as um
from tradingbot.oberflaeche import daten, texte

WURZEL = Path(__file__).parents[2]


def saetze():
    for b, t in texte.BUECHER.items():
        for s in (t.ziel, *(s for _, s in t.regeln), *t.wissen):
            yield b, s


# --- Texte ------------------------------------------------------------------------------------------------------------------
def test_jede_zahl_hat_eine_quelle_und_die_quelle_stimmt():
    for b, s in saetze():
        zahlen = re.findall(r"\d", s.text.replace("S&P 500", ""))
        assert not zahlen or s.belege, f"{b}: „{s.text}“ ohne Quelle"
        for q in s.belege:
            inhalt = " ".join((WURZEL / q.datei).read_text(encoding="utf-8").split())
            assert " ".join(q.fundstelle.split()) in inhalt, f"{b}: Fundstelle fehlt in {q.datei}: {q.fundstelle}"


def test_prozentwerte_stehen_gerundet_in_der_quelle():
    """Jede Prozentzahl eines Satzes kommt (gerundet, ohne Vorzeichen) in seinen Fundstellen vor."""
    for b, s in saetze():
        quelle = {round(float(z.replace(",", ".")) + 1e-9, 1) for q in s.belege for z in re.findall(r"\d+,\d+|\d+\.\d+", q.fundstelle)}
        for z in re.findall(r"(\d+,\d)(?= %)", s.text):
            assert float(z.replace(",", ".")) in quelle, f"{b}: {z} % nicht in {quelle}"


def test_alle_buecher_haben_texte_und_unbekannte_brechen_nicht():
    assert set(texte.BUECHER) == set(betrieb()["buecher"])
    assert all(len(t.regeln) == 4 and t.wissen for t in texte.BUECHER.values())
    assert texte.buchtext("neu").name == "neu"


# --- Darstellung ------------------------------------------------------------------------------------------------------------
def test_zahlen_deutsch():
    assert daten.euro(9579.02) == "9.579 €" and daten.prozent(-0.0423) == "−4,2 %" and daten.prozent(0.0) == "0,0 %"
    assert daten.prozent(-0.0001) == "0,0 %" and daten.euro(None) == "–" and daten.geld(4.0, "USD") == "4,00 $"
    assert daten.tag("2026-12-28") == "28. Dez." and daten.kurzname("EUNN.DE") == "Aktien Japan" and daten.kurzname("SPYI.DE") == "Welt-ETF"


def test_pfade_werden_gekuerzt():
    x = daten.ohne_pfade({"a": [r"Sperrdatei: C:\Users\erika\Projekte\bot\daten\lauf.sperre belegt", "D:/x/y.txt", r"\\server\ordner\z.log"]})
    assert x == {"a": ["Sperrdatei: lauf.sperre belegt", "y.txt", "z.log"]}
    assert daten.ohne_pfade("Uhr 22:10, 12/2026, A: gut") == "Uhr 22:10, 12/2026, A: gut"


# --- Verlauf ----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("einz", [{"2026-11-03": 10_000.0}, {"2026-11-03": 10_000.0, "2026-11-05": 5_000.0}])
def test_verlauf_endet_bei_der_bisherigen_rendite(einz):
    e = pd.Series({pd.Timestamp(d): x for d, x in einz.items()})
    zusatz = e.iloc[1:].sum()
    werte = pd.Series({"2026-11-03": 9_990.0, "2026-11-04": 10_100.0, "2026-11-05": 9_800.0 + zusatz, "2026-11-06": 10_300.0 + zusatz})
    assert daten.verlauf_buch(werte, e).iloc[-1] - 1 == pytest.approx(ansicht.rendite_seit_messbeginn(werte, e), abs=1e-12)
    spyi = pd.Series({pd.Timestamp(d): k for d, k in (("2026-11-02", 99.0), ("2026-11-03", 100.0), ("2026-11-04", 101.0), ("2026-11-06", 104.0))})
    welt = daten.verlauf_welt(spyi, e, pd.to_datetime(werte.index))
    if not zusatz:
        assert welt.iloc[-1] - 1 == pytest.approx(ansicht.rendite_spyi(spyi, e, "2026-11-06"), abs=1e-12)
    assert pd.Timestamp("2026-11-05") not in welt.index                       # fehlender Schluss bleibt leer, nichts geschätzt


def test_verlauf_ohne_daten():
    leer = pd.Series(dtype=float)
    assert not len(daten.verlauf_buch(leer, leer)) and not len(daten.verlauf_welt(None, leer, []))
    assert list(daten.verlauf_buch(leer, pd.Series({pd.Timestamp("2026-11-03"): 100.0}))) == [1.0]


# --- Bücherseite --------------------------------------------------------------------------------------------------------------
def gefuellt(journal):
    journal.messbeginn_setzen("crossover", "2026-11-02")
    journal.ausfuehrung("alt1", "crossover:a", "EUNK.DE", 1, 10, 100.0, 1.0, "2026-11-03T09:00:00", waehrung="EUR", preis=100.0)
    journal.ausfuehrung("neu1", "crossover:b", "EUNN.DE", 1, 7, 70.0, 1.0, "2026-11-10T09:00:00", waehrung="EUR", preis=70.0)
    journal.zustand_speichern("crossover", {"nach": {"positionen": {"EUNK.DE": {"stop": 97.0}, "EUNN.DE": {"stop": 72.0}}}})
    for d, w in (("2026-11-03", 10_100.0), ("2026-11-04", 9_800.0), ("2026-11-10", 10_050.0)):
        journal.db.execute("INSERT INTO buchwerte (buch, tag, wert, kasse) VALUES ('crossover', ?, ?, 0)", (d, w))
    journal.db.commit()
    e = erg_mit([vorschlag(1, "crossover", "IUSA.DE")])
    e.kurse_eur = {"EUNK.DE": 100.0, "EUNN.DE": 71.0}
    e.buchwerte = {"crossover": 10_050.0}
    e.spyi = pd.Series({pd.Timestamp(d): k for d, k in (("2026-11-02", 10.0), ("2026-11-04", 10.1), ("2026-11-10", 10.2))})
    e.abgleich = "ok"
    return e


def seite(e, journal, letzter=None, jetzt=datetime(2026, 12, 22, 22, 10), b=None):
    return daten.buecherseite(e, journal, b or betrieb(), letzter=letzter, jetzt=jetzt)


def test_buecherseite_vollstaendig_und_json_faehig(journal):
    s = seite(gefuellt(journal), journal)
    json.dumps(s, allow_nan=False)
    assert s["fehler"] == [] and s["lage"]["art"] == "ok" and [b["id"] for b in s["buecher"]] == list(betrieb()["buecher"])
    c = next(b for b in s["buecher"] if b["id"] == "crossover")
    assert c["rendite"] == "+0,5 %" and c["welt"] == "+2,0 %" and c["unterschied"] == "−1,5 Punkte" and c["rueckgang"] == "−3,0 %"
    assert c["linie"][-1] == ["2026-11-10", 0.5] and c["vorschlaege"] == 1 and c["grund"] == ""
    assert {p["titel"]: p["luft"] for p in c["positionen"]} == {"Aktien Europa": "3,0 %", "Aktien Japan": "−1,4 %"}
    assert s["stops"][0] == {"titel": "Aktien Japan", "buch": "Crossover", "luft": "−1,4 %", "gerissen": True}
    m = next(b for b in s["buecher"] if b["id"] == "momentum")
    assert m["start"] == "noch nicht gestartet" and m["grund"] and m["rendite"] == "–"


def test_seit_dem_letzten_lauf(journal):
    e = gefuellt(journal)
    e.kurse = ["Kein Schluss für 12 Titel"]
    alt = {"beginn": "2026-11-09T22:05:00", "buecher": {"crossover": {"ausfuehrungen": ["alt1"], "kassenbuchungen": []}}}
    x = seite(e, journal, alt)["seit"]
    assert x["zeilen"] == ["Crossover hat 7 × Aktien Japan gekauft."] and x["luecken"] == ["Kein Schluss für 12 Titel"] and "9. Nov., 22:05" in x["kopf"]
    assert "noch keinen früheren Lauf" in seite(e, journal)["seit"]["kopf"]


def test_termine_aus_dem_kalender():
    x = daten.termine(datetime(2026, 12, 22, 22, 10), betrieb())
    assert [(t["tag"], t["text"]) for t in x] == [("23. Dez.", "Nächster Tageslauf"), ("30. Dez.", "Regime prüft die Lage"),
                                                  ("4. Jan.", "Momentum prüft das Jahresplus"), ("4. Jan.", "Fundamental-Bücher schichten um")]
    assert daten.termine(datetime(2026, 12, 23, 22, 10), betrieb())[0]["tag"] == "28. Dez."


def test_gestoppter_lauf_und_gestopptes_buch(journal):
    e = erg_mit()
    e.gestoppt = "Abgleich mit IBKR weicht ab"
    assert seite(e, journal)["lage"] == {"art": "fehler", "text": "Der Lauf ist gestoppt. Es kann nichts gesendet werden.", "genauer": "Abgleich mit IBKR weicht ab"}
    from tradingbot.betrieb import buchstopp
    je: dict = {}
    buchstopp.eintragen(je, "crossover", "IUSA.DE", [], "IUSA.DE: Bücher 3 Stück, IBKR 5 Stück")
    buchstopp.aktualisieren(journal, je, datetime(2026, 11, 10, 22, 0))
    s = seite(erg_mit(), journal)
    assert "Gestoppt: Crossover." in s["lage"]["text"] and s["buecher"][3]["stopp"]["quittierbar"] is False


def test_ein_kaputter_teil_verdeckt_die_anderen_nicht(journal, monkeypatch):
    monkeypatch.setattr(daten, "termine", lambda *a: 1 / 0)
    s = seite(gefuellt(journal), journal)
    assert s["fehler"] == ["Termine nicht verfügbar (ZeroDivisionError)"] and len(s["buecher"]) == 6


# --- Umschichtung -------------------------------------------------------------------------------------------------------------
def test_umschichtung_nutzt_das_lesemodul_und_schreibt_nichts(journal):
    b, e = betrieb(), erg_mit()
    e.umschichtung = um.meldungen(journal, b, datetime(2027, 1, 6, 21, 0))
    vorher = journal.db.execute("SELECT COUNT(*) FROM ereignisse").fetchone()[0]
    x = daten.umschichtung(e, journal, b, datetime(2027, 1, 6, 21, 0))
    frist = um.termin(datetime(2027, 1, 6, 21, 0), b).frist
    assert x["fundamental_a"]["text"] == f"Umschichtung steht aus, letzte Frist {daten.tag(frist, jahr=True)}, 24 Uhr." and x["fundamental_a"]["art"] == "fehler"
    assert "fundamental_a" in x["fundamental_a"]["genauer"] and set(x) == {"fundamental_a", "fundamental_b"}
    assert "ab 22:15 Uhr" in daten.umschichtung(erg_mit(), journal, b, datetime(2027, 1, 4, 21, 0))["fundamental_a"]["text"]
    assert daten.umschichtung(erg_mit(), journal, b, datetime(2026, 12, 23, 22, 0)) == {}
    assert daten.umschichtung(erg_mit(), journal, b, datetime(2027, 2, 1, 22, 0)) == {}
    assert journal.db.execute("SELECT COUNT(*) FROM ereignisse").fetchone()[0] == vorher


def test_umschichtung_steht_auf_der_buecherseite_und_fehler_haelt_nicht_auf(journal, monkeypatch):
    s = seite(erg_mit(), journal, jetzt=datetime(2027, 1, 6, 21, 0))
    assert next(b for b in s["buecher"] if b["id"] == "fundamental_b")["umschichtung"]["text"].startswith("Umschichtung steht aus, letzte Frist")
    assert next(b for b in s["buecher"] if b["id"] == "real")["umschichtung"] is None
    monkeypatch.setattr(um, "termin", lambda *a: 1 / 0)
    assert "Stand der Umschichtung nicht verfügbar (ZeroDivisionError)" in seite(erg_mit(), journal)["fehler"]


def test_seitendaten_aendern_das_journal_nicht(journal):
    e = gefuellt(journal)
    vorher = "\n".join(journal.db.iterdump())
    seite(e, journal)
    assert "\n".join(journal.db.iterdump()) == vorher


def test_gleicher_hinweis_fuer_mehrere_buecher_ist_ein_kasten():
    h = {"text": "Umschichtung steht aus.", "art": "fehler"}
    x = daten.zusammenfassen([("Fundamental A", {**h, "genauer": "a"}), ("Fundamental B", {**h, "genauer": "b"}), ("Regime", {**h, "text": "Anderes."})])
    assert [k["text"] for k in x] == ["Fundamental A und B: Umschichtung steht aus.", "Regime: Anderes."]
    assert x[0]["einzeln"] == [["Fundamental A", "a"], ["Fundamental B", "b"]] and x[1]["einzeln"] == []
    assert daten.namen_verbinden(["Crossover", "Momentum", "Regime"]) == "Crossover, Momentum und Regime"


def test_ausstehende_umschichtung_nennt_nicht_erst_das_naechste_quartal(journal):
    e = erg_mit()
    e.xetra = e.nyse = date(2027, 1, 5)
    s = daten.buecherseite(e, journal, betrieb(), letzter=None, jetzt=datetime(2027, 1, 6, 21, 0))
    a = next(b for b in s["buecher"] if b["id"] == "fundamental_a")
    assert a["grund"] == a["umschichtung"]["text"] and "04.2027" not in a["grund"]
    assert len(s["buchhinweise"]) == 1 and s["buchhinweise"][0]["text"].startswith("Fundamental A und B: Umschichtung steht aus")
