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
  .venv\Scripts\python tools\tageslauf.py --probe --ohne-fenster   Probelauf als Bericht auf der Konsole und in daten/betrieb/probe/
  .venv\Scripts\python tools\tageslauf.py --kopie                   Probelauf aller Bücher auf einer Kopie des echten Journals
                                (Gateway nur lesend, sendet nie, keine Sicherung; Kopie und Bericht in daten/betrieb/probe/)
  .venv\Scripts\python tools\tageslauf.py --kopie --ohne-fenster --schnappschuss-simulieren
                                wie --kopie; zusätzlich gilt die aktuelle NYSE-Sitzung nur für den Prognose-Schnappschuss als
                                Quartalsstichtag (docs/PROGNOSE.md 2.9); Ablage nur in der Schicht unter daten/betrieb/probe/
  .venv\Scripts\python tools\tageslauf.py --kopie --ohne-fenster --quartalsende-simulieren 2026-12-11
                                wie --kopie; das laufende Quartal endet für das Quartals-Review an diesem Tag (ohne
                                Auslöser); Ablage nur in der Schicht (docs/BETRIEB.md, Quartals-Review Q7)
"""
import argparse
import logging
import sys
import traceback
from datetime import date, datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from tradingbot.backtest.tresor import betriebsmodus
from tradingbot.betrieb import benachrichtigung
from tradingbot.betrieb.journal import Journal, konto_kurz
from tradingbot.betrieb.sperre import LaufGesperrt, laufsperre
from tradingbot.betrieb.speicher import betriebspfad
from tradingbot.betrieb.tageslauf import freigeben_und_senden, tageslauf
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration

BERLIN = ZoneInfo("Europe/Berlin")


def broker_oder_none(meldungen: list[str], nur_lesen: bool = False):
    from tradingbot.broker.ibkr import IbkrBroker

    try:
        b = IbkrBroker(lade_konfiguration("betrieb"), PROJEKT_WURZEL, nur_lesen=nur_lesen, client_id=94 if nur_lesen else None)
        b.verbinden()
        meldungen.append(f"Gateway verbunden, Konto {konto_kurz(b.konto_id())} (Paper: {b.konto_id().startswith('DU')})")
        return b
    except Exception as f:  # noqa: BLE001
        meldungen.append(f"Gateway nicht verbunden ({type(f).__name__}) – Vorschläge aus dem Journal, Abgleich vor dem Senden")
        return None


def bericht(erg, journal, betrieb: dict) -> str:
    zeilen = [f"Tageslauf {erg.jetzt:%d.%m.%Y %H:%M}", ""]
    zeilen += [f"- {m}" for m in erg.meldungen]
    if getattr(erg, "risiko", None):                  # Risiko-Übersicht: nur im Bericht (Schritt 4, Jakob 30.11.2026)
        zeilen += [""] + list(erg.risiko)
    if erg.gestoppt:
        zeilen += ["", f"GESTOPPT: {erg.gestoppt}"]
    konto = journal.zustand("_konto")
    if konto.get("kassenbasis") is not None:
        zeilen += ["", "Kassenbasis (Kontokasse ohne Bot-Bewegungen): " + ", ".join(f"{w} {v:,.2f}" for w, v in konto["kassenbasis"].items())
                   + f", festgehalten {konto.get('festgehalten', '–')}"]
    for buch, bk in betrieb["buecher"].items():
        vs = [(bv, u) for bv, u in erg.vorschlaege if bv.vorschlag.buch == buch]
        zeilen += ["", f"== {buch} ({bk['art']}, Budget {bk['budget_eur']:,.0f} €, Kasse {_kasse_eur(journal, buch, erg):,.2f} €, "
                       f"Freigabe {'einzeln' if bk['freigabe'] == 'einzeln' else 'als Sammelfreigabe'}) =="]
        bestand = journal.bestand(buch)
        zeilen.append("  Bestand: " + (", ".join(f"{t} {s:g}" for t, s in sorted(bestand.items())) if bestand else "–")
                      + "; Kasse je Währung: " + ", ".join(f"{w} {v:,.2f}" for w, v in journal.kasse_je_waehrung(buch).items()))
        if buch in erg.befunde:
            zeilen.append("  Datenprüfung – keine Vorschläge: " + "; ".join(erg.befunde[buch][:5]))
        if not vs:
            zeilen.append("  keine Vorschläge")
        for bv, u in vs:
            v = bv.vorschlag
            limit = f"Limit {bv.limit_order:.2f} {bv.waehrung}" if bv.limit_order else "ohne Limit"
            art = "TAUSCH" if v.art == "fx" else ("KAUF" if v.richtung > 0 else "VERKAUF")
            zeilen.append(f"  {art} {v.stueck} × {v.ticker} ({limit}, Wert ≈ {v.orderwert:,.2f} €) → {'frei' if u.frei else 'VETO: ' + '; '.join(u.gruende)}")
            zeilen.append(f"     Kern: {bv.kern or v.these}")
            if u.hinweise:
                zeilen.append("     Hinweise: " + "; ".join(u.hinweise))
            zeilen += ["     " + x for x in (bv.details or "").splitlines()]
    return "\n".join(zeilen)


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


def _kasse_eur(journal, buch: str, erg) -> float:
    """Kasse in EUR wie im Buchwert (Fremdwährung zum Laufkurs, Befund 1, 25.11.2026); ohne Laufkurs alte Konvention."""
    try:
        return journal.kasse_bewertet(buch, getattr(erg, "fx", None) or {})
    except ValueError:
        return journal.kasse(buch)


def rechnen(probe: bool, kopie: bool = False, schnappschuss_simulieren: bool = False, quartalsende_simulieren=None):
    meldungen = []
    with betriebsmodus("Probelauf (Kopie des echten Journals)" if kopie else "Probelauf" if probe else "Tageslauf"):
        if kopie:                                     # nur lesend: echtes Journal kopieren, Gateway readonly (09.11.2026)
            import shutil
            ziel = betriebspfad(f"probe/kopie_{datetime.now():%Y-%m-%d_%H%M%S}.sqlite")
            ziel.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(betriebspfad("journal.sqlite"), ziel)
            meldungen.append(f"Probelauf auf Kopie des echten Journals ({ziel.name}); Gateway nur lesend, nichts gesendet")
            journal = Journal(ziel)
        else:
            journal = Journal(betriebspfad("probe/journal.sqlite" if probe else "journal.sqlite"))
        # eigener Kurs-Cache des Betriebs (Befund 5): einmalige Übernahme, auch im Probelauf (Jakob 17.11.2026)
        from tradingbot.betrieb import kurscache
        meldungen.append(kurscache.protokollzeile(kurscache.sicherstellen()))
        # eigener SEC-Cache des Betriebs (SEC-Aktualisierung Schritt 1, Jakob 23.11.2026): einmalige Übernahme, auch in der Probe
        from tradingbot.betrieb import seccache
        meldungen.append(seccache.protokollzeile(seccache.sicherstellen()))
        broker = broker_oder_none(meldungen, nur_lesen=probe or kopie)
        erg = tageslauf(datetime.now(BERLIN), journal, broker=broker, sichern=not probe,
                        prognose_schnappschuss="simulieren" if schnappschuss_simulieren else "auto",
                        quartalsreview=quartalsende_simulieren or "auto")
        gateway = getattr(broker, "gateway_meldungen", [])
        erg.meldungen = meldungen + erg.meldungen + [f"(kein Abbruch) {m}" for m in gateway]
        return erg, journal, broker


def ohne_fenster(probe: bool, kopie: bool = False, schnappschuss_simulieren: bool = False, quartalsende_simulieren=None) -> int:
    try:
        with laufsperre(sperrdatei(probe), zweck="Probelauf" if probe else "Tageslauf"):
            return _ohne_fenster(probe, kopie, schnappschuss_simulieren, quartalsende_simulieren)
    except LaufGesperrt as f:
        print(f"ABGEBROCHEN: {f}")
        return 2


def _ohne_fenster(probe: bool, kopie: bool = False, schnappschuss_simulieren: bool = False, quartalsende_simulieren=None) -> int:
    betrieb = lade_konfiguration("betrieb")
    try:
        erg, journal, broker = rechnen(probe, kopie, schnappschuss_simulieren, quartalsende_simulieren)
    except Exception as f:
        fehler_melden("Tageslauf", f, betrieb, probe or kopie)
        raise
    melden_nach_lauf(erg, journal, betrieb, probe or kopie)
    text = bericht(erg, journal, betrieb)
    print(text)
    with betriebsmodus("Probelauf-Bericht" if probe else "Tageslauf-Bericht"):
        ziel = betriebspfad(f"{'probe/' if probe else ''}bericht_{datetime.now():%Y-%m-%d_%H%M}.txt")
        ziel.write_text(text, encoding="utf-8")
    if broker:
        broker.trennen()
    journal.schliessen()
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
    from tradingbot.broker.ibkr import IbkrBroker

    try:
        erg, journal, broker = rechnen(probe=probe, kopie=kopie)
        erg.meldungen = hinweise + erg.meldungen
        melden_nach_lauf(erg, journal, betrieb, probe)
    except Exception as f:  # noqa: BLE001
        fehler_melden("Tageslauf", f, betrieb, probe)
        messagebox.showerror("Tageslauf fehlgeschlagen", traceback.format_exc()[-1500:])
        return 1
    zustand = {"broker": broker}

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
    Tagesfenster(wurzel, erg, journal, betrieb, probe=probe, senden_fn=senden_fn, status_fn=status_fn, gateway=gateway,
                 jetzt_fn=lambda: datetime.now(BERLIN).replace(tzinfo=None), einspruch=protokoll)
    wurzel.mainloop()
    if zustand["broker"]:
        try:
            zustand["broker"].trennen()
        except Exception:  # noqa: BLE001
            pass
    journal.schliessen()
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
        return ohne_fenster(arg.probe)
    return fenster(probe=arg.probe)


if __name__ == "__main__":
    sys.exit(main())
