r"""Tageslauf und Freigabe des Paper Tradings (Bedienung per Doppelklick auf Tageslauf_neu.bat, ohne Terminal).

Ablauf: Fenster öffnen → Tageslauf rechnen (Betriebsmodus, protokolliert) → Vorschläge je Buch mit These und Urteil des
Risk-Managers anzeigen → Freigabe (Realbuch einzeln je Order, Skalierungsbücher als Sammelfreigabe je Buch) → Senden
über das IB Gateway (nur wenn alle Riegel offen sind; `senden_freigeschaltet` steht bis zu Jakobs Freigabe auf aus).

Das Fenster ist immer die Oberfläche aus betrieb/oberflaeche_neu.py; die alte Oberfläche ist seit 30.11.2026 entfernt.
`--neu` wird weiter angenommen (die .bat-Dateien übergeben es), wirkt aber nicht mehr.

Aufrufe:
  Tageslauf_neu.bat             Fenster (pythonw, ohne Konsole), echtes Journal, Freigabe 18–24 Uhr
  Tageslauf_Probe_neu.bat       Fenster auf einer Kopie des echten Journals (--neu --kopie), Gateway nur lesend, sendet nie
  .venv\Scripts\python tools\tageslauf.py --probe                  Fenster auf dem Probe-Journal (daten/betrieb/probe),
                                jederzeit bedienbar, sendet nie, setzt nie einen Messbeginn
  .venv\Scripts\python tools\tageslauf.py --probe --ohne-fenster   Probelauf als Bericht auf der Konsole
  .venv\Scripts\python tools\tageslauf.py --kopie                   Probelauf aller Bücher auf einer Kopie des echten Journals
                                (Gateway nur lesend, sendet nie, keine Sicherung; Kopie in daten/betrieb/probe/)
  .venv\Scripts\python tools\tageslauf.py --kopie --ohne-fenster --schnappschuss-simulieren
                                wie --kopie; zusätzlich gilt die aktuelle NYSE-Sitzung nur für den Prognose-Schnappschuss als
                                Quartalsstichtag (docs/PROGNOSE.md 2.9); Ablage nur in der Schicht unter daten/betrieb/probe/
  .venv\Scripts\python tools\tageslauf.py --kopie --ohne-fenster --quartalsende-simulieren 2026-12-11
                                wie --kopie; das laufende Quartal endet für das Quartals-Review an diesem Tag (ohne
                                Auslöser); Ablage nur in der Schicht (docs/BETRIEB.md, Quartals-Review Q7)

Jeder Lauf schreibt sein Protokoll nach daten/betrieb/protokolle/, eine Probe nach daten/betrieb/probe/protokolle/
(betrieb/laufprotokoll.py, 23.12.2026).
"""
import argparse
import logging
import os
import sys
import traceback
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from tradingbot import meldung as mld
from tradingbot.backtest.tresor import betriebsmodus
from tradingbot.betrieb import benachrichtigung
from tradingbot.betrieb.journal import Journal, konto_kurz
from tradingbot.betrieb.laufprotokoll import Laufprotokoll, programmstand
from tradingbot.betrieb.sperre import LaufGesperrt, laufsperre
from tradingbot.betrieb.speicher import betriebspfad
from tradingbot.betrieb.tageslauf import Laufergebnis, freigeben_und_senden, tageslauf
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration

BERLIN = ZoneInfo("Europe/Berlin")


def broker_oder_none(meldungen: list[str], nur_lesen: bool = False):
    from tradingbot.broker.ibkr import IbkrBroker

    try:
        b = IbkrBroker(lade_konfiguration("betrieb"), PROJEKT_WURZEL, nur_lesen=nur_lesen, client_id=94 if nur_lesen else None)
        b.verbinden()
        meldungen.append(mld.ok(f"Gateway verbunden, Konto {konto_kurz(b.konto_id())} (Paper: {b.konto_id().startswith('DU')})"))
        return b
    except Exception as f:  # noqa: BLE001
        meldungen.append(mld.fehler(f"Gateway nicht verbunden ({type(f).__name__}) – Vorschläge aus dem Journal, Abgleich vor dem Senden"))
        return None


def sperrdatei(probe: bool):
    """Sperre gegen zwei gleichzeitige Läufe auf demselben Journal (echt und Probe getrennt), gilt für die ganze Sitzung."""
    with betriebsmodus("Laufsperre"):
        return betriebspfad("probe/tageslauf.sperre" if probe else "tageslauf.sperre")


def melden_nach_lauf(erg, journal, betrieb: dict, probe: bool) -> None:
    """Kurzfassung bzw. Stoppmeldung und Lebenszeichen nach einem echten Tageslauf (Jakob 12.11.2026); Probe meldet nie."""
    if probe:
        return
    erg.meldungen += benachrichtigung.nach_tageslauf(erg, journal, betrieb, benachrichtigung.melder_aus_env(betrieb))


def fehler_melden(was: str, ausnahme: BaseException, betrieb: dict, probe: bool) -> None:
    """Sofortmeldung bei einer Ausnahme (nur der Typ) und Lebenszeichen „fehlgeschlagen“; wirft nie."""
    if probe:
        return
    try:
        melder = benachrichtigung.melder_aus_env(betrieb)
        melder.melden(benachrichtigung.fehlermeldung(was, ausnahme, datetime.now(BERLIN)))
        melder.lebenszeichen(fehler=True)
    except Exception:  # noqa: BLE001
        pass


def senden_melden(journal, ids, start: datetime, meldungen: list[str], betrieb: dict) -> list[str]:
    """Sofortmeldung, wenn beim Senden etwas abgelehnt, unbestätigt oder abgebrochen wurde (Jakob 12.11.2026)."""
    try:
        text = benachrichtigung.sendeprobleme(journal, list(ids), start.isoformat(timespec="seconds"), meldungen, datetime.now(BERLIN))
        if text:
            return meldungen + [benachrichtigung.melder_aus_env(betrieb).melden(text)]
    except Exception as f:  # noqa: BLE001
        return meldungen + [f"Benachrichtigung nach dem Senden fehlgeschlagen ({type(f).__name__})"]
    return meldungen


def umschichtung_warnung(betrieb: dict) -> str | None:
    """Warnung, bevor ein weiterer echter Lauf offene Umschichtungsvorschläge ersetzt (Jakob 23.12.2026); wirft nie."""
    from tradingbot.betrieb import umschichtung

    try:
        with betriebsmodus("Offene Umschichtungsvorschläge prüfen (nur lesend)"):
            datei = betriebspfad("journal.sqlite")
            return umschichtung.warnung_vor_lauf(datei, betrieb, datetime.now(BERLIN)) if datei.exists() else None
    except Exception:  # noqa: BLE001 – nur eine Warnung, der Lauf darf daran nie scheitern
        return None


def protokoll_beginnen(probe: bool, kopie: bool, betrieb: dict) -> tuple[Laufprotokoll, list[str]]:
    """Protokolldatei des Laufs anlegen („läuft noch“); dazu die Meldung, wenn der letzte Lauf ohne Abschluss blieb.
    Wirft nie: Ohne Ordner oder .env läuft der Tageslauf weiter, das Problem steht in den Meldungen."""
    ordner, muster, problem, vergleich, daten = None, [], None, [], None
    try:
        from tradingbot.betrieb.protokolldatei import muster_aus_env

        muster = muster_aus_env(PROJEKT_WURZEL / ".env")   # ohne Muster keine Datei: lieber kein Protokoll als ein Schlüssel darin
        with betriebsmodus("Protokoll des Laufs"):
            ordner = betriebspfad("probe/protokolle" if probe else "protokolle")
            vergleich = [betriebspfad("protokolle")] if kopie else []      # Kopie des echten Journals: gegen den letzten echten Lauf
            daten = betriebspfad("journal.sqlite").parent
    except Exception as f:  # noqa: BLE001
        problem = f"Protokoll dieses Laufs wird nicht gespeichert ({type(f).__name__})"
    lauf = "PROBE auf einer Kopie des Journals, sendet nie" if kopie else "PROBE, sendet nie" if probe else "echter Lauf, Paper-Konto"
    ziel = os.environ.get("JOURNAL_BACKUP_DIR", "").strip()
    lp = Laufprotokoll(ordner, betrieb=betrieb, lauf=lauf, muster=muster, git=programmstand(), problem=problem, vergleich=vergleich,
                       betriebsordner=daten, sicherungsziel=Path(ziel) if ziel else None)
    offen = lp.vorlauf_meldung()
    lp.beginnen()
    return lp, [mld.fehler(offen)] if offen else []


def rechnen(probe: bool, kopie: bool = False, schnappschuss_simulieren: bool = False, quartalsende_simulieren=None, lp=None):
    meldungen, erg = [], Laufergebnis(datetime.now(BERLIN))
    try:
        return _rechnen(probe, kopie, schnappschuss_simulieren, quartalsende_simulieren, meldungen, erg)
    except Exception as f:
        if lp is not None:
            lp.abgebrochen(f, meldungen + erg.meldungen)
        raise


def _rechnen(probe: bool, kopie: bool, schnappschuss_simulieren: bool, quartalsende_simulieren, meldungen: list[str], erg: Laufergebnis):
    with betriebsmodus("Probelauf (Kopie des echten Journals)" if kopie else "Probelauf" if probe else "Tageslauf"):
        if kopie:                                     # nur lesend: echtes Journal kopieren, Gateway readonly (09.11.2026)
            import shutil
            ziel = betriebspfad(f"probe/kopie_{datetime.now():%Y-%m-%d_%H%M%S}.sqlite")
            ziel.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(betriebspfad("journal.sqlite"), ziel)
            meldungen.append(mld.info(f"Probelauf auf Kopie des echten Journals ({ziel.name}); Gateway nur lesend, nichts gesendet"))
            journal = Journal(ziel)
        else:
            journal = Journal(betriebspfad("probe/journal.sqlite" if probe else "journal.sqlite"))
        # eigener Kurs-Cache des Betriebs (Befund 5): einmalige Übernahme, auch im Probelauf (Jakob 17.11.2026)
        from tradingbot.betrieb import kurscache
        meldungen.append(mld.info(kurscache.protokollzeile(kurscache.sicherstellen())))
        # eigener SEC-Cache des Betriebs (SEC-Aktualisierung Schritt 1, Jakob 23.11.2026): einmalige Übernahme, auch in der Probe
        from tradingbot.betrieb import seccache
        meldungen.append(mld.info(seccache.protokollzeile(seccache.sicherstellen())))
        broker = broker_oder_none(meldungen, nur_lesen=probe or kopie)
        erg.jetzt = datetime.now(BERLIN)
        erg = tageslauf(erg.jetzt, journal, broker=broker, sichern=not probe, erg=erg,
                        prognose_schnappschuss="simulieren" if schnappschuss_simulieren else "auto",
                        quartalsreview=quartalsende_simulieren or "auto")
        gateway = getattr(broker, "gateway_meldungen", [])
        erg.meldungen = meldungen + erg.meldungen + [mld.hinweis(f"(kein Abbruch) {m}") for m in gateway]
        return erg, journal, broker


def ohne_fenster(probe: bool, kopie: bool = False, schnappschuss_simulieren: bool = False, quartalsende_simulieren=None, trotzdem: bool = False) -> int:
    try:
        with laufsperre(sperrdatei(probe), zweck="Probelauf" if probe else "Tageslauf"):
            return _ohne_fenster(probe, kopie, schnappschuss_simulieren, quartalsende_simulieren, trotzdem)
    except LaufGesperrt as f:
        print(f"ABGEBROCHEN: {f}")
        return 2


def _ohne_fenster(probe: bool, kopie: bool = False, schnappschuss_simulieren: bool = False, quartalsende_simulieren=None, trotzdem: bool = False) -> int:
    betrieb = lade_konfiguration("betrieb")
    if not (probe or kopie or trotzdem) and (warnung := umschichtung_warnung(betrieb)):
        print(f"ABGEBROCHEN, nichts gerechnet.\n{warnung}\nTrotzdem rechnen: denselben Aufruf mit --trotzdem.")
        return 3
    lp, hinweise = protokoll_beginnen(probe, kopie, betrieb)
    try:
        erg, journal, broker = rechnen(probe, kopie, schnappschuss_simulieren, quartalsende_simulieren, lp=lp)
        erg.meldungen = hinweise + erg.meldungen
    except Exception as f:
        fehler_melden("Tageslauf", f, betrieb, probe or kopie)
        lp.warten()
        raise
    lp.berechnet(erg, journal)
    melden_nach_lauf(erg, journal, betrieb, probe or kopie)
    lp.berechnet(erg, journal)
    if broker:
        broker.trennen()
        lp.aktion([mld.info("Verbindung zum Gateway getrennt")])
    lp.schliessen()
    journal.schliessen()
    print(lp.text())
    problem = lp.warten()
    print("\n".join([f"Protokolldatei: {lp.datei}", *lp.probleme_abholen(), *([problem] if problem else [])]))
    return 0


def fenster(probe: bool = False, kopie: bool = False) -> int:
    """Fenster des Tageslaufs (betrieb/oberflaeche_neu.py; die alte Oberfläche ist seit 30.11.2026 entfernt).
    `kopie`: Probe-Fenster auf einer Kopie des echten Journals (Gateway nur lesend, sendet nie)."""
    import tkinter as tk
    from tkinter import messagebox

    betrieb = lade_konfiguration("betrieb")
    wurzel = tk.Tk()
    hinweise: list[str] = []
    try:
        with laufsperre(sperrdatei(probe), zweck="Probefenster" if probe else "Tageslauf-Fenster", meldungen=hinweise):
            return _fenster_neu(tk, messagebox, betrieb, wurzel, probe, kopie, hinweise)
    except LaufGesperrt as f:
        messagebox.showerror("Tageslauf läuft schon", str(f))
        return 2


def _fenster_neu(tk, messagebox, betrieb, wurzel, probe, kopie, hinweise) -> int:
    from tradingbot.betrieb import ansicht
    from tradingbot.betrieb.oberflaeche_neu import Tagesfenster
    from tradingbot.betrieb import umschichtung
    from tradingbot.broker.ibkr import IbkrBroker

    if not probe and (warnung := umschichtung_warnung(betrieb)):
        if not messagebox.askyesno("Offene Umschichtungsvorschläge", warnung + "\n\nTrotzdem neu rechnen?", default="no", icon="warning"):
            return 0
    lp, offen = protokoll_beginnen(probe, kopie, betrieb)
    try:
        erg, journal, broker = rechnen(probe=probe, kopie=kopie, lp=lp)
        erg.meldungen = hinweise + offen + erg.meldungen
        lp.berechnet(erg, journal)                         # vor Telegram, das bis zum Zeitlimit warten kann
        melden_nach_lauf(erg, journal, betrieb, probe)
        lp.berechnet(erg, journal)
    except Exception as f:  # noqa: BLE001
        lp.abgebrochen(f)                                  # ohne Wirkung, wenn rechnen() den Abbruch schon festgehalten hat
        fehler_melden("Tageslauf", f, betrieb, probe)
        lp.warten()
        messagebox.showerror("Tageslauf fehlgeschlagen", traceback.format_exc()[-1500:])
        return 1
    zustand = {"broker": broker}
    if not probe and benachrichtigung.zu_frueh(erg):
        messagebox.showwarning("Zu früh für die Umschichtung", "\n".join(erg.umschichtung))

    class Fenster(Tagesfenster):
        """Fragt vor dem Schließen nach, solange Umschichtungsvorschläge offen sind: Freigeben geht nur in diesem Fenster."""

        def schliessen(self):
            try:
                warnung = None if probe else umschichtung.warnung_vor_schliessen(journal, betrieb, datetime.now(BERLIN))
            except Exception:  # noqa: BLE001 – nur eine Rückfrage, Schließen muss immer gehen
                warnung = None
            if warnung and not messagebox.askyesno("Umschichtung noch nicht freigegeben", warnung + "\n\nWirklich schließen?", default="no", icon="warning"):
                return
            super().schliessen()

    def status_fn():
        """Gateway und Schreibzugriff prüfen (beim Start und per Knopf); in Probe und Kopie nur lesend verbunden."""
        if zustand["broker"] is None:
            try:
                zustand["broker"] = IbkrBroker(betrieb, PROJEKT_WURZEL, nur_lesen=probe, client_id=94 if probe else None)
            except Exception:  # noqa: BLE001
                return ansicht.gateway_status(None)
        return ansicht.gateway_status(zustand["broker"])

    def senden_fn(ids):
        with betriebsmodus("Probe-Freigabe" if probe else "Freigabe"):
            if probe:
                return freigeben_und_senden(journal, ids, None, datetime.now(BERLIN), probe=True)
            b = zustand["broker"] or IbkrBroker(betrieb, PROJEKT_WURZEL)
            zustand["broker"] = b
            start = datetime.now()
            m = freigeben_und_senden(journal, ids, b, datetime.now(BERLIN), fortschritt=wurzel.update)
            return senden_melden(journal, ids, start, m, betrieb)

    from tradingbot.betrieb import einspruch
    with betriebsmodus("Einspruch-Protokoll"):                       # nur Protokoll; in der Probe schreibt die Schicht
        protokoll = einspruch.Protokoll(betriebspfad(einspruch.DATEI))
    gateway = status_fn() if broker is not None else ansicht.gateway_status(None)
    Fenster(wurzel, erg, journal, betrieb, probe=probe, senden_fn=senden_fn, status_fn=status_fn, gateway=gateway,
                 jetzt_fn=lambda: datetime.now(BERLIN).replace(tzinfo=None), einspruch=protokoll, laufprotokoll=lp)
    wurzel.mainloop()
    lp.schliessen()                                        # sonst schon beim Schließen des Fensters geschehen
    if zustand["broker"]:
        try:
            zustand["broker"].trennen()
            lp.aktion([mld.info("Verbindung zum Gateway getrennt")])
        except Exception:  # noqa: BLE001
            pass
    journal.schliessen()
    lp.warten()
    return 0


def main() -> int:
    load_dotenv(PROJEKT_WURZEL / ".env")
    a = argparse.ArgumentParser()
    a.add_argument("--probe", action="store_true", help="eigenes Probe-Journal, keine Sicherung, sendet nie")
    a.add_argument("--ohne-fenster", action="store_true")
    a.add_argument("--kopie", action="store_true", help="Probelauf auf einer Kopie des echten Journals (nur lesend, ohne Fenster)")
    a.add_argument("--neu", action="store_true", help="ohne Wirkung (die neue Oberfläche ist seit 30.11.2026 die einzige); "
                   "bleibt für Tageslauf_neu.bat und Tageslauf_Probe_neu.bat; mit --kopie als Probe-Fenster auf einer Kopie")
    a.add_argument("--schnappschuss-simulieren", action="store_true",
                   help="nur mit --kopie --ohne-fenster: aktuelle NYSE-Sitzung gilt für den Prognose-Schnappschuss als Stichtag")
    a.add_argument("--quartalsende-simulieren", metavar="JJJJ-MM-TT", type=date.fromisoformat,
                   help="nur mit --kopie --ohne-fenster: Quartals-Review mit diesem Tag als Quartalsende, Ablage nur in der Schicht")
    a.add_argument("--trotzdem", action="store_true", help="nur mit --ohne-fenster: rechnen, auch wenn offene Umschichtungsvorschläge ersetzt werden")
    arg = a.parse_args()
    if arg.schnappschuss_simulieren and not (arg.kopie and arg.ohne_fenster and not arg.neu and not arg.probe):
        a.error("--schnappschuss-simulieren nur zusammen mit --kopie --ohne-fenster (Probe auf einer Kopie, kein Fenster)")
    if arg.quartalsende_simulieren and not (arg.kopie and arg.ohne_fenster and not arg.neu and not arg.probe):
        a.error("--quartalsende-simulieren nur zusammen mit --kopie --ohne-fenster (Probe auf einer Kopie, kein Fenster)")
    logging.basicConfig(level=logging.WARNING)
    if arg.probe or arg.kopie:
        # Befund 20 (Jakob 17.11.2026): eine Probe verändert keinerlei Betriebsdaten. Der ganze Probe-Prozess (Lauf,
        # Bericht, Probe-Freigabe im Fenster) liest zuerst aus daten/betrieb/probe/cache und schreibt nur dorthin; die
        # Schicht wird zu Beginn jeder Probe geleert (daten/schicht.py).
        from tradingbot.daten.schicht import probe_schicht

        with probe_schicht(leeren=True):
            return _starten(arg)
    return _starten(arg)


def _starten(arg) -> int:
    if arg.neu:                                       # Tageslauf_neu.bat und Tageslauf_Probe_neu.bat (unverändert)
        return fenster(probe=arg.probe or arg.kopie, kopie=arg.kopie)
    if arg.kopie:
        kw = {"quartalsende_simulieren": arg.quartalsende_simulieren} if arg.quartalsende_simulieren else {}
        return ohne_fenster(True, kopie=True, schnappschuss_simulieren=arg.schnappschuss_simulieren, **kw)
    if arg.ohne_fenster:
        return ohne_fenster(arg.probe, **({"trotzdem": True} if arg.trotzdem else {}))
    return fenster(probe=arg.probe)


if __name__ == "__main__":
    sys.exit(main())
