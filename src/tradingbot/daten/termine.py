"""Amtliche Termine (config/termine_<jahr>.yaml, Auftrag Jakob 23.12.2026): lesen und prüfen. Noch ohne Wirkung im Bot.

Aufruf von Hand: .venv\\Scripts\\python -m tradingbot.daten.termine [Jahr], Ausgang 1 bei Fehlern."""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from tradingbot.betrieb.kalender import ist_handelstag
from tradingbot.konfiguration import lade_konfiguration

BOERSE = {"USA": "nyse", "Eurozone": "xetra"}
BELEGE = {"termin", "regel", "indirekt", "zuletzt", "offen"}
ZEITRAUM = re.compile(r"^\d{4}-(0[1-9]|1[0-2]|Q[1-4])$")


@dataclass(frozen=True)
class Termin:
    datum: date
    uhrzeit: time | None          # Ortszeit in `zeitzone`; None = amtlich nicht genannt
    zeitzone: str
    ereignis: str
    region: str
    quelle: str                   # Adresse der amtlichen Seite
    abgerufen: date
    zeitraum: str | None = None
    schaetzung: str | None = None

    @property
    def zeitpunkt(self) -> datetime | None:
        return None if self.uhrzeit is None else datetime.combine(self.datum, self.uhrzeit, tzinfo=ZoneInfo(self.zeitzone))


def termine(konfig: dict) -> list[Termin]:
    """Alle Termine der Datei, nach Tag und Ereignis sortiert."""
    aus = []
    for r in konfig["reihen"].values():
        q = konfig["quellen"][r["quelle"]]
        uhr = None if r["uhrzeit"] is None else time.fromisoformat(r["uhrzeit"])
        aus += [Termin(t["datum"], uhr, r["zeitzone"], r["ereignis"], r["region"], q["url"], q["abgerufen"], t.get("zeitraum"), t.get("schaetzung"))
                for t in r["termine"]]
    return sorted(aus, key=lambda t: (t.datum, t.ereignis))


def pruefe(konfig: dict) -> tuple[list[str], list[str]]:
    """(Fehler, Hinweise). Fehler: Aufbau, falsches Jahr, Dublette, Wochenende. Hinweis: Feiertag der Heimatbörse (US: NYSE, Euroraum:
    Xetra), denn Behörden veröffentlichen auch dann, etwa den US-Arbeitsmarktbericht an Karfreitag."""
    fehler, hinweise = [], []
    for name, r in konfig["reihen"].items():
        if r["region"] not in BOERSE:
            fehler.append(f"{name}: unbekannte Region {r['region']!r}")
        if r["uhrzeit_beleg"] not in BELEGE or (r["uhrzeit"] is None) != (r["uhrzeit_beleg"] == "offen"):
            fehler.append(f"{name}: Uhrzeit und Beleg passen nicht zusammen")
        if not str(konfig["quellen"].get(r["quelle"], {}).get("url", "")).startswith("https://"):
            fehler.append(f"{name}: Quelle fehlt")
        fehler += [f"{name}: Zeitraum {t['zeitraum']!r} unlesbar" for t in r["termine"] if "zeitraum" in t and not ZEITRAUM.match(t["zeitraum"])]
    if fehler:
        return fehler, hinweise
    alle = termine(konfig)
    tage, zahlen = set(), set()
    for t in alle:
        wo = f"{t.datum}: {t.ereignis}"
        if t.datum.year != konfig["jahr"]:
            fehler.append(f"{wo} liegt nicht in {konfig['jahr']}")
        if (t.datum, t.ereignis) in tage:
            fehler.append(f"{wo} steht doppelt")
        if t.zeitraum and (t.ereignis, t.zeitraum, t.schaetzung) in zahlen:
            fehler.append(f"{wo}: Zeitraum {t.zeitraum} steht doppelt")
        tage.add((t.datum, t.ereignis))
        zahlen.add((t.ereignis, t.zeitraum, t.schaetzung))
        if t.datum.weekday() >= 5:
            fehler.append(f"{wo} liegt am Wochenende")
        elif not ist_handelstag(BOERSE[t.region], t.datum):
            hinweise.append(f"{wo} ist kein Handelstag ({BOERSE[t.region]})")
    return fehler, hinweise


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    konfig = lade_konfiguration(f"termine_{argv[0] if argv else 2027}")
    fehler, hinweise = pruefe(konfig)
    for art, liste in (("FEHLER", fehler), ("Hinweis", hinweise), ("offen", konfig.get("offen") or [])):
        for x in liste:
            print(f"{art}: {x}")
    if not fehler:
        print(f"{len(termine(konfig))} Termine, {len(hinweise)} nicht an einem Handelstag")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
