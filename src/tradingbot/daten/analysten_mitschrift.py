"""Unveränderliche Mitschrift der Analysten-Schätzungen (Alpha Vantage, EARNINGS_ESTIMATES; Freigabe Jakob 23.12.2026,
docs/BETRIEB.md, „Analysten-Schätzungen mitschreiben“). Nur sammeln, keine Auswertung.

Ablage in einem Ordner:
- `antworten/JJJJ-MM/….json`: die Antwort, Byte für Byte wie empfangen, nie überschrieben.
- `JJJJ-MM.jsonl` und `stand.json`: Kette mit Prüfsummen, gleiches Verfahren wie `nachrichten_mitschrift` (dort `lesen`). Arten:
  `start` (einmal), `firma` (Aufnahme oder neues Symbol, mit Datum und Grund), `abruf` (einer je Versuch: ok, leer, fehler, limit).
- `zaehler.json`: Zeitpunkte aller Abrufe, geschrieben vor dem Abruf. So zählt auch ein Abruf, der mittendrin abbrach.

Tag: Wann der Anbieter seinen Zähler zurücksetzt, ist nicht belegt. Gezählt wird deshalb nach dem Kalendertag in Berlin und in New York,
der strengere Wert gilt.

Schlüssel: Er steht in der Abruf-Adresse, und der Anbieter wiederholt ihn in Limit-Meldungen. Von Fehlern und Limit-Meldungen wird
deshalb nur die Art notiert, nie Adresse, Ausnahmetext oder Antworttext. Eine Antwort mit dem Schlüssel wird nicht abgelegt.

Die Antworten enthalten Werte ab 2025 (Tresorzeitraum) und liegen deshalb im Betriebsbereich.
"""
from __future__ import annotations

import json
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

from tradingbot.daten import nachrichten_mitschrift as nm
from tradingbot.daten.alphavantage import ADRESSE, _verbindungsprotokoll_stumm
from tradingbot.daten.nachrichten_mitschrift import BERLIN, MitschriftFehler

FUNKTION = "EARNINGS_ESTIMATES"
NEW_YORK = ZoneInfo("America/New_York")
ZAEHLER = "zaehler.json"
ANTWORTEN = "antworten"


def _jetzt_utc() -> datetime:
    return datetime.now(timezone.utc)


# --- Zähler -----------------------------------------------------------------------------------------------------------------------
def _gleicher_tag(a: datetime, b: datetime, zone: ZoneInfo) -> bool:
    return a.astimezone(zone).date() == b.astimezone(zone).date()


class Zaehler:
    """Eigene Abrufe des Tages. `weitere`: Zähler anderer Ordner, die nur mitgelesen werden (Probe und echter Lauf teilen das Kontingent)."""

    def __init__(self, ordner: Path, weitere: tuple[Path, ...] = ()):
        self.pfad = Path(ordner) / ZAEHLER
        self.weitere = tuple(Path(w) / ZAEHLER for w in weitere)

    @staticmethod
    def _lesen(pfad: Path) -> dict[str, list[str]]:
        if not pfad.exists():
            return {"abrufe": [], "limit": []}
        try:
            d = json.loads(pfad.read_text(encoding="utf-8"))
            for z in d["abrufe"] + d["limit"]:
                if datetime.fromisoformat(z).utcoffset() != timedelta(0):
                    raise ValueError
            return {"abrufe": list(d["abrufe"]), "limit": list(d["limit"])}
        except (ValueError, KeyError, TypeError):
            raise MitschriftFehler(f"{ZAEHLER} nicht lesbar, Kontingent unbekannt") from None      # nie von vorn zählen

    def _heute(self, art: str, jetzt: datetime) -> int:
        zeiten = [datetime.fromisoformat(z) for p in (self.pfad, *self.weitere) for z in self._lesen(p)[art]]
        return max(sum(_gleicher_tag(z, jetzt, zone) for z in zeiten) for zone in (BERLIN, NEW_YORK))

    def abrufe_heute(self, jetzt: datetime) -> int:
        return self._heute("abrufe", jetzt)

    def limit_heute(self, jetzt: datetime) -> bool:
        return self._heute("limit", jetzt) > 0

    def eintragen(self, art: str, jetzt: datetime) -> None:
        d = self._lesen(self.pfad)
        d[art] = [*d[art], jetzt.isoformat()][-2000:]
        self.pfad.parent.mkdir(parents=True, exist_ok=True)
        nm._schreiben(self.pfad, json.dumps(d).encode("utf-8"))


# --- Abruf ------------------------------------------------------------------------------------------------------------------------
def einordnen(inhalt: bytes, symbol: str, schluessel: str) -> tuple[str, str | None, int]:
    """(Status, Grund, Zahl der Schätzungen). Nur bei „ok“ und „leer“ darf die Antwort abgelegt werden."""
    try:
        d = json.loads(inhalt.decode("utf-8"))
    except ValueError:
        return "fehler", "Antwort ist kein JSON", 0
    if not isinstance(d, dict):
        return "fehler", "Antwort hat ein unerwartetes Format", 0
    schaetzungen = d.get("estimates")
    if not schaetzungen:
        if "Note" in d or "Information" in d:
            return "limit", "Alpha Vantage lehnt ab (Abruflimit oder Tarif)", 0
        if "Error Message" in d:
            return "fehler", "Alpha Vantage kennt das Symbol oder den Aufruf nicht", 0
    if schluessel.encode("utf-8") in inhalt:
        return "fehler", "Antwort enthält den Schlüssel, nicht abgelegt", 0
    if not schaetzungen and not set(d) - {"symbol", "estimates"}:
        return "leer", None, 0
    if not isinstance(schaetzungen, list):
        return "fehler", "Antwort hat ein unerwartetes Format", 0
    if str(d.get("symbol", "")).replace(".", "-") != symbol.replace(".", "-"):
        return "fehler", "Antwort gehört zu einem anderen Symbol", 0
    return "ok", None, len(schaetzungen)


def abrufen(sitzung, symbol: str, schluessel: str, zeitlimit_s: float) -> tuple[str, str | None, int, bytes | None]:
    """Ein Abruf ohne Wiederholung: (Status, Grund, Zahl der Schätzungen, Bytes oder None)."""
    grund, inhalt, status = None, None, None
    with _verbindungsprotokoll_stumm():
        try:
            r = sitzung.get(ADRESSE, params={"function": FUNKTION, "symbol": symbol, "apikey": schluessel}, timeout=zeitlimit_s, allow_redirects=False)
            status, inhalt = r.status_code, r.content
        except Exception as f:  # noqa: BLE001 – der Text der Bibliothek enthält die Adresse: nur die Art nennen
            grund = type(f).__name__
    if grund:
        return "fehler", f"Abruf gescheitert ({grund})", 0, None
    if status != 200:
        return ("limit" if status == 429 else "fehler"), f"HTTP {status}", 0, None
    art, grund, anzahl = einordnen(inhalt, symbol, schluessel)
    return art, grund, anzahl, inhalt if art in ("ok", "leer") else None


# --- Firmen und Reihenfolge -------------------------------------------------------------------------------------------------------
def firmen(zeilen: list[dict]) -> dict[int, dict]:
    """Aufgenommene Firmen je CIK mit ihrem jüngsten Symbol. `ruht`: Eine später aufgenommene Firma trägt dasselbe Symbol."""
    aus: dict[int, dict] = {}
    for z in zeilen:
        if z["art"] == "firma":
            aus[z["cik"]] = {"symbol": z["symbol"], "nr": aus.get(z["cik"], z)["nr"], "seit": z["nr"]}
    inhaber: dict[str, int] = {}
    for cik, f in sorted(aus.items(), key=lambda x: x[1]["seit"]):
        inhaber[f["symbol"]] = cik
    for cik, f in aus.items():
        f["ruht"] = inhaber[f["symbol"]] != cik
    return aus


def aufzunehmen(bekannt: dict[int, dict], titel: dict[str, dict]) -> list[dict]:
    """Neue Firmen und neue Symbole aus der Zielliste. Weggefallene Titel bleiben unberührt."""
    je_cik: dict[int, list[str]] = {}
    for s, z in titel.items():
        je_cik.setdefault(int(z["cik"]), []).append(s)
    aus = []
    for cik, symbole in je_cik.items():
        alt = bekannt.get(cik)
        if alt and alt["symbol"] in symbole:
            continue
        z = titel[symbole[0]]
        gruende = ", ".join(z.get("gruende") or []) or "Zielliste ohne Grund"
        aus.append({"symbol": symbole[0], "cik": cik, "name": z.get("name"),
                    "grund": f"neues Symbol, vorher {alt['symbol']}; {gruende}" if alt else gruende})
    return aus


def reihenfolge(zeilen: list[dict], jetzt: datetime, wiederholen_nach_tagen: int) -> list[tuple[int, str]]:
    """Fällige Firmen als (CIK, Symbol): nie abgerufene zuerst, dann die am längsten nicht abgerufenen. Ein Limit zählt nicht als Abruf."""
    letzter: dict[int, dict] = {z["cik"]: z for z in zeilen if z["art"] == "abruf" and z["status"] != "limit"}
    heute, faellig = jetzt.astimezone(BERLIN).date(), []
    for cik, f in firmen(zeilen).items():
        z = letzter.get(cik)
        if f["ruht"]:
            continue
        if z is not None:
            alter = (heute - datetime.fromisoformat(z["eingang_utc"]).astimezone(BERLIN).date()).days
            if alter < (1 if z["status"] == "fehler" else wiederholen_nach_tagen):
                continue
        faellig.append(((z["nr"] if z else 0), f["nr"], cik, f["symbol"]))
    return [(cik, s) for _, _, cik, s in sorted(faellig)]


# --- Kette ------------------------------------------------------------------------------------------------------------------------
class Mitschrift:
    """Geprüfte Kette im Speicher; `anhaengen` schreibt sofort, damit ein Abbruch höchstens den laufenden Abruf kostet."""

    def __init__(self, ordner: Path, uhr: Callable[[], datetime] = _jetzt_utc):
        self.ordner, self._uhr = Path(ordner), uhr
        self.zeilen = nm.lesen(self.ordner)

    def jetzt(self) -> datetime:
        """Zeit in UTC; bricht ab, wenn die Uhr hinter dem letzten Eingang liegt."""
        t = self._uhr().astimezone(timezone.utc).replace(microsecond=0)
        if self.zeilen:
            letzter = datetime.fromisoformat(self.zeilen[-1]["eingang_utc"])
            if t < letzter - nm.UHR_TOLERANZ or f"{t:%Y-%m}" < f"{letzter:%Y-%m}":
                raise MitschriftFehler("Die Uhr des Rechners liegt vor dem letzten Eingang")
        return t

    def anhaengen(self, art: str, felder: dict, eingang: datetime | None = None) -> dict:
        eingang = eingang or self.jetzt()
        z = {"nr": len(self.zeilen) + 1, "art": art, "eingang_utc": eingang.isoformat(), **felder,
             "vorher_sha256": self.zeilen[-1]["sha256"] if self.zeilen else ""}
        z["sha256"] = nm.sha(nm._text(z).encode("utf-8"))
        self.ordner.mkdir(parents=True, exist_ok=True)
        if not self.zeilen:
            nm._schreiben(self.ordner / nm.STAND, nm._text({"zeilen": 0, "kopf": ""}).encode("utf-8"))
        ziel = self.ordner / f"{eingang:%Y-%m}.jsonl"
        nm._schreiben(ziel, (ziel.read_bytes() if ziel.exists() else b"") + (nm._text(z) + "\n").encode("utf-8"))
        self.zeilen.append(z)
        nm._schreiben(self.ordner / nm.STAND, nm._text({"zeilen": len(self.zeilen), "kopf": z["sha256"]}).encode("utf-8"))
        return z

    def antwort_ablegen(self, inhalt: bytes, symbol: str, eingang: datetime) -> str:
        """Neue Datei, nie eine vorhandene; Rückgabe relativ zum Ordner."""
        rel = f"{ANTWORTEN}/{eingang:%Y-%m}/{eingang:%Y-%m-%dT%H%M%SZ}_{symbol}_{len(self.zeilen) + 1}.json"
        ziel = self.ordner / rel
        if ziel.exists():
            raise MitschriftFehler(f"{rel} gibt es schon")
        ziel.parent.mkdir(parents=True, exist_ok=True)
        nm._schreiben(ziel, inhalt)
        return rel


def antworten_pruefen(ordner: Path, zeilen: list[dict]) -> list[str]:
    """Alle abgelegten Antworten gegen ihre Prüfsumme; liefert Dateien ohne Zeile (Abbruch zwischen Ablage und Zeile)."""
    erwartet = {z["datei"]: z["datei_sha256"] for z in zeilen if z["art"] == "abruf" and z["datei"]}
    for rel, summe in erwartet.items():
        p = Path(ordner) / rel
        if not p.is_file():
            raise MitschriftFehler(f"{rel} fehlt")
        if nm.sha(p.read_bytes()) != summe:
            raise MitschriftFehler(f"{rel}: Prüfsumme stimmt nicht, die Antwort wurde verändert")
    return sorted(set(p.relative_to(ordner).as_posix() for p in (Path(ordner) / ANTWORTEN).rglob("*.json")) - set(erwartet))


def gewertete(ordner: Path) -> list[dict]:
    """Einziger Zugang für spätere Auswertungen: erfolgreiche Abrufe ab `gewertet_ab`, nach voller Prüfung von Kette und Antworten."""
    zeilen = nm.lesen(ordner)
    antworten_pruefen(ordner, zeilen)
    return [z for z in zeilen if z["art"] == "abruf" and z["status"] == "ok" and z["wertung"] == "ja"]


# --- Lauf -------------------------------------------------------------------------------------------------------------------------
def kontingent_pruefen(konfig: dict, gegenprobe: dict) -> None:
    summe = int(konfig["max_abrufe_je_tag"]) + int(gegenprobe["max_abrufe_je_tag"])
    if summe > int(konfig["limit_anbieter"]):
        raise MitschriftFehler(f"Kontingente zusammen {summe}, erlaubt sind {konfig['limit_anbieter']}")


def mitschreiben(ordner: Path, titel: dict[str, dict] | None, konfig: dict, *, sitzung, schluessel: str, zaehler: Zaehler, probe: bool = False,
                 hoechstens: int | None = None, ruhe: Callable[[], float] = lambda: 0.0, uhr: Callable[[], datetime] = _jetzt_utc,
                 schlafen: Callable[[float], None] = time.sleep) -> dict:
    """Neue Firmen aufnehmen und fällige abrufen, bis Kontingent, Limit oder Fehler in Folge den Lauf beenden.
    `titel`: Inhalt der Zielliste oder None (nicht lesbar: nur bekannte Firmen). `ruhe()`: Sekunden, die noch zu warten sind."""
    m = Mitschrift(ordner, uhr)
    antworten_pruefen(m.ordner, m.zeilen)
    ab, gewertet_ab = konfig["mitschrift_ab"], konfig["gewertet_ab"]
    start = {"mitschrift_ab": ab.isoformat(), "gewertet_ab": gewertet_ab.isoformat(), "probe": probe}
    if m.zeilen and {k: m.zeilen[0].get(k) for k in start} != start:
        raise MitschriftFehler("Startwerte in der Konfiguration weichen von der Startzeile ab")
    zaehler.abrufe_heute(m.jetzt())                                        # unlesbarer Zähler oder falsche Uhr: abbrechen, bevor etwas geschrieben wird
    if not m.zeilen:
        m.anhaengen("start", start)
    neu = [m.anhaengen("firma", f) for f in aufzunehmen(firmen(m.zeilen), titel or {})]

    grenze = int(konfig["max_abrufe_je_tag"])
    abrufe, in_folge, ende = [], 0, "alle fälligen Firmen abgerufen"
    for cik, symbol in reihenfolge(m.zeilen, m.jetzt(), int(konfig["wiederholen_nach_tagen"])):
        if hoechstens is not None and len(abrufe) >= hoechstens:
            ende = f"Höchstzahl dieses Aufrufs ({hoechstens}) erreicht"
            break
        if abrufe:
            schlafen(float(konfig["fehlerpause_s"] if in_folge else konfig["min_abstand_s"]))
        while (s := ruhe()) > 0:
            schlafen(s)
        t = m.jetzt()
        if zaehler.limit_heute(t):
            ende = "Alpha Vantage hat heute das Limit gemeldet"
            break
        verbraucht = sum(1 for z in m.zeilen if z["art"] == "abruf" and any(
            _gleicher_tag(datetime.fromisoformat(z["eingang_utc"]), t, zone) for zone in (BERLIN, NEW_YORK)))
        if max(zaehler.abrufe_heute(t), verbraucht) >= grenze:             # die Zeilen zählen mit, falls der Zähler verloren ging
            ende = f"Tageskontingent von {grenze} Abrufen erreicht"
            break
        zaehler.eintragen("abrufe", t)                                     # vor dem Abruf: auch ein abgebrochener zählt
        status, grund, anzahl, inhalt = abrufen(sitzung, symbol, schluessel, float(konfig["zeitlimit_s"]))
        eingang = m.jetzt()
        if status == "limit":
            zaehler.eintragen("limit", eingang)
        tag: date = eingang.astimezone(BERLIN).date()
        datei = m.antwort_ablegen(inhalt, symbol, eingang) if inhalt is not None else None
        abrufe.append(m.anhaengen("abruf", {
            "symbol": symbol, "cik": cik, "funktion": FUNKTION, "angefragt_utc": t.isoformat(), "status": status, "grund": grund, "schaetzungen": anzahl,
            "datei": datei, "datei_sha256": nm.sha(inhalt) if inhalt is not None else None, "bytes": len(inhalt) if inhalt is not None else 0,
            "wertung": "probe" if probe or tag < gewertet_ab else "ja"}, eingang))
        if status == "limit":
            ende = "Alpha Vantage hat das Limit gemeldet"
            break
        in_folge = in_folge + 1 if status == "fehler" else 0
        if in_folge >= int(konfig["fehler_in_folge"]):
            ende = f"{in_folge} Fehler in Folge"
            break
    return {"neu": neu, "abrufe": abrufe, "ende": ende, "abgebrochen": in_folge >= int(konfig["fehler_in_folge"])}
