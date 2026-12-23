r"""Analysten-Schätzungen von Alpha Vantage unveränderlich mitschreiben (Freigabe Jakob 23.12.2026, docs/BETRIEB.md,
„Analysten-Schätzungen mitschreiben“). Nur sammeln, keine Auswertung.

  .venv\Scripts\python tools\analysten_mitschreiben.py       echter Lauf, höchstens 11 Abrufe am Tag
  ... --probe [--hoechstens N]                               eigener Probe-Ordner, alles als Probe markiert; zählt zum selben Kontingent
  ... --pruefen [--probe]                                    nur Kette und Antworten prüfen, kein Abruf
  ... --protokoll                                            Windows-Aufgabe: Ausgabe nach daten/betrieb/analysten_mitschrift.log

Ausgang: 0 in Ordnung (auch Limit erreicht oder kein Schlüssel), 1 Zielliste nicht lesbar oder mehrere Fehler in Folge, 2 Kette, Zähler,
Uhr, Sperre oder Kontingent nicht in Ordnung, 3 unerwarteter Fehler. Ausgaben enthalten nie Schlüssel, Adresse oder Inhalte der Antworten.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tradingbot.backtest.tresor import betriebsmodus  # noqa: E402
from tradingbot.betrieb.speicher import betriebspfad  # noqa: E402
from tradingbot.betrieb.sperre import LaufGesperrt, laufsperre  # noqa: E402
from tradingbot.daten import analysten_mitschrift as am  # noqa: E402
from tradingbot.daten import nachrichten_mitschrift as nm  # noqa: E402
from tradingbot.daten.alphavantage import SCHLUESSEL  # noqa: E402
from tradingbot.konfiguration import KonfigurationsFehler, geheimnis, lade_konfiguration  # noqa: E402

ZIELE = "abspaltung/ziele.json"
GEGENPROBE = "alphavantage/abrufe.json"


def ziele_lesen(pfad: Path) -> dict[str, dict] | None:
    """Titel der Zielliste des Tageslaufs; None, wenn sie fehlt oder nicht lesbar ist."""
    try:
        titel = json.loads(pfad.read_text(encoding="utf-8"))["titel"]
        return {str(s): {**z, "cik": int(z["cik"])} for s, z in titel.items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def ruhe_nach(pfad: Path, sekunden: float) -> float:
    """Sekunden, bis der letzte Abruf der Gegenprobe `sekunden` zurückliegt (Änderungszeit ihres Zählers)."""
    try:
        return max(0.0, min(sekunden, pfad.stat().st_mtime + sekunden - time.time()))
    except OSError:
        return 0.0


def stand_zeigen(ordner: Path, jetzt: datetime) -> int:
    zeilen = nm.lesen(ordner)
    if not zeilen:
        print(f"Noch keine Mitschrift in {ordner}")
        return 1
    ohne_zeile = am.antworten_pruefen(ordner, zeilen)
    abrufe = [z for z in zeilen if z["art"] == "abruf"]
    arten = ", ".join(f"{sum(z['status'] == s for z in abrufe)} {s}" for s in ("ok", "leer", "fehler", "limit"))
    ok = [z for z in abrufe if z["status"] == "ok"]
    print(f"Kette und Antworten in Ordnung: {len(zeilen)} Zeilen, {len(am.firmen(zeilen))} Firmen, {len(abrufe)} Abrufe ({arten}), "
          f"letzte Prüfsumme {zeilen[-1]['sha256'][:16]}")
    if ok:
        zeit = datetime.fromisoformat(ok[-1]["eingang_utc"])
        print(f"Letzter Erfolg: {zeit.astimezone(nm.BERLIN):%d.%m.%Y %H:%M}, vor {(jetzt - zeit).days} Tagen")
    if ohne_zeile:
        print(f"HINWEIS: {len(ohne_zeile)} Antworten ohne Zeile (Abbruch beim Schreiben), sie zählen nicht: {', '.join(ohne_zeile[:3])}")
    return 0


def lauf(arg, *, sitzung=None, uhr=lambda: datetime.now(timezone.utc), schlafen=time.sleep) -> int:
    cfg = lade_konfiguration("analysten_mitschrift")
    echt, probe = betriebspfad(cfg["ablage"]), betriebspfad(cfg["probe"])
    ordner, anderer = (probe, echt) if arg.probe else (echt, probe)
    try:
        if arg.pruefen:
            return stand_zeigen(ordner, uhr())
        am.kontingent_pruefen(cfg, lade_konfiguration("alphavantage"))
        try:
            schluessel = geheimnis(SCHLUESSEL)
        except KonfigurationsFehler:
            print(f"{SCHLUESSEL} fehlt in .env, Mitschrift übersprungen")
            return 0
        if arg.protokoll:
            schlafen(float(cfg["startverzoegerung_s"]))
        titel = ziele_lesen(betriebspfad(ZIELE))
        if titel is None:
            print("FEHLER: Zielliste fehlt oder ist nicht lesbar, abgerufen werden nur die bekannten Firmen")
        if sitzung is None:
            import requests

            sitzung = requests.Session()
        with laufsperre(ordner / "mitschrift.sperre", zweck="Analysten-Mitschrift", max_alter_stunden=2):
            erg = am.mitschreiben(ordner, titel, cfg, sitzung=sitzung, schluessel=schluessel, zaehler=am.Zaehler(ordner, (anderer,)), probe=arg.probe,
                                  hoechstens=arg.hoechstens, ruhe=lambda: ruhe_nach(betriebspfad(GEGENPROBE), float(cfg["ruhe_nach_gegenprobe_s"])),
                                  uhr=uhr, schlafen=schlafen)
        for f in erg["neu"]:
            print(f"  aufgenommen: {f['symbol']} (CIK {f['cik']}), {f['grund']}")
        for z in erg["abrufe"]:
            print(f"  {z['symbol']}: {z['status']}" + (f", {z['grund']}" if z["grund"] else f", {z['schaetzungen']} Schätzungen, {z['bytes']} Bytes"))
        print(f"{len(erg['abrufe'])} Abrufe, Ende: {erg['ende']}")
        code = stand_zeigen(ordner, uhr())                    # nach dem Schreiben noch einmal von der Platte prüfen
        return 1 if titel is None or erg["abgebrochen"] else code
    except LaufGesperrt:
        print("FEHLER: Eine andere Mitschrift läuft gerade, nichts abgerufen")
    except nm.MitschriftFehler as f:
        print(f"FEHLER: {f}. Lauf beendet")
    return 2


def main(argv: list[str] | None = None, **kw) -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--probe", action="store_true", help="eigener Probe-Ordner")
    a.add_argument("--hoechstens", type=int, help="höchstens so viele Abrufe in diesem Aufruf")
    a.add_argument("--pruefen", action="store_true", help="nur prüfen, kein Abruf")
    a.add_argument("--protokoll", action="store_true", help="Ausgabe ins Protokoll (Windows-Aufgabe)")
    arg = a.parse_args(argv)
    with contextlib.ExitStack() as stapel:
        stapel.enter_context(betriebsmodus("Analysten-Mitschrift"))
        if arg.protokoll:
            datei = stapel.enter_context(betriebspfad("analysten_mitschrift.log").open("a", encoding="utf-8"))
            stapel.enter_context(contextlib.redirect_stdout(datei))
            stapel.enter_context(contextlib.redirect_stderr(datei))
            print(f"\n=== Analysten-Mitschrift {datetime.now():%d.%m.%Y %H:%M:%S} ===", flush=True)
        try:
            code = lauf(arg, **kw)
        except Exception as f:  # noqa: BLE001 – der Fehlertext könnte Fremdes enthalten: nur Art und Fundstelle
            stelle = traceback.extract_tb(f.__traceback__)[-1]
            print(f"Unerwarteter Fehler: {type(f).__name__} in {Path(stelle.filename).name}:{stelle.lineno}")
            code = 3
        if arg.protokoll:
            print(f"Ausgang {code}", flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
