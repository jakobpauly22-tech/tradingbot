"""Übernimmt das Briefing-Archiv aus Google Drive nach daten/briefings/, prüft alle Dateien und meldet Lücken.

Aufruf: python tools/briefing_uebernehmen.py [--ohne-kopie]

- Quelle und Ablage stehen in config/briefing.yaml. Die Quelle wird nur gelesen, nie beschrieben oder gelöscht.
- Neue Dateien werden kopiert. Eine vorhandene Datei wird nur bei geänderter Prüfsumme (SHA-256) überschrieben,
  und das wird laut gemeldet (eine geänderte Datei kann ein anderes `erstellt_um` haben, Look-ahead-Schutz).
- Ungültige Dateien werden trotzdem kopiert, aber in der Übersicht markiert.
- Lücken: Tage ohne Datei seit der ersten Datei bis gestern (Wochenende zählt mit), heute erst ab der Export-Uhrzeit.
- Doppelte item_keys im selben Block werden nur in der Kopie eindeutig gemacht (`eindeutig_machen`): das erste Vorkommen
  behält den Schlüssel, weitere bekommen -d1, -d2 …, der ursprüngliche steht in `item_key_original` (30.11.2026).
- Bekannte ungültige Dateien stehen in config/briefing.yaml unter `quittiert`: Anzeige QUITTIERT, kein Code 1.
- `--ohne-kopie` prüft nur, was schon in der Ablage liegt (kein Zugriff auf Drive).
- `--protokoll` hängt die Ausgabe an daten/betrieb/briefing_uebernahme.log an (Windows-Aufgabe, pythonw; docs/BETRIEB.md).
Ist die Quelle nicht erreichbar, wird einmal nach 5 s erneut versucht, danach Code 2.
Beendet sich mit Code 1, wenn eine nicht quittierte Datei ungültig oder nicht lesbar ist; Lücken allein ändern den Code nicht.
Code 3: unerwarteter Fehler (nur mit --protokoll abgefangen, Traceback im Log).
"""
import argparse
import contextlib
import datetime as dt
import hashlib
import json
import os
import pathlib
import sys
import time
import traceback

WARTEZEIT_S = 5

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

import pruefe_bot_anhang as anhang  # noqa: E402
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration  # noqa: E402

WOCHENTAG = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


def pruefsumme(inhalt: bytes) -> str:
    return hashlib.sha256(inhalt).hexdigest()


def _erstellt_um(inhalt: bytes) -> str:
    try:
        return str(json.loads(inhalt.decode("utf-8")).get("erstellt_um"))
    except (ValueError, AttributeError):
        return "unlesbar"


def eindeutig_machen(inhalt: bytes) -> tuple[bytes, int]:
    """Macht doppelte item_keys im selben Block eindeutig; liefert (neue Bytes, Zahl der umbenannten Schlüssel).

    Das erste Vorkommen behält seinen Schlüssel, weitere heißen `<Schlüssel>-d1`, `-d2` … in der Reihenfolge des Auftretens
    (belegte Namen werden übersprungen); der ursprüngliche Schlüssel steht in `item_key_original`. Schlüssel gelten je Block.
    Dateien mit Fehlern (`pruefe`), ohne gültiges JSON oder ohne Dubletten kommen byteidentisch zurück. Das Format
    (eingerückt wie die Export-Dateien oder kompakt, Zeilenende) bleibt erhalten."""
    try:
        d = json.loads(inhalt.decode("utf-8"))
        if not isinstance(d, dict) or anhang.pruefe(d):
            return inhalt, 0
    except (ValueError, TypeError, AttributeError, KeyError):
        return inhalt, 0
    belegt = {(n["block_id"], n["item_key"]) for n in d["nachrichten"]}
    gesehen, geaendert = set(), 0
    for n in d["nachrichten"]:
        schluessel = (n["block_id"], n["item_key"])
        if schluessel not in gesehen:
            gesehen.add(schluessel)
            continue
        original, i = n["item_key"], 1
        while (n["block_id"], f"{original}-d{i}") in belegt:
            i += 1
        n["item_key_original"], n["item_key"] = original, f"{original}-d{i}"
        belegt.add((n["block_id"], n["item_key"]))
        geaendert += 1
    if not geaendert:
        return inhalt, 0
    text = (json.dumps(d, ensure_ascii=False, indent=1) if inhalt.startswith(b"{\n")
            else json.dumps(d, ensure_ascii=False, separators=(",", ":")))
    return (text + ("\n" if inhalt.endswith(b"\n") else "")).encode("utf-8"), geaendert


def uebernehmen(quelle: pathlib.Path, ablage: pathlib.Path) -> list[tuple[str, str, str]]:
    """Kopiert neue und geänderte JSON-Dateien von `quelle` nach `ablage`. Liefert (Dateiname, Aktion, Detail) mit
    Aktion in neu, unverändert, geändert, nachgezogen, nicht lesbar. Die Quelle wird nur gelesen (read_bytes).

    Verglichen wird die Ablage mit der Quelle nach `eindeutig_machen`, damit ein zweiter Lauf nichts ändert.
    „nachgezogen“: Die Ablage ist noch die unveränderte Quelle (Kopie von vor dem 30.11.2026), nur die Schlüssel werden
    angepasst, `erstellt_um` bleibt gleich. Das Detail nennt die Zahl der eindeutig gemachten Schlüssel."""
    ablage.mkdir(parents=True, exist_ok=True)
    ergebnis = []
    for datei in sorted(quelle.glob("*.json")):
        try:
            roh = datei.read_bytes()   # bei Streaming lädt das Lesen den Platzhalter aus Drive
        except OSError as e:
            ergebnis.append((datei.name, "nicht lesbar", str(e)))
            continue
        neu, n_schluessel = eindeutig_machen(roh)
        hinweis = f"{n_schluessel} Schlüssel eindeutig gemacht" if n_schluessel else ""
        ziel = ablage / datei.name
        if ziel.exists():
            alt = ziel.read_bytes()
            if pruefsumme(alt) == pruefsumme(neu):
                ergebnis.append((datei.name, "unverändert", hinweis))
                continue
            if n_schluessel and pruefsumme(alt) == pruefsumme(roh):
                aktion, detail = "nachgezogen", hinweis
            else:
                aktion = "geändert"
                detail = (f"Prüfsumme {pruefsumme(alt)[:10]} → {pruefsumme(neu)[:10]}, "
                          f"erstellt_um {_erstellt_um(alt)} → {_erstellt_um(neu)}")
                detail += f", {hinweis}" if hinweis else ""
        else:
            aktion, detail = "neu", hinweis
        zwischen = ziel.with_name(ziel.name + ".tmp")
        zwischen.write_bytes(neu)
        os.replace(zwischen, ziel)
        ergebnis.append((datei.name, aktion, detail))
    return ergebnis


def tage_der_dateien(namen) -> list[dt.date]:
    tage = []
    for n in namen:
        stem = pathlib.Path(n).stem
        if anhang.DATUM.match(stem):
            try:
                tage.append(dt.date.fromisoformat(stem))
            except ValueError:
                pass
    return sorted(set(tage))


def luecken(vorhandene: list[dt.date], bis: dt.date) -> list[tuple[dt.date, dt.date]]:
    """Zusammenhängende Bereiche fehlender Tage zwischen der ersten Datei und `bis` (einschließlich)."""
    if not vorhandene:
        return []
    da = set(vorhandene)
    bereiche, start, tag = [], None, vorhandene[0]
    while tag <= bis:
        if tag not in da:
            start = start or tag
        elif start:
            bereiche.append((start, tag - dt.timedelta(days=1)))
            start = None
        tag += dt.timedelta(days=1)
    if start:
        bereiche.append((start, bis))
    return bereiche


def letzter_faelliger_tag(jetzt: dt.datetime, export_uhrzeit: str) -> dt.date:
    """Gestern; heute erst, wenn die Export-Uhrzeit erreicht ist."""
    stunde, minute = map(int, export_uhrzeit.split(":"))
    faellig = jetzt.time() >= dt.time(stunde, minute)
    return jetzt.date() if faellig else jetzt.date() - dt.timedelta(days=1)


def _tag(d: dt.date) -> str:
    return f"{WOCHENTAG[d.weekday()]} {d:%d.%m.%Y}"


PROTOKOLL = PROJEKT_WURZEL / "daten" / "betrieb" / "briefing_uebernahme.log"


def quittierte_dateien(cfg: dict) -> dict[str, str]:
    """Dateiname → Grund der quittierten ungültigen Dateien (config/briefing.yaml, `quittiert`)."""
    return {str(e["datei"]): f"{e.get('grund', '')} (quittiert {e.get('datum', '?')})" for e in cfg.get("quittiert") or []}


def main(argv: list[str] | None = None) -> int:
    """Rahmen: optional Protokolldatei (`--protokoll`, Zeitplan mit pythonw), unerwartete Fehler dann mit Traceback und Code 3."""
    a = argparse.ArgumentParser()
    a.add_argument("--ohne-kopie", action="store_true", help="nur prüfen, was in der Ablage liegt (kein Zugriff auf Drive)")
    a.add_argument("--protokoll", action="store_true", help="Ausgabe an daten/betrieb/briefing_uebernahme.log anhängen")
    arg = a.parse_args(argv)
    with contextlib.ExitStack() as stapel:
        if arg.protokoll:
            PROTOKOLL.parent.mkdir(parents=True, exist_ok=True)
            datei = stapel.enter_context(PROTOKOLL.open("a", encoding="utf-8"))
            stapel.enter_context(contextlib.redirect_stdout(datei))
            stapel.enter_context(contextlib.redirect_stderr(datei))
            print(f"\n=== Briefing-Übernahme {dt.datetime.now():%d.%m.%Y %H:%M:%S} ===", flush=True)
        try:
            code = lauf(arg.ohne_kopie)
        except Exception:  # noqa: BLE001 – im Zeitplan: Traceback ins Protokoll, Code 3
            if not arg.protokoll:
                raise
            traceback.print_exc()
            code = 3
        if arg.protokoll:
            print(f"Ausgang {code}", flush=True)
    return code


def lauf(ohne_kopie: bool) -> int:
    cfg = lade_konfiguration("briefing")
    quelle = pathlib.Path(cfg["quelle"])
    ablage = PROJEKT_WURZEL / cfg["ablage"]
    quittiert = quittierte_dateien(cfg)
    code = 0

    if not ohne_kopie:
        if not quelle.is_dir():   # Drive meldet sich manchmal kurz nicht: einmal nach 5 s erneut versuchen
            print(f"Quelle nicht erreichbar: {quelle}, neuer Versuch in {WARTEZEIT_S} s")
            time.sleep(WARTEZEIT_S)
        if not quelle.is_dir():
            print(f"Quelle nicht erreichbar: {quelle} (Google Drive für Desktop gestartet?)")
            return 2
        print(f"Übernahme aus {quelle}")
        for name, aktion, detail in uebernehmen(quelle, ablage):
            if aktion in ("neu", "geändert", "nachgezogen", "nicht lesbar"):
                print(f"  {aktion.upper():<13} {name} {detail}".rstrip())
            if aktion == "nicht lesbar":
                code = 1
        print()

    dateien = sorted(ablage.glob("*.json"))
    zaehler = {"gültig": 0, "Warnung": 0, "ungültig": 0, "quittiert": 0}
    auffaellig, schemas, eindeutig, eindeutig_dateien = [], {}, 0, 0
    for pfad in dateien:
        status, gruende = anhang.pruefe_datei(pfad)
        if status == "ungültig" and pfad.name in quittiert:
            status = "quittiert"
            gruende = [*gruende, f"Grund: {quittiert[pfad.name]}"]
        zaehler[status] += 1
        if status != "gültig":
            auffaellig.append((pfad.name, status, gruende))
        try:
            d = json.loads(pfad.read_text(encoding="utf-8"))
            version = d.get("schema_version")
            n = sum(1 for x in d.get("nachrichten", []) if isinstance(x, dict) and "item_key_original" in x)
            eindeutig, eindeutig_dateien = eindeutig + n, eindeutig_dateien + bool(n)
        except (OSError, ValueError, AttributeError):
            version = "unlesbar"
        schemas[version] = schemas.get(version, 0) + 1

    tage = tage_der_dateien(p.name for p in dateien)
    print(f"Ablage {ablage}: {len(dateien)} Dateien")
    if tage:
        print(f"  ältestes {_tag(tage[0])}, neuestes {_tag(tage[-1])}")
    print(f"  schema_version: {', '.join(f'{v}: {n}' for v, n in sorted(schemas.items(), key=str))}")
    print(f"  gültig {zaehler['gültig']} · Warnung {zaehler['Warnung']} · ungültig {zaehler['ungültig']}"
          + (f" · quittiert {zaehler['quittiert']}" if zaehler["quittiert"] else ""))
    if eindeutig:
        print(f"  Info: {eindeutig} Schlüssel eindeutig gemacht (-d1, -d2 …) in {eindeutig_dateien} Dateien, Original in item_key_original")
    for name, status, gruende in auffaellig:
        print(f"  {status.upper()}: {name}")
        for g in gruende:
            print(f"      {g}")
    if zaehler["ungültig"]:
        code = 1

    bis = letzter_faelliger_tag(dt.datetime.now(), cfg["export_uhrzeit"])
    fehlend = luecken(tage, bis)
    print(f"Lücken bis {_tag(bis)}: " + ("keine" if not fehlend else f"{sum((b - a).days + 1 for a, b in fehlend)} Tage"))
    for von, bis_ in fehlend:
        n = (bis_ - von).days + 1
        print(f"  {_tag(von)}" + (f" bis {_tag(bis_)}" if n > 1 else "") + f" ({n} {'Tag' if n == 1 else 'Tage'})")
    return code


if __name__ == "__main__":
    sys.exit(main())
