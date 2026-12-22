"""Datensicherung außerhalb des Tageslaufs (docs/BETRIEB.md, Abschnitt „Datensicherung“).

Aufruf: python tools/datensicherung.py --plan                      zeigt je Art Dateien, Größe und Schalter, schreibt nichts
        python tools/datensicherung.py --art gross                 eine Art jetzt sichern (taeglich, gross, kurse)
        python tools/datensicherung.py --monatlich [--protokoll]   gross und kurse, höchstens einmal je Kalendermonat (Aufgabe)
        python tools/datensicherung.py --ruecksichern ORDNER       neuesten Stand in einen leeren Ordner holen und prüfen
        python tools/datensicherung.py --abnahme                   alles in der Probe-Schicht sichern, zurückholen, vergleichen
Gesichert wird nur bei eingeschaltetem Schalter der Art (config/datensicherung.yaml); `--abnahme` braucht keinen Schalter
und berührt den Sicherungsordner nicht. Der Zielpfad wird nie ausgegeben. Code 1: Hinweise oder Fehler.
"""
from __future__ import annotations

import argparse
import contextlib
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tradingbot.backtest.tresor import betriebsmodus  # noqa: E402
from tradingbot.betrieb import datensicherung as ds  # noqa: E402
from tradingbot.daten.schicht import probe_schicht  # noqa: E402
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration  # noqa: E402


def _eine(art, daten, ziel, k, geheim) -> int:
    e = ds.sichern(art, daten, ziel, k, datetime.now().astimezone(), geheim=geheim)
    print(e.zeile(), *e.hinweise, sep="\n  ")
    return int(bool(e.hinweise))


def abnahme(k: dict) -> int:
    daten, geheim, code = PROJEKT_WURZEL / "daten", ds.geheimnisse(PROJEKT_WURZEL / ".env"), 0
    schicht = daten / "betrieb" / "probe" / "datensicherung_abnahme"
    with probe_schicht(schicht, leeren=True):
        ziel, zurueck = schicht / "ziel", schicht / "zurueck"
        with ThreadPoolExecutor(3) as pool:                          # die Arten sind unabhängig voneinander
            for c in pool.map(lambda art: _eine(art, daten, ziel, k, geheim), ds.ARTEN):
                code |= c
            t = time.monotonic()
            zahl = {}
            for z in pool.map(lambda art: ds.ruecksichern(ziel, zurueck / art, (art,)), ds.ARTEN):
                zahl |= z
        soll = {f.relative_to(daten).as_posix(): ds.sha(f.read_bytes()) for a in ds.ARTEN for f in ds.quelldateien(daten, k[a]["bestaende"])}
        ist = {f.relative_to(zurueck / a).as_posix(): ds.sha(f.read_bytes()) for a in ds.ARTEN for f in (zurueck / a).rglob("*") if f.is_file()}
        ungleich = sorted(n for n in soll.keys() | ist.keys() if soll.get(n) != ist.get(n))
        print(f"Rücksicherung {zahl}, {time.monotonic() - t:.0f} s: {len(soll) - len(ungleich)} von {len(soll)} Prüfsummen gleich", *ungleich[:10])
        print(f"Belegt am Ziel: {ds.Ablage(ziel).groesse() / 1e6:.1f} MB")
        for art in ds.ARTEN:
            _eine(art, daten, ziel, k, geheim)                       # zweiter Lauf: nichts Neues
    return int(bool(code or ungleich))


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument("--plan", action="store_true")
    g.add_argument("--art", choices=ds.ARTEN)
    g.add_argument("--monatlich", action="store_true")
    g.add_argument("--ruecksichern", metavar="ORDNER")
    g.add_argument("--abnahme", action="store_true")
    a.add_argument("--protokoll", action="store_true", help="Ausgabe an daten/betrieb/datensicherung.log anhängen")
    arg = a.parse_args()
    k = lade_konfiguration("datensicherung")
    if arg.abnahme:
        return abnahme(k)
    with betriebsmodus("Datensicherung"):
        daten, ordner, geheim = ds.orte()
        ziel = ordner / ds.ORDNER
        if arg.plan:
            for art in ds.ARTEN:
                f = ds.quelldateien(daten, k[art]["bestaende"])
                print(f"{art}: {len(f)} Dateien, {sum(x.stat().st_size for x in f) / 1e6:.1f} MB, Schalter {'EIN' if k[art]['eingeschaltet'] else 'AUS'}")
            print("nicht eingeordnet:", ", ".join(ds.unbekannte(daten, k)) or "nichts")
            return 0
        if arg.ruecksichern:
            print("zurückgeholt, alle Prüfsummen gleich:", ds.ruecksichern(ziel, Path(arg.ruecksichern)))
            return 0
        code = 0
        for art in ([arg.art] if arg.art else ["gross", "kurse"]):
            if k[art]["eingeschaltet"] is not True:
                print(f"{art}: Schalter AUS, nichts gesichert")
                continue
            marke = daten / "betrieb" / f"datensicherung_{art}.monat"
            monat = f"{datetime.now():%Y-%m}"
            if arg.monatlich and marke.exists() and marke.read_text(encoding="utf-8") == monat:
                print(f"{art}: in {monat} schon gesichert")
                continue
            c = _eine(art, daten, ziel, k, geheim)
            if not c:
                marke.write_text(monat, encoding="utf-8")
            code |= c
        return code


if __name__ == "__main__":
    if "--protokoll" in sys.argv:
        with (PROJEKT_WURZEL / "daten/betrieb/datensicherung.log").open("a", encoding="utf-8") as log, \
                contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            print(f"=== {datetime.now():%Y-%m-%d %H:%M:%S}")
            try:
                code = main()
            except Exception as f:  # noqa: BLE001 – Pfad nicht ins Log
                print(f"Fehler: {type(f).__name__}")
                code = 3
        sys.exit(code)
    sys.exit(main())
