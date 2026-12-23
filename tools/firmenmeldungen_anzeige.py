r"""Offizielle Meldungen (SEC 8-K) für die neue Oberfläche abrufen (Jakob 23.12.2026, docs/OBERFLAECHE.md, Teil 4).

  .venv\Scripts\python tools\firmenmeldungen_anzeige.py [--ohne-abruf]

Firmen: gehaltene Titel und Top 40 der Ranglisten A und B (`daten/betrieb/abspaltung/ziele.json` des Tageslaufs, daraus kommen die
Vorschläge). Je Firma höchstens eine Anfrage am Tag, mit 2 Sekunden Abstand. Schreibt nur daten/betrieb/anzeige; der SEC-Cache des
Betriebs wird weder benutzt noch verändert. Reine Anzeige, kein Einfluss auf Auswahl oder Orders."""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timedelta


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--ohne-abruf", action="store_true", help="vorhandene Listen nicht erneuern, nur fehlende abrufen")
    arg = a.parse_args()
    from tradingbot.backtest.tresor import betriebsmodus
    from tradingbot.betrieb.abspaltung_vorwarnung import ZIELE
    from tradingbot.betrieb.speicher import betriebspfad
    from tradingbot.daten.abruf import Drossel
    from tradingbot.daten.sec import SecClient, SecGesperrt
    from tradingbot.konfiguration import lade_konfiguration
    from tradingbot.oberflaeche import offizielle_meldungen as om

    beginn, regeln = time.time(), lade_konfiguration("nachrichten_anzeige")["offizielle_meldungen"]
    with betriebsmodus("Offizielle Meldungen der neuen Oberfläche"):
        quelle, ziel = betriebspfad(ZIELE), betriebspfad(om.DATEI)
        if not quelle.exists():
            print("Es fehlt die Liste der Firmen, sie entsteht im Tageslauf.")
            return 1
        ziele = json.loads(quelle.read_text(encoding="utf-8"))["titel"]
        client = SecClient(cache_wurzel=betriebspfad("anzeige/cache/sec"), drossel=Drossel(float(regeln["abstand_s"])),
                           max_alter=None if arg.ohne_abruf else timedelta(hours=float(regeln["max_alter_stunden"])), pausen=(10.0, 30.0))
        try:
            inhalt, fehler = om.abrufen(ziele, client, datetime.now(), regeln, om.laden(ziel))
        except SecGesperrt as f:
            print(f"SEC sperrt den Zugriff, abgebrochen, alter Stand bleibt: {f}")
            return 2
        om.ablegen(inhalt, ziel)
    n = sum(len(f["meldungen"]) for f in inhalt["firmen"].values())
    print(f"{len(inhalt['firmen'])} von {len(ziele)} Firmen, {n} Meldungen in {regeln['aufbewahren_tage']} Tagen, {time.time() - beginn:.0f} s")
    print("Fehler: " + "; ".join(fehler) if fehler else "keine Fehler")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
