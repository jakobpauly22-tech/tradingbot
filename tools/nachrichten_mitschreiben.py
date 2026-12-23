r"""Newsletter-Meldungen unveränderlich mitschreiben (Freigabe Jakob 23.12.2026, docs/NEWS.md, Abschnitt 2.9).

  .venv\Scripts\python tools\nachrichten_mitschreiben.py             echter Lauf, danach Ping an Healthchecks
  ... --probe [--ab JJJJ-MM-TT]                                      eigener Probe-Ordner, alles als Probe markiert, nie ein Ping
  ... --pruefen [--probe [--ab JJJJ-MM-TT]]                          nur die Kette prüfen, schreibt und pingt nicht
  ... --protokoll                                                    Windows-Aufgabe: Ausgabe nach daten/betrieb/nachrichten_mitschrift.log

Liest nur daten/briefings (die Kopie der Übernahme von 22:00 Uhr) und schreibt nur die Mitschrift. Meldungstexte stehen nie in der Ausgabe.
Ausgang: 0 in Ordnung, 1 Datei nicht lesbar, 2 Kette, Uhr, Sperre oder Ordner nicht in Ordnung (nichts geschrieben), 3 unerwarteter Fehler.
Ping: HEALTHCHECKS_MITSCHRIFT_PING_URL in .env; Ausgang 0 = Erfolg, sonst …/fail. Lücken und ungültige Briefings sind kein Fehler der
Mitschrift, sie stehen als eigene Zeile darin; das veraltete Archiv meldet schon der Tageslauf.
"""
from __future__ import annotations

import argparse
import contextlib
import os
import sys
import time
import traceback
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import briefing_uebernehmen as uebernahme  # noqa: E402
import pruefe_bot_anhang as anhang  # noqa: E402
from tradingbot.daten import nachrichten_mitschrift as nm  # noqa: E402
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration  # noqa: E402

PROTOKOLL = PROJEKT_WURZEL / "daten" / "betrieb" / "nachrichten_mitschrift.log"
VARIABLE = "HEALTHCHECKS_MITSCHRIFT_PING_URL"


def lebenszeichen(erfolg: bool, umgebung: dict | None = None, **kw) -> str:
    """Ping ohne Inhalt; der Text enthält nie die Adresse."""
    from tradingbot.betrieb.benachrichtigung import Melder

    if umgebung is None:
        from dotenv import load_dotenv
        load_dotenv(PROJEKT_WURZEL / ".env", override=False)
        umgebung = os.environ
    url = (umgebung.get(VARIABLE) or "").strip()
    if not url:
        return f"Lebenszeichen Mitschrift: nicht eingerichtet ({VARIABLE} in .env)"
    return str(Melder([], url, **kw).lebenszeichen(fehler=not erfolg)).replace("Lebenszeichen", "Lebenszeichen Mitschrift", 1)


def warten(quelle: Path, minuten: float, uhrzeit: str, schlafen=time.sleep, uhr=datetime.now) -> None:
    """Nach einem verpassten Start laufen Übernahme und Mitschrift gleichzeitig an: kurz auf die zuletzt fällige Datei warten."""
    ende = time.monotonic() + minuten * 60
    datei = quelle / f"{uebernahme.letzter_faelliger_tag(uhr(), uhrzeit).isoformat()}.json"
    while not datei.exists() and time.monotonic() < ende:
        schlafen(10)


def lauf(ordner: Path, quelle: Path, ab: date, gewertet_ab: date, probe: bool, nur_pruefen: bool) -> int:
    from tradingbot.betrieb.sperre import LaufGesperrt, laufsperre

    try:
        if not nur_pruefen:
            with laufsperre(ordner / "mitschrift.sperre", zweck="Mitschrift", max_alter_stunden=1):
                erg = nm.mitschreiben(quelle, ordner, mitschrift_ab=ab, gewertet_ab=gewertet_ab, pruefer=anhang.pruefe_datei, probe=probe)
            for name, fassung, status, n, w in erg["dateien"]:
                print(f"  {name}: Fassung {fassung}, {status}, {n} Meldungen, Wertung {w}")
            for tag in erg["luecken"]:
                print(f"  {tag}: LÜCKE, keine Datei")
            for f in erg["fehler"]:
                print(f"  FEHLER {f}")
            print(f"{erg['neu']} neue Zeilen")
        zeilen = nm.lesen(ordner)                         # nach dem Schreiben noch einmal von der Platte prüfen
    except LaufGesperrt:
        print("FEHLER: Eine andere Mitschrift läuft gerade, nichts geschrieben")
        return 2
    except nm.MitschriftFehler as f:
        print(f"FEHLER: {f}. Nichts geschrieben")
        return 2
    if not zeilen:
        print(f"Noch keine Mitschrift in {ordner}")
        return 1
    arten = {a: sum(z["art"] == a for z in zeilen) for a in ("datei", "meldung", "luecke")}
    print(f"Kette in Ordnung: {len(zeilen)} Zeilen ({arten['datei']} Dateien, {arten['meldung']} Meldungen, {arten['luecke']} Lücken), "
          f"davon gewertet {len(nm.gewertete(ordner))}, letzte Prüfsumme {zeilen[-1]['sha256'][:16]}")
    return 1 if not nur_pruefen and erg["fehler"] else 0


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--probe", action="store_true", help="eigener Probe-Ordner, kein Ping")
    a.add_argument("--ab", type=date.fromisoformat, help="nur mit --probe: anderer erster Tag, eigener Unterordner")
    a.add_argument("--pruefen", action="store_true", help="nur die Kette prüfen")
    a.add_argument("--protokoll", action="store_true", help="Ausgabe ins Protokoll (Windows-Aufgabe)")
    arg = a.parse_args(argv)
    if arg.ab and not arg.probe:
        a.error("--ab nur zusammen mit --probe")
    with contextlib.ExitStack() as stapel:
        if arg.protokoll:
            PROTOKOLL.parent.mkdir(parents=True, exist_ok=True)
            datei = stapel.enter_context(PROTOKOLL.open("a", encoding="utf-8"))
            stapel.enter_context(contextlib.redirect_stdout(datei))
            stapel.enter_context(contextlib.redirect_stderr(datei))
            print(f"\n=== Mitschrift {datetime.now():%d.%m.%Y %H:%M:%S} ===", flush=True)
        try:
            cfg, briefing = lade_konfiguration("nachrichten_mitschrift"), lade_konfiguration("briefing")
            quelle = PROJEKT_WURZEL / briefing["ablage"]
            ordner = PROJEKT_WURZEL / cfg["probe" if arg.probe else "ablage"] / (f"ab_{arg.ab}" if arg.ab else "")
            if arg.protokoll and not arg.pruefen and not arg.probe:
                warten(quelle, float(cfg["wartezeit_min"]), briefing["export_uhrzeit"])
            code = lauf(ordner, quelle, arg.ab or cfg["mitschrift_ab"], cfg["gewertet_ab"], arg.probe, arg.pruefen)
        except Exception:  # noqa: BLE001 – auch ein unerwarteter Fehler muss den Ping …/fail auslösen
            traceback.print_exc()
            code = 3
        if not arg.probe and not arg.pruefen:
            print(lebenszeichen(code == 0))
        if arg.protokoll:
            print(f"Ausgang {code}", flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
