"""Art einer Meldung, festgelegt dort, wo sie entsteht (Jakob 23.12.2026, docs/BETRIEB.md, „Protokolldatei je Lauf“).

Eine `Meldung` ist ein gewöhnlicher Text (str) mit dem Merkmal `art`; Journal, Telegram und alle Vergleiche sehen nur den
Text. Wird daraus neuer Text gebildet (f-String, +), geht die Art verloren: Dann gilt „unklar“, nie still „in Ordnung“.
Wer eine Meldung mit einer Vorsilbe weitergibt, nutzt `wie(alt, neu)`.

- fehler: etwas ist gescheitert, gestoppt oder abgelehnt, oder ein Stop ist ohne Vorschlag gerissen
- hinweis: ansehen oder entscheiden; der Lauf rechnet weiter
- ok: eine Prüfung ist bestanden (zählt im Protokoll zu den Infos)
- info: Ablauf und Zahlen
"""
from __future__ import annotations

FEHLER, HINWEIS, INFO, OK, UNKLAR = "fehler", "hinweis", "info", "ok", "unklar"


class Meldung(str):
    art: str = UNKLAR


def _mit_art(text: str, art: str) -> Meldung:
    m = Meldung(text)
    m.art = art
    return m


def fehler(text: str) -> Meldung:
    return _mit_art(text, FEHLER)


def hinweis(text: str) -> Meldung:
    return _mit_art(text, HINWEIS)


def info(text: str) -> Meldung:
    return _mit_art(text, INFO)


def ok(text: str) -> Meldung:
    return _mit_art(text, OK)


def art(text: str) -> str:
    return getattr(text, "art", UNKLAR)


def wie(alt: str, neu: str) -> str:
    """`neu` mit der Art von `alt` (Vorsilbe, Zeitangabe)."""
    return _mit_art(neu, art(alt))
