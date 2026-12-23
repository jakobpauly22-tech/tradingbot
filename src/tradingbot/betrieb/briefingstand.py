"""Zeile zum Briefing-Archiv im Tageslauf (Jakob 30.11.2026, docs/BETRIEB.md, Abschnitt „Briefing-Übernahme“).

Liest nur Dateinamen und Inhalte in `daten/briefings` (Ablage der Übernahme, kein Betriebsbereich). Meldet in der
Kurzfassung (Telegram), aber nie als Sofortmeldung und nie als Stopp:

- neueste Datei (Datum aus dem Dateinamen) mehr als `meldung_max_alter_tage` (2) Kalendertage alt, Ordner fehlt oder leer,
- ungültige, nicht quittierte Datei („Briefing-Archiv: 2026-12-03.json ungültig“), geprüft mit tools/pruefe_bot_anhang.py.
Ist alles in Ordnung, entsteht keine Zeile.
"""
from __future__ import annotations

import importlib.util
from datetime import date
from pathlib import Path

from tradingbot import meldung as mld


def _pruefer(wurzel: Path):
    spec = importlib.util.spec_from_file_location("pruefe_bot_anhang_betrieb", wurzel / "tools" / "pruefe_bot_anhang.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def briefing_zeilen(heute: date, konfig: dict, ablage: Path, *, wurzel: Path | None = None) -> list[str]:
    """Meldezeilen zum Briefing-Archiv; leer, wenn alles in Ordnung ist."""
    from tradingbot.konfiguration import PROJEKT_WURZEL

    grenze = int(konfig.get("meldung_max_alter_tage", 2))
    quittiert = {str(e["datei"]) for e in konfig.get("quittiert") or []}
    dateien = sorted(Path(ablage).glob("*.json")) if Path(ablage).is_dir() else []
    if not dateien:
        return [mld.hinweis("Briefing-Archiv: keine Datei in daten/briefings")]
    pruefer = _pruefer(wurzel or PROJEKT_WURZEL)
    zeilen = []
    tage = []
    for pfad in dateien:
        try:
            tage.append(date.fromisoformat(pfad.stem))
        except ValueError:
            pass
    if tage:
        neueste = max(tage)
        alter = (heute - neueste).days
        if alter > grenze:
            zeilen.append(mld.hinweis(f"Briefing-Archiv: neuestes Briefing vom {neueste:%d.%m.%Y} ist {alter} Tage alt (Grenze {grenze} Tage)"))
    else:
        zeilen.append(mld.hinweis("Briefing-Archiv: keine Datei mit Datum im Namen in daten/briefings"))
    for pfad in dateien:
        if pfad.name in quittiert:
            continue
        try:
            status = pruefer.pruefe_datei(pfad)[0]
        except Exception:  # noqa: BLE001 – Meldung, nie Stopp
            status = "ungültig"
        if status == "ungültig":
            zeilen.append(mld.hinweis(f"Briefing-Archiv: {pfad.name} ungültig"))
    return zeilen
