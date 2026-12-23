"""Vorschläge, Freigeben und Protokoll der neuen Oberfläche (Jakob 23.12.2026, Schritt 3)."""
from datetime import date, datetime

import pytest

from hilfen import Fenster, als_seite, warten
from test_ansicht import FREI, READ_ONLY, betrieb, erg_mit, journal, vorschlag  # noqa: F401
from test_oberflaeche_steuerung import ABEND, baue, seite
from tradingbot.betrieb import ansicht
from tradingbot.oberflaeche import steuerung as st, vorschlaege as vs

FRIST = "2026-11-10T23:59:59"


def lauf(journal, *vorschlaege_):
    """Lauf mit Vorschlägen (nr, buch[, frei]) im Journal."""
    paare = [vorschlag(nr, buch, "IUSA.DE", frei=(rest[0] if rest else True)) for nr, buch, *rest in vorschlaege_]
    for bv, u in paare:
        journal.vorschlag_speichern(bv.vorschlag, u, waehrung=bv.waehrung, freigabe_bis=FRIST, limit_order=bv.limit_order, jetzt=ABEND)
    e = erg_mit(paare)
    e.abgleich = "ok"
    return e


class Sendeweg:
    """Attrappe an der Stelle des Sendewegs: merkt sich die übergebenen Orders und setzt den Status."""

    def __init__(self, journal, status="gesendet", tun=None):
        self.journal, self.status, self.tun, self.aufrufe = journal, status, tun, []

    def __call__(self, ids, fortschritt=None):
        self.aufrufe.append(sorted(ids))
        if self.tun:
            self.tun(self)
        for i in ids:
            self.journal.status_setzen(i, self.status, order_id="7")
            if fortschritt:
                fortschritt()
        return ["ok"]


def spielen(s, spiel):
    def huelle():
        c = seite()
        c.daten()
        return spiel(c)
    return als_seite(s, huelle)[1]


def freigeben(c, *ids):
    r = c.auftrag("pruefen", ids=list(ids))
    return c.auftrag("senden", kennung=r["kennung"]) if r["ok"] else r


# --- Gleiches Ergebnis wie die bisherige Oberfläche ------------------------------------------------------------------------------
@pytest.mark.parametrize("auswahl, erwartet", [(["real-1"], ["real-1"]), (["real-1", "real-2"], ["real-1", "real-2"]), (["crossover-3"], ["crossover-3", "crossover-4"]),
                                               (["real-2", "crossover-4"], ["crossover-3", "crossover-4", "real-2"])])
def test_beide_oberflaechen_geben_dieselben_orders_weiter(journal, tmp_path, monkeypatch, auswahl, erwartet):
    import tkinter as tk
    from tradingbot.betrieb import oberflaeche_neu as alt
    e = lauf(journal, (1, "real"), (2, "real"), (3, "crossover"), (4, "crossover"), (5, "momentum", False))
    monkeypatch.setattr(alt.messagebox, "askyesno", lambda *a, **k: True)
    bisher = []
    try:
        w = tk.Tk()
    except tk.TclError:
        pytest.skip("kein Tk")
    w.withdraw()
    f = alt.Tagesfenster(w, e, journal, betrieb(), probe=False, senden_fn=lambda ids: bisher.append(sorted(ids)) or ["ok"], gateway=FREI, jetzt_fn=lambda: ABEND)
    for i in auswahl:
        f.umschalten(i)
    f.umschalten("momentum-5")                                                            # Veto: in beiden nicht wählbar
    f.senden()
    w.destroy()
    neu = Sendeweg(journal)
    s = baue(journal, e, probe=False, senden_fn=neu)

    def spiel(c):
        zeilen = {v["id"]: v for v in c.daten()["vorschlaege"]}
        ids = {w_["id"] for i in auswahl for w_ in zeilen.values() if w_["id"] == i or (zeilen[i]["sammel"] and w_["buch"] == zeilen[i]["buch"])}
        assert not zeilen["momentum-5"]["waehlbar"]
        return freigeben(c, *ids)
    assert spielen(s, spiel)["ok"]
    assert neu.aufrufe == bisher == [erwartet]


# --- Abgewiesen ------------------------------------------------------------------------------------------------------------------------
def test_auswahl_prueft_das_hauptprogramm(journal):
    weg = Sendeweg(journal)
    s = baue(journal, lauf(journal, (1, "real"), (3, "crossover"), (4, "crossover"), (5, "momentum", False)), senden_fn=weg)

    def spiel(c):
        assert all(v["status"] == "" for v in c.daten()["vorschlaege"] if v["waehlbar"])
        return [c.auftrag("pruefen", ids=x)["text"] for x in ([], None, "real-1", [1], ["momentum-5"], ["gibtesnicht"], ["crossover-3"])]
    texte = spielen(s, spiel)
    assert all("nichts ausgewählt" in t for t in texte[:4]) and all("passt nicht mehr" in t for t in texte[4:6]) and texte[6] == "Das Buch Crossover geht nur als Ganzes."
    assert weg.aufrufe == []


def test_gesperrtes_und_gestopptes_buch_sind_nicht_waehlbar(journal, monkeypatch):
    from tradingbot.betrieb import buchstopp
    b = betrieb(alle_an=False)
    e = lauf(journal, (1, "real"), (3, "crossover"))
    monkeypatch.setattr(buchstopp, "gestoppt", lambda j: {"real": {"kategorie": "x", "titel": ["A"]}})
    e.buchstopps = {"real": {}}
    Fenster.alle = []
    s = st.Steuerung(e, journal, b, probe=False, oeffner=Fenster, gateway=FREI, jetzt_fn=lambda: ABEND)

    def spiel(c):
        d = c.daten()
        assert not d["freigabe"]["gesperrt"] and next(p for p in d["freigabe"]["pruefungen"] if p["name"] == "Bücher")["farbe"] == "gelb"
        assert [v["waehlbar"] for v in d["vorschlaege"]] == [False, False]
        return [c.auftrag("pruefen", ids=[i])["ok"] for i in ("real-1", "crossover-3")]
    assert spielen(s, spiel) == [False, False]


def test_jede_rueckfrage_sendet_hoechstens_einmal(journal):
    weg = Sendeweg(journal, status="vorgeschlagen")                                       # Order bliebe sonst wegen ihres Status gesperrt
    s = baue(journal, lauf(journal, (1, "real")), senden_fn=weg)

    def spiel(c):
        k1 = c.auftrag("pruefen", ids=["real-1"])["kennung"]
        k2 = c.auftrag("pruefen", ids=["real-1"])["kennung"]
        return [c.auftrag("senden", kennung=k)["ok"] for k in (k1, k2)] + [c.auftrag("senden", kennung=k)["ok"] for k in (k2, "", None)]
    assert spielen(s, spiel) == [False, False, False, False, False] and weg.aufrufe == []  # schon ein falscher Versuch entwertet die Rückfrage

    def einmal(c):
        k = c.auftrag("pruefen", ids=["real-1"])["kennung"]
        return [c.auftrag("senden", kennung=k)["ok"] for _ in range(3)]
    assert spielen(baue(journal, s.erg, senden_fn=weg), einmal) == [True, False, False] and weg.aufrufe == [["real-1"]]


def test_rueckfrage_zeigt_alle_orders_und_den_gesamtbetrag(journal):
    e = lauf(journal, (1, "real"), (3, "crossover"), (4, "crossover"))
    journal.status_setzen("real-1", "freigegeben")                                        # früherer Versuch ohne Verbindung: geht mit
    s = baue(journal, e)
    r = spielen(s, lambda c: c.auftrag("pruefen", ids=["crossover-3", "crossover-4"]))
    assert {o["id"]: o["schon_freigegeben"] for o in r["orders"]} == {"real-1": True, "crossover-3": False, "crossover-4": False}
    assert r["ohne_betrag"] == "" and r["gesamt"] == "918,00 €" and r["teile"] == [["Käufe", "918,00 €"]]


def test_summe_der_rueckfrage_ist_nie_still_zu_niedrig(journal):
    """Früher freigegebene Orders stehen nicht im heutigen Lauf: Betrag aus dem Journal, sonst deutlich ohne Betrag."""
    alt = [vorschlag(nr, "real", "IUSA.DE")[0] for nr in (7, 8, 9)]
    e = lauf(journal, (1, "real"))
    for bv in alt:
        journal.vorschlag_speichern(bv.vorschlag, vorschlag(1, "real", "IUSA.DE")[1], waehrung="EUR", freigabe_bis=FRIST, limit_order=bv.limit_order, jetzt=ABEND)
        journal.status_setzen(bv.vorschlag.id, "freigegeben")
    journal.db.execute("UPDATE vorschlaege SET stueck=2, limit_preis=50 WHERE id='real-7'")
    journal.db.execute("UPDATE vorschlaege SET stueck=2, limit_preis=NULL, letzter_kurs_eur=40 WHERE id='real-8'")
    journal.db.execute("UPDATE vorschlaege SET limit_preis=NULL, letzter_kurs_eur=0 WHERE id='real-9'")
    journal.db.commit()
    r = spielen(baue(journal, e), lambda c: c.auftrag("pruefen", ids=["real-1"]))
    x = {o["id"]: o for o in r["orders"]}
    assert (x["real-7"]["wert"], x["real-8"]["wert"], x["real-9"]["wert"]) == ("etwa 100 €", "etwa 80 €", "unbekannt")
    assert not x["real-1"]["wert"].startswith("etwa") and [i for i, o in x.items() if o["schon_freigegeben"]] == ["real-7", "real-8", "real-9"]
    assert r["gesamt"] == "etwa 486,00 €" and r["ohne_betrag"] == "ohne 1 Order mit unbekanntem Betrag"


def test_betrag_aus_dem_journal_in_dollar_und_tausch():
    z = {"art": "aktie", "stueck": 2, "waehrung": "USD", "limit_preis": 117.0, "letzter_kurs_eur": 90.0}
    assert vs.betrag_aus_journal(z, {"USD": 1.17}) == pytest.approx(200.0)
    assert vs.betrag_aus_journal(z, {}) == 180.0                                          # ohne Devisenkurs nie Dollar als Euro
    assert vs.betrag_aus_journal({**z, "art": "fx", "stueck": 500}, {}) == 500.0


def test_schon_freigegebenes_im_gestoppten_buch_steht_nicht_in_der_rueckfrage(journal, monkeypatch):
    """Der Sendeweg überspringt gestoppte Bücher, also darf die Seite nicht sagen, dass die Order mitgeht."""
    from tradingbot.betrieb import buchstopp
    e = lauf(journal, (1, "real"), (3, "crossover"))
    journal.status_setzen("crossover-3", "freigegeben")
    monkeypatch.setattr(buchstopp, "gestoppt", lambda j: {"crossover": {"kategorie": "x", "titel": ["A"]}})
    r = spielen(baue(journal, e), lambda c: c.auftrag("pruefen", ids=["real-1"]))
    assert [o["id"] for o in r["orders"]] == ["real-1"]


# --- Sperren ------------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("gateway, uhr, gestoppt, text", [
    ({"verbunden": False}, ABEND, None, "Keine Verbindung"), (READ_ONLY, ABEND, None, "Read-Only ausschalten"), (FREI, ABEND, "Abgleich weicht ab", "gestoppt"),
    (FREI, ABEND.replace(hour=17, minute=59), None, "ab 18 Uhr"), (FREI, datetime(2026, 11, 11, 18, 30), None, "von gestern")])
def test_sendeknopf_gesperrt(journal, gateway, uhr, gestoppt, text):
    e = lauf(journal, (1, "real"))
    e.gestoppt = gestoppt
    weg = Sendeweg(journal)
    s = baue(journal, e, probe=False, gateway=gateway, jetzt_fn=lambda: uhr, senden_fn=weg)

    def spiel(c):
        d = c.daten()["freigabe"]
        assert d["gesperrt"] and any(p["farbe"] == "rot" for p in d["pruefungen"])
        return c.auftrag("pruefen", ids=["real-1"])["text"] + d["unter"]
    assert text in spielen(s, spiel) and weg.aufrufe == []


def test_gelbe_hinweise_sperren_nicht(journal):
    e = lauf(journal, (1, "real"))
    e.kurse, e.abgleich = ["Kein Schluss für 12 Titel"], "teilweise"
    s = baue(journal, e, probe=False)
    d = spielen(s, lambda c: c.daten())["freigabe"]
    assert not d["gesperrt"] and d["titel"] == "Du kannst freigeben, 2 Hinweise"


def test_sperre_gilt_noch_beim_senden(journal):
    """Zwischen Rückfrage und Senden ändert sich die Lage: Der Bot prüft unmittelbar vor dem Senden erneut."""
    uhr, weg = [ABEND], Sendeweg(journal)
    s = baue(journal, lauf(journal, (1, "real")), probe=False, jetzt_fn=lambda: uhr[0], senden_fn=weg)

    def spiel(c):
        k = c.auftrag("pruefen", ids=["real-1"])["kennung"]
        uhr[0] = datetime(2026, 11, 11, 0, 1)
        return c.auftrag("senden", kennung=k)
    assert not spielen(s, spiel)["ok"] and weg.aufrufe == []


def test_neuer_signaltag_sperrt():
    e = erg_mit()
    e.xetra = date(2026, 11, 9)
    v = vorschlag(1, "real", "SPYI.DE")[0].vorschlag
    assert "Xetra geschlossen (10. Nov.)" in vs.veraltet(e, [v], ABEND) and vs.veraltet(e, [v], ABEND.replace(hour=17, minute=0)) == ""
    us = vorschlag(1, "fundamental_a", "MSFT", art="aktie")[0].vorschlag
    e.nyse = date(2026, 11, 9)
    assert "US-Börse" in vs.veraltet(e, [us], ABEND.replace(minute=30)) and vs.veraltet(e, [us], ABEND.replace(hour=21)) == ""


# --- Ergebnis --------------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("status, wort", [("gesendet", "Gesendet"), ("unbestaetigt", vs.UNKLAR), ("abgelehnt", "Von IBKR abgelehnt"), ("freigegeben", "Nicht gesendet, noch freigegeben")])
def test_ergebnis_je_order_aus_dem_journal(journal, status, wort):
    s = baue(journal, lauf(journal, (1, "real")), probe=False, senden_fn=Sendeweg(journal, status))

    def spiel(c):
        freigeben(c, "real-1")
        return c.daten()["ergebnis"]
    e = spielen(s, spiel)
    assert e["zeilen"][0]["ergebnis"] == wort and (e["titel"] == "1 Order gesendet") == (status == "gesendet")


def test_abbruch_beim_senden_heisst_unklar_nie_gesendet(journal):
    def kaputt(ids, fortschritt):
        journal.status_setzen("real-1", "gesendet", order_id="7")
        raise ConnectionError("weg")
    s = baue(journal, lauf(journal, (1, "real"), (2, "real")), probe=False, senden_fn=kaputt)

    def spiel(c):
        freigeben(c, "real-1", "real-2")
        return c.daten()
    d = spielen(s, spiel)
    assert [z["ergebnis"] for z in d["ergebnis"]["zeilen"]] == ["Gesendet", vs.UNKLAR]
    assert d["ergebnis"]["titel"] == "1 von 2 Orders gesendet" and vs.UNKLAR in d["ergebnis"]["unter"]
    assert any("Senden abgebrochen" in t for _, t in d["protokoll"]["wichtig"])


def test_probe_sendet_nie_und_sagt_es(journal):
    from tradingbot.betrieb.tageslauf import freigeben_und_senden
    s = baue(journal, lauf(journal, (1, "real")), senden_fn=lambda ids, f: freigeben_und_senden(journal, ids, None, ABEND, probe=True))

    def spiel(c):
        freigeben(c, "real-1")
        return c.daten()["ergebnis"]
    assert spielen(s, spiel)["titel"] == "Probe: 1 Order freigegeben, nichts gesendet"


def test_schliessen_waehrend_des_sendens_zeigt_danach_das_ergebnis(journal):
    class Protokoll:
        datei, zeilen = None, []
        def senden_beginnt(self, ids): self.zeilen.append(("beginnt", tuple(ids)))
        def gesendet(self, m): self.zeilen.append(("gesendet", tuple(m)))
        def aktion(self, m, schritt=None): pass
        def probleme_abholen(self): return []
        def text(self): return "Text"
    lp = Protokoll()

    def schliessen(weg):
        Fenster.alle[0].zu()
        s.server.letzter_kontakt = -1e9
    weg = Sendeweg(journal, tun=schliessen)
    s = baue(journal, lauf(journal, (1, "real")), probe=False, senden_fn=weg, laufprotokoll=lp)

    def spiel(c):
        freigeben(c, "real-1")
        warten(lambda: len(Fenster.alle) == 2)
        d = seite().daten()
        return d["ergebnis"]["titel"]
    assert spielen(s, spiel) == "1 Order gesendet" and weg.aufrufe == [["real-1"]]
    assert lp.zeilen == [("beginnt", ("real-1",)), ("gesendet", ("ok",))]


def test_f5_nach_dem_senden_sendet_nichts(journal):
    weg = Sendeweg(journal)
    s = baue(journal, lauf(journal, (1, "real")), probe=False, senden_fn=weg)

    def spiel(c):
        freigeben(c, "real-1")
        c.roh("GET", "/")
        return c.daten()["vorschlaege"][0]
    v = spielen(s, spiel)
    assert v["status"] == "Gesendet" and not v["waehlbar"] and weg.aufrufe == [["real-1"]]


# --- Inhalte -----------------------------------------------------------------------------------------------------------------------------------
def test_rueckkauf_hinweis_mit_grenze(journal):
    for nr, r, zeit, preis in (("1", 1, "2026-11-02T09:00:00", 60.0), ("2", -1, "2026-11-09T09:00:00", 64.0)):
        journal.ausfuehrung(nr, f"crossover:{nr}", "IUSA.DE", r, 5, preis, 1.0, zeit, waehrung="EUR", preis=preis)
    assert vs.rueckkauf(journal, "crossover", "IUSA.DE", 67.2, date(2026, 11, 10)) == "Das Buch hat diesen Titel erst vor einem Handelstag zu 64,00 € verkauft. Der Rückkauf ist 5,0 % teurer."
    assert "günstiger" in vs.rueckkauf(journal, "crossover", "IUSA.DE", 60.8, date(2026, 11, 11))
    assert vs.rueckkauf(journal, "crossover", "IUSA.DE", 60.8, date(2026, 12, 4)) is not None       # Kauf am 07.12. = 20 Handelstage
    assert vs.rueckkauf(journal, "crossover", "IUSA.DE", 60.8, date(2026, 12, 7)) is None
    assert vs.rueckkauf(journal, "momentum", "IUSA.DE", 60.8, date(2026, 11, 10)) is None
    journal.ausfuehrung("3", "crossover:3", "IUSA.DE", 1, 5, 66.0, 1.0, "2026-11-10T09:00:00", waehrung="EUR", preis=66.0)
    assert vs.rueckkauf(journal, "crossover", "IUSA.DE", 67.0, date(2026, 11, 11)) is None


def test_technik_vorschlag_in_einfacher_sprache(journal):
    e = lauf(journal, (3, "crossover"))
    e.vorschlaege[0][0].daten = {"typ": "technik", "kurs": 100.0, "sma50": 98.0, "sma200": 94.0, "abstand": 98 / 94 - 1, "mom": 0.153, "stop": 95.0, "max_verlust": 15.0, "max_verlust_anteil": 0.002}
    e.buchwerte = {"crossover": 10_000.0}
    v = vs.vorschlaege(e, journal, betrieb(), probe=False, heute=ABEND.date(), einsprueche={})[0]
    assert v["warum"].startswith("Der Durchschnitt der letzten 50 Tage liegt 4,3 % über dem der letzten 200 Tage.")
    assert [k["name"] for k in v["kurse"]] == ["Stop", "Kurs", "Limit", "200-Tage-Schnitt", "50-Tage-Schnitt"]
    assert v["fakten"] == [["Verlust bis zum Stop", "15 €", "Das sind 0,2 % des Buchs."], ["Anteil am Buch danach", "3,1 %", "Erlaubt sind 25 %."],
                           ["Plus auf Jahressicht", "15,3 %", "Ohne den letzten Monat gerechnet."]]
    assert v["falsch"] == "Wenn der Kurs unter 95,00 € schließt oder der 50-Tage-Schnitt unter den 200-Tage-Schnitt fällt."
    assert v["pruefungen"] is None and v["eingangswerte"] is None                          # erscheinen erst mit den Protokollschritten 3 und 4


def test_einspruch_eintragen_und_zuruecknehmen_aendert_die_order_nicht(journal, tmp_path):
    from tradingbot.betrieb.einspruch import Protokoll
    s = baue(journal, lauf(journal, (1, "real"), (5, "momentum", False)), einspruch=Protokoll(tmp_path / "einsprueche.jsonl"))
    vorher = [tuple(z) for z in journal.vorschlaege()]

    def spiel(c):
        assert not c.auftrag("einspruch", id="real-1", grund="", text="")["ok"] and not c.auftrag("einspruch", id="momentum-5", grund="Kosten")["ok"]
        assert c.auftrag("einspruch", id="real-1", grund="Kosten", text="<b>teuer</b>")["ok"]
        da = c.daten()["vorschlaege"][0]
        assert c.auftrag("einspruch_zurueck", id="real-1")["ok"]
        return da["einspruch"], da["waehlbar"], c.daten()["vorschlaege"][0]["einspruch"]
    assert spielen(s, spiel) == ({"grund": "Kosten", "text": "<b>teuer</b>", "spaet": False}, True, None)
    assert [tuple(z) for z in journal.vorschlaege()] == vorher


def test_bilanz_erst_ab_zehn_faellen_je_gruppe(journal, monkeypatch):
    import pandas as pd
    from tradingbot.betrieb import einspruch as es
    assert "Noch kein Einspruch" in vs.einspruch_bilanz(journal, betrieb(), [], ABEND.date())["text"]

    def auswerten(n):
        def f(buch, *a, **k):
            n_ = n if buch == "crossover" else 0
            return pd.DataFrame({"richtung": [1] * (n_ + 10), "gruppe": [es.G_EINSPRUCH] * n_ + [es.G_OHNE] * 10, "stand": [es.BEWERTET] * (n_ + 10), "wert_bp": [120.0] * n_ + [-30.0] * 10})
        return f
    monkeypatch.setattr(es, "auswerten", auswerten(9))
    assert vs.einspruch_bilanz(journal, betrieb(), [{}], ABEND.date(), kurse=lambda t: None)["zeilen"] == []
    monkeypatch.setattr(es, "auswerten", auswerten(10))
    assert vs.einspruch_bilanz(journal, betrieb(), [{}], ABEND.date(), kurse=lambda t: None)["zeilen"] == [["Crossover, Käufe", "+1,20 % (10)", "−0,30 % (10)"]]


def test_protokoll_ist_derselbe_text_wie_in_der_datei(journal, tmp_path, monkeypatch):
    from test_laufprotokoll import protokoll
    from tradingbot.betrieb import zwischenablage
    lp = protokoll(tmp_path)
    lp.beginnen()
    e = lauf(journal, (1, "real"))
    lp.berechnet(e, journal)
    kopiert = []
    monkeypatch.setattr(zwischenablage, "kopieren", lambda t: kopiert.append(t) or True)
    s = baue(journal, e, laufprotokoll=lp)

    def spiel(c):
        d = c.daten()["protokoll"]
        assert c.auftrag("kopieren")["ok"]
        return d
    d = spielen(s, spiel)
    lp.warten()
    datei = lp.datei.read_text(encoding="utf-8")
    assert kopiert == [datei] and d["text"] == datei and d["datei"] == lp.datei.name and str(tmp_path) not in str(d)


def test_ansicht_bleibt_letzte_instanz(monkeypatch):
    """Sperrt die bisherige Regel aus einem neuen Grund, sperrt auch die Seite."""
    monkeypatch.setattr(ansicht, "senden_erlaubt", lambda *a: (False, "neuer Grund"))
    assert vs.sperren(FREI, erg_mit(), ABEND, probe=False) == ["neuer Grund"]
