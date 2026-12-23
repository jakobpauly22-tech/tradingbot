"""Schutz der Regel „nur zählen“ für Version 2 (docs/PROGNOSE.md, Nachträge 23.12.2026): Fehlerausgaben zeigen nie Inhalte.

Der Text einer Ausnahme kann Daten enthalten (eine Serverantwort, einen nicht lesbaren Wert). Die Werkzeuge der Version 2 geben
deshalb nur Fehlerart, Datei und Zeile aus."""
from __future__ import annotations

import sys
import traceback
from pathlib import Path


def fehlerort(f: BaseException) -> str:
    """„ValueError (tiingo.py:134)“: Fehlerart und innerste Stelle im Projekt, nie der Text der Ausnahme."""
    stellen = traceback.extract_tb(f.__traceback__)
    eigene = [s for s in stellen if "site-packages" not in s.filename and "Lib" not in Path(s.filename).parts] or stellen
    ort = f" ({Path(eigene[-1].filename).name}:{eigene[-1].lineno})" if eigene else ""
    return type(f).__name__ + ort


def antwort_kurz(antwort) -> str:
    """HTTP-Antwort ohne Inhalt: nur Status und Länge."""
    return f"HTTP {antwort.status_code}, {len(antwort.content)} Bytes"


def _haken(art, wert, tb) -> None:
    print(f"Abbruch: {fehlerort(wert.with_traceback(tb))} – Inhalt wird nach der Regel „nur zählen“ nicht gezeigt", file=sys.stderr)


def fehlerausgabe_sperren() -> None:
    """Am Anfang jedes Werkzeugs der Version 2 aufrufen: auch unerwartete Abbrüche zeigen keinen Inhalt."""
    sys.excepthook = _haken
