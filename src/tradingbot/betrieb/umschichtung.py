"""Meldungen zur Umschichtung der Fundamental-Bücher am Quartalsstichtag (Jakob 23.12.2026; docs/BETRIEB.md, „Umschichtung:
Meldungen und Frist“; Plan docs/berichte/2026-12-23_nachholweg_plan.md, Schritt 1).

Nur Meldungen: Das Modul liest Journal und Kalender und ändert weder Vorschläge noch Orders. Einzige Schreibstelle ist das Ereignis
„umschichtung_verfallen“, damit der Ablauf der Frist genau einmal gemeldet wird.

- Stichtag: erster NYSE-Handelstag des Quartals. Gerechnet wird nur in einem Lauf, der im Rechenfenster beginnt: vom Schluss des
  Stichtags (22:15 Uhr) bis zum Schluss des nächsten NYSE-Handelstags.
- Höchstfrist: `umschichtung.frist_handelstage` NYSE-Handelstage nach dem Stichtag, 24 Uhr. Das Nachholen selbst (Schritte 2 und 3) ist
  noch nicht eingebaut; die Meldungen sagen das.
- Gerechnet ist ein Buch, wenn sein gespeicherter Zustand den Stichtag als letzten Signaltag nennt.
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from tradingbot import meldung as mld
from tradingbot.betrieb.kalender import BOERSEN, ist_handelstag

BERLIN = ZoneInfo("Europe/Berlin")
EREIGNIS_VERFALLEN = "umschichtung_verfallen"
NACHTRAG = "Nachtrag fehlender US-Schlüsse: docs/BETRIEB.md, „Zweite Quelle für US-Titel“, vor 15:30 Uhr"


# --- Termine --------------------------------------------------------------------------------------------------------------
def _naiv(jetzt: datetime) -> datetime:
    """Deutsche Zeit ohne Zeitzone (Uhrzeiten im Journal sind lokal)."""
    return jetzt.astimezone(BERLIN).replace(tzinfo=None) if jetzt.tzinfo else jetzt


def _handelstag_nach(tag: date, anzahl: int = 1) -> date:
    while anzahl:
        tag += timedelta(days=1)
        anzahl -= ist_handelstag("nyse", tag)
    return tag


def _nyse_schluss(tag: date) -> datetime:
    """Ab wann der NYSE-Schluss des Tags als abgeschlossen gilt (wie `letzte_abgeschlossene_sitzung`), deutsche Zeit."""
    b = BOERSEN["nyse"]
    return datetime.combine(tag, b["schluss"], tzinfo=b["zone"]).astimezone(BERLIN).replace(tzinfo=None)


@dataclass(frozen=True)
class Termin:
    stichtag: date
    beginn: datetime                                         # ab hier rechnet ein Lauf die Umschichtung
    ende: datetime                                           # ab hier nicht mehr
    frist: date                                              # letzter Tag, 24 Uhr

    def rechenbar(self, jetzt: datetime) -> bool:
        return self.beginn <= _naiv(jetzt) < self.ende


def termin(jetzt: datetime, betrieb: dict) -> Termin | None:
    """Letzter Quartalsstichtag bis heute (ab `umschichtung.ab`); None, wenn es noch keinen gibt."""
    k = betrieb.get("umschichtung") or {}
    if not k.get("ab"):
        return None
    heute = _naiv(jetzt).date()
    tag = date(heute.year, 3 * ((heute.month - 1) // 3) + 1, 1)
    if not ist_handelstag("nyse", tag):
        tag = _handelstag_nach(tag)
    if tag > heute or tag < date.fromisoformat(str(k["ab"])):
        return None                                          # vor dem ersten Stichtag des Quartals ist die alte Frist längst vorbei
    return Termin(tag, _nyse_schluss(tag), _nyse_schluss(_handelstag_nach(tag)), _handelstag_nach(tag, int(k["frist_handelstage"])))


# --- Stand je Buch --------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Stand:
    buch: str
    gerechnet: bool
    kaeufe: int = 0                                          # nicht freigegeben (offen, abgelaufen oder ersetzt)
    verkaeufe: int = 0
    freigebbar: int = 0                                      # davon jetzt noch freigebbar
    unterwegs: int = 0
    ausgefuehrt: int = 0
    verkauf_gescheitert: int = 0                             # von IBKR abgelehnt oder verfallen; Käufe holt der Nachkauf nach

    @property
    def offen(self) -> int:
        return self.kaeufe + self.verkaeufe

    @property
    def erledigt(self) -> bool:
        return self.gerechnet and not self.offen and not self.verkauf_gescheitert

    def text(self) -> str:
        return f"{self.offen} Vorschl{'ag' if self.offen == 1 else 'äge'} ({self.verkaeufe} Verkäufe, {self.kaeufe} Käufe)"


def _letzter_rechenlauf(db, stichtag: date) -> str:
    """Zeit des letzten Laufs mit dem Stichtag als NYSE-Signaltag (Ereignis „tageslauf“), sonst leer."""
    zeit = db.execute("SELECT MAX(zeit) FROM ereignisse WHERE art='tageslauf' AND text LIKE ?", (f"%NYSE {stichtag:%d.%m.%Y}%",)).fetchone()[0]
    return (zeit or "")[:19]


def stand(db, buch: str, stichtag: date, jetzt: datetime) -> Stand:
    z = db.execute("SELECT json FROM zustand WHERE buch=?", (buch,)).fetchone()
    if z is None or json.loads(z[0]).get("letzter_signaltag") != str(stichtag):
        return Stand(buch, False)
    rechenlauf, uhr = _letzter_rechenlauf(db, stichtag), _naiv(jetzt).isoformat(timespec="seconds")
    n = dict.fromkeys(("kaeufe", "verkaeufe", "freigebbar", "unterwegs", "ausgefuehrt", "verkauf_gescheitert"), 0)
    for richtung, status, bis, aktualisiert in db.execute(
            "SELECT richtung, status, freigabe_bis, aktualisiert FROM vorschlaege WHERE buch=? AND signaltag=? AND art!='fx'", (buch, str(stichtag))):
        if status == "ersetzt" and (aktualisiert or "")[:19] <= rechenlauf:
            continue                                         # von einer neuen Rechnung desselben Stichtags abgelöst
        if status in ("vorgeschlagen", "freigegeben", "abgelaufen", "ersetzt"):
            n["kaeufe" if richtung > 0 else "verkaeufe"] += 1
            n["freigebbar"] += status in ("vorgeschlagen", "freigegeben") and uhr <= (bis or "")
        elif status in ("gesendet", "unbestaetigt"):
            n["unterwegs"] += 1
        elif status == "ausgefuehrt":
            n["ausgefuehrt"] += 1
        elif status in ("abgelehnt", "verfallen") and richtung < 0:
            n["verkauf_gescheitert"] += 1
    return Stand(buch, True, **n)


def buecher(betrieb: dict) -> list[str]:
    return [n for n in betrieb["buecher"] if n.startswith("fundamental")]


def staende(db, betrieb: dict, t: Termin, jetzt: datetime) -> list[Stand]:
    return [stand(db, n, t.stichtag, jetzt) for n in buecher(betrieb)]


# --- Texte ----------------------------------------------------------------------------------------------------------------
def _uhr(z: datetime) -> str:
    return f"{z:%d.%m.%Y %H:%M} Uhr"


def _frist(t: Termin) -> str:
    return f"Letzte Frist: {t.frist:%d.%m.%Y}, 24 Uhr."


NICHT_EINGEBAUT = "Automatisches Nachholen ist noch nicht eingebaut, bitte entscheiden (docs/ROADMAP.md)."


def zu_frueh(jetzt: datetime, betrieb: dict) -> str | None:
    """Text, wenn heute Stichtag ist und ein jetzt gestarteter Lauf die Umschichtung noch nicht rechnet."""
    t, uhr = termin(jetzt, betrieb), _naiv(jetzt)
    if t is None or uhr.date() != t.stichtag or uhr >= t.beginn:
        return None
    return (f"ZU FRÜH: Heute ist Umschichtungstag der Fundamental-Bücher, dieser Lauf rechnet die Umschichtung nicht. Bitte ab {t.beginn:%H:%M} Uhr "
            f"neu starten und bis 24 Uhr freigeben (empfohlen bis 22:50 Uhr).")


def meldungen(journal, betrieb: dict, jetzt: datetime, *, befunde: dict | None = None, gestoppt: bool = False, buchstopps=()) -> list[str]:
    """Zeilen für Protokoll, Zusammenfassung und Kurzfassung nach einem Lauf, der um `jetzt` begann. Leer, wenn nichts aussteht."""
    if (text := zu_frueh(jetzt, betrieb)):
        return [mld.fehler(text)]
    t = termin(jetzt, betrieb)
    if t is None:
        return []
    nach_frist = _naiv(jetzt).date() > t.frist
    aus = []
    for s in staende(journal.db, betrieb, t, jetzt):
        if s.erledigt:
            if s.unterwegs and not nach_frist:
                aus.append(mld.info(f"Umschichtung {s.buch} zum {t.stichtag:%d.%m.%Y} läuft: {s.ausgefuehrt} ausgeführt, {s.unterwegs} unterwegs"))
            continue
        kopf = f"Umschichtung {s.buch} zum {t.stichtag:%d.%m.%Y}"
        if nach_frist:
            schluessel = f"{t.stichtag.isoformat()} {s.buch}"
            if journal.db.execute("SELECT 1 FROM ereignisse WHERE art=? AND text LIKE ?", (EREIGNIS_VERFALLEN, schluessel + ":%")).fetchone():
                continue
            text = (f"{kopf} ist verfallen, Frist war der {t.frist:%d.%m.%Y}: "
                    + ("nie gerechnet" if not s.gerechnet else f"{s.text()} nie freigegeben" if s.offen else f"{s.verkauf_gescheitert} Verkäufe nicht ausgeführt"))
            journal.ereignis(EREIGNIS_VERFALLEN, f"{schluessel}: {text}")
            aus.append(mld.fehler(text))
        elif not s.gerechnet:
            n = len((befunde or {}).get(s.buch) or [])
            grund = ("Lauf gestoppt" if gestoppt else "Buch gestoppt" if s.buch in buchstopps else
                     f"Datenprüfung mit {n} Befund{'en' if n != 1 else ''}" if n else
                     "Bewertung nicht gerechnet" if t.rechenbar(jetzt) else "nicht im Rechenfenster gerechnet")
            weg = (f"Neuer Tageslauf nur bis {_uhr(t.ende)} möglich. " + (f"{NACHTRAG}. " if n else "") if t.rechenbar(jetzt) else "")
            aus.append(mld.fehler(f"{kopf} steht aus ({grund}). {weg}{_frist(t)}" + ("" if weg else f" {NICHT_EINGEBAUT}")))
        elif s.freigebbar:
            aus.append(mld.hinweis(f"{kopf} ist gerechnet, aber noch nicht freigegeben: {s.text()}. Heute bis 24 Uhr freigeben und dieses Fenster "
                                   f"bis dahin nicht schließen."))
        elif s.offen:
            aus.append(mld.fehler(f"{kopf} ist gerechnet, aber nicht freigegeben: {s.text()} abgelaufen oder ersetzt. {_frist(t)} {NICHT_EINGEBAUT}"))
        if s.verkauf_gescheitert and not nach_frist:
            aus.append(mld.fehler(f"{kopf}: {s.verkauf_gescheitert} Verkäufe von IBKR abgelehnt oder verfallen, sie werden nicht automatisch wiederholt. "
                                  f"{_frist(t)}"))
    return aus


# --- Warnungen vor dem Start und vor dem Schließen (tools/tageslauf.py) -----------------------------------------------------
def _freigebbare(db, betrieb: dict, jetzt: datetime) -> tuple[Termin | None, list[Stand]]:
    t = termin(jetzt, betrieb)
    return t, [s for s in staende(db, betrieb, t, jetzt) if s.freigebbar] if t else []


def _liste(ss: list[Stand]) -> str:
    return "; ".join(f"{s.buch}: {s.text()}" for s in ss)


def warnung_vor_lauf(journal_datei, betrieb: dict, jetzt: datetime) -> str | None:
    """Text, wenn ein jetzt gestarteter Lauf noch freigebbare Umschichtungsvorschläge ersetzen würde. Nur lesend."""
    db = sqlite3.connect(f"file:{journal_datei}?mode=ro", uri=True)
    try:
        t, ss = _freigebbare(db, betrieb, jetzt)
    finally:
        db.close()
    if not ss:
        return None
    folge = (f"Ein neuer Lauf ersetzt sie und rechnet sie neu (möglich bis {_uhr(t.ende)}). Danach bitte im neuen Fenster freigeben." if t.rechenbar(jetzt) else
             f"Ein neuer Lauf ersetzt sie, OHNE sie neu zu rechnen: Das Rechenfenster endete am {_uhr(t.ende)}. {_frist(t)} {NICHT_EINGEBAUT}")
    return f"Umschichtung zum {t.stichtag:%d.%m.%Y}, noch nicht freigegeben: {_liste(ss)}.\n\n{folge}"


def warnung_vor_schliessen(journal, betrieb: dict, jetzt: datetime) -> str | None:
    """Text, wenn mit dem Fenster noch freigebbare Umschichtungsvorschläge verloren gingen (freigeben geht nur in diesem Fenster)."""
    t, ss = _freigebbare(journal.db, betrieb, jetzt)
    if not ss:
        return None
    folge = (f"Freigeben geht nur in diesem Fenster. Nach dem Schließen hilft nur ein neuer Tageslauf bis {_uhr(t.ende)}." if t.rechenbar(jetzt) else
             "Freigeben geht nur in diesem Fenster. Nach dem Schließen sind die Vorschläge verloren, neu gerechnet wird heute nichts mehr.")
    return f"Umschichtung zum {t.stichtag:%d.%m.%Y}, noch nicht freigegeben: {_liste(ss)}.\n\n{folge}"


# --- Wächter (tools/waechter.py) --------------------------------------------------------------------------------------------
def erinnerung(journal_datei, betrieb: dict, jetzt: datetime) -> str | None:
    """Telegram-Erinnerung des Wächters: am Stichtag, wenn nach 22:15 Uhr noch kein Lauf fertig ist; am nächsten NYSE-Handelstag bis 22:15
    Uhr, wenn die Umschichtung nicht gerechnet oder nicht freigegeben ist. Nur Buchnamen, Zahlen und Zeiten. Nur lesend."""
    t, uhr = termin(jetzt, betrieb), _naiv(jetzt)
    if t is None or not t.rechenbar(jetzt):
        return None
    db = sqlite3.connect(f"file:{journal_datei}?mode=ro", uri=True)
    try:
        if uhr.date() == t.stichtag:
            if _letzter_rechenlauf(db, t.stichtag):
                return None
            return (f"⏰ Umschichtungstag: Seit {t.beginn:%H:%M} Uhr ist noch kein Tageslauf fertig. Ein früherer Lauf zählt heute nicht. "
                    "Bitte jetzt starten und bis 24 Uhr freigeben (läuft er gerade schon, ist nichts zu tun).")
        offen = [s for s in staende(db, betrieb, t, jetzt) if not s.erledigt]
    finally:
        db.close()
    if not offen:
        return None
    lage = "; ".join(f"{s.buch}: " + ("nicht gerechnet" if not s.gerechnet else f"{s.text()} nicht freigegeben" if s.offen else
                                       f"{s.verkauf_gescheitert} Verkäufe nicht ausgeführt") for s in offen)
    weg = ("Fehlen US-Schlüsse, bitte vor 15:30 Uhr nachtragen. " if uhr.hour < 15 else "") + (
        f"Tageslauf zwischen 21:50 und 22:10 Uhr starten, ab 22:05 Uhr freigeben. Nach {t.ende:%H:%M} Uhr wird sie nicht mehr gerechnet.")
    return f"⏰ Umschichtung zum {t.stichtag:%d.%m.%Y} steht aus: {lage}. {weg}"
