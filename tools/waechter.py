r"""Wächter für den Tageslauf (Benachrichtigung b, Jakob 12.11.2026).

Läuft über die Windows-Aufgabenplanung montags bis freitags um 22:25, seit 23.12.2026 auch um 10:00 und 21:30 (Einrichtung:
tools\waechter_einrichten.ps1). Die beiden zusätzlichen Zeiten melden nur eine ausstehende Umschichtung der Fundamental-Bücher.
- Umschichtungstag: Ein Lauf vor 22:15 Uhr zählt nicht (betrieb/umschichtung.py).
- Xetra-Handelstag ohne Tageslauf im echten Journal → Erinnerung per Telegram.
- Xetra-Feiertag unter der Woche → Lebenszeichen an Healthchecks.io (kein Fehlalarm, wenn der Laptop an ist).
- Nach Mitternacht nachgeholt (Laptop war aus oder schlief) → nichts; dann meldet Healthchecks.io von außen.
Liest das Journal nur (SQLite read-only). Ergebnis jeder Prüfung in daten/betrieb/waechter.log (nicht, wenn nichts zu prüfen war).

Aufruf von Hand: .venv\Scripts\python tools\waechter.py
"""
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from tradingbot.backtest.tresor import betriebsmodus
from tradingbot.betrieb.benachrichtigung import melder_aus_env, waechter
from tradingbot.betrieb.speicher import betriebspfad
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration


def main() -> int:
    load_dotenv(PROJEKT_WURZEL / ".env")
    jetzt = datetime.now(ZoneInfo("Europe/Berlin")).replace(tzinfo=None)
    with betriebsmodus("Wächter Tageslauf"):
        journal = betriebspfad("journal.sqlite")
        log = betriebspfad("waechter.log")
        try:
            betrieb = lade_konfiguration("betrieb")
            ergebnis = waechter(jetzt, journal, melder_aus_env(betrieb), betrieb)
        except Exception as f:  # noqa: BLE001
            ergebnis = f"Fehler {type(f).__name__}"
        if not ergebnis.endswith("nichts geprüft"):          # 10:00 und 21:30 ohne Umschichtung: letzte Zeile bleibt die von 22:25
            with log.open("a", encoding="utf-8") as datei:
                datei.write(f"{jetzt.isoformat(timespec='seconds')} | {ergebnis}\n")
    print(ergebnis)
    return 0


if __name__ == "__main__":
    sys.exit(main())
