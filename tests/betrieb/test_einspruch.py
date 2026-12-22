"""Einspruch-Protokoll (Jakob 22.12.2026; docs/BETRIEB.md, Nachtrag, E1–E6): Grenze, Rücknahme, Kette, Handrechnungen,
Abgleich mit W1/W2, Oberfläche ohne Wirkung auf Auswahl, Freigabe und Journal, Review unverändert außer dem Abschnitt."""
import importlib.util
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

from test_ansicht import betrieb, journal, vorschlag  # noqa: F401
from test_ausfuehrung_messung import _o, _orders
from test_oberflaeche_neu import dialoge, wurzel  # noqa: F401
from test_quartalsreview import aufbau, rechnen  # noqa: F401
from tradingbot.betrieb import ausfuehrung_messung as am, einspruch as es, quartalsreview as qr
from tradingbot.betrieb.prognose_vorwaerts import UngeprueftKontrolle

BERLIN = ZoneInfo("Europe/Berlin")
ABEND, MORGEN = datetime(2026, 12, 22, 22, 10, tzinfo=BERLIN), datetime(2026, 12, 23, 9, 0, tzinfo=BERLIN)


def zeile(vid="crossover-1", ticker="IUSA.DE", richtung=-1, erstellt="2026-12-22T21:00:00+01:00", **k):
    return {"id": vid, "buch": "crossover", "ticker": ticker, "art": "etf", "richtung": richtung, "stueck": 27, "signaltag": "2026-12-22",
            "erstellt": erstellt, "status": "vorgeschlagen", **k}


@pytest.fixture
def p(tmp_path):
    return es.Protokoll(tmp_path / es.DATEI)


# --- E3 ---------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("erstellt, ticker, erwartet", [
    ("2026-12-22T21:00:00+01:00", "IUSA.DE", "2026-12-23T09:00:00+01:00"),
    ("2026-12-23T08:59:00+01:00", "IUSA.DE", "2026-12-23T09:00:00+01:00"),
    ("2026-12-23T09:00:00+01:00", "IUSA.DE", "2026-12-28T09:00:00+01:00"),        # 24.–26.12. Xetra zu, dann Wochenende
    ("2026-12-22T21:00:00+01:00", "BBY", "2026-12-23T15:30:00+01:00"),
    ("2026-12-24T21:00:00+01:00", "BBY", "2026-12-28T15:30:00+01:00"),
])
def test_grenze_ist_die_naechste_boerseneroeffnung(erstellt, ticker, erwartet):
    assert es.grenze(erstellt, ticker) == datetime.fromisoformat(erwartet)


def test_rechtzeitig_nachtraeglich_und_ruecknahme(p):
    assert "nachträglich" not in p.eintragen(zeile("a"), "Kosten", "", ABEND)
    assert p.eintragen(zeile("b"), "Kosten", "", MORGEN).endswith("nachträglich")
    s = p.stand()
    assert (s["a"]["nachtraeglich"], s["b"]["nachtraeglich"]) == (False, True)
    p.zuruecknehmen("a", ABEND)                                        # vor der Grenze: zählt nicht
    assert "a" not in p.stand()
    p.eintragen(zeile("a"), "Klumpen", "", ABEND)
    assert "zählt weiter" in p.zuruecknehmen("a", MORGEN)              # ab der Grenze: zählt weiter, vermerkt
    s = p.stand()["a"]
    assert s["zurueckgenommen"] and not s["nachtraeglich"] and s["grund"] == "Klumpen"
    with pytest.raises(ValueError, match="nichts zurückzunehmen"):
        p.zuruecknehmen("a", MORGEN)


def test_neuer_grund_aendert_die_rechtzeitigkeit_nicht_und_ausfuehrung_vor_eroeffnung_zaehlt(p):
    p.eintragen(zeile("a"), "Kosten", "", ABEND)
    p.eintragen(zeile("a"), es.SONSTIGES, "zu früh", MORGEN)
    s = p.stand()["a"]
    assert (s["grund"], s["text"], s["nachtraeglich"]) == (es.SONSTIGES, "zu früh", False)
    assert es.stand(p.saetze(), {"a": pd.Timestamp("2026-12-22T21:30:00+01:00")})["a"]["nachtraeglich"]


def test_gruende_veto_und_devisentausch(p):
    assert "Kein Verkauf im Rücksetzer" in es.GRUENDE
    for z, grund in ((zeile(), "Grund auswählen"), (zeile(), es.SONSTIGES), (zeile(status="veto"), "Kosten"), (zeile(art="fx"), "Kosten")):
        with pytest.raises(ValueError):
            p.eintragen(z, grund, "", ABEND)
    assert p.saetze() == [] and not p.datei.exists()


def test_kette_bricht_bei_veraenderter_zeile(p):
    p.eintragen(zeile("a"), "Kosten", "", ABEND)
    p.eintragen(zeile("b"), "Kosten", "", ABEND)
    p.datei.write_bytes(p.datei.read_bytes().replace(b"Kosten", b"Klumpen", 1))
    with pytest.raises(UngeprueftKontrolle):
        p.saetze()


def test_probe_schreibt_nur_in_die_schicht(tmp_path):
    from tradingbot.daten.schicht import aktive_schicht, probe_schicht
    from tradingbot.konfiguration import PROJEKT_WURZEL

    datei = PROJEKT_WURZEL / "daten" / "betrieb" / es.DATEI
    vorher = datei.read_bytes() if datei.exists() else None
    with probe_schicht(tmp_path / "schicht"):
        q = es.Protokoll(datei)
        q.eintragen(zeile("nur-probe"), "Kosten", "", ABEND)
        assert "nur-probe" in q.stand() and aktive_schicht() is not None
    assert (datei.read_bytes() if datei.exists() else None) == vorher


# --- E4, E5: Handrechnungen ---------------------------------------------------------------------------------------------------
def _satz(vid, ticker, richtung, zeit=ABEND, vermerk=""):
    return {"art": "einspruch", "vorschlag": vid, "buch": "crossover", "ticker": ticker, "richtung": richtung, "stueck": 1, "signaltag": "2026-12-22",
            "grund": "Kosten", "text": "", "zeit": zeit.isoformat(), "grenze": "2026-12-23T09:00:00+01:00", "vermerk": vermerk}


def _werten(saetze, orders, stichtag="2027-03-31", kurse=None, signaltage=None, **k):
    v = pd.DataFrame([{"id": o["ref"].split(":")[1], "signaltag": (signaltage or {}).get(o["ref"].split(":")[1], "2026-12-22"), "status": "ausgefuehrt"}
                      for _, o in orders.iterrows()])
    a = pd.DataFrame([{"order_ref": o["ref"], "zeit": f"{pd.Timestamp(o['tag']):%Y-%m-%d}T08:30:00+00:00", "preis": o["preis"], "preis_eur": o["preis"] / k.get("eurusd", 1.0),
                       "stueck": o["stueck"]} for _, o in orders.iterrows()])
    return es.auswerten("crossover", saetze, v, a, orders, kurse or (lambda t: None), stichtag, faelle=k.get("faelle")).set_index("vorschlag")


KAUF_VORHER = _o("2026-11-04", 1, 27, 60.0, ref="crossover:alt")
ALT = {"alt": "2026-11-03"}


def _reihe(tage: dict, split=None):
    k = pd.DataFrame({"close": list(tage.values()), "split": 0.0}, index=pd.DatetimeIndex(list(tage)))
    for t, f in (split or {}).items():
        k.loc[pd.Timestamp(t), "split"] = f
    return k


def test_verkauf_bis_zum_wiedereinstieg():
    o = _orders(KAUF_VORHER, _o("2026-12-23", -1, 27, 64.0, ref="crossover:v"), _o("2027-01-08", 1, 54, 66.0, ref="crossover:k"))
    d = _werten([_satz("v", "IUSA.DE", -1)], o, signaltage=ALT)
    # Halten statt Verkaufen: 27 · (66 − 64) + 3 € Verkauf + 3 € Wiedereinstieg anteilig 27/54
    assert d.loc["v", "wert"] == pytest.approx(54 + 3 + 1.5) and d.loc["v", "wert_bp"] == pytest.approx(58.5 / (27 * 64) * 1e4)
    assert (d.loc["v", "gruppe"], d.loc["v", "stand"], d.loc["v", "abgleich"]) == ("einspruch", "bewertet", "")
    assert "alt" not in d.index                                        # Signaltag vor dem 22.12.2026: nicht in der Vergleichsgruppe
    assert d.loc["k", "gruppe"] == "ohne"


def test_verkauf_ohne_wiedereinstieg_und_offen_und_fehlender_kurs():
    o = _orders(KAUF_VORHER, _o("2026-12-23", -1, 27, 64.0, ref="crossover:v"))
    ende = pd.Timestamp(es._tag_nach("2026-12-23", 20, "xetra"))
    assert am.handelstage_zwischen("2026-12-23", ende, "xetra") == 20
    k = {"IUSA.DE": _reihe({"2026-12-23": 64.0, ende: 60.0})}
    d = _werten([_satz("v", "IUSA.DE", -1)], o, kurse=k.get, signaltage=ALT)
    assert d.loc["v", "wert"] == pytest.approx(27 * (60 - 64) + 3) and d.loc["v", "bis"] == ende          # Verkauf war richtig: negativ
    assert _werten([_satz("v", "IUSA.DE", -1)], o, stichtag=ende - pd.Timedelta(days=1), kurse=k.get, signaltage=ALT).loc["v", "stand"] == "offen"
    assert _werten([_satz("v", "IUSA.DE", -1)], o, signaltage=ALT).loc["v", "stand"] == "nicht bewertbar"
    mit_split = {"IUSA.DE": _reihe({"2026-12-23": 64.0, "2027-01-05": 32.0, ende: 30.0}, split={"2027-01-05": 2.0})}
    assert _werten([_satz("v", "IUSA.DE", -1)], o, kurse=mit_split.get, signaltage=ALT).loc["v", "stand"] == "nicht bewertbar"


def test_kauf_bis_zum_ausstieg_und_in_dollar():
    o = _orders(_o("2026-12-23", 1, 10, 100.0, ticker="BBY", ref="crossover:k", gebuehr=1.0), _o("2027-01-05", -1, 4, 95.0, ticker="BBY", ref="crossover:t"),
                _o("2027-01-08", -1, 6, 90.0, ticker="BBY", ref="crossover:v", gebuehr=1.0))
    d = _werten([_satz("k", "BBY", 1)], o, eurusd=1.25)
    # nicht kaufen: 10 · (100 − 90) USD / 1,25 + 1 € Kauf + 1 € Ausstieg (10 > 6: volle Gebühr); Teilverkauf beendet den Fall nicht
    assert d.loc["k", "wert"] == pytest.approx(80 + 2) and d.loc["k", "bis"] == pd.Timestamp("2027-01-08")
    assert d.loc["k", "wert_bp"] == pytest.approx(82 / (1000 / 1.25) * 1e4)


def test_abgleich_mit_whipsaw_und_fehlausbruch():
    o = _orders(_o("2026-12-23", 1, 10, 100.0, 99.5, ref="crossover:k1"), _o("2027-01-05", -1, 10, 95.0, 95.5, ref="crossover:v1"),
                _o("2027-01-12", 1, 9, 98.0, 97.0, ref="crossover:k2"))
    f = am.faelle(o)
    d = _werten([_satz("k1", "IUSA.DE", 1), _satz("v1", "IUSA.DE", -1)], o, faelle=f)
    assert d.loc["k1", "wert"] == f["fehlausbruch"].iloc[0]["kosten"] == pytest.approx(10 * 5 + 6) and d.loc["k1", "abgleich"] == "W2"
    assert d.loc["v1", "wert"] == f["whipsaw"].iloc[0]["kosten"] and d.loc["v1", "abgleich"] == "W1"
    eigen = _werten([_satz("k1", "IUSA.DE", 1)], o)
    assert eigen.loc["k1", "wert"] == pytest.approx(d.loc["k1", "wert"])                # gleiche Rechnung bei gleicher Stückzahl


def test_gruppen_und_nicht_ausgefuehrte():
    o = _orders(_o("2026-12-23", 1, 10, 100.0, ref="crossover:a"), _o("2026-12-23", 1, 10, 100.0, ticker="EUNM.DE", ref="crossover:b"),
                _o("2026-12-23", 1, 10, 100.0, ticker="EUNN.DE", ref="crossover:c"))
    saetze = [_satz("a", "IUSA.DE", 1), _satz("b", "EUNM.DE", 1, zeit=MORGEN, vermerk="x"), _satz("z", "EUNK.DE", 1)]
    d = _werten(saetze, o)
    assert dict(d["gruppe"]) == {"a": "einspruch", "b": "nachtraeglich", "c": "ohne", "z": "einspruch"}
    assert d.loc["z", "stand"] == "nicht ausgeführt"


# --- E6: Review ---------------------------------------------------------------------------------------------------------------
def test_review_ohne_einspruch_nur_ein_satz_und_mit_einspruch_uebrige_kennzahlen_gleich(aufbau, tmp_path):  # noqa: F811
    ohne = rechnen(aufbau)
    md = qr.review_md(ohne).split("## Einspruch (nur Protokoll)")[1].split("## Über alle")[0]
    assert "keine Einsprüche" in md and "einspruch:" not in qr.kennzahlen_csv(ohne)
    vorher = aufbau.journal.read_bytes()
    aufbau.einsprueche = tmp_path / es.DATEI
    q = es.Protokoll(aufbau.einsprueche)
    q.eintragen({**zeile("v2", "SPYI.DE", 1, "2026-12-14T19:00:00"), "buch": "real", "signaltag": "2026-12-14"}, "Klumpen", "a|b", ABEND)
    q.eintragen({**zeile("v9", "SPYI.DE", 1, "2026-12-01T19:00:00"), "buch": "real", "signaltag": "2026-12-01"}, "Kosten", "", ABEND)
    mit = rechnen(aufbau)
    zeilen = [z for z in qr.kennzahlen_csv(mit).splitlines() if "einspruch:" not in z]
    assert zeilen == qr.kennzahlen_csv(ohne).splitlines() and "einspruch:" in qr.kennzahlen_csv(mit)
    assert aufbau.journal.read_bytes() == vorher and str(aufbau.einsprueche) in mit.gelesen
    md = qr.review_md(mit).split("## Einspruch (nur Protokoll)")[1].split("## Über alle")[0]
    assert "Klumpen: a/b" in md and "| nicht ausgeführt |" in md and "verfallen" in md
    assert mit.buecher["real"].wert("einspruch:nicht_ausgefuehrt:gesamt") == 1


def test_review_unterschied_je_buch_und_richtung(aufbau, monkeypatch):  # noqa: F811
    aufbau.einsprueche = aufbau.journal.parent / es.DATEI
    es.Protokoll(aufbau.einsprueche).eintragen(zeile(), "Kosten", "", ABEND)
    d = pd.DataFrame([{"vorschlag": str(i), "richtung": -1, "gruppe": g, "stand": "bewertet", "von": pd.Timestamp("2026-12-10"), "bis": b,
                       "wert": w, "wert_bp": w * 10, "grund": "Kosten", "text": "", "vermerk": "", "zurueckgenommen": "", "abgleich": "", "status": ""}
                      for i, (g, b, w) in enumerate((("einspruch", pd.Timestamp("2026-12-20"), 4.0), ("einspruch", pd.Timestamp("2026-12-21"), 2.0),
                                                     ("ohne", pd.Timestamp("2026-12-21"), 1.0), ("nachtraeglich", pd.Timestamp("2026-12-21"), 99.0)))])
    monkeypatch.setattr(es, "auswerten", lambda *a, **k: d)
    r = rechnen(aufbau)
    b = r.buecher["crossover"]
    z = b.zeile("einspruch:verkauf:unterschied")
    assert z.wert == pytest.approx(30 - 10) and "Einspruch (2) minus ohne Einspruch (1); zu wenige Fälle" in z.hinweis      # ohne die Altfälle
    assert b.wert("einspruch:verkauf:nachtraeglich:summe") == 99 and b.zeile("einspruch:kauf:unterschied") is None
    assert "fehlt" not in qr.review_md(r).split("## Einspruch (nur Protokoll)")[1].split("## Über alle")[0]


def test_review_mit_gebrochener_kette_laeuft_weiter(aufbau, tmp_path):  # noqa: F811
    aufbau.einsprueche = tmp_path / es.DATEI
    aufbau.einsprueche.write_text(json.dumps({"art": "einspruch", "vorher_sha256": "falsch"}) + "\n", encoding="utf-8")
    assert "fehlt (UngeprueftKontrolle" in qr.review_md(rechnen(aufbau))


# --- Oberfläche -----------------------------------------------------------------------------------------------------------------
@pytest.fixture
def fenster_mit(wurzel, journal, p):  # noqa: F811
    from test_ansicht import FREI, erg_mit
    from tradingbot.betrieb.oberflaeche_neu import Tagesfenster
    gesendet = []

    def bauen(einspruch):
        vs = [vorschlag(1, "real", "SPYI.DE"), vorschlag(2, "crossover", "IUSA.DE"), vorschlag(3, "crossover", "EUNK.DE", frei=False)]
        for bv, u in vs:
            v = bv.vorschlag
            journal.db.execute("INSERT OR REPLACE INTO vorschlaege (id, erstellt, signaltag, buch, ticker, art, waehrung, richtung, stueck, letzter_kurs_eur, "
                               "frei, status, freigabe_bis) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                               (v.id, "2026-11-10T19:00:00+01:00", "2026-11-10", v.buch, v.ticker, v.art, "EUR", v.richtung, v.stueck, 100.0, int(u.frei),
                                "vorgeschlagen" if u.frei else "veto", "2026-11-10T23:59:59"))
        journal.db.commit()
        return Tagesfenster(wurzel, erg_mit(vs), journal, betrieb(), probe=False, senden_fn=lambda ids: gesendet.append(ids) or [], gateway=FREI,
                            jetzt_fn=lambda: datetime(2026, 11, 10, 22, 10), einspruch=einspruch)
    return bauen, gesendet


def _dump(journal):  # noqa: F811
    return "\n".join(journal.db.iterdump())


def test_oberflaeche_eintragen_zuruecknehmen_ohne_wirkung(fenster_mit, p, journal, dialoge):  # noqa: F811
    bauen, gesendet = fenster_mit
    f = bauen(p)
    vorher, urteile = _dump(journal), [(bv.vorschlag, u.frei, list(u.gruende)) for bv, u in f.erg.vorschlaege]
    f.tabelle.selection_set("crossover-2")
    f._detail_zeigen()
    f.einspruch_felder["eintragen"].invoke()                          # ohne Grund: nur Hinweis
    assert dialoge[-1][0] == "showwarning" and p.saetze() == []
    f.einspruch_felder["grund"].set("Kein Verkauf im Rücksetzer")
    f.einspruch_felder["eintragen"].invoke()
    assert p.stand()["crossover-2"]["grund"] == "Kein Verkauf im Rücksetzer" and not p.stand()["crossover-2"]["nachtraeglich"]
    assert "Einspruch vermerkt: Kein Verkauf im Rücksetzer" in f.detail_text() and "Einspruch" in str(f.tabelle.item("crossover-2")["values"][-1])
    assert f.gewaehlt == set() and _dump(journal) == vorher
    assert [(bv.vorschlag, u.frei, list(u.gruende)) for bv, u in f.erg.vorschlaege] == urteile
    f.umschalten("crossover-2")                                       # trotz Einspruch normal freigeben
    f.senden()
    assert gesendet == [["crossover-2"]]
    f.tabelle.selection_set("crossover-2")
    f._detail_zeigen()
    f.einspruch_felder["zurueck"].invoke()
    assert p.stand() == {} and "eintragen" in f.einspruch_felder


def test_kein_knopf_bei_veto_und_ohne_protokoll(fenster_mit, p, tmp_path):
    bauen, _ = fenster_mit
    f = bauen(p)
    f.tabelle.selection_set("crossover-3")
    f._detail_zeigen()
    assert f.einspruch_felder == {}
    p.datei.write_text('{"vorher_sha256": "falsch"}\n', encoding="utf-8")        # kaputte Datei: Fenster startet, Freigabe bleibt
    g = bauen(p)
    assert g.einspruch is None and "nicht lesbar" in g.protokoll.get("1.0", "end") and not g.knopf_freigabe.instate(["disabled"])
    g.tabelle.selection_set("crossover-2")
    g._detail_zeigen()
    assert g.einspruch_felder == {}


# --- Werkzeug ---------------------------------------------------------------------------------------------------------------------
def test_altfaelle_einmal_und_nur_nachtraeglich(p, tmp_path):
    spec = importlib.util.spec_from_file_location("nachtrag", Path(__file__).parents[2] / "tools" / "einspruch_nachtragen.py")
    w = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(w)
    j = tmp_path / "j.sqlite"
    db = sqlite3.connect(j)
    db.execute("CREATE TABLE vorschlaege (id TEXT, buch TEXT, ticker TEXT, art TEXT, richtung INT, stueck REAL, signaltag TEXT, erstellt TEXT, status TEXT)")
    for i in w.ALTFAELLE[:3]:
        db.execute("INSERT INTO vorschlaege VALUES (?,?,?,?,?,?,?,?,?)", (i, i.split("-")[0], i.split("-")[2], "etf", -1, 10, "2026-12-15",
                                                                          "2026-12-15T22:26:03+01:00", "ausgefuehrt"))
    db.commit()
    with pytest.raises(ValueError, match="nicht im Journal"):
        w.altfaelle(p, j, ABEND)
    assert p.saetze() == []
    i = w.ALTFAELLE[3]
    db.execute("INSERT INTO vorschlaege VALUES (?,?,?,?,?,?,?,?,?)", (i, "momentum", "IUSA.DE", "etf", -1, 27, "2026-12-15", "2026-12-15T22:26:03+01:00", "ausgefuehrt"))
    db.commit()
    db.close()
    w.altfaelle(p, j, ABEND)
    s = p.stand()
    assert set(s) == set(w.ALTFAELLE) and all(e["nachtraeglich"] and e["vermerk"] == w.VERMERK_ALT for e in s.values())
    assert all(x.startswith("schon vermerkt") for x in w.altfaelle(p, j, ABEND)) and len(p.saetze()) == 4


def test_grund_ergaenzen_haengt_an_und_behaelt_die_gruppe(p):
    p.eintragen(zeile("a"), es.SONSTIGES, "ohne Grund", MORGEN, vermerk="nachträglich")
    vorher = p.datei.read_bytes()
    p.eintragen(zeile("a"), "Kein Verkauf im Rücksetzer", "Jakob", MORGEN, vermerk="nachträglich; Grund nachgetragen")
    assert p.datei.read_bytes().startswith(vorher) and len(p.saetze()) == 2
    s = p.stand()["a"]
    assert (s["grund"], s["vermerk"], s["nachtraeglich"]) == ("Kein Verkauf im Rücksetzer", "nachträglich; Grund nachgetragen", True)


# --- Sicherung (Jakob 22.12.2026) ---------------------------------------------------------------------------------------------------
def test_sicherung_nimmt_die_einsprueche_mit(journal, tmp_path, monkeypatch):  # noqa: F811
    ordner = tmp_path / "s"
    ziel = journal.sichern(str(ordner))
    assert [x.name for x in ordner.iterdir()] == [ziel.name]                                   # ohne Datei: wie bisher
    q = es.Protokoll(journal.datei.parent / es.DATEI)
    q.eintragen(zeile("a"), "Kosten", "", ABEND)
    ziel = journal.sichern(str(ordner))
    kopie = ordner / f"{ziel.stem}_einsprueche.jsonl"
    assert kopie.read_bytes() == q.datei.read_bytes() and es.Protokoll(kopie).stand()["a"]["grund"] == "Kosten"

    def voll(self, inhalt):
        raise OSError("Datenträger voll")
    monkeypatch.setattr(Path, "write_bytes", voll)
    ziel = journal.sichern(str(ordner))                                                         # Fehler: Journal-Kopie bleibt
    assert ziel.exists() and not (ordner / f"{ziel.stem}_einsprueche.jsonl").exists()
    assert "Einsprüche NICHT gesichert (OSError" in journal.db.execute("SELECT text FROM ereignisse WHERE art='sicherung' ORDER BY rowid DESC").fetchone()[0]
