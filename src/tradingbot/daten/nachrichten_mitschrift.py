"""Unveränderliche Mitschrift der Newsletter-Meldungen (docs/NEWS.md, Abschnitte 2.9 und 3.5).

Zweck: später belegen, wann der Bot welche Einschätzung kannte. Eine Zeile je Ereignis in `JJJJ-MM.jsonl` (Monat des Eingangs in UTC).
Arten: `start` (einmal), `datei` (eine je Datei und Fassung, auch ungültige), `meldung`, `luecke`.

- Jede Zeile enthält die Prüfsumme der vorigen; `stand.json` hält Zahl und Prüfsumme der letzten Zeile, damit auch ein abgeschnittenes
  Ende auffällt. Passt etwas nicht, wird nichts geschrieben.
- `eingang_utc` ist die eigene Uhr nach dem Lesen, nie das `erstellt_um` aus der Datei.
- `wertung`: `ja` nur für die erste gültige Fassung ab `gewertet_ab`, höchstens einen Kalendertag nach dem Datum eingegangen; sonst
  `probe`, `fassung` oder `verspätet`. Auswertungen lesen nur über `gewertete`.
- Ab Format 1.2 tragen `datei` und `meldung` zusätzlich `schema_version`; fehlt das Feld, ist es 1.1 (oder die Datei ungültig). Zeilen zu 1.1 bleiben, wie sie waren.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
UNBEKANNT = "unbekannt"
STAND = "stand.json"
DATEINAME = re.compile(r"^\d{4}-\d{2}-\d{2}\.json$")
MONATSDATEI = re.compile(r"^\d{4}-\d{2}\.jsonl$")
UHR_TOLERANZ = timedelta(minutes=5)


class MitschriftFehler(RuntimeError):
    """Kette, Stand, Startwerte oder Uhr passen nicht: nichts schreiben, laut melden."""


def sha(inhalt: bytes) -> str:
    return hashlib.sha256(inhalt).hexdigest()


def _text(x) -> str:
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def _schreiben(pfad: Path, inhalt: bytes) -> None:
    """Ganz oder gar nicht: erst daneben schreiben, dann austauschen."""
    neu = pfad.with_name(pfad.name + ".neu")
    try:
        with neu.open("wb") as f:
            f.write(inhalt)
            f.flush()
            os.fsync(f.fileno())
        for versuch in range(5):
            try:
                os.replace(neu, pfad)
                return
            except PermissionError:                       # Virenscanner oder Sicherung hält die Datei kurz offen
                if versuch == 4:
                    raise
                time.sleep(0.5)
    finally:
        neu.unlink(missing_ok=True)


# --- Lesen und Prüfen -------------------------------------------------------------------------------------------------------------
def lesen(ordner: Path) -> list[dict]:
    """Alle Zeilen in Reihenfolge, vollständig geprüft. Leere Liste = noch keine Mitschrift. Sonst `MitschriftFehler`."""
    ordner = Path(ordner)
    dateien = sorted(p for p in ordner.glob("*.jsonl")) if ordner.is_dir() else []
    fremd = [p.name for p in dateien if not MONATSDATEI.match(p.name)]
    if fremd:
        raise MitschriftFehler(f"unbekannte Datei in der Mitschrift: {', '.join(fremd)}")
    if not (ordner / STAND).exists():
        if dateien:
            raise MitschriftFehler(f"{STAND} fehlt, obwohl es Zeilen gibt")
        return []
    zeilen, vorher, eingang = [], "", None
    for p in dateien:
        inhalt = p.read_bytes()
        if not inhalt.endswith(b"\n"):
            raise MitschriftFehler(f"{p.name}: letzte Zeile unvollständig")
        for i, roh in enumerate(inhalt[:-1].split(b"\n"), start=1):
            wo = f"{p.name}, Zeile {i}"
            try:
                z = json.loads(roh.decode("utf-8"))
                eigene = z.pop("sha256")
                zeit = datetime.fromisoformat(z["eingang_utc"])
                if zeit.utcoffset() != timedelta(0):
                    raise ValueError("Eingang nicht in UTC")
                stimmt = (sha(_text(z).encode("utf-8")) == eigene and _text({**z, "sha256": eigene}).encode("utf-8") == roh
                          and z["vorher_sha256"] == vorher and z["nr"] == len(zeilen) + 1 and f"{zeit:%Y-%m}" == p.stem)
            except (ValueError, KeyError, TypeError, AttributeError) as f:
                raise MitschriftFehler(f"{wo}: nicht lesbar ({type(f).__name__})") from None
            if not stimmt:
                raise MitschriftFehler(f"{wo}: Prüfsumme oder Reihenfolge stimmt nicht, die Mitschrift wurde verändert")
            if eingang is not None and zeit < eingang - UHR_TOLERANZ:
                raise MitschriftFehler(f"{wo}: Eingang liegt vor der vorigen Zeile")
            eingang, vorher = zeit, eigene
            zeilen.append({**z, "sha256": eigene})
    try:
        stand = json.loads((ordner / STAND).read_text(encoding="utf-8"))
        n, kopf = int(stand["zeilen"]), str(stand["kopf"])
    except (ValueError, KeyError, TypeError):
        raise MitschriftFehler(f"{STAND} nicht lesbar") from None
    # Mehr Zeilen als im Stand sind erlaubt: Abbruch zwischen dem Schreiben der Zeilen und des Stands.
    if n < 0 or len(zeilen) < n or (zeilen[n - 1]["sha256"] if n else "") != kopf:
        raise MitschriftFehler(f"Ende fehlt oder wurde ersetzt: {len(zeilen)} Zeilen, laut {STAND} {n}")
    if zeilen and (zeilen[0]["art"] != "start" or any(z["art"] == "start" for z in zeilen[1:])):
        raise MitschriftFehler("Startzeile fehlt oder ist doppelt")
    return zeilen


def gewertete(ordner: Path) -> list[dict]:
    """Einziger Zugang für Auswertungen: nur Meldungen mit `wertung` „ja“, nach voller Prüfung der Kette."""
    zeilen = lesen(ordner)
    if not zeilen:
        return []
    ab = zeilen[0]["gewertet_ab"]
    return [z for z in zeilen if z["art"] == "meldung" and z["wertung"] == "ja" and z["datum"] >= ab]


# --- Mitschreiben -----------------------------------------------------------------------------------------------------------------
def wertung(tag: date, eingang: datetime, fassung: int, gewertet_ab: date, probe: bool) -> str:
    lokal = eingang.astimezone(BERLIN).date()
    if probe or tag < gewertet_ab or lokal < gewertet_ab:
        return "probe"
    return "fassung" if fassung > 1 else "verspätet" if (lokal - tag).days > 1 else "ja"


def _datei_lesen(pfad: Path, pruefer: Callable[[Path], tuple[str, list[str]]]) -> tuple[bytes, dict | None, str, list[str]]:
    """(Bytes, Inhalt oder None, Status, Gründe). Ändert sich die Datei beim Prüfen, gilt sie als nicht lesbar."""
    inhalt = pfad.read_bytes()
    status, gruende = pruefer(pfad)
    if pfad.read_bytes() != inhalt:
        raise OSError("wird gerade geändert")
    if status == "ungültig":
        return inhalt, None, status, [str(g).encode("utf-8", "replace").decode("utf-8") for g in gruende]
    d = json.loads(inhalt.decode("utf-8"))
    try:
        _text(d).encode("utf-8")
    except UnicodeEncodeError:
        return inhalt, None, "ungültig", ["enthält ungültige Zeichen"]
    return inhalt, d, status, list(gruende)


def mitschreiben(quelle: Path, ordner: Path, *, mitschrift_ab: date, gewertet_ab: date, pruefer: Callable[[Path], tuple[str, list[str]]],
                 probe: bool = False, uhr: Callable[[], datetime] = lambda: datetime.now(timezone.utc)) -> dict:
    """Neue und geänderte Dateien aus `quelle` anhängen. Ein zweiter Lauf ohne neue Dateien schreibt nichts.
    Ergebnis: {zeilen, neu, kopf, dateien: [(Name, Fassung, Status, Meldungen, Wertung)], luecken: [Tag], fehler: [Text]}."""
    quelle, ordner = Path(quelle), Path(ordner)
    if not quelle.is_dir():
        raise MitschriftFehler(f"Ordner mit den Briefings fehlt: {quelle}")
    zeilen = lesen(ordner)
    start = {"mitschrift_ab": mitschrift_ab.isoformat(), "gewertet_ab": gewertet_ab.isoformat(), "probe": probe}
    if zeilen and {k: zeilen[0].get(k) for k in start} != start:
        raise MitschriftFehler("Startwerte in der Konfiguration weichen von der Startzeile ab")

    letzte_sha = {z["datei"]: z["datei_sha256"] for z in zeilen if z["art"] == "datei"}
    fassungen: dict[str, int] = {}
    for z in zeilen:
        if z["art"] == "datei" and z["status"] != "ungültig":
            fassungen[z["datei"]] = z["fassung"]
    gelesen, fehler = [], []
    namen = sorted(p.name for p in quelle.glob("*.json") if DATEINAME.match(p.name) and p.stem >= start["mitschrift_ab"])
    for name in namen:
        try:
            tag = date.fromisoformat(name[:-5])
            inhalt, d, status, gruende = _datei_lesen(quelle / name, pruefer)
        except (OSError, ValueError) as f:
            fehler.append(f"{name}: nicht lesbar ({type(f).__name__})")
            continue
        if letzte_sha.get(name) != sha(inhalt):
            gelesen.append((name, tag, sha(inhalt), d, status, gruende))

    eingang = uhr().astimezone(timezone.utc).replace(microsecond=0)        # erst nach dem Lesen: ab jetzt ist der Inhalt bekannt
    if zeilen and eingang < datetime.fromisoformat(zeilen[-1]["eingang_utc"]) - UHR_TOLERANZ:
        raise MitschriftFehler("Die Uhr des Rechners liegt vor dem letzten Eingang")
    neu: list[dict] = []
    vorher = zeilen[-1]["sha256"] if zeilen else ""

    def anhaengen(art: str, felder: dict) -> None:
        nonlocal vorher
        z = {"nr": len(zeilen) + len(neu) + 1, "art": art, "eingang_utc": eingang.isoformat(), **felder, "vorher_sha256": vorher}
        vorher = z["sha256"] = sha(_text(z).encode("utf-8"))
        neu.append(z)

    if not zeilen:
        anhaengen("start", start)
    dateien = []
    for name, tag, summe, d, status, gruende in gelesen:
        gueltig = d is not None
        d = d or {}
        fassung = fassungen.get(name, 0) + 1
        w = wertung(tag, eingang, fassung, gewertet_ab, probe) if gueltig else "ungültig"
        kopf = {"datum": tag.isoformat(), "datei": name, "datei_sha256": summe, "erstellt_um": d.get("erstellt_um"), "fassung": fassung, "wertung": w}
        herkunft = {"modell": d.get("modell") or UNBEKANNT, "prompt_version": d.get("prompt_version") or UNBEKANNT}
        if gueltig and d.get("schema_version") != "1.1":
            herkunft["schema_version"] = d["schema_version"]
        meldungen = d.get("nachrichten", [])
        anhaengen("datei", {**kopf, "status": status, "gruende": gruende, "anzahl": len(meldungen), **herkunft})
        for m in meldungen:
            anhaengen("meldung", {**kopf, "meldung": m, **herkunft})
        dateien.append((name, fassung, status, len(meldungen), w))

    # Lücke erst, wenn die Datei auch als Nachzügler nicht mehr zählen würde (mehr als ein Kalendertag).
    bekannt = {z["datum"] for z in zeilen if z["art"] in ("datei", "luecke")} | {n[:-5] for n in namen}
    luecken, tag, bis = [], mitschrift_ab, eingang.astimezone(BERLIN).date() - timedelta(days=2)
    while tag <= bis:
        if tag.isoformat() not in bekannt:
            anhaengen("luecke", {"datum": tag.isoformat()})
            luecken.append(tag.isoformat())
        tag += timedelta(days=1)

    if neu:
        ordner.mkdir(parents=True, exist_ok=True)
        if not (ordner / STAND).exists():
            _schreiben(ordner / STAND, _text({"zeilen": 0, "kopf": ""}).encode("utf-8"))
        ziel = ordner / f"{eingang:%Y-%m}.jsonl"
        _schreiben(ziel, (ziel.read_bytes() if ziel.exists() else b"") + "".join(_text(z) + "\n" for z in neu).encode("utf-8"))
    if neu or zeilen:                                                      # holt auch einen Stand nach, der beim Abbruch fehlte
        _schreiben(ordner / STAND, _text({"zeilen": len(zeilen) + len(neu), "kopf": vorher}).encode("utf-8"))
    return {"zeilen": len(zeilen) + len(neu), "neu": len(neu), "kopf": vorher, "dateien": dateien, "luecken": luecken, "fehler": fehler}
