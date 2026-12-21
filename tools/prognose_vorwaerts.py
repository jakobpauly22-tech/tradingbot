r"""Prognose-Vorwärtsprotokoll von Hand (docs/BETRIEB.md, „Prognose-Vorwärtsprotokoll im Tageslauf“; docs/PROGNOSE.md,
Nachtrag 21.12.2026 (2)). Dieselbe Funktion wie im Tageslauf: rechnet für jeden Schnappschuss ohne Prognose die Prognose
und für jeden Stichtag mit erreichtem e' das Label; überschreibt nie. Reine Diagnose, kein Gateway, kein Handel.

  .venv\Scripts\python tools\prognose_vorwaerts.py            echter Betriebsbereich
  .venv\Scripts\python tools\prognose_vorwaerts.py --probe    nur in der Probe-Schicht (daten/betrieb/probe/…)

Ausgegeben werden nur Zählungen (vor dem Januar 2030 keine Kennzahlen, PROGNOSE.md V2).
"""
import argparse
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from tradingbot.konfiguration import PROJEKT_WURZEL


def ausfuehren(probe: bool, jetzt: datetime | None = None) -> int:
    from tradingbot.backtest.tresor import betriebsmodus
    from tradingbot.betrieb import prognose_vorwaerts as pv
    from tradingbot.betrieb.kalender import letzte_abgeschlossene_sitzung

    jetzt = jetzt or datetime.now(ZoneInfo("Europe/Berlin"))
    nyse = letzte_abgeschlossene_sitzung("nyse", jetzt)
    with betriebsmodus("Prognose-Vorwärtsprotokoll (Probe)" if probe else "Prognose-Vorwärtsprotokoll"):
        if probe:
            from tradingbot.daten.schicht import probe_schicht

            with probe_schicht():
                meldungen, fehler = pv.verarbeiten(nyse, jetzt)
        else:
            meldungen, fehler = pv.verarbeiten(nyse, jetzt)
    for z in meldungen or ["Nichts fällig."]:
        print(z)
    for z in fehler:
        print(f"FEHLER: {z}")
    return 1 if fehler else 0


def main() -> int:
    load_dotenv(PROJEKT_WURZEL / ".env")
    a = argparse.ArgumentParser(description="Prognose-Vorwärtsprotokoll von Hand (überschreibt nie)")
    a.add_argument("--probe", action="store_true", help="nur in der Probe-Schicht schreiben")
    return ausfuehren(a.parse_args().probe)


if __name__ == "__main__":
    sys.exit(main())
