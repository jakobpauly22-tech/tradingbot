"""Sperre des echten Betriebsbereichs für alle Tests (Jakob 15.12.2026; Anlass: Tests von Schritt S schrieben 75 Zeilen
„Test“ in daten/betrieb/betriebsfreigaben.log). Eingebunden über tests/conftest.py.

Ein Audit-Hook (`sys.addaudithook`, PEP 578) prüft jeden schreibenden Dateizugriff des Prozesses: `open` mit Schreib-
modus oder Schreib-Flags, `os.mkdir` (nur für einen neuen Ordner), `os.rename`/`os.replace`, `os.remove`, `os.rmdir`,
`os.chmod`, `os.truncate`, `shutil.rmtree`, `shutil.copyfile`/`copytree`/`move` und `sqlite3.connect` ohne `mode=ro`.
Liegt das Ziel unter `daten/betrieb/`, bricht der Zugriff mit `BetriebSchreibGesperrt` ab, und der Versuch steht in
`VERSUCHE`. Die Fixture lässt den Test danach fehlschlagen, auch wenn der Code die Ausnahme selbst abgefangen hat.
Lesen bleibt erlaubt. Ein Audit-Hook lässt sich nicht entfernen; außerhalb der Tests (`_AKTIV`) prüft er nichts.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

WURZEL = os.path.normcase(os.path.abspath(Path(__file__).parents[1] / "daten" / "betrieb"))
VERSUCHE: list[str] = []
_AKTIV = {"an": False}
_SCHREIBFLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC


class BetriebSchreibGesperrt(PermissionError):
    """Ein Test wollte unter daten/betrieb/ schreiben – gesperrt durch tests/conftest.py."""


def _im_betrieb(pfad) -> bool:
    if pfad is None or isinstance(pfad, int):
        return False
    try:
        p = os.fsdecode(os.fspath(pfad))
    except TypeError:
        return False
    if p.startswith("file:"):                       # SQLite-URI
        p = p[5:].split("?", 1)[0]
    if p in ("", ":memory:"):
        return False
    voll = os.path.normcase(os.path.abspath(p))
    return voll == WURZEL or voll.startswith(WURZEL + os.sep)


def _sperren(ereignis: str, pfad) -> None:
    text = f"{ereignis}: {os.fsdecode(os.fspath(pfad))}"
    VERSUCHE.append(text)
    raise BetriebSchreibGesperrt(f"Testsperre: Schreiben im Betriebsbereich gesperrt ({text}); tests/conftest.py")


def _hook(ereignis: str, args: tuple) -> None:
    if not _AKTIV["an"]:
        return
    if ereignis == "open":
        pfad, modus, flags = (tuple(args) + (None, None, None))[:3]
        schreibend = (isinstance(modus, str) and any(z in modus for z in "wax+")) or (
            modus is None and isinstance(flags, int) and flags & _SCHREIBFLAGS)
        if schreibend and _im_betrieb(pfad):
            _sperren(ereignis, pfad)
    elif ereignis == "os.mkdir":
        if _im_betrieb(args[0]) and not os.path.isdir(args[0]):
            _sperren(ereignis, args[0])
    elif ereignis in ("os.remove", "os.rmdir", "os.chmod", "os.truncate", "shutil.rmtree"):
        if _im_betrieb(args[0]):
            _sperren(ereignis, args[0])
    elif ereignis in ("os.rename", "shutil.copyfile", "shutil.copytree", "shutil.move"):
        if len(args) > 1 and _im_betrieb(args[1]):
            _sperren(ereignis, args[1])
        elif ereignis in ("os.rename", "shutil.move") and _im_betrieb(args[0]):
            _sperren(ereignis, args[0])
    elif ereignis == "sqlite3.connect":
        db = args[0] if args else None
        if _im_betrieb(db) and "mode=ro" not in os.fsdecode(os.fspath(db)):
            _sperren(ereignis, db)


sys.addaudithook(_hook)
