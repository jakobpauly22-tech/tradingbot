"""Fenster, Abbruch und Buchaktionen der neuen Oberfläche (Jakob 23.12.2026, Schritt 2)."""
from datetime import datetime

import pytest

from hilfen import Client, Fenster, als_seite, warten
from test_ansicht import FREI, betrieb, erg_mit, journal, vorschlag  # noqa: F401
from tradingbot.oberflaeche import edge
from tradingbot.oberflaeche import steuerung as st

ABEND = datetime(2026, 11, 10, 22, 10)


def baue(journal, erg=None, **kw):
    Fenster.alle = []
    kw = {"probe": True, "gateway": FREI, "jetzt_fn": lambda: ABEND, "oeffner": Fenster} | kw
    return st.Steuerung(erg or erg_mit(), journal, betrieb(), **kw)


def seite(nr=-1):
    c = Client(warten(lambda: Fenster.alle and Fenster.alle[nr]).adresse)
    assert c.anmelden()[0] == 303
    return c


def mit_vorschlag(journal, buch="crossover"):
    bv, u = vorschlag(1, buch, "IUSA.DE")
    journal.vorschlag_speichern(bv.vorschlag, u, waehrung="EUR", freigabe_bis=datetime(2026, 11, 10, 23, 59, 59), limit_order=bv.limit_order, jetzt=ABEND)
    return erg_mit([(bv, u)])


def test_seite_bekommt_daten_und_beendet_sauber(journal):
    s = baue(journal)

    def spiel():
        c = seite()
        d = c.daten()
        assert d["kopf"]["band"] == "PROBE, SENDET NIE" and len(d["buecher"]) == 6 and d["ampel"] and d["noch_offen"] == []
        assert c.auftrag("gibtesnicht") == {"ok": False, "text": "Diesen Auftrag gibt es nicht."}
        return c.auftrag("beenden")
    assert als_seite(s, spiel) == (st.BEENDET, {"ok": True, "text": "Der Lauf ist beendet."})
    assert not Fenster.alle[0].offen


def test_html_in_namen_bleibt_text_und_geheimes_fehlt(journal):
    e = erg_mit()
    e.gestoppt = r"<img src=x onerror=alert(1)> DU1234567 C:\Users\erika\Projekte\x.sperre geheim-token-42"
    from tradingbot.betrieb.protokolldatei import geheime_muster
    s = baue(journal, e, muster=geheime_muster({"X_TOKEN": "geheim-token-42"}))

    def spiel():
        c = seite()
        d, roh = c.daten(), c.roh("GET", "/daten")[2].decode()
        assert d["lage"]["genauer"].startswith("<img src=x onerror=alert(1)>")            # unverändert als JSON-Text; die Seite setzt nur Textknoten
        assert not any(x in roh for x in ("DU1234567", "erika", "Projekte", "geheim-token-42"))
    als_seite(s, spiel)


def test_rueckfall_wenn_sich_die_seite_nie_meldet(journal, monkeypatch):
    monkeypatch.setattr(st, "KONTAKT_S", 0.0)
    assert baue(journal).laufen() == st.RUECKFALL

    def kaputt(adresse):
        raise edge.KeinEdge("fehlt")
    assert baue(journal, oeffner=kaputt).laufen() == st.RUECKFALL


def test_kein_rueckfall_mehr_nach_beginn_des_sendens(journal, monkeypatch):
    monkeypatch.setattr(st, "KONTAKT_S", 0.0)
    s = baue(journal)
    s.senden_begonnen = True
    s._oeffnen()
    assert s._takt() is None
    s.server.schliessen()


def test_geschlossen_ohne_offene_vorschlaege_beendet_sofort(journal):
    s = baue(journal)

    def spiel():
        c = seite()
        c.daten()
        s.server.letzter_kontakt = -1e9
        Fenster.alle[0].zu()
        warten(lambda: not s.server._thread.is_alive())
    assert als_seite(s, spiel)[0] == st.BEENDET


def test_geschlossen_mit_offenen_vorschlaegen_bleibt_der_lauf_und_oeffnet_wieder(journal, tmp_path):
    klingel = tmp_path / "fenster.oeffnen"
    klingel.touch()                                                                       # Rest eines alten Laufs zählt nicht
    e = mit_vorschlag(journal)
    s = baue(journal, e, klingel=klingel)

    def spiel():
        c = seite()
        vorher = c.daten()
        assert vorher["noch_offen"] == ["Crossover, 1 Order"] and len(Fenster.alle) == 1
        s.server.letzter_kontakt = -1e9
        Fenster.alle[0].zu()
        warten(lambda: s._zu_seit is not None)
        st.anklingeln(klingel)
        warten(lambda: len(Fenster.alle) == 2)
        neu = seite()
        assert c.daten() == 403                                                         # die alte Sitzung ist vorbei
        d = neu.daten()
        assert d["buecher"] == vorher["buecher"] and s.erg is e and not klingel.exists()
    als_seite(s, spiel)


def test_aufbewahrung_endet_nach_der_frist_und_um_mitternacht(journal, monkeypatch):
    uhr, jetzt = [1000.0], [ABEND]
    s = baue(journal, mit_vorschlag(journal), uhr=lambda: uhr[0], jetzt_fn=lambda: jetzt[0])
    s.veroeffentlichen()
    s._oeffnen()
    s._gemeldet = True
    s.fenster.zu()
    assert s._takt() is None
    uhr[0] += st.HALTEN_S - 1
    assert s._takt() is None
    jetzt[0] = datetime(2026, 11, 11, 0, 0, 1)
    assert s._takt() == st.BEENDET
    jetzt[0] = ABEND
    uhr[0] += 2
    assert s._takt() == st.BEENDET
    s.server.schliessen()


def test_ruhezustand_und_gedrosselte_zeitgeber_gelten_nicht_als_zu(journal):
    s = baue(journal)
    s.veroeffentlichen()
    s._oeffnen()
    s._gemeldet = True
    s.server.letzter_kontakt = -1e9                                                       # stundenlang keine Abfrage, Prozess lebt
    assert not s.fenster_zu() and s._takt() is None
    s.server.schliessen()


def test_waehrend_eines_vorgangs_werden_auftraege_abgewiesen(journal, monkeypatch):
    import threading
    weiter = threading.Event()
    monkeypatch.setattr(st, "ANTWORT_S", 0.2)
    s = baue(journal, status_fn=lambda: weiter.wait(8) and FREI)

    def spiel():
        c = seite()
        c.daten()
        assert c.auftrag("status")["laeuft"] is True
        assert "arbeitet gerade" in c.auftrag("status")["text"] and c.daten()["vorgang"]["name"] == "status"
        weiter.set()
        return warten(lambda: (d := c.daten())["vorgang"] is None and d["notiz"])
    assert als_seite(s, spiel)[1]["text"] == "Verbindung und Schreibzugriff sind in Ordnung."


def test_buchaktionen_rufen_die_bisherigen_funktionen(journal, monkeypatch):
    from tradingbot.betrieb import buchstopp, kapitalmassnahmen as km
    gerufen = []
    monkeypatch.setattr(buchstopp, "gestoppt", lambda j: {"crossover": {"kategorie": "x", "titel": ["A"], "abweichung_weg": True}, "regime": {"kategorie": "x", "titel": ["A"]}})
    monkeypatch.setattr(buchstopp, "quittieren", lambda j, b, t: gerufen.append(("stopp", b)) or "Stopp quittiert")
    monkeypatch.setattr(km, "bestaetigung_offen", lambda j, b=None: [{"beleg_id": "B1", "text": "Übernahme", "bestaetigbar": True}, {"beleg_id": "B2", "text": "?", "bestaetigbar": False}])
    monkeypatch.setattr(km, "bestaetigen", lambda j, b, t: gerufen.append(("ja", b)) or "bestätigt")
    monkeypatch.setattr(km, "ablehnen", lambda j, b, t: gerufen.append(("nein", b)) or "abgelehnt")
    monkeypatch.setattr(km, "flex_split_offen", lambda j, b=None: {"S1": {"ticker": "SPYI.DE", "r": 4.0}})
    monkeypatch.setattr(km, "flex_split_quittieren", lambda j, b, t: gerufen.append(("split", b)) or "übernommen")
    monkeypatch.setattr(km, "form8937_offen", lambda j, b=None: [{"beleg_id": "F1", "text": "Mutter"}])
    monkeypatch.setattr(km, "form8937_eintragen", lambda j, b, a, q, t: gerufen.append(("8937", b, a, q)) or "eingetragen")
    s = baue(journal)

    def spiel():
        c = seite()
        d = c.daten()
        assert d["buecher"][0]["flex_split"][0]["text"] == "Split SPYI.DE 4 aus Flex übernehmen"
        gut = [c.auftrag("stopp_quittieren", buch="crossover"), c.auftrag("massnahme", beleg="B1", bestaetigen=True), c.auftrag("massnahme", beleg="B2", bestaetigen=False),
               c.auftrag("flex_split", beleg="S1"), c.auftrag("form8937", beleg="F1", anteil="80", quelle="IR")]
        schlecht = [c.auftrag("stopp_quittieren", buch="regime"), c.auftrag("stopp_quittieren", buch="x"), c.auftrag("massnahme", beleg="B2", bestaetigen=True),
                    c.auftrag("massnahme", beleg="B9"), c.auftrag("flex_split", beleg=["S1"]), c.auftrag("form8937")]
        return gut, schlecht
    gut, schlecht = als_seite(s, spiel)[1]
    assert all(x["ok"] for x in gut) and not any(x["ok"] for x in schlecht) and all(x["text"] for x in schlecht)
    assert gerufen == [("stopp", "crossover"), ("ja", "B1"), ("nein", "B2"), ("split", "S1"), ("8937", "F1", "80", "IR")]


def test_fehler_in_einem_auftrag_beendet_das_fenster_nicht(journal):
    s = baue(journal, status_fn=lambda: 1 / 0)

    def spiel():
        c = seite()
        c.daten()
        return c.auftrag("status"), c.daten()["vorgang"]
    antwort, vorgang = als_seite(s, spiel)[1]
    assert antwort == {"ok": False, "text": "Das hat nicht geklappt (ZeroDivisionError)."} and vorgang is None


# --- Edge -----------------------------------------------------------------------------------------------------------------------
def test_edge_eigenes_leeres_profil_wird_geloescht(monkeypatch, tmp_path):
    monkeypatch.setattr(edge, "programm", lambda: tmp_path / "msedge.exe")
    monkeypatch.setattr(edge.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(edge.tempfile, "mkdtemp", lambda prefix: str((tmp_path / f"{prefix}1")) if not (tmp_path / f"{prefix}1").mkdir() else "")
    aufruf = []

    class Prozess:
        ende = None
        def poll(self): return self.ende
        def terminate(self): self.ende = 0
        def wait(self, s): return 0
    f = edge.Fenster("http://127.0.0.1:1/start?k=x", start=lambda a: aufruf.extend(a) or Prozess())
    assert f"--user-data-dir={f.profil}" in aufruf and not list(f.profil.iterdir())
    assert {"--disable-extensions", "--disable-sync", "--no-first-run", "--inprivate"} <= set(aufruf) and any("Translate" in x for x in aufruf)
    assert f.lebt()
    f.schliessen()
    assert not f.lebt() and not f.profil.exists()


def test_edge_fehlt_verraet_keinen_pfad(monkeypatch, tmp_path):
    monkeypatch.setattr(edge, "programm", lambda: tmp_path / "msedge.exe")

    def start(a):
        raise FileNotFoundError(str(a))
    with pytest.raises(edge.KeinEdge) as f:
        edge.Fenster("http://127.0.0.1:1/start?k=geheim", start=start)
    assert str(f.value) == "Microsoft Edge startet nicht (FileNotFoundError)"
