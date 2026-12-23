"""Zeigt für einen Tag ohne Yahoo-Schlusskurs die Werte von Tiingo für die US-Titel und trägt sie nur nach Jakobs Freigabe ein
(Jakob 23.12.2026; Regeln in betrieb/us_nachtrag.py und docs/BETRIEB.md, „Zweite Quelle für US-Titel“).

    python tools/us_nachtragen.py --tag 2026-12-22                    # nur Anzeige
    python tools/us_nachtragen.py --tag 2026-12-22 --eintragen        # Anzeige, dann Rückfrage in der Konsole
    python tools/us_nachtragen.py --tag 2026-12-22 --titel KO,PEP     # zusätzliche Titel (sonst Bestand und Top 40 von A und B)

Die Freigabe gilt für genau einen Tag und wird in der Konsole getippt („FREIGABE 2026-12-22“). Ohne Konsole wird nie eingetragen.
An der Stundengrenze von Tiingo bleibt der Rest offen; derselbe Aufruf setzt später fort. `--probe`: alles nur in der Probe-Schicht."""
import argparse
import contextlib
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tradingbot.backtest.tresor import betriebsmodus  # noqa: E402
from tradingbot.betrieb import us_nachtrag as un  # noqa: E402
from tradingbot.betrieb.schluss_nachtrag import freigabe_einholen  # noqa: E402
from tradingbot.betrieb.sperre import LaufGesperrt, laufsperre  # noqa: E402
from tradingbot.betrieb.speicher import betriebspfad  # noqa: E402
from tradingbot.daten.schicht import probe_schicht  # noqa: E402
from tradingbot.daten.tiingo import TiingoClient  # noqa: E402
from tradingbot.daten.tiingo_zaehler import Zaehler, gemeinsame_datei  # noqa: E402
from tradingbot.konfiguration import lade_konfiguration  # noqa: E402


def main(argv=None) -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--tag", required=True, type=date.fromisoformat)
    a.add_argument("--titel", default="")
    a.add_argument("--eintragen", action="store_true")
    a.add_argument("--probe", action="store_true")
    arg = a.parse_args(argv)
    k = lade_konfiguration("us_nachtrag")
    with contextlib.ExitStack() as stapel:
        stapel.enter_context(betriebsmodus("Nachtrag US-Schlusskurs"))
        if arg.probe:
            stapel.enter_context(probe_schicht())
        titel, stand = un.titel(arg.titel.split(","))
        client = TiingoClient(anfragen_pro_stunde=k["je_stunde"], warten=False)
        v = un.vorschlaege(arg.tag, titel, client, Zaehler(gemeinsame_datei(), k["je_tag"], k["titel_je_monat"]), k, datetime.now())
        print("\n".join(un.anzeige(arg.tag, v, len(titel), stand)))
        if not arg.eintragen or not any(not x["gruende"] for x in v):
            return 0
        freigabe = freigabe_einholen(arg.tag)
        if freigabe is None:
            return 1
        try:
            with laufsperre(betriebspfad("tageslauf.sperre"), zweck="Nachtrag US-Schlusskurs"):
                print("\n".join(un.eintragen(arg.tag, v, freigabe, datetime.now())))
        except LaufGesperrt as f:
            print(f"Nichts eingetragen: {f}")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
