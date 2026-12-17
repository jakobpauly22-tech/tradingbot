"""Ergänzung gemeinsamer Einreichungen aus der XBRL-Instanz (SEC-Lücke A2), Schritt 2 des Umsetzungsplans
(Freigabe Jakob 01.12.2026, docs/BETRIEB.md, Abschnitt „SEC-Lücke bei gemeinsamen Einreichungen“, Unterabschnitt
„Umsetzungsplan“): Kandidatenregel, Abruf über `index.json` und Ablage der Instanzen mit SHA-256; Schritt 3
(03.12.2026): Ergänzungsdatei mit Index, gemischte Sicht, Prüfregel P1/P2, Ergänzung einer CIK in einem Zug.

Eingebaut in den Samstagslauf (Schritte 7–9, Jakob 17.12.2026): `betrieb/secergaenzung_lauf.py`. Die gemischte Sicht
ist nur offen, wenn die Freischaltung `ergaenzung/SCHARF.json` „scharf“ sagt (`sicht_offen`); bis dahin Schattenbetrieb.

**Kandidatenregel** (ohne zusätzliche Abrufe; Eingang sind die submissions und die companyfacts aller CIKs der Firma,
`accn_der_firma`; Präzisierung Jakob 01.12.2026):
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
    """Kandidatenregel (Moduldoku) für eine CIK. `companyfacts_accn`: accn der companyfacts aller CIKs der Firma
    (`accn_der_firma`, im Samstagslauf nach deren Aktualisierung). `seite_laden(name)` → Zusatzseite der submissions."""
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


# --- Ergänzungsdatei, gemischte Sicht, Prüfregel P1/P2 (Schritt 3, Jakob 03.12.2026) -------------------------------
# Ablage `<SEC-Rohdaten des Betriebs>/ergaenzung/`: je CIK `CIK##########.json.gz` im Aufbau der companyfacts (A3) mit
# `facts` (nur die genutzten Begriffe, wie `daten/xbrl_instanz.py` sie liest) und `einreichungen` (je accn Quelle
# „XBRL-Instanz“, SHA der Instanz, Abrufzeit, Formular, filed, Stand der Bestätigungen). Dazu `INDEX.json` (CIK → SHA-256
# der ungepackten Datei, accn, Änderungszeit). Gelesen werden nur CIKs aus dem Index; der Index wird zuletzt geschrieben
# und macht eine Ergänzung sichtbar. Der Index ist der einzige feste Lesepfad: im versiegelten Vergleich
# (tools/bewertung_vergleich.py) gilt er als „fehlte bei der Referenz“ (Jakob 03.12.2026).
QUELLE = "XBRL-Instanz"
INDEX_DATEI = "INDEX.json"
UEBERNOMMEN, ALTER_STAND, UNVERAENDERT = "übernommen", "alter Stand", "unverändert"


def ergaenzung_wurzel() -> Path:
    """Ablage der Ergänzung im SEC-Cache des Betriebs; außerhalb des Betriebsmodus gesperrt (betriebspfad)."""
    from tradingbot.betrieb.seccache import betriebs_secwurzel

    return betriebs_secwurzel() / "ergaenzung"


SCHARF_DATEI = "SCHARF.json"


def sichtzustand(wurzel: Path | None = None) -> dict:
    """Inhalt der Freischaltung `ergaenzung/SCHARF.json` (Schritt 9, Jakob 17.12.2026) oder {} (Schatten). Schreibt nur
    der SEC-Lauf (`sicht_schreiben`); er nimmt die Laufsperre des Tageslaufs, beide laufen also nie gleichzeitig."""
    from tradingbot.daten.schicht import lesepfad

    pfad = lesepfad(Path(wurzel or ergaenzung_wurzel()) / SCHARF_DATEI)
    if not pfad.exists():
        return {}
    return dict(json.loads(pfad.read_text(encoding="utf-8")))


def sicht_offen(wurzel: Path | None = None) -> bool:
    """Gemischte Sicht offen (scharf)? Nur laut Freischaltung, nie nach dem Kalender allein (E4, Jakob 17.12.2026)."""
    return sichtzustand(wurzel).get("scharf") is True


def sicht_schreiben(inhalt: dict, wurzel: Path | None = None) -> None:
    """Freischaltung schreiben (atomar; Probe: nur Schicht)."""
    from tradingbot.daten.schicht import schreibpfad

    _atomar(schreibpfad(Path(wurzel or ergaenzung_wurzel()) / SCHARF_DATEI),
            json.dumps(inhalt, ensure_ascii=False, indent=1, default=str).encode("utf-8"))


def _cik_datei(wurzel: Path, cik) -> Path:
    from tradingbot.daten.sec import cik10

    return wurzel / f"CIK{cik10(cik)}.json.gz"


def index_lesen(wurzel: Path | None = None) -> dict:
    """Index der Ergänzung: {CIK10: {sha, accn, geaendert}}; leer, wenn es (noch) keinen gibt."""
    from tradingbot.daten.schicht import lesepfad

    pfad = lesepfad(Path(wurzel or ergaenzung_wurzel()) / INDEX_DATEI)
    if not pfad.exists():
        return {}
    return dict(json.loads(pfad.read_text(encoding="utf-8")).get("ciks") or {})


def ergaenzung_sha(cik, wurzel: Path | None = None) -> str | None:
    """SHA-256 der Ergänzung einer CIK laut Index, oder None (keine Ergänzung)."""
    from tradingbot.daten.sec import cik10

    return (index_lesen(wurzel).get(cik10(cik)) or {}).get("sha")


def ergaenzung_lesen(cik, wurzel: Path | None = None) -> dict | None:
    """Ergänzung einer CIK oder None (nicht im Index). SHA weicht vom Index ab → DatenFehler (Ablage verändert)."""
    from tradingbot.daten.schicht import lesepfad
    from tradingbot.daten.sec import cik10

    wurzel = Path(wurzel or ergaenzung_wurzel())
    eintrag = index_lesen(wurzel).get(cik10(cik))
    if eintrag is None:
        return None
    pfad = lesepfad(_cik_datei(wurzel, cik))
    if not pfad.exists():
        raise DatenFehler(f"Ergänzung CIK {int(cik)}: im Index, Datei fehlt")
    daten = gzip.decompress(pfad.read_bytes())
    sha = hashlib.sha256(daten).hexdigest()
    if sha != eintrag["sha"]:
        raise DatenFehler(f"Ergänzung CIK {int(cik)}: SHA-256 {sha[:12]}… statt {eintrag['sha'][:12]}… laut Index – Ablage verändert")
    return json.loads(daten)


def ergaenzung_schreiben(cik, inhalt: dict, *, wurzel: Path | None = None, jetzt=None) -> str:
    """Datei der CIK schreiben (atomar), danach den Index (macht sie sichtbar). Gibt die SHA-256 zurück. Probe: nur Schicht."""
    from tradingbot.daten.schicht import schreibpfad
    from tradingbot.daten.sec import cik10

    wurzel = Path(wurzel or ergaenzung_wurzel())
    daten = json.dumps(inhalt, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    sha = hashlib.sha256(daten).hexdigest()
    _atomar(schreibpfad(_cik_datei(wurzel, cik)), gzip.compress(daten, mtime=0))
    index = index_lesen(wurzel)
    index[cik10(cik)] = {"sha": sha, "accn": sorted(inhalt.get("einreichungen", {})),
                         "geaendert": (jetzt or (lambda: datetime.now(timezone.utc)))().isoformat(timespec="seconds")}
    _atomar(schreibpfad(wurzel / INDEX_DATEI),
            json.dumps({"ciks": dict(sorted(index.items()))}, ensure_ascii=False, indent=1).encode("utf-8"))
    return sha


def _datum(wert) -> str | None:
    return None if wert is None or pd.isna(wert) else str(pd.Timestamp(wert).date())


def _zahl(wert: float):
    wert = float(wert)
    return int(wert) if wert.is_integer() else wert


def fakten_als_companyfacts(tabelle: pd.DataFrame) -> dict:
    """Zeilen im Format von `fakten_tabelle` → `facts` im Aufbau der companyfacts (A3); Stichtagswerte ohne `start`."""
    facts: dict = {}
    for z in tabelle.itertuples(index=False):
        eintrag = {"end": _datum(z.ende), "val": _zahl(z.wert), "filed": _datum(z.filed), "form": z.form, "accn": z.accn,
                   "fy": None if z.fy is None or pd.isna(z.fy) else int(z.fy), "fp": z.fp, "frame": None}
        if _datum(z.start) is not None:
            eintrag = {"start": _datum(z.start), **eintrag}
        facts.setdefault(z.taxonomie, {}).setdefault(z.konzept, {"units": {}})["units"].setdefault(z.einheit, []).append(eintrag)
    return facts


def gemischt(roh: dict | None, ergaenzung: dict | None, begriffe=None) -> dict | None:
    """Gemischte Sicht (nur Betrieb): companyfacts plus Ergänzung. Für eine accn der Ergänzung gelten deren Zeilen; liefert
    die SEC dieselbe accn später nach, fallen deren Zeilen der genutzten Begriffe (`begriffe`, Standard: alle aus
    config/fundamental.yaml) aus der Sicht und werden nur verglichen (Schritt 7). Übrige Begriffe bleiben unberührt."""
    if not ergaenzung or not ergaenzung.get("einreichungen"):
        return roh
    if begriffe is None:
        from tradingbot.daten.xbrl_instanz import genutzte_begriffe
        from tradingbot.konfiguration import lade_konfiguration

        begriffe = genutzte_begriffe(lade_konfiguration("fundamental"))
    accn = set(ergaenzung["einreichungen"])
    facts: dict = {}
    for taxonomie, konzepte in ((roh or {}).get("facts") or {}).items():
        for konzept, inhalt in konzepte.items():
            ersetzt = f"{taxonomie}:{konzept}" in begriffe
            units = {e: [w for w in werte if not (ersetzt and w.get("accn") in accn)] for e, werte in inhalt.get("units", {}).items()}
            facts.setdefault(taxonomie, {})[konzept] = {**inhalt, "units": units}
    return {**(roh or {}), "facts": _anhaengen(facts, ergaenzung.get("facts", {}))}


def _anhaengen(facts: dict, zusatz: dict) -> dict:
    """`zusatz` (Aufbau der companyfacts) an `facts` anhängen; gibt ein neues dict zurück, die Eingaben bleiben unverändert."""
    aus = {t: {k: {**i, "units": {e: list(w) for e, w in i.get("units", {}).items()}} for k, i in ks.items()} for t, ks in facts.items()}
    for taxonomie, konzepte in zusatz.items():
        for konzept, inhalt in konzepte.items():
            ziel = aus.setdefault(taxonomie, {}).setdefault(konzept, {"units": {}})
            for einheit, werte in inhalt.get("units", {}).items():
                ziel["units"].setdefault(einheit, []).extend(werte)
    return aus


def pruefe_p1(alt: dict | None, neu: dict) -> tuple[bool, str]:
    """P1: Die Ergänzungsdatei wird nur fortgeschrieben – jede bisherige accn mit genau denselben Angaben und Zeilen."""
    if not alt:
        return True, "neu angelegt"
    for accn, angaben in alt.get("einreichungen", {}).items():
        if neu.get("einreichungen", {}).get(accn) != angaben:
            return False, f"bisherige Einreichung {accn} geändert oder entfernt"

    def zeilen(inhalt: dict) -> list:
        return sorted(json.dumps([t, k, e, w], sort_keys=True) for t, ks in inhalt.get("facts", {}).items() for k, i in ks.items()
                      for e, ws in i.get("units", {}).items() for w in ws)

    from collections import Counter

    fehlen = Counter(zeilen(alt)) - Counter(zeilen(neu))
    if fehlen:
        return False, f"{sum(fehlen.values())} bisherige Zeilen der Ergänzung geändert oder entfernt"
    return True, "fortgeschrieben"


def ciks_der_firmen(universum: pd.DataFrame, tag) -> dict[int, frozenset]:
    """Je CIK des Samstagslaufs (`ciks_betrieb`) alle CIKs der Firma(en), zu denen sie gehört: Firma und Vorgänger
    (Präzisierung Jakob 01.12.2026, „eigene companyfacts“ = alle CIKs der Firma)."""
    from tradingbot.daten.universum import mitglieder_am

    aktiv = mitglieder_am(universum, pd.Timestamp(tag))
    gruppen: dict[int, set] = {}
    for _, z in aktiv.iterrows():
        vorgaenger = z["vorgaenger_ciks"]                # Liste oder numpy-Array (Parquet), wie in `ciks_betrieb`
        firma = ({int(z["cik"])} if pd.notna(z["cik"]) else set()) | {int(c) for c in (list(vorgaenger) if vorgaenger is not None else [])}
        for c in firma:
            gruppen.setdefault(c, set()).update(firma)
    return {c: frozenset(g) for c, g in gruppen.items()}


def accn_der_firma(ciks, client) -> frozenset:
    """accn aller Fakten in den gecachten companyfacts aller `ciks` einer Firma (Eingang von `erkenne_kandidaten`)."""
    accn: set = set()
    for c in ciks:
        roh, _ = client.companyfacts_aus_cache(c)
        accn |= accn_der_companyfacts(roh)
    return frozenset(accn)


def _schluessel(taxonomie, konzept, einheit, start, ende) -> tuple:
    """Schlüssel eines Fakts: (Taxonomie, Konzept, Einheit, Start oder „“, Ende) mit Daten als JJJJ-MM-TT."""
    return (taxonomie, konzept, einheit, _datum(start) or "", _datum(ende))


def schluessel_der_companyfacts(roh: dict | None) -> frozenset:
    """Schlüssel aller Fakten der companyfacts (alle Taxonomien, Begriffe, Einheiten, Einreichungen)."""
    if not roh:
        return frozenset()
    return frozenset(_schluessel(t, k, e, f.get("start"), f.get("end")) for t, ks in roh.get("facts", {}).items()
                     for k, i in ks.items() for e, ws in i.get("units", {}).items() for f in ws)


def schluessel_der_firma(ciks, client) -> frozenset:
    """Schlüssel der Fakten in den gecachten companyfacts aller `ciks` einer Firma (Präzisierung P2, Jakob 17.12.2026)."""
    aus: set = set()
    for c in ciks:
        roh, _ = client.companyfacts_aus_cache(c)
        aus |= schluessel_der_companyfacts(roh)
    return frozenset(aus)


def nur_neue_fakten(fakten: pd.DataFrame, vorhanden) -> tuple[pd.DataFrame, int]:
    """Präzisierung P2 (Jakob 17.12.2026, immer angewendet): nur Fakten, deren Schlüssel in keinen companyfacts der
    Firma vorkommt. Gibt (neue Fakten, Zahl der weggelassenen) zurück."""
    if fakten.empty:
        return fakten, 0
    maske = [_schluessel(z.taxonomie, z.konzept, z.einheit, z.start, z.ende) not in vorhanden for z in fakten.itertuples()]
    neu = fakten[maske].reset_index(drop=True)
    return neu, int(len(fakten) - len(neu))


def ergaenze_cik(cik, kandidaten, *, client, roh: dict | None, abgerufen, einreichung, begriffe, jetzt=None,
                 wurzel: Path | None = None, instanzen: Path | None = None, vorhanden=None) -> dict:
    """Alle fehlenden Einreichungen einer CIK in einem Zug ergänzen (Umsetzungsplan, „Prüfregel analog“).

    - `kandidaten`: aus `erkenne_kandidaten`; schon ergänzte accn werden nie neu gelesen (P1).
    - je Kandidat Instanz holen (`instanz_holen`), Konzernfakten lesen (`fakten_aus_instanz`); Ablehnung oder gescheiterte
      Vorprüfung → keine Ergänzung dieser Einreichung, Meldung.
    - P1 (nur fortgeschrieben) und P2: `pruefe_erstmeldungen` auf der gemischten Sicht (companyfacts `roh` plus Ergänzung)
      vorher gegen nachher, Grenze aus dem Abruf der companyfacts (`abgerufen`), Beleg über `einreichung(accn)`.
      Verletzt → Ergänzung dieser CIK nicht übernommen (alter Stand), Meldung.
    - **Präzisierung P2 (Jakob 17.12.2026, immer):** geschrieben werden nur Fakten, deren Schlüssel (Taxonomie, Konzept,
      Einheit, Start, Ende) in keinen companyfacts der Firma vorkommt (`vorhanden`: Schlüssel aller CIKs der Firma,
      `schluessel_der_firma`; ohne Angabe die Schlüssel von `roh`). Vorhandene Erstmeldungen werden so nie geändert,
      auch wenn eine spätere Einreichung mit Vergleichszahlen schon in den companyfacts steht; ein späteres
      Verfügbarkeitsdatum ist vorsichtig und kein Look-ahead. Die weggelassenen Fakten werden je Einreichung gezählt
      (`zeilen_vorhanden`). P1 und P2 bleiben als Sicherung.
    `SecGesperrt` (403) wird durchgereicht. Gibt den Eintrag für STAND.json zurück (`ergaenzung`, `ergaenzt`, `text`,
    `meldungen`)."""
    from copy import deepcopy

    from tradingbot.betrieb.secaktualisierung import grenze_fuer, pruefe_erstmeldungen
    from tradingbot.daten.sec import erstmeldungen, fakten_tabelle
    from tradingbot.daten.xbrl_instanz import fakten_aus_instanz

    jetzt = jetzt or (lambda: datetime.now(timezone.utc))
    vorhanden = schluessel_der_companyfacts(roh) if vorhanden is None else frozenset(vorhanden)
    alt = ergaenzung_lesen(cik, wurzel)
    offen = [k for k in kandidaten if k.accn not in (alt or {}).get("einreichungen", {})]
    meldungen, neue, tabellen = [], {}, []
    for k in offen:
        try:
            inst = instanz_holen(client, k, wurzel=instanzen, jetzt=jetzt)
            daten, _ = instanz_lesen(k.accn, instanzen)
        except ErgaenzungAbgelehnt as f:
            meldungen.append(str(f))
            continue
        erg = fakten_aus_instanz(daten, k.cik, begriffe, filed=k.filed, form=k.form, accn=k.accn)
        meldungen += erg.meldungen
        if not erg.vorpruefung["bestanden"]:
            continue
        if erg.fakten.empty:
            meldungen.append(f"{k.accn}: keine Fakten der genutzten Begriffe – keine Ergänzung")
            continue
        fakten, weggelassen = nur_neue_fakten(erg.fakten, vorhanden)
        if fakten.empty:
            meldungen.append(f"{k.accn}: keine neuen Fakten ({weggelassen} schon in den companyfacts) – keine Ergänzung")
            continue
        tabellen.append(fakten)
        neue[k.accn] = {"quelle": QUELLE, "form": k.form, "filed": k.filed, "instanz": inst.name, "instanz_sha256": inst.sha256,
                        "instanz_abgerufen_um": inst.abgerufen_um, "zeilen": int(len(fakten)), "zeilen_vorhanden": weggelassen,
                        "ergaenzt_um": jetzt().isoformat(timespec="seconds"),
                        "bestaetigung": {"sec_nachlieferung": None, "fsds": None}}
    if not neue:
        return {"ergaenzung": UNVERAENDERT, "ergaenzt": [], "meldungen": meldungen,
                "text": f"{len(offen)} offene Kandidaten, keine Ergänzung" if offen else "keine offenen Kandidaten"}
    basis = deepcopy(alt) if alt else {"cik": int(cik), "facts": {}, "einreichungen": {}}
    neu = {"cik": int(cik), "facts": _anhaengen(basis["facts"], fakten_als_companyfacts(pd.concat(tabellen, ignore_index=True))),
           "einreichungen": {**basis["einreichungen"], **neue}}
    ok1, text1 = pruefe_p1(alt, neu)
    if not ok1:
        return {"ergaenzung": ALTER_STAND, "ergaenzt": [], "meldungen": meldungen, "text": f"P1 verletzt: {text1}"}
    alt_fakten = fakten_tabelle(gemischt(roh, alt, begriffe=begriffe) or {"facts": {}})
    neu_fakten = fakten_tabelle(gemischt(roh, neu, begriffe=begriffe))
    ok2, text2, _, hinweise = pruefe_erstmeldungen(erstmeldungen(alt_fakten), erstmeldungen(neu_fakten), grenze_fuer(abgerufen),
                                                   alt_accn=frozenset(alt_fakten["accn"].dropna()), einreichung=einreichung)
    if not ok2:
        return {"ergaenzung": ALTER_STAND, "ergaenzt": [], "meldungen": meldungen, "text": f"P2 verletzt: {text2}"}
    sha = ergaenzung_schreiben(cik, neu, wurzel=wurzel, jetzt=jetzt)
    return {"ergaenzung": UEBERNOMMEN, "ergaenzt": sorted(neue), "meldungen": meldungen, "sha": sha,
            "text": f"{len(neue)} Einreichungen ergänzt ({', '.join(sorted(neue))}); P2: {text2}"}


def tabellen_neu_bauen(cik, client) -> None:
    """Erstmeldungen und Aktienfakten (Jahr, Quartale) einer CIK offline neu bauen, damit die Bewertung die gemischte
    Sicht liest (sie liest die Tabelle `sec_erstmeldungen` direkt). Nur im Betriebsmodus sinnvoll; im Samstagslauf
    (Schritt 7) nach `ergaenze_cik` mit Ergebnis „übernommen“ aufzurufen."""
    from tradingbot.daten.sec import lade_erstmeldungen
    from tradingbot.engines.fundamental.aktienzahl import lade_aktienfakten

    lade_erstmeldungen(cik, client=client)
    lade_aktienfakten([cik], client=client)                       # Jahr
    lade_aktienfakten([cik], client=client, mit_quartalen=True)   # Quartale (Nachtrag 17.12.2026, Schritt 6: fehlte)
    lade_aktienfakten([cik], mit_quartalen=True)
