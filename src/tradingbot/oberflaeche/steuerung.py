"""Steuerung der neuen Oberfläche im Hauptprogramm (Jakob 23.12.2026, docs/OBERFLAECHE.md, Abschnitte Fenster und Sperren).

Journal, Broker und Sendeweg gehören dem Hauptthread. Er arbeitet Aufträge der Seite nacheinander ab und stellt danach den fertigen
Stand bereit; die Server-Threads lesen nur diese Bytes. Läuft ein Vorgang, werden weitere Aufträge abgewiesen statt gesammelt.

Fensterende: Maßgeblich ist der Edge-Prozess. Ist er beendet und noch etwas offen, bleibt der Lauf `HALTEN_S` erhalten, längstens
bis zum Ende des Tages. Ein erneuter Doppelklick auf die .bat legt die Klingel-Datei an (`anklingeln`); das Hauptprogramm öffnet dann
dasselbe Fenster wieder, ohne neu zu rechnen. Endet das Senden bei geschlossenem Fenster, öffnet es sich von selbst mit dem Ergebnis."""
from __future__ import annotations

import json
import queue
import secrets
import threading
import time
from concurrent.futures import Future
from concurrent.futures import TimeoutError as Zeitablauf
from datetime import datetime
from pathlib import Path

from tradingbot import meldung as mld
from tradingbot.betrieb import ansicht
from tradingbot.betrieb.protokolldatei import bereinigt
from tradingbot.oberflaeche import daten, vorschlaege as vs
from tradingbot.oberflaeche.server import Server

HALTEN_S = 2 * 3600.0                                      # so lange bleibt der Lauf nach dem Schließen erhalten
KONTAKT_S = 25.0                                           # so lange darf die Seite bis zum ersten Lebenszeichen brauchen
UEBERGABE_S = 180.0                                        # Edge hat an einen anderen Prozess übergeben: erst dann gilt es als zu
AKTUALISIEREN_S = 30.0
RUECKFRAGE_S = 300.0                                       # so lange gilt eine Rückfrage
ANTWORT_S = 8.0                                            # danach heißt die Antwort „läuft“
BEENDET, RUECKFALL = "beendet", "rueckfall"


def anklingeln(datei: Path) -> None:
    """Zweiter Start: das laufende Programm bitten, sein Fenster wieder zu öffnen. Die Datei enthält nichts."""
    Path(datei).touch()


class Steuerung:
    def __init__(self, erg, journal, betrieb: dict, *, probe: bool, oeffner, senden_fn=None, status_fn=None, gateway: dict | None = None,
                 jetzt_fn=datetime.now, einspruch=None, laufprotokoll=None, letzter_stand: dict | None = None, muster=(), klingel: Path | None = None,
                 bilanz_fn=None, vorschau: bool = False, uhr=time.monotonic, cashflow: dict | None = None, nachrichten: list[dict] | None = None,
                 offizielle: dict | None = None):
        self.erg, self.journal, self.betrieb, self.probe, self.vorschau = erg, journal, betrieb, probe, vorschau
        self.oeffner, self.senden_fn, self.status_fn = oeffner, senden_fn, status_fn
        self.gateway = gateway or ansicht.gateway_status(None)
        self.jetzt_fn, self.einspruch, self.laufprotokoll = jetzt_fn, einspruch, laufprotokoll
        self.letzter_stand, self.muster, self.klingel, self.uhr = letzter_stand, list(muster), klingel, uhr
        self.cashflow = cashflow                           # Ablage aus oberflaeche/cashflow.laden, None = nicht berechnet
        self.nachrichten = nachrichten                     # Archiv aus oberflaeche/nachrichten.laden, None = nicht verfügbar
        self.offizielle = offizielle                       # Ablage aus oberflaeche/offizielle_meldungen.laden, None = nicht abgerufen
        self.meldungen: list[str] = [*erg.meldungen, *([mld.fehler(f"GESTOPPT: {erg.gestoppt}")] if erg.gestoppt else [])]
        self.notiz: dict | None = None                     # letzte Rückmeldung für die Seite
        self.vorgang: dict | None = None                   # läuft gerade: {name, text, fertig, gesamt}
        self.senden_begonnen = False
        self.fenster = None
        self.bilanz = self._bilanz(bilanz_fn)
        self.ergebnis: dict | None = None                  # letztes Sendeergebnis
        self._rueckfrage: tuple[str, tuple[str, ...], float] | None = None
        self._ungesehen: float | None = None               # Zeit des Sendeendes, bis die Seite das Ergebnis geholt hat
        self._sendet: tuple[str, ...] = ()
        self._nr = self._stand = 0
        self._bytes = b"{}"
        self._roh, self._inhalt = "", {}
        self._warteschlange: queue.Queue = queue.Queue()
        self._belegt = threading.Lock()                    # genau ein Auftrag zur Zeit
        self._ende = False
        self._zu_seit: float | None = None
        self._tag = jetzt_fn().date()
        self._zuletzt = 0.0
        self._offen_seit = 0.0
        self.server = Server(lambda: (self._stand, self._bytes), self.auftrag)
        if klingel is not None:
            Path(klingel).unlink(missing_ok=True)          # Rest eines früheren Laufs
        self.auftraege = {"status": self._status, "beenden": self._beenden, "pruefen": self._pruefen, "senden": self._senden,
                          "einspruch": self._einspruch, "einspruch_zurueck": self._einspruch_zurueck, "kopieren": self._kopieren,
                          "stopp_quittieren": self._stopp_quittieren,
                          "massnahme": self._massnahme, "flex_split": self._flex_split, "form8937": self._form8937}

    # --- Stand für die Seite ------------------------------------------------------------------------------------------------
    def meldungen_zu(self, jetzt: datetime):
        """Ticker → Nachrichten und, nur bei Firmen, offizielle Meldungen. Reine Anzeige; ein Fehler ergibt nur einen Satz."""
        from tradingbot.konfiguration import lade_konfiguration
        from tradingbot.oberflaeche import nachrichten as na, offizielle_meldungen as om

        regeln = lade_konfiguration("nachrichten_anzeige")

        def sicher(f, modul) -> dict:
            try:
                return f()
            except Exception:  # noqa: BLE001 – die Anzeige darf Vorschläge nie verdecken
                return {"satz": modul.SATZ, "fehlt": modul.NICHT_DA}

        def block(ticker: str) -> dict:
            return {"nachrichten": sicher(lambda: na.titel(self.nachrichten, ticker, jetzt, regeln["nachrichten"]), na),
                    "offiziell": None if ticker.endswith(".DE") else sicher(lambda: om.firma(self.offizielle, ticker, jetzt, regeln["offizielle_meldungen"]), om)}
        return block

    def inhalt(self) -> dict:
        jetzt = self.jetzt_fn()
        b = daten.buecherseite(self.erg, self.journal, self.betrieb, letzter=self.letzter_stand, jetzt=jetzt, cashflow=self.cashflow, meldungen=self.meldungen_zu(jetzt))
        return {"kopf": daten.kopf(self.erg, probe=self.probe, vorschau=self.vorschau), **b,
                "ampel": daten.ampel(self.erg, self.journal, self.betrieb, probe=self.probe, gateway=self.gateway, jetzt=jetzt),
                "noch_offen": self.noch_offen(jetzt), "ergebnis": self.ergebnis, "bilanz": self.bilanz, **self._freigabeseiten(b, jetzt)}

    def _freigabeseiten(self, b: dict, jetzt: datetime) -> dict:
        from tradingbot.betrieb.einspruch import GRUENDE

        def teil(name, f, ersatz):
            try:
                return f()
            except Exception as e:  # noqa: BLE001 – ein Fehler in einem Teil verdeckt die anderen nicht
                b["fehler"].append(f"{name} nicht verfügbar ({type(e).__name__})")
                return ersatz
        einsprueche = teil("Einspruch-Protokoll", lambda: self.einspruch.stand() if self.einspruch is not None else {}, None)
        zeilen = teil("Vorschläge", lambda: vs.vorschlaege(self.erg, self.journal, self.betrieb, probe=self.probe, heute=jetzt.date(), einsprueche=einsprueche or {}, cashflow=self.cashflow,
                                                              meldungen=self.meldungen_zu(jetzt)), [])
        lp = self.laufprotokoll
        return {"vorschlaege": zeilen, "einspruch_gruende": list(GRUENDE) if self.einspruch is not None and einsprueche is not None else [],
                "freigabe": teil("Prüfungen", lambda: vs.freigabe(self.erg, self.journal, self.betrieb, self.gateway, jetzt, probe=self.probe, buecher=b["buecher"]),
                                 {"titel": "Senden ist gesperrt", "unter": "Die Prüfungen sind nicht verfügbar.", "gesperrt": True, "nicht_neu": "", "pruefungen": [], "status_pruefen": True}),
                "protokoll": vs.protokoll(lp.text() if lp is not None else "\n".join(self.meldungen), self.meldungen, lp.datei.name if lp is not None and lp.datei else None)}

    @staticmethod
    def _bilanz(f) -> dict | None:
        if f is None:
            return None
        try:
            return f()
        except Exception as e:  # noqa: BLE001 – nur Information
            return {"text": f"Bilanz nicht verfügbar ({type(e).__name__}).", "zeilen": []}

    def noch_offen(self, jetzt: datetime) -> list[str]:
        """Berechnete, noch nicht freigegebene Vorschläge je Buch, für die Warnung vor dem Schließen (Frist immer
        heute 24 Uhr). Nur, was sich noch freigeben lässt."""
        if self.erg.gestoppt or not self.erg.vorschlaege:
            return []
        status = {z["id"]: z for z in self.journal.vorschlaege()}
        aus = []
        for b in self.betrieb["buecher"]:
            n = [z for z in ansicht.vorschlagszeilen(self.erg, self.betrieb, probe=self.probe) if z.buch == b and z.waehlbar and self._freigebbar(status.get(z.id), jetzt)]
            if n:
                aus.append(f"{daten.buchtext(b).name}, {len(n)} {'Order' if len(n) == 1 else 'Orders'}")
        return aus

    @staticmethod
    def _freigebbar(zeile, jetzt: datetime) -> bool:
        if zeile is None or zeile["status"] not in vs.SENDBAR:
            return False
        frist = zeile["freigabe_bis"]
        return not frist or datetime.fromisoformat(frist).replace(tzinfo=None) >= jetzt.replace(tzinfo=None, microsecond=0)   # auf die Sekunde wie Journal.freigeben

    def veroeffentlichen(self, *, nur_vorgang: bool = False) -> None:
        """Stand neu bauen (Hauptthread). `nur_vorgang`: während eines Vorgangs nur den Fortschritt ändern."""
        if not nur_vorgang:
            self._inhalt = daten.ohne_pfade(bereinigt(self.inhalt(), self.muster))
        x = {**self._inhalt, "notiz": daten.ohne_pfade(bereinigt(self.notiz, self.muster)), "vorgang": self.vorgang}
        roh = json.dumps(x, ensure_ascii=False, allow_nan=False)
        if roh != self._roh:
            self._roh = roh
            self._bytes, self._stand = roh.encode("utf-8"), self._stand + 1
        self._zuletzt = self.uhr()

    # --- Aufträge (Server-Thread) ----------------------------------------------------------------------------------------------
    def auftrag(self, name: str, inhalt: dict) -> dict:
        if name not in self.auftraege:
            return {"ok": False, "text": "Diesen Auftrag gibt es nicht."}
        if self._ende or not self._belegt.acquire(blocking=False):
            return {"ok": False, "text": "Der Bot arbeitet gerade. Bitte kurz warten."}
        f: Future = Future()
        self._warteschlange.put((name, inhalt, f))
        try:
            return f.result(ANTWORT_S)
        except Zeitablauf:
            return {"ok": True, "laeuft": True, "text": "Läuft noch, das Ergebnis erscheint gleich."}

    # --- Hauptschleife (Hauptthread) ---------------------------------------------------------------------------------------------
    def laufen(self) -> str:
        """Bis zum Ende der Sitzung. `RUECKFALL`: Die Seite hat sich nie gemeldet, die jetzige Oberfläche soll übernehmen."""
        try:
            self.veroeffentlichen()
            if not self._oeffnen():
                return RUECKFALL
            while True:
                try:
                    name, inhalt, f = self._warteschlange.get(timeout=0.25)
                except queue.Empty:
                    pass
                else:
                    self._ausfuehren(name, inhalt, f)
                if (ergebnis := self._takt()) is not None:
                    return ergebnis
        finally:
            self.server.schliessen()
            if self.fenster is not None:
                self.fenster.schliessen()

    def _oeffnen(self) -> bool:
        alt, self.fenster = self.fenster, None
        if alt is not None:
            alt.schliessen()
        try:
            self.fenster = self.oeffner(self.server.neue_adresse())
        except Exception as f:  # noqa: BLE001 – ohne Edge übernimmt die jetzige Oberfläche
            self._melden([mld.fehler(f"Neue Oberfläche öffnet sich nicht ({type(f).__name__})")])
            return False
        self._offen_seit, self._zu_seit, self._gemeldet = self.uhr(), None, False
        return True

    def _ausfuehren(self, name: str, inhalt: dict, f: Future) -> None:
        try:
            antwort = self.auftraege[name](inhalt)
        except ValueError as e:                            # fachliche Ablehnung mit verständlichem Text
            antwort = {"ok": False, "text": str(e)}
            self._melden([mld.hinweis(str(e))])
        except Exception as e:  # noqa: BLE001 – ein Fehler beendet das Fenster nie
            antwort = {"ok": False, "text": f"Das hat nicht geklappt ({type(e).__name__})."}
            self._melden([mld.fehler(f"Auftrag „{name}“ fehlgeschlagen ({type(e).__name__}: {e})")])
        self.vorgang = None
        self._nr += 1
        self.notiz = {"nr": self._nr, "ok": bool(antwort.get("ok")), "text": antwort.get("text", "")} if antwort.get("text") else self.notiz
        try:
            self.veroeffentlichen()
        except Exception as e:  # noqa: BLE001
            self._melden([mld.fehler(f"Anzeige nicht aktualisiert ({type(e).__name__})")])
        self._belegt.release()
        f.set_result(daten.ohne_pfade(bereinigt(antwort, self.muster)))

    def fenster_zu(self) -> bool:
        if self.fenster is None:
            return True
        if self.fenster.lebt():
            return False
        kontakt = self.server.letzter_kontakt
        return kontakt is None or time.monotonic() - kontakt > (UEBERGABE_S if self.uhr() - self._offen_seit < UEBERGABE_S else 10.0)

    def _takt(self) -> str | None:
        if self._ende:
            return BEENDET
        if self.klingel is not None and Path(self.klingel).exists():
            Path(self.klingel).unlink(missing_ok=True)
            self._oeffnen()
        jetzt = self.uhr()
        if not self._gemeldet:
            self._gemeldet = self.server.letzter_kontakt is not None
            if not self._gemeldet and (jetzt - self._offen_seit > KONTAKT_S or self.fenster is None) and not self.senden_begonnen:
                return RUECKFALL
        if self._ungesehen is not None and (self.server.letzter_kontakt or -1.0) > self._ungesehen:
            self._ungesehen = None
        if self.fenster_zu():
            if self._ungesehen is not None and self._zu_seit is None:      # beim Senden geschlossen: Ergebnis einmal von selbst zeigen
                self._oeffnen()
                self._zu_seit = jetzt if self.fenster is None else None
                self._ungesehen = None
                return None
            self._zu_seit = self._zu_seit if self._zu_seit is not None else jetzt
            neuer_tag = self.jetzt_fn().date() != self._tag
            if neuer_tag or not self.noch_offen(self.jetzt_fn()) or jetzt - self._zu_seit > HALTEN_S:
                return BEENDET
        elif jetzt - self._zuletzt > AKTUALISIEREN_S:      # Uhrzeit, Fristen und Sperren
            self._schreibprobleme()
            self.veroeffentlichen()
        return None

    # --- Meldungen und Protokoll ----------------------------------------------------------------------------------------------------
    def _melden(self, meldungen: list[str], *, gesendet: bool = False) -> None:
        self.meldungen += meldungen
        if self.laufprotokoll is not None:                 # schreibt im Hintergrund, wirft nie
            (self.laufprotokoll.gesendet if gesendet else self.laufprotokoll.aktion)(meldungen)
            self._schreibprobleme()

    def _schreibprobleme(self) -> None:
        self.meldungen += self.laufprotokoll.probleme_abholen() if self.laufprotokoll is not None else []

    def _erledigt(self, text: str) -> dict:
        self._melden([mld.info(text)])
        return {"ok": True, "text": text}

    # --- Aufträge im Hauptthread --------------------------------------------------------------------------------------------------
    def _status(self, _: dict) -> dict:
        self.vorgang = {"name": "status", "text": "Verbindung und Schreibzugriff werden geprüft."}
        self.veroeffentlichen(nur_vorgang=True)
        self.gateway = self.status_fn() if self.status_fn is not None else ansicht.gateway_status(None)
        ok, _grund = ansicht.senden_erlaubt(self.gateway, self.probe, None)
        return {"ok": ok, "text": "Verbindung und Schreibzugriff sind in Ordnung." if ok else
                "Schreibzugriff fehlt." if self.gateway.get("verbunden") else "Keine Verbindung zum Gateway."}

    # --- Freigeben und Senden (der Sendeweg selbst ist `senden_fn`, unverändert) ------------------------------------------------------
    def _auswahl_pruefen(self, ids) -> list:
        """Journalzeilen der Auswahl. Nur wählbare Vorschläge, Übungsbücher nur als Ganzes. Dazu schon freigegebene, noch nicht
        gesendete Orders: Der Sendeweg nimmt sie immer mit, also müssen sie in der Rückfrage stehen."""
        jetzt = self.jetzt_fn()
        if not isinstance(ids, (list, tuple)) or not ids or not all(isinstance(i, str) for i in ids):
            raise ValueError("Es ist nichts ausgewählt.")
        status = {z["id"]: z for z in self.journal.vorschlaege()}
        from tradingbot.betrieb import buchstopp

        gestoppt = buchstopp.gestoppt(self.journal)
        waehlbar = {z.id: z for z in ansicht.vorschlagszeilen(self.erg, self.betrieb, probe=self.probe)
                    if z.waehlbar and z.buch not in gestoppt and self._freigebbar(status.get(z.id), jetzt)}
        gewaehlt = set(ids)
        schon = {i for i, z in status.items() if z["status"] == "freigegeben" and z["buch"] not in gestoppt}   # gestoppte Bücher überspringt der Sendeweg
        if gewaehlt - set(waehlbar) - schon:
            raise ValueError("Die Auswahl passt nicht mehr zu den Vorschlägen. Bitte neu auswählen.")
        for b in {waehlbar[i].buch for i in gewaehlt & set(waehlbar) if waehlbar[i].freigabe == "sammel"}:
            if {i for i, z in waehlbar.items() if z.buch == b} - gewaehlt:
                raise ValueError(f"Das Buch {daten.buchtext(b).name} geht nur als Ganzes.")
        return [z for i, z in status.items() if i in gewaehlt | schon]

    def _sperre_pruefen(self) -> None:
        if (s := vs.sperren(self.gateway, self.erg, self.betrieb, self.jetzt_fn(), probe=self.probe)):
            raise ValueError(" ".join(s))

    def _pruefen(self, inhalt: dict) -> dict:
        """Rückfrage vor dem Senden: alle Orders, Gesamtbetrag, Hinweise und eine Kennung, die genau einmal sendet."""
        from tradingbot.betrieb.tageslauf import zeitfenster_hinweis

        self._rueckfrage = None
        self._sperre_pruefen()
        zeilen = self._auswahl_pruefen(inhalt.get("ids"))
        werte = {bv.vorschlag.id: float(bv.vorschlag.orderwert) for bv, _ in self.erg.vorschlaege}
        kennung = secrets.token_urlsafe(24)
        self._rueckfrage = (kennung, tuple(z["id"] for z in zeilen), self.uhr())
        return {"ok": True, "kennung": kennung, **vs.rueckfrage(zeilen, werte, getattr(self.erg, "fx", None) or {}),
                "hinweise": [h for h in (vs.nicht_neu_starten(self.journal, self.betrieb, self.jetzt_fn()),) if h]
                + vs.neuer_schluss(self.erg, [bv.vorschlag for bv, _ in self.erg.vorschlaege if bv.vorschlag.id in {z["id"] for z in zeilen}], self.jetzt_fn())
                + [str(h).removeprefix("HINWEIS Zeitpunkt: ") for h in zeitfenster_hinweis(self.jetzt_fn(), zeilen)]}

    def _senden(self, inhalt: dict) -> dict:
        r, self._rueckfrage = self._rueckfrage, None       # jede Rückfrage sendet höchstens einmal
        if r is None or not isinstance(inhalt.get("kennung"), str) or not secrets.compare_digest(r[0].encode(), inhalt["kennung"].encode()):
            raise ValueError("Diese Freigabe wurde schon verwendet oder ist ungültig. Es wurde nichts gesendet.")
        if self.uhr() - r[2] > RUECKFRAGE_S:
            raise ValueError("Die Rückfrage ist zu alt. Bitte noch einmal bestätigen.")
        self._sperre_pruefen()                             # Kalendertag, Freigabefenster und Zugriff unmittelbar vor dem Senden; Frist und Status je Order prüft die Auswahl
        if {z["id"] for z in self._auswahl_pruefen(list(r[1]))} != set(r[1]):
            raise ValueError("Die Auswahl passt nicht mehr zu den Vorschlägen. Bitte neu auswählen.")
        ids = self._sendet = r[1]
        self.senden_begonnen = True
        if self.laufprotokoll is not None:
            self.laufprotokoll.senden_beginnt(ids)
        self.vorgang = {"name": "senden", "text": f"{'Die Probe läuft' if self.probe else 'Es wird gesendet'}, bitte warten.", "fertig": 0, "gesamt": len(ids)}
        self.veroeffentlichen(nur_vorgang=True)
        abbruch = False
        try:
            meldungen = self.senden_fn(list(ids), self.puls)
            abbruch = any(str(m).startswith("Senden abgebrochen") for m in meldungen)
        except Exception as f:  # noqa: BLE001 – ein Fehler beim Senden beendet das Fenster nie
            abbruch, meldungen = True, [f"Senden abgebrochen ({type(f).__name__}: {f}) – Journal und offene Orders prüfen"]
        self._sendet = ()
        self._melden(meldungen, gesendet=True)
        if vs.nicht_neu_starten(self.journal, self.betrieb, self.jetzt_fn()):   # der Sendeweg kennt diesen Fall nicht; das Protokoll behält den Wortlaut
            meldungen = [str(m).replace("Tageslauf neu starten", "Tageslauf nicht neu starten") for m in meldungen]
        self.ergebnis = {"nr": self._nr + 1, **vs.ergebnis(self.journal, ids, meldungen, probe=self.probe, abbruch=abbruch)}
        if self.ergebnis["read_only"]:
            self.gateway = {**self.gateway, "schreiben": False, "grund": "Read-Only im Gateway ist aktiv"}
        self._ungesehen = time.monotonic()
        return {"ok": True, "text": self.ergebnis["titel"]}

    def puls(self) -> None:
        """Fortschritt beim Senden; der Sendeweg ruft das zwischen den Orders auf (Hauptthread). Wirft nie."""
        try:
            if not self._sendet or self.vorgang is None or self.uhr() - self._zuletzt < 0.3:
                return
            status = {z["id"]: z["status"] for z in self.journal.vorschlaege()}
            self.vorgang = {**self.vorgang, "fertig": sum(status.get(i) not in vs.SENDBAR for i in self._sendet)}
            self.veroeffentlichen(nur_vorgang=True)
        except Exception:  # noqa: BLE001 – die Anzeige darf das Senden nie stören
            pass

    # --- Einspruch (nur Protokoll) und Kopieren ------------------------------------------------------------------------------------------
    def _einspruch(self, inhalt: dict) -> dict:
        zeile = next((dict(z) for z in self.journal.vorschlaege() if z["id"] == inhalt.get("id")), None)
        if zeile is None or self.einspruch is None:
            raise ValueError("Einspruch: Dieser Vorschlag steht nicht im Journal.")
        return self._erledigt(self.einspruch.eintragen(zeile, str(inhalt.get("grund") or ""), str(inhalt.get("text") or "")[:500], self.jetzt_fn()))

    def _einspruch_zurueck(self, inhalt: dict) -> dict:
        if self.einspruch is None:
            raise ValueError("Einspruch: Das Protokoll ist nicht verfügbar.")
        return self._erledigt(self.einspruch.zuruecknehmen(str(inhalt.get("id") or ""), self.jetzt_fn()))

    def _kopieren(self, _: dict) -> dict:
        """Derselbe Text wie in der Datei, über Windows: bleibt auch nach dem Schließen in der Zwischenablage."""
        from tradingbot.betrieb import zwischenablage

        ok = self.laufprotokoll is not None and zwischenablage.kopieren(self.laufprotokoll.text())
        return {"ok": ok, "text": "Protokoll kopiert." if ok else "Kopieren ging nicht. Bitte die Datei öffnen."}

    def _beenden(self, _: dict) -> dict:
        self._ende = True
        return {"ok": True, "text": "Der Lauf ist beendet."}

    def _buch(self, inhalt: dict) -> str:
        b = inhalt.get("buch")
        if b not in self.betrieb["buecher"]:
            raise ValueError("Dieses Buch gibt es nicht.")
        return b

    def _beleg(self, inhalt: dict, offene) -> str:
        b = inhalt.get("beleg")
        if not isinstance(b, str) or b not in offene:
            raise ValueError("Dieser Beleg ist nicht mehr offen.")
        return b

    def _stopp_quittieren(self, inhalt: dict) -> dict:
        from tradingbot.betrieb import buchstopp

        b = self._buch(inhalt)
        if not (buchstopp.gestoppt(self.journal).get(b) or {}).get("abweichung_weg"):
            raise ValueError("Dieser Stopp lässt sich noch nicht quittieren.")
        return self._erledigt(buchstopp.quittieren(self.journal, b, self.jetzt_fn()))

    def _massnahme(self, inhalt: dict) -> dict:
        from tradingbot.betrieb import kapitalmassnahmen as km

        offene = {m["beleg_id"]: m for m in km.bestaetigung_offen(self.journal)}
        b, ja = self._beleg(inhalt, offene), inhalt.get("bestaetigen") is True
        if ja and not offene[b]["bestaetigbar"]:
            raise ValueError("Diese Maßnahme lässt sich nur ablehnen.")
        return self._erledigt((km.bestaetigen if ja else km.ablehnen)(self.journal, b, self.jetzt_fn()))

    def _flex_split(self, inhalt: dict) -> dict:
        from tradingbot.betrieb import kapitalmassnahmen as km

        return self._erledigt(km.flex_split_quittieren(self.journal, self._beleg(inhalt, km.flex_split_offen(self.journal)), self.jetzt_fn()))

    def _form8937(self, inhalt: dict) -> dict:
        from tradingbot.betrieb import kapitalmassnahmen as km

        b = self._beleg(inhalt, {m["beleg_id"] for m in km.form8937_offen(self.journal)})
        anteil, quelle = str(inhalt.get("anteil") or "")[:20], str(inhalt.get("quelle") or "")[:300]
        return self._erledigt(km.form8937_eintragen(self.journal, b, anteil, quelle, self.jetzt_fn()))
