"""Zusatzteile des Protokolls je Lauf (Schritt 2, Jakob 23.12.2026): Meldungsarten, Vergleich mit dem letzten Lauf, Bücher,
Einstellungen, Datenstand. Alle Beträge sind erfunden."""
import ast
import json
import random
from datetime import date, datetime
from pathlib import Path

import pytest

from test_ansicht import betrieb, erg_mit, journal  # noqa: F401
from test_laufprotokoll import lesen, protokoll
from tradingbot import meldung as mld
from tradingbot.betrieb import ansicht, laufvergleich as lv
from tradingbot.betrieb.laufprotokoll import STAND_VERSION, buch_stand

QUELLE = Path(__file__).parents[2] / "src" / "tradingbot"


# --- Art der Meldung ------------------------------------------------------------------------------------------------------
def test_meldung_ist_text_mit_art():
    m = mld.fehler("Gateway nicht verbunden")
    assert m == "Gateway nicht verbunden" and isinstance(m, str) and mld.art(m) == mld.FEHLER
    assert mld.art("irgendein Text, Fehler, gesichert") == mld.UNKLAR        # nie aus dem Wortlaut geraten, nie still ok
    assert mld.art(mld.wie(m, f"S&P: {m}")) == mld.FEHLER and mld.art(mld.wie("roh", "S&P: roh")) == mld.UNKLAR
    assert json.loads(json.dumps([m])) == [str(m)]


def test_fenster_nutzt_die_festgelegte_art():
    assert ansicht.meldungsart(mld.info("Fehler im Wortlaut, trotzdem nur Info")) == "info"
    assert ansicht.meldungsart(mld.fehler("alles gut")) == "fehler"


def test_tageslauf_haengt_nur_eingeordnete_texte_an():
    """Neue Meldungen im Tageslauf brauchen eine Art: erg.meldungen.append("…") ohne Merkmal fällt hier auf. Der Sendeweg
    (freigeben_und_senden, _senden) folgt erst mit Schritt 3 und zählt bis dahin als „unklar“."""
    roh = []
    for name in ("betrieb/tageslauf.py", "betrieb/regimebuch.py", "betrieb/dividenden.py", "betrieb/kapitalmassnahmen.py", "betrieb/zinsen.py",
                 "betrieb/kursluecken.py", "betrieb/buchstopp.py", "betrieb/secmeldungen.py"):
        baum = ast.parse((QUELLE / name).read_text(encoding="utf-8"))
        for fn in [f for f in baum.body if isinstance(f, ast.FunctionDef) and f.name not in ("freigeben_und_senden", "_senden")]:
            for k in ast.walk(fn):
                if (isinstance(k, ast.Call) and isinstance(k.func, ast.Attribute) and k.func.attr == "append" and k.args
                        and ast.unparse(k.func.value) == "erg.meldungen" and isinstance(k.args[0], (ast.JoinedStr, ast.Constant))):
                    roh.append(f"{name}:{k.lineno}")
    assert roh == []


# --- Zusammenfassung --------------------------------------------------------------------------------------------------------
def test_fehler_und_neues_oben_unveraendertes_darunter_nichts_faellt_weg():
    letzter = {"meldungen": [["hinweis", "alt H"], ["fehler", "alt F"], ["unklar", "alt U"]]}
    meldungen = [mld.info("gut"), mld.hinweis("alt H"), mld.hinweis("neu H"), mld.fehler("alt F"), mld.fehler("neu F"), "alt U", "neu U", mld.ok("ja")]
    z = lv.zusammenfassung(meldungen, [("22:10:00", "Order gesendet"), ("22:11:00", mld.info("getrennt"))], letzter)
    assert z == ["Fehler: 2", "  - alt F (auch im letzten Lauf)", "  - neu F", "Neue Hinweise: 1", "  - neu H",
                 "Unklar (Art noch nicht festgelegt, bitte ansehen): 2", "  - neu U", "  - 22:10:00 Order gesendet",
                 "Hinweise, unverändert seit dem letzten Lauf: 2", "  - alt H", "  - alt U [unklar]",
                 "Infos und bestandene Prüfungen: 3 (vollständig unten)"]


def test_alle_meldungen_mit_stopp_sofort_und_datenbefunden():
    e = erg_mit()
    e.gestoppt, e.sofort = "Abgleich weicht ab", ["Test", "Nur sofort"]
    e.befunde = {"fundamental_a": ["ADBE: Schluss fehlt", "BBY: Schluss fehlt", "Reihe leer"]}
    m = lv.alle_meldungen(e)
    assert [(mld.art(x), str(x)) for x in m] == [
        ("unklar", "Test"), ("fehler", "Abgleich weicht ab"), ("hinweis", "Nur sofort"),
        ("hinweis", "Datenprüfung fundamental_a, keine Vorschläge: Schluss fehlt (2 Titel: ADBE, BBY)"),
        ("hinweis", "Datenprüfung fundamental_a, keine Vorschläge: Reihe leer")]


# --- Aufteilung der Änderung -------------------------------------------------------------------------------------------------
def stand(journal, buch, kurse, fx):
    """Vergleichsstand mit Buchwert aus Kasse und Kursen in der Handelswährung."""
    e = erg_mit()
    e.fx = {"USD": fx}
    waehrung = {t: z["waehrung"] or "EUR" for t, z in journal.einstaende(buch).items()}
    e.kurse_eur = {t: k / (fx if waehrung.get(t) == "USD" else 1.0) for t, k in kurse.items()}
    e.buchwerte = {buch: journal.kasse_bewertet(buch, e.fx) + sum(s * e.kurse_eur[t] for t, s in journal.bestand(buch).items())}
    return buch_stand(e, journal, buch), e.fx


def kauf(j, nr, buch, ticker, richtung, stueck, preis, waehrung="EUR", gebuehr=1.0, fx=1.1):
    f = fx if waehrung == "USD" else 1.0
    j.ausfuehrung(nr, f"{buch}:x{nr}", ticker, richtung, stueck, preis / f, gebuehr / f, "2026-12-22T09:00:00", waehrung=waehrung, preis=preis,
                  gebuehr=gebuehr, gebuehr_waehrung=waehrung)


def test_aufteilung_von_hand(journal):
    b = "fundamental_a"
    journal.tausch("t0", f"{b}:t0", "EUR", "USD", 1000.0, 1100.0, 2.0, "2026-12-21")
    kauf(journal, "a", b, "AAA", 1, 5, 100.0, "USD")
    alt, fx0 = stand(journal, b, {"AAA": 100.0}, 1.10)
    kauf(journal, "b", b, "AAA", 1, 2, 108.0, "USD", gebuehr=0.5)
    journal.kassenbuchung(beleg_id="d1", buch=b, art="ersatzzahlung", waehrung="USD", betrag=4.0, betrag_eur=3.2)
    neu, fx1 = stand(journal, b, {"AAA": 110.0}, 1.25)
    teile, rest, gruende = lv.aenderung(journal, b, alt, fx0, neu, fx1)
    assert teile["Kurs"] == pytest.approx(5 * 10 / 1.25) and teile["Handel"] == pytest.approx(2 * 2 / 1.25)
    assert teile["Gebühren"] == pytest.approx(-0.5 / 1.25) and teile["Dividenden"] == pytest.approx(4 / 1.25)
    assert teile["Währung"] == pytest.approx((5 * 100 + 1100 - 500 - 1) * (1 / 1.25 - 1 / 1.10))
    assert rest == pytest.approx(0, abs=1e-9) and gruende == []


@pytest.mark.parametrize("saat", range(25))
def test_summe_der_teile_ist_immer_die_aenderung(journal, saat):
    """Zufällige Käufe, Verkäufe (auch ganz), Tausche, Dividenden und Kurse: ohne Sonderfall bleibt kein Rest."""
    z, b, nr = random.Random(saat), "fundamental_a", 0
    titel = {"AAA": "USD", "BBB": "USD", "CCC.DE": "EUR"}

    def handeln(n):
        nonlocal nr
        for _ in range(n):
            nr += 1
            t = z.choice(list(titel))
            s = journal.bestand(b).get(t, 0)
            richtung, stueck = (-1, z.choice([s, 1])) if s and z.random() < 0.5 else (1, z.randint(1, 9))
            kauf(journal, f"e{nr}", b, t, richtung, stueck, z.uniform(20, 200), titel[t], gebuehr=z.uniform(0, 2))
            if z.random() < 0.4:
                nr += 1
                ibkr = z.choice([{}, {"gebuehr_ibkr": 2.0, "gebuehr_ibkr_waehrung": "USD"}])
                journal.tausch(f"t{nr}", f"{b}:t{nr}", *z.choice([("EUR", "USD"), ("USD", "EUR")]), z.uniform(50, 500), z.uniform(50, 500), 1.8,
                               "2026-12-22", **ibkr)
            if z.random() < 0.4:
                journal.kassenbuchung(beleg_id=f"d{nr}", buch=b, art=z.choice(["ersatzzahlung", "zinsen"]), waehrung=z.choice(["EUR", "USD"]),
                                      betrag=z.uniform(-5, 20), betrag_eur=1.0)
    handeln(6)
    alt, fx0 = stand(journal, b, {t: z.uniform(20, 200) for t in titel}, z.uniform(1.0, 1.3))
    handeln(8)
    neu, fx1 = stand(journal, b, {t: z.uniform(20, 200) for t in titel}, z.uniform(1.0, 1.3))
    teile, rest, gruende = lv.aenderung(journal, b, alt, fx0, neu, fx1)
    assert rest == pytest.approx(0, abs=1e-6) and gruende == []
    assert sum(teile.values()) == pytest.approx(neu["buchwert"] - alt["buchwert"], abs=1e-6)


def test_nicht_trennbares_bleibt_im_rest_mit_grund(journal):
    b = "crossover"
    kauf(journal, "a", b, "AAA.DE", 1, 10, 50.0)
    alt, fx = stand(journal, b, {"AAA.DE": 50.0}, 1.1)
    neu, _ = stand(journal, b, {"AAA.DE": 52.0}, 1.1)
    ohne = json.loads(json.dumps(alt))
    ohne["positionen"]["AAA.DE"]["kurs"] = None
    teile, rest, gruende = lv.aenderung(journal, b, ohne, fx, neu, fx)
    assert teile["Kurs"] == 0 and rest == pytest.approx(20) and gruende == ["AAA.DE: Kurs fehlt im letzten Lauf"]
    split = json.loads(json.dumps(alt))
    split["positionen"]["AAA.DE"]["stueck"] = 5
    _, _, gruende = lv.aenderung(journal, b, split, fx, neu, fx)
    assert gruende == ["AAA.DE: Stückzahl ohne Ausführung geändert (Kapitalmaßnahme oder Berichtigung)"]
    ersetzt = json.loads(json.dumps(alt)) | {"ausfuehrungen": ["angenommen-1"]}
    assert "frühere Buchung nachträglich ersetzt" in lv.aenderung(journal, b, ersetzt, fx, neu, fx)[2]


def test_ohne_schluss_vom_tag_steht_der_letzte_kurs_mit_datum(journal):
    import pandas as pd

    from tradingbot.betrieb.kursluecken import Lader

    reihe = pd.DataFrame({"close": [118.4, 123.45, None]}, index=pd.to_datetime(["2026-12-18", "2026-12-21", "2026-12-22"]))
    lader = Lader(lambda t, bis, art: reihe)
    lader("AAA", date(2026, 12, 22), "us")
    kauf(journal, "a", "fundamental_a", "AAA", 1, 5, 100.0, "USD")
    e = erg_mit()
    e.letzte_schluesse, e.kursstand = lader.letzte, {"AAA": date(2026, 12, 21)}
    z = lv.buch_zeilen(e, journal, "fundamental_a", False, buch_stand(e, journal, "fundamental_a"), [])
    zeile = next(x for x in z if x.startswith("  AAA "))
    assert "123,45 USD  21.12.2026" in zeile and "alter Kurs, nicht bewertet" in zeile


# --- im Protokoll --------------------------------------------------------------------------------------------------------------
def lauf(ordner, journal, tag, kurs, meldungen, **kw):
    lp = protokoll(ordner, jetzt_fn=lambda: datetime(2026, 12, tag, 22, 0), **kw)
    lp.beginnen()
    e = erg_mit()
    e.xetra, e.fx, e.meldungen = date(2026, 12, tag), {"USD": 1.1}, meldungen
    if kurs is not None:
        e.kurse_eur = {"AAA.DE": kurs}
        e.buchwerte = {"crossover": journal.kasse_je_waehrung("crossover")["EUR"] + 10 * kurs}
    lp.berechnet(e, journal)
    lp.schliessen()
    assert lp.probleme_abholen() == []
    return lesen(lp)


def test_erster_lauf_dann_vergleich_auch_ueber_einen_lauf_ohne_kurs(tmp_path, journal):
    kauf(journal, "a", "crossover", "AAA.DE", 1, 10, 50.0)
    t1 = lauf(tmp_path, journal, 21, 50.0, [mld.hinweis("Lücke")])
    assert "Erster Lauf mit Vergleich" in t1 and "Neue Hinweise: 1\n  - Lücke" in t1 and "Änderung: erster Lauf mit Vergleich" in t1
    t2 = lauf(tmp_path, journal, 22, None, [mld.hinweis("Lücke"), mld.fehler("Gateway fehlt")])
    assert "Vergleich mit: echter Lauf vom 21.12.2026 22:00" in t2 and "Fehler: 1\n  - Gateway fehlt" in t2 and "Neue Hinweise: keine" in t2
    assert "unverändert seit dem letzten Lauf: 1\n  - Lücke" in t2 and "== crossover: heute kein Buchwert ==" in t2
    assert "1 von 1 Titeln ohne Schluss" in t2
    t3 = lauf(tmp_path, journal, 23, 52.0, [])
    assert "Vergleich mit: echter Lauf vom 22.12.2026" in t3 and "Änderung seit echter Lauf vom 21.12.2026 22:00: +20,00 €" in t3
    assert "Kurs +20,00, Handel 0,00, Gebühren 0,00" in t3 and "Rest" not in t3.split("STAND NACH DER BERECHNUNG")[0]
    reihe = [t3.index(x) for x in ("ZUSAMMENFASSUNG", "AKTIONEN", "EINSTELLUNGEN SEIT", "BÜCHER", "DATENSTAND", "STAND NACH DER BERECHNUNG")]
    assert reihe == sorted(reihe)


def test_probe_auf_kopie_vergleicht_mit_dem_letzten_echten_lauf(tmp_path, journal):
    lauf(tmp_path / "echt", journal, 21, None, [mld.hinweis("Lücke")])
    probe = {"lauf": "Probe", "vergleich": [tmp_path / "echt"]}
    for _ in range(2):                                     # auch die zweite Probe gegen den echten Lauf
        assert "Vergleich mit: echter Lauf vom 21.12.2026" in lauf(tmp_path / "probe", journal, 22, None, [], **probe)
    assert "Vergleich mit: Probe vom" in lauf(tmp_path / "probe", journal, 23, None, [], lauf="Probe", vergleich=[tmp_path / "leer"])


def test_staende_uebergehen_kaputte_und_alte_formate(tmp_path):
    (tmp_path / "2026-12-21_1.json").write_text(json.dumps({"version": STAND_VERSION, "beginn": "2026-12-21T22:00:00"}), encoding="utf-8")
    (tmp_path / "2026-12-22_1.json").write_text("{kaputt", encoding="utf-8")
    (tmp_path / "2026-12-23_1.json").write_text('{"version": 1}', encoding="utf-8")
    assert [s["beginn"] for s in lv.staende([tmp_path / "fehlt", tmp_path], STAND_VERSION)] == ["2026-12-21T22:00:00"]


def test_fehler_in_einem_teil_verdeckt_die_anderen_nicht(tmp_path, journal, monkeypatch):
    monkeypatch.setattr(lv, "buch_zeilen", lambda *a: 1 / 0)
    lp = protokoll(tmp_path)
    lp.beginnen()
    lp.berechnet(erg_mit(), journal)
    t = lesen(lp)
    assert "nicht berechenbar (ZeroDivisionError" in t and "DATENSTAND" in t and "STAND NACH DER BERECHNUNG" in t
    assert any("nicht berechenbar" in p for p in lp.probleme_abholen())


# --- Einstellungen und Datenstand ------------------------------------------------------------------------------------------------
def test_geaenderte_einstellungen_mit_zeilen():
    alt, neu = {"einstellungen": {"a.yaml": "1", "b.yaml": "2", "weg.yaml": "3"}}, {"a.yaml": "9", "b.yaml": "2", "neu.yaml": "4"}
    z = lv.einstellungen_geaendert(alt, neu, {"a.yaml": "x: 1\ny: 3\n"}, {"1": "x: 1\ny: 2\n"}.get)
    assert z == ["a.yaml: geändert", "  - y: 2", "  + y: 3", "neu.yaml: neu", "weg.yaml: entfernt"]
    assert "nicht abgelegt" in lv.einstellungen_geaendert(alt, {**neu, "a.yaml": "8"}, {"a.yaml": ""}, lambda s: None)[0]
    assert lv.einstellungen_geaendert(alt, alt["einstellungen"], {}, None) == ["keine"]
    assert "erster Lauf mit Vergleich" in lv.einstellungen_geaendert(None, neu, {}, None)[0]


def test_datenstand_aus_dateien_und_ohne_dateien(tmp_path, journal):
    e = erg_mit()
    e.kursstand, e.fx = {"SPYI.DE": date(2026, 11, 9), "IUSA.DE": date(2026, 11, 10), "EURUSD=X": date(2026, 11, 10)}, {"USD": 1.0704}
    ordner = tmp_path / "betrieb"
    for name, inhalt in {"cache/sec/STAND.json": '{"letzter_erfolg": "2026-11-09T19:24:00", "erfolgreich": true}',
                         "alphavantage/messung.jsonl": '{"zeit": "2026-11-10T18:15:09", "ticker": "IUSA.DE", "schluss_da": false, "letzter_tag": "2026-11-09"}\n',
                         "waechter.log": "2026-11-09T22:25:00 | alt\n2026-11-10T22:25:01 | Tageslauf lief heute\n"}.items():
        (ordner / name).parent.mkdir(parents=True, exist_ok=True)
        (ordner / name).write_text(inhalt, encoding="utf-8")
    (tmp_path / "ziel" / "datensicherung" / "verzeichnis").mkdir(parents=True)
    (tmp_path / "ziel" / "datensicherung" / "verzeichnis" / "taeglich_1.json.xz").write_bytes(b"x")
    b = {"flex": {"token_gueltig_bis": date(2026, 11, 20)}}
    t = "\n".join(lv.datenstand(e, journal, b, ordner, tmp_path / "ziel", date(2026, 11, 10)))
    for teil in ("Kurse Xetra (Yahoo): 2 Reihen, neuester Schluss 10.11.2026", "älter: SPYI.DE (09.11.2026)", "EURUSD (Yahoo): 1,0704, vom 10.11.2026",
                 "Kurse US (Yahoo): heute nichts geladen", "Kurslücken: keine offen", "erfolgreicher Lauf 09.11.2026 19:24", "10.11.2026 18:15 (IUSA.DE)",
                 "noch nicht da", "1 Stände am Ziel", "noch 10 Tage", "2026-11-10 22:25:01 | Tageslauf lief heute"):
        assert teil in t
    leer = lv.datenstand(e, journal, {}, tmp_path / "nichts", None, date(2026, 11, 10))
    assert len(leer) == 9 and sum("keine Datei" in x for x in leer) == 3 and any("Flex-Token: nicht lesbar" in x for x in leer)
