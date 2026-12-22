"""Gegenprobe der Xetra-Schlusskurse mit Alpha Vantage (Jakob 22.12.2026; docs/BETRIEB.md, „Zweite Quelle für Xetra“).

    python tools/alphavantage_gegenprobe.py --taeglich   # ein Abruf: liegt der Schluss von heute vor?
    python tools/alphavantage_gegenprobe.py --woche      # zwölf Abrufe: Vergleich mit dem Kurs-Cache des Betriebs
    … --probe        nur in die Probe-Schicht schreiben (die Abrufe zählen beim Anbieter trotzdem)
    … --protokoll    Ausgabe an daten/betrieb/alphavantage.log anhängen (Windows-Aufgabe, pythonw)

Eigene Aufgaben (tools/alphavantage_einrichten.ps1), unabhängig von Tageslauf und SEC-Lauf. Trägt nie Kurse ein. Fehlt der
Schlüssel, endet das Werkzeug mit einer Zeile und Code 0. Ausgaben und Fehlertexte enthalten nie Schlüssel oder Adresse;
unerwartete Fehler erscheinen deshalb nur mit ihrer Art und Fundstelle, nicht mit ihrem Text."""
import argparse
import contextlib
import sys
import traceback
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tradingbot.backtest.tresor import betriebsmodus  # noqa: E402
from tradingbot.betrieb import xetra_gegenprobe as gp  # noqa: E402
from tradingbot.betrieb.speicher import betriebspfad  # noqa: E402
from tradingbot.daten import alphavantage as av  # noqa: E402
from tradingbot.daten.schicht import probe_schicht  # noqa: E402
from tradingbot.konfiguration import lade_konfiguration  # noqa: E402


def lauf(arg, *, client=None, jetzt=None) -> int:
    jetzt, konfig = jetzt or datetime.now(), lade_konfiguration("alphavantage")
    client = client or av.AlphaVantageClient(gp.ablage(), konfig)
    try:
        zeilen = gp.wochenvergleich(client, konfig, jetzt, erneut=arg.erneut) if arg.woche else [gp.messen(client, konfig, jetzt)]
    except av.SchluesselFehlt as f:
        zeilen = [f"{f} – Gegenprobe übersprungen"]
    print("\n".join(zeilen), flush=True)
    return 0


def main(argv=None) -> int:
    a = argparse.ArgumentParser()
    art = a.add_mutually_exclusive_group(required=True)
    art.add_argument("--taeglich", action="store_true")
    art.add_argument("--woche", action="store_true")
    a.add_argument("--erneut", action="store_true", help="Wochenvergleich trotz Mindestabstand")
    a.add_argument("--probe", action="store_true")
    a.add_argument("--protokoll", action="store_true")
    arg = a.parse_args(argv)
    with contextlib.ExitStack() as stapel:
        stapel.enter_context(betriebsmodus("Gegenprobe Alpha Vantage"))
        if arg.protokoll:
            datei = stapel.enter_context(betriebspfad("alphavantage.log").open("a", encoding="utf-8"))
            stapel.enter_context(contextlib.redirect_stdout(datei))
            stapel.enter_context(contextlib.redirect_stderr(datei))
            print(f"\n=== Alpha Vantage {datetime.now():%d.%m.%Y %H:%M:%S} ===", flush=True)
        if arg.probe:
            stapel.enter_context(probe_schicht())
        try:
            return lauf(arg)
        except Exception as f:  # noqa: BLE001 – Fehlertext könnte Fremdes enthalten: nur Art und Fundstelle
            stelle = traceback.extract_tb(f.__traceback__)[-1]
            print(f"Unerwarteter Fehler: {type(f).__name__} in {Path(stelle.filename).name}:{stelle.lineno}", flush=True)
            return 3


if __name__ == "__main__":
    sys.exit(main())
