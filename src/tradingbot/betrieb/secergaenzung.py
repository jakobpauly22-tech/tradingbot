"""Ergänzung gemeinsamer Einreichungen aus der XBRL-Instanz (SEC-Lücke A2), Schritt 2 des Umsetzungsplans
(Freigabe Jakob 01.12.2026, docs/BETRIEB.md, Abschnitt „SEC-Lücke bei gemeinsamen Einreichungen“, Unterabschnitt
„Umsetzungsplan“): Kandidatenregel, Abruf über `index.json` und Ablage der Instanzen mit SHA-256.

Noch nicht eingebaut: Ergänzungsdatei, gemischte Sicht, Prüfregel P1/P2 (Schritt 3) und Samstagslauf (Schritt 7).

**Kandidatenregel** (ohne zusätzliche Abrufe; Eingang sind die submissions und die companyfacts derselben CIK):
eine Einreichung der submissions ist Kandidat, wenn
- ihr Formular 10-K, 10-Q, 10-K/A, 10-Q/A oder 10-KT ist und `isXBRL = 1`,
- ihre accn in keinem Fakt der eigenen companyfacts vorkommt (auch nicht teilweise, A10),
- `filed` ab 01.01.2025 (A1; ältere werden nur gezählt) und
- `filed` mindestens 3 Kalendertage vor dem Lauftag (A2, wie `PUFFER_TAGE`; jüngere warten auf den nächsten Lauf).

**Abruf** je Kandidat zwei Anfragen über den `SecClient` (gemeinsame Drossel, 429/5xx mit Pause wiederholt, 403 bricht
ab): `index.json` des Archivordners unter der Mutter-CIK, dann die Instanz. Keine Ergänzung (`ErgaenzungAbgelehnt`,
Meldung), wenn der Ordner nicht genau eine Datei `*_htm.xml` enthält, ihr Name nicht zu `primaryDocument` passt oder die
Datei keine XBRL-Instanz ist (sicher geparst, `daten/xbrl_instanz.py`).

**Ablage** `<SEC-Rohdaten des Betriebs>/instanzen/<accn>.xml.gz` (Bytes wie geliefert, gzip ohne Zeitstempel) und daneben
`<accn>.json` mit URL, Name, Größe, SHA-256 der ungepackten Bytes und Abrufzeit; die JSON-Datei entsteht zuletzt und
macht die Ablage vollständig. Eine abgelegte Instanz ändert sich nie und wird nie neu geladen; beim Lesen wird die SHA
geprüft, eine Abweichung ist ein Fehler, kein Anlass zum Nachladen. Nur im Betriebsmodus (`instanz_wurzel`), in der
Probe nur in der Schicht.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from tradingbot.betrieb.secaktualisierung import PUFFER_TAGE
from tradingbot.daten.abruf import DatenFehler

FORMULARE = ("10-K", "10-Q", "10-K/A", "10-Q/A", "10-KT")
UNTERGRENZE = pd.Timestamp("2025-01-01")       # A1 (Jakob 01.12.2026)
WARTEFRIST_TAGE = PUFFER_TAGE                   # A2 (Jakob 01.12.2026): 3 Kalendertage
XBRL_WURZEL = "{http://www.xbrl.org/2003/instance}xbrl"

_ACCN = re.compile(r"^\d{10}-\d{2}-\d{6}$")
_INSTANZNAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*_htm\.xml$")


class ErgaenzungAbgelehnt(DatenFehler):
    """Die Einreichung wird nicht ergänzt (Ordner, Name oder Inhalt passen nicht); Meldung, kein Abbruch des Laufs."""


# --- Kandidatenregel ----------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Kandidat:
    cik: int
    accn: str
    form: str
    filed: str                  # filingDate der submissions (JJJJ-MM-TT)
    berichtsdatum: str          # reportDate
    primaerdokument: str        # primaryDocument


@dataclass
class Erkennung:
    cik: int
    kandidaten: list = field(default_factory=list)          # werden ergänzt
    vor_untergrenze: list = field(default_factory=list)     # A1: nur gezählt (aus den geladenen Listen)
    in_wartefrist: list = field(default_factory=list)       # A2: Kandidat ab dem nächsten Lauf
    seiten_fehlen: list = field(default_factory=list)       # Zusatzseiten der submissions, die nicht ladbar waren


def accn_der_companyfacts(roh: dict | None) -> frozenset:
    """Alle accn, die in irgendeinem Fakt der companyfacts vorkommen (alle Taxonomien, Begriffe, Einheiten)."""
    if not roh:
        return frozenset()
    return frozenset(f["accn"] for taxonomie in roh.get("facts", {}).values() for begriff in taxonomie.values()
                     for liste in begriff.get("units", {}).values() for f in liste if f.get("accn"))


def _einreichungen(subs: dict, seite_laden, ab: pd.Timestamp, fehlend: list) -> list[dict]:
    """Einreichungen aus `recent` und den Zusatzseiten, die bis `ab` oder später reichen (`filingTo` ≥ ab); jede accn
    einmal. Eine Seite, die `seite_laden` nicht liefert (DatenFehler), steht in `fehlend`."""
    zeilen: dict[str, dict] = {}

    def aufnehmen(seite: dict) -> None:
        spalten = ("accessionNumber", "filingDate", "form", "isXBRL", "reportDate", "primaryDocument")
        werte = [seite.get(s, []) for s in spalten]
        for z in zip(*werte):
            zeilen.setdefault(z[0], dict(zip(spalten, z)))

    aufnehmen(subs.get("filings", {}).get("recent", {}))
    for datei in subs.get("filings", {}).get("files", []):
        if pd.Timestamp(datei.get("filingTo", "1900-01-01")) < ab:
            continue
        if seite_laden is None:
            fehlend.append(datei["name"])
            continue
        try:
            aufnehmen(seite_laden(datei["name"]))
        except DatenFehler as f:
            fehlend.append(f"{datei['name']} ({f})"[:200])
    return list(zeilen.values())


def erkenne_kandidaten(cik: int, subs: dict, companyfacts_accn, lauf_tag, *, seite_laden=None) -> Erkennung:
    """Kandidatenregel (Moduldoku) für eine CIK. `companyfacts_accn`: `accn_der_companyfacts` der companyfacts derselben
    CIK (im Samstagslauf nach deren Aktualisierung). `seite_laden(name)` → Zusatzseite der submissions."""
    erg = Erkennung(cik=int(cik))
    spaetestens = pd.Timestamp(lauf_tag).normalize() - pd.Timedelta(days=WARTEFRIST_TAGE)
    for e in _einreichungen(subs, seite_laden, UNTERGRENZE, erg.seiten_fehlen):
        if e["form"] not in FORMULARE or int(e.get("isXBRL") or 0) != 1 or e["accessionNumber"] in companyfacts_accn:
            continue
        k = Kandidat(cik=int(cik), accn=e["accessionNumber"], form=e["form"], filed=e["filingDate"],
                     berichtsdatum=e.get("reportDate") or "", primaerdokument=e.get("primaryDocument") or "")
        filed = pd.Timestamp(k.filed)
        if filed < UNTERGRENZE:
            erg.vor_untergrenze.append(k)
        elif filed > spaetestens:
            erg.in_wartefrist.append(k)
        else:
            erg.kandidaten.append(k)
    for liste in (erg.kandidaten, erg.vor_untergrenze, erg.in_wartefrist):
        liste.sort(key=lambda k: (k.filed, k.accn))
    return erg


# --- Abruf und Ablage ---------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Instanz:
    cik: int
    accn: str
    name: str
    url: str
    groesse: int
    sha256: str
    abgerufen_um: str
    datei: Path
    neu: bool                   # in diesem Aufruf geladen (False: aus der Ablage)


def instanz_wurzel() -> Path:
    """Ablage der Instanzen im SEC-Cache des Betriebs; außerhalb des Betriebsmodus gesperrt (betriebspfad)."""
    from tradingbot.betrieb.seccache import betriebs_secwurzel

    return betriebs_secwurzel() / "instanzen"


def erwarteter_name(primaerdokument: str) -> str:
    """`dte-20260630.htm` → `dte-20260630_htm.xml` (Namensregel der SEC für die aus Inline-XBRL erzeugte Instanz)."""
    stamm, punkt, endung = primaerdokument.rpartition(".")
    return f"{stamm}_{endung}.xml" if punkt else ""


def instanzname(index: dict, kandidat: Kandidat) -> str:
    """Name der Instanz aus `index.json`: genau eine Datei `*_htm.xml`, gültiger Dateiname, passend zu `primaryDocument`."""
    namen = [e.get("name", "") for e in index.get("directory", {}).get("item", []) if str(e.get("name", "")).endswith("_htm.xml")]
    if len(namen) != 1:
        raise ErgaenzungAbgelehnt(f"{kandidat.accn}: {len(namen)} Dateien *_htm.xml im Archivordner ({', '.join(namen[:5]) or '–'})")
    name = namen[0]
    if not _INSTANZNAME.match(name):
        raise ErgaenzungAbgelehnt(f"{kandidat.accn}: ungültiger Dateiname {name!r}")
    if name != erwarteter_name(kandidat.primaerdokument):
        raise ErgaenzungAbgelehnt(f"{kandidat.accn}: Instanz {name} passt nicht zu primaryDocument {kandidat.primaerdokument!r}")
    return name


def _dateien(wurzel: Path, accn: str) -> tuple[Path, Path]:
    if not _ACCN.match(accn):
        raise ErgaenzungAbgelehnt(f"ungültige accn {accn!r}")
    return wurzel / f"{accn}.xml.gz", wurzel / f"{accn}.json"


def instanz_lesen(accn: str, wurzel: Path | None = None) -> tuple[bytes, dict] | None:
    """(Bytes, Metadaten) einer abgelegten Instanz oder None, wenn sie (vollständig) fehlt. SHA-Abweichung → DatenFehler."""
    from tradingbot.daten.schicht import lesepfad

    xml, meta = _dateien(Path(wurzel or instanz_wurzel()), accn)
    xml, meta = lesepfad(xml), lesepfad(meta)
    if not (xml.exists() and meta.exists()):
        return None
    angaben = json.loads(meta.read_text(encoding="utf-8"))
    daten = gzip.decompress(xml.read_bytes())
    sha = hashlib.sha256(daten).hexdigest()
    if sha != angaben["sha256"] or len(daten) != angaben["groesse"]:
        raise DatenFehler(f"Instanz {accn}: SHA-256 {sha[:12]}… statt {angaben['sha256'][:12]}… – Ablage verändert, "
                          "wird nicht neu geladen")
    return daten, angaben


def _pruefe_inhalt(daten: bytes, kandidat: Kandidat) -> None:
    from tradingbot.daten.xbrl_instanz import InstanzUnsicher, sicher_parsen

    try:
        wurzel = sicher_parsen(daten)
    except (InstanzUnsicher, DatenFehler) as f:
        raise ErgaenzungAbgelehnt(f"{kandidat.accn}: Instanz nicht lesbar ({f})"[:300]) from None
    if wurzel.tag != XBRL_WURZEL:
        raise ErgaenzungAbgelehnt(f"{kandidat.accn}: keine XBRL-Instanz (Wurzel {wurzel.tag[:80]})")


def _atomar(pfad: Path, inhalt: bytes) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    temporaer = pfad.with_name(pfad.name + ".tmp")
    temporaer.write_bytes(inhalt)
    os.replace(temporaer, pfad)


def instanz_holen(client, kandidat: Kandidat, *, wurzel: Path | None = None, jetzt=None) -> Instanz:
    """Instanz eines Kandidaten aus der Ablage oder, wenn sie fehlt, über `index.json` von der SEC (zwei Anfragen) und
    ablegen. Fehler: `ErgaenzungAbgelehnt` (keine Ergänzung, Meldung), `SecGesperrt` (Abbruch), sonst `DatenFehler`."""
    from tradingbot.daten.schicht import schreibpfad
    from tradingbot.daten.sec import SEC_WWW

    wurzel = Path(wurzel or instanz_wurzel())
    xml, meta = _dateien(wurzel, kandidat.accn)
    vorhanden = instanz_lesen(kandidat.accn, wurzel)
    if vorhanden is not None:
        _, a = vorhanden
        return Instanz(cik=a["cik"], accn=a["accn"], name=a["name"], url=a["url"], groesse=a["groesse"], sha256=a["sha256"],
                       abgerufen_um=a["abgerufen_um"], datei=xml, neu=False)
    name = instanzname(client.archiv_index(kandidat.cik, kandidat.accn), kandidat)
    url = f"{SEC_WWW}/Archives/edgar/data/{kandidat.cik}/{kandidat.accn.replace('-', '')}/{name}"
    daten = client.bytes_holen(url)
    _pruefe_inhalt(daten, kandidat)
    zeit = (jetzt or (lambda: datetime.now(timezone.utc)))().isoformat(timespec="seconds")
    angaben = {"cik": kandidat.cik, "accn": kandidat.accn, "form": kandidat.form, "filed": kandidat.filed, "name": name,
               "url": url, "groesse": len(daten), "sha256": hashlib.sha256(daten).hexdigest(), "abgerufen_um": zeit}
    _atomar(schreibpfad(xml), gzip.compress(daten, mtime=0))                 # erst die Instanz,
    _atomar(schreibpfad(meta), json.dumps(angaben, ensure_ascii=False, indent=1).encode("utf-8"))   # dann die Angaben
    return Instanz(cik=kandidat.cik, accn=kandidat.accn, name=name, url=url, groesse=len(daten), sha256=angaben["sha256"],
                   abgerufen_um=zeit, datei=xml, neu=True)
