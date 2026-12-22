"""Zeigt für einen Tag ohne Yahoo-Schlusskurs die Werte von Alpha Vantage und trägt sie nur nach Jakobs Freigabe ein
(Jakob 22.12.2026; Regeln in betrieb/xetra_nachtrag.py und docs/BETRIEB.md, „Zweite Quelle für Xetra“).

    python tools/xetra_nachtragen.py --tag 2026-12-21                 # nur Anzeige
    python tools/xetra_nachtragen.py --tag 2026-12-21 --eintragen     # Anzeige, dann Rückfrage in der Konsole

Die Freigabe gilt für genau einen Tag und wird in der Konsole getippt („FREIGABE 2026-12-21“). Ohne Konsole (Aufgabe,
umgeleitete Eingabe) wird nie eingetragen. `--probe`: alles nur in der Probe-Schicht."""
import argparse
import contextlib
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tradingbot.backtest.tresor import betriebsmodus  # noqa: E402
from tradingbot.betrieb import xetra_gegenprobe as gp, xetra_nachtrag as nt  # noqa: E402
from tradingbot.betrieb.sperre import LaufGesperrt, laufsperre  # noqa: E402
from tradingbot.betrieb.speicher import betriebspfad  # noqa: E402
from tradingbot.daten import alphavantage as av  # noqa: E402
from tradingbot.daten.schicht import probe_schicht  # noqa: E402
from tradingbot.konfiguration import lade_konfiguration  # noqa: E402


def freigabe_einholen(tag: date) -> str | None:
    if not sys.stdin.isatty():
        print("Keine Konsole: Eine Freigabe ist nur durch Eintippen möglich. Nichts eingetragen.")
        return None
    text = input(f"Zum Eintragen der eintragbaren Titel tippen: FREIGABE {tag}\n> ").strip()
    if text != f"FREIGABE {tag}":
        print("Keine Freigabe. Nichts eingetragen.")
        return None
    return f"Konsole, {datetime.now():%Y-%m-%d %H:%M:%S}, Tag {tag}"


def main(argv=None) -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--tag", required=True, type=date.fromisoformat)
    a.add_argument("--eintragen", action="store_true")
    a.add_argument("--probe", action="store_true")
    arg = a.parse_args(argv)
    konfig = lade_konfiguration("alphavantage")
    with contextlib.ExitStack() as stapel:
        stapel.enter_context(betriebsmodus("Nachtrag Xetra-Schlusskurs"))
        if arg.probe:
            stapel.enter_context(probe_schicht())
        v = nt.vorschlaege(arg.tag, av.AlphaVantageClient(gp.ablage(), konfig), konfig, datetime.now())
        print("\n".join(nt.anzeige(arg.tag, v)))
        if not arg.eintragen or not any(not x["gruende"] for x in v):
            return 0
        freigabe = freigabe_einholen(arg.tag)
        if freigabe is None:
            return 1
        try:
            with laufsperre(betriebspfad("tageslauf.sperre"), zweck="Nachtrag Xetra-Schlusskurs"):
                print("\n".join(nt.eintragen(arg.tag, v, freigabe, datetime.now())))
        except LaufGesperrt as f:
            print(f"Nichts eingetragen: {f}")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
