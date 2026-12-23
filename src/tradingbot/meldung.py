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
    thema: str = ""                                          # gleiches Thema trotz anderem Wortlaut (z. B. Kurslücke neu/weiter offen)
    betrifft: tuple[str, ...] = ()                           # Titel und Tage, die der Text gekürzt oder nicht einzeln nennt
    abgleich: bool = False                                   # Abweichung zu IBKR (Kasse, Bestände): jede geänderte Zahl macht sie neu


def _mit_art(text: str, art: str, thema: str = "", betrifft=()) -> Meldung:
    m = Meldung(text)
    m.art, m.thema, m.betrifft = art, thema, tuple(betrifft)
    return m


def fehler(text: str) -> Meldung:
    return _mit_art(text, FEHLER)


def hinweis(text: str, *, thema: str = "", betrifft=()) -> Meldung:
    """`thema`, `betrifft`: nur nötig, wenn der Text Titel kürzt („…“) oder derselbe Sachverhalt anders formuliert wird;
    sonst liest der Vergleich mit dem letzten Lauf beides aus dem Text (betrieb/laufvergleich.py)."""
    return _mit_art(text, HINWEIS, thema, betrifft)


def info(text: str) -> Meldung:
    return _mit_art(text, INFO)


def ok(text: str) -> Meldung:
    return _mit_art(text, OK)


def abweichung(m: str) -> str:
    """Kennzeichnet eine Meldung als Abweichung beim Abgleich mit IBKR (Jakob 23.12.2026): Ändert sich Betrag oder Stückzahl,
    auch nach unten, gilt sie im Protokoll als neu und nie als „unverändert, Wert geändert“."""
    m = _mit_art(m, art(m), getattr(m, "thema", ""), getattr(m, "betrifft", ()))
    m.abgleich = True
    return m


def art(text: str) -> str:
    return getattr(text, "art", UNKLAR)


def wie(alt: str, neu: str) -> str:
    """`neu` mit der Art von `alt` (Vorsilbe, Zeitangabe)."""
    m = _mit_art(neu, art(alt), getattr(alt, "thema", ""), getattr(alt, "betrifft", ()))
    m.abgleich = getattr(alt, "abgleich", False)
    return m
