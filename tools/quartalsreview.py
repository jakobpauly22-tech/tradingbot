r"""Quartals-Review nachholen oder neu erzeugen (docs/BETRIEB.md, Abschnitt „Quartals-Review“, Q1 und Q7, Nachtrag
16.12.2026). Rechnet mit demselben Kern wie der Tageslauf (betrieb/quartalsreview.py) aus denselben Quellen: echtes
Journal (nur lesend, SQLite mode=ro), Risiko-Übersicht und Kurs-Cache des Betriebs, feste Referenzläufe. Kein Gateway,
kein Netz, keine Wirkung auf Vorschläge, Freigaben, Risk-Manager oder Journal.

Ablage unter daten/betrieb/review/<JJJJqN>/. Überschreibt nie: Liegt schon ein Review vor, entsteht die nächste Fassung
(review.v2.md, kennzahlen.v2.csv, manifest.v2.json usw.); dafür ist --grund Pflicht und steht im Manifest.

  .venv\Scripts\python tools\quartalsreview.py --quartal 2026q4
  .venv\Scripts\python tools\quartalsreview.py --quartal 2026q4 --grund "Kursreihe SPYI korrigiert"
"""
import argparse
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from tradingbot.konfiguration import PROJEKT_WURZEL


def ausfuehren(quartal: str, grund: str | None, jetzt: datetime | None = None) -> int:
    from tradingbot.backtest.tresor import betriebsmodus
    from tradingbot.betrieb import quartalsreview as qr
    from tradingbot.betrieb.speicher import betriebspfad

    jetzt = jetzt or datetime.now(ZoneInfo("Europe/Berlin"))
    with betriebsmodus(f"Quartals-Review nachholen ({quartal})"):
        try:
            r, pfad = qr.nachholen(quartal, betriebspfad("journal.sqlite"), jetzt, grund=grund)
        except (ValueError, qr.ReviewVorhanden) as f:
            print(f"ABGEBROCHEN: {f}")
            return 2
        print(qr.kurzzeile(r, qr._anzeigepfad(pfad)))
        print(f"Fassung {r.fassung} ({r.grund})")
    return 0


def main() -> int:
    load_dotenv(PROJEKT_WURZEL / ".env")
    a = argparse.ArgumentParser(description="Quartals-Review nachholen oder als neue Fassung erzeugen (überschreibt nie)")
    a.add_argument("--quartal", required=True, help="z. B. 2026q4")
    a.add_argument("--grund", help="Pflicht, wenn schon ein Review vorliegt (neue Fassung .v2, .v3 …)")
    arg = a.parse_args()
    return ausfuehren(arg.quartal, arg.grund)


if __name__ == "__main__":
    sys.exit(main())
