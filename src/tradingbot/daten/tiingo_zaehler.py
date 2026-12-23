"""Zähler für die Grenzen des Gratis-Zugangs von Tiingo: Abrufe je Tag und verschiedene Titel je Monat, gemeinsam für den Kursabruf
der Prognose Version 2 und den Nachtrag von US-Schlusskursen (Jakob 23.12.2026). Die Stundengrenze führt daten/tiingo.py."""
from __future__ import annotations

import json
import time
from pathlib import Path

from tradingbot.daten.schicht import lesepfad, schreibpfad

TAG_S, MONAT_S = 86400, 31 * 86400


class GrenzeErreicht(RuntimeError):
    """Tages- oder Monatsgrenze von Tiingo erreicht; der Abruf lässt sich später fortsetzen."""


class Zaehler:
    """Zählt Tiingo-Abrufe je Tag (24 h) und verschiedene Titel je Monat (31 Tage), angehängt an eine Datei. Die Stundengrenze
    führt TiingoClient über alle Werkzeuge gemeinsam (anfragen.json)."""

    def __init__(self, datei: Path, je_tag: int, titel_je_monat: int, uhr=time.time):
        self.datei, self.je_tag, self.titel_je_monat, self.uhr = Path(datei), je_tag, titel_je_monat, uhr

    def _zeilen(self) -> list[dict]:
        datei = lesepfad(self.datei)
        return [json.loads(z) for z in datei.read_text(encoding="utf-8").splitlines() if z] if datei.exists() else []

    def stand(self) -> dict:
        jetzt = self.uhr()
        z = [x for x in self._zeilen() if jetzt - x["zeit"] < MONAT_S]
        return {"abrufe_24h": sum(jetzt - x["zeit"] < TAG_S and not x.get("vorher") for x in z), "titel": {x["ticker"] for x in z}}

    def pruefen(self, ticker: str) -> None:
        s = self.stand()
        if s["abrufe_24h"] >= self.je_tag:
            raise GrenzeErreicht(f"Tagesgrenze {self.je_tag} erreicht")
        if ticker.lower() not in s["titel"] and len(s["titel"]) >= self.titel_je_monat:
            raise GrenzeErreicht(f"Monatsgrenze {self.titel_je_monat} verschiedene Titel erreicht")

    def eintragen(self, ticker: str, *, zeit: float | None = None, vorher: bool = False) -> None:
        ziel = schreibpfad(self.datei)                       # Probe: nur in die Schicht (Befund 20)
        ziel.parent.mkdir(parents=True, exist_ok=True)
        if ziel != self.datei and self.datei.exists() and not ziel.exists():
            ziel.write_bytes(self.datei.read_bytes())
        with ziel.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"zeit": zeit or self.uhr(), "ticker": ticker.lower(), **({"vorher": True} if vorher else {})}) + "\n")


def gemeinsame_datei() -> Path:
    from tradingbot.konfiguration import PROJEKT_WURZEL

    return PROJEKT_WURZEL / "daten" / "prognose" / "v2_kurse" / "tiingo_abrufe.jsonl"
