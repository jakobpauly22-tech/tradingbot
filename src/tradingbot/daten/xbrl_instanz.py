"""Leser für XBRL-Instanzen einzelner SEC-Einreichungen (SEC-Lücke A2, Umsetzungsplan Schritt 1; Festlegung Jakob
25.11.2026, Plan 01.12.2026, docs/BETRIEB.md, Abschnitt „SEC-Lücke bei gemeinsamen Einreichungen“).

Zweck: Seit Juli 2026 führt die SEC die Konzernwerte gemeinsamer Einreichungen unter der CIK eines Mitanmelders; den
companyfacts der Mutter fehlen diese Einreichungen. Der Leser holt die Konzernwerte aus der Instanz (`*_htm.xml`) der
Einreichung selbst und gibt sie im Format von `daten.sec.fakten_tabelle` zurück. Abruf, Ablage und Einbau folgen in
späteren Schritten; dieses Modul liest nur Bytes und rechnet nichts.

Regeln (festgelegt vor dem Code):
- **Vorprüfung der Einreichung:** genau ein `dei:EntityCentralIndexKey` in einem Kontext ohne Dimension, gleich der
  CIK der Firma, und jeder Kontext-Identifier (Schema `http://www.sec.gov/CIK`) gleich dieser CIK. Sonst wird aus der
  Einreichung nichts gelesen (Aufrufer meldet).
- **Konzernkontext je Fakt:** Kontext ohne `segment` und ohne `scenario` (also ohne `LegalEntityAxis` der Mitanmelder
  und ohne andere Achsen), Identifier gleich der CIK.
- **Nur genutzte Begriffe** (`genutzte_begriffe`: alle `konzepte` aus `kennzahlen` in config/fundamental.yaml,
  darunter die Aktienzahlen); Taxonomie über den Namensraum, nicht über das Präfix im Dokument.
- **Werte wie in der Instanz:** keine Skalierung, keine Rundung; Einheiten wie in den companyfacts (`USD`, `shares`,
  `USD/shares` aus `divide`, `pure`); Stichtagswerte nur mit Ende, Zeitraumwerte mit Start und Ende.
- `xsi:nil` und Fakten ohne Einheit werden übersprungen.
- **Doppelte Fakten** (gleicher Begriff, Kontext und Einheit; bei Inline-XBRL üblich), Präzisierung Jakob 01.12.2026
  nach der XBRL-Regel für doppelte Fakten: verträglich, wenn alle Werte auf die kleinste Genauigkeit (`decimals`)
  gerundet gleich sind; dann gilt der genaueste Wert (wie in den companyfacts). Sonst wird der Fakt verworfen und
  gemeldet. Anlass: DTE 10-K Februar 2026, Gewinnrücklage einmal genau (`decimals=-6`) und einmal gerundet aus dem
  Text (`decimals=-8`). Fehlt `decimals`, zählt der Wert als genau (INF).
- `form`, `filed`, `accn` kommen vom Aufrufer (submissions); `fy`/`fp` aus `dei:DocumentFiscalYearFocus` und
  `dei:DocumentFiscalPeriodFocus` im Konzernkontext; `frame` bleibt leer.

Sicherheit (Jakob 01.12.2026): Die Instanzen sind Daten von außen. XBRL-Instanzen haben keine DTD; jedes Dokument mit
`<!DOCTYPE` oder Entity-Deklaration wird vor dem eigentlichen Parsen abgewiesen (`InstanzUnsicher`). Zusätzlich
schützt expat ab 2.4.1 selbst gegen Entity-Expansion (Billion Laughs, quadratische Aufblähung), und ElementTree lädt
keine externen Entitäten oder DTDs. Geprüft mit präparierten Dateien in tests/daten/test_xbrl_instanz.py; Python
3.15.1 mit expat 2.9.0 (01.12.2026), daher keine neue Abhängigkeit (kein defusedxml).
"""
from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from xml.parsers import expat

import pandas as pd

from tradingbot.daten.abruf import DatenFehler

XBRLI = "http://www.xbrl.org/2003/instance"
XSI_NIL = "{http://www.w3.org/2001/XMLSchema-instance}nil"
CIK_SCHEMA = "http://www.sec.gov/CIK"
SPALTEN = ["taxonomie", "konzept", "einheit", "start", "ende", "wert", "filed", "form", "accn", "fy", "fp", "frame"]

# Namensräume → Taxonomie (Jahrgang egal): http://fasb.org/us-gaap/2025, http://xbrl.sec.gov/dei/2025
_TAXONOMIEN = [(re.compile(r"^http://fasb\.org/us-gaap/\d{4}(-\d\d-\d\d)?$"), "us-gaap"),
               (re.compile(r"^http://xbrl\.sec\.gov/dei/\d{4}(-\d\d-\d\d)?$"), "dei")]
_ISO4217 = "http://www.xbrl.org/2003/iso4217"


class InstanzUnsicher(DatenFehler):
    """Die Instanz enthält eine DTD oder Entity-Deklarationen und wird nicht gelesen."""


class _Prologende(Exception):
    pass


def _prolog_pruefen(daten: bytes) -> None:
    """Liest nur den Prolog (bis zum Wurzelelement) mit expat und weist DOCTYPE, Entity-Deklarationen und externe
    Entitäten ab. Kein Abruf, keine Expansion: Die Handler brechen ab, bevor expat etwas auflöst."""
    p = expat.ParserCreate()

    def doctype(*_):
        raise InstanzUnsicher("XBRL-Instanz mit <!DOCTYPE> – nicht gelesen")

    def entity(*_):
        raise InstanzUnsicher("XBRL-Instanz mit Entity-Deklaration – nicht gelesen")

    def extern(*_):
        raise InstanzUnsicher("XBRL-Instanz mit externer Entität – nicht gelesen")

    def wurzel(*_):
        raise _Prologende

    p.StartDoctypeDeclHandler = doctype
    p.EntityDeclHandler = entity
    p.ExternalEntityRefHandler = extern
    p.StartElementHandler = wurzel
    try:
        p.Parse(daten, True)
    except _Prologende:
        return
    except expat.ExpatError as f:
        raise DatenFehler(f"XBRL-Instanz nicht lesbar: {f}") from None


def sicher_parsen(daten: bytes) -> ET.Element:
    """Wurzelelement der Instanz; wirft `InstanzUnsicher` bei DTD/Entitäten, `DatenFehler` bei kaputtem XML."""
    _prolog_pruefen(daten)
    try:
        return ET.fromstring(daten)
    except ET.ParseError as f:
        raise DatenFehler(f"XBRL-Instanz nicht lesbar: {f}") from None


def taxonomie(namensraum: str) -> str | None:
    for muster, name in _TAXONOMIEN:
        if muster.match(namensraum):
            return name
    return None


def genutzte_begriffe(konfig_fundamental: dict) -> frozenset[str]:
    """Alle Begriffe („us-gaap:Assets“ …) aus `kennzahlen.*.konzepte` in config/fundamental.yaml."""
    return frozenset(k for d in konfig_fundamental["kennzahlen"].values() for k in d.get("konzepte", []))


def _qname(text: str) -> tuple[str, str]:
    praefix, _, name = (text or "").strip().rpartition(":")
    return praefix, name


@dataclass
class _Kontext:
    identifier: tuple[str | None, str | None]
    start: str | None
    ende: str | None
    mit_dimension: bool


def _kontexte(wurzel: ET.Element) -> dict[str, _Kontext]:
    ergebnis = {}
    for c in wurzel.iter(f"{{{XBRLI}}}context"):
        ident = c.find(f"{{{XBRLI}}}entity/{{{XBRLI}}}identifier")
        segment = c.find(f"{{{XBRLI}}}entity/{{{XBRLI}}}segment")
        szenario = c.find(f"{{{XBRLI}}}scenario")
        periode = c.find(f"{{{XBRLI}}}period")
        stichtag = periode.findtext(f"{{{XBRLI}}}instant") if periode is not None else None
        start = periode.findtext(f"{{{XBRLI}}}startDate") if periode is not None else None
        ende = stichtag if stichtag is not None else (periode.findtext(f"{{{XBRLI}}}endDate") if periode is not None else None)
        ergebnis[c.get("id")] = _Kontext(
            identifier=(ident.get("scheme") if ident is not None else None, (ident.text or "").strip() if ident is not None else None),
            start=start.strip() if start else None, ende=ende.strip() if ende else None,
            mit_dimension=(segment is not None and len(segment) > 0) or (szenario is not None and len(szenario) > 0))
    return ergebnis


def _einheit_text(element: ET.Element) -> str | None:
    """`USD`, `shares`, `pure` aus einem measure (iso4217 ohne Präfix, xbrli:shares → shares)."""
    if element is None or not (element.text or "").strip():
        return None
    return _qname(element.text)[1]


def _einheiten(wurzel: ET.Element) -> dict[str, str]:
    ergebnis = {}
    for u in wurzel.iter(f"{{{XBRLI}}}unit"):
        teilung = u.find(f"{{{XBRLI}}}divide")
        if teilung is not None:
            oben = [_einheit_text(m) for m in teilung.findall(f"{{{XBRLI}}}unitNumerator/{{{XBRLI}}}measure")]
            unten = [_einheit_text(m) for m in teilung.findall(f"{{{XBRLI}}}unitDenominator/{{{XBRLI}}}measure")]
            if len(oben) == 1 and len(unten) == 1:
                ergebnis[u.get("id")] = f"{oben[0]}/{unten[0]}"
            continue
        masse = [_einheit_text(m) for m in u.findall(f"{{{XBRLI}}}measure")]
        if len(masse) == 1:
            ergebnis[u.get("id")] = masse[0]
    return ergebnis


def _cik_text(cik) -> str:
    return f"{int(cik):010d}"


def _ist_cik(text: str | None, cik) -> bool:
    return bool(text) and text.strip().isdigit() and int(text) == int(cik)


def _fakten_elemente(wurzel: ET.Element):
    """(Taxonomie, Konzept, Element) für alle Fakten der Taxonomien us-gaap und dei (direkte Kinder der Wurzel)."""
    for e in wurzel:
        if not isinstance(e.tag, str) or not e.tag.startswith("{"):
            continue
        ns, _, name = e.tag[1:].partition("}")
        t = taxonomie(ns)
        if t is not None:
            yield t, name, e


def vorpruefung(daten: bytes | ET.Element, cik) -> dict:
    """Prüft, ob die Einreichung der Firma `cik` gehört (Regel oben). Ergebnis:
    {bestanden, text, identifier (Menge der Identifier), ecik_ohne_dimension, mitanmelder [(CIK, Achsen-Member)]}."""
    wurzel = daten if isinstance(daten, ET.Element) else sicher_parsen(daten)
    kontexte = _kontexte(wurzel)
    identifier = sorted({k.identifier for k in kontexte.values()}, key=str)
    ecik_ohne, mitanmelder = [], []
    for t, name, e in _fakten_elemente(wurzel):
        if t != "dei" or name != "EntityCentralIndexKey":
            continue
        k = kontexte.get(e.get("contextRef"))
        wert = (e.text or "").strip()
        if k is not None and not k.mit_dimension:
            ecik_ohne.append(wert)
        else:
            c = next((c for c in wurzel.iter(f"{{{XBRLI}}}context") if c.get("id") == e.get("contextRef")), None)
            member = [(m.text or "").strip() for m in c.iter() if m.get("dimension")] if c is not None else []
            mitanmelder.append((wert, member))
    fehler = []
    if len(ecik_ohne) != 1:
        fehler.append(f"{len(ecik_ohne)} EntityCentralIndexKey ohne Dimension (erwartet 1)")
    elif not _ist_cik(ecik_ohne[0], cik):
        fehler.append(f"EntityCentralIndexKey ohne Dimension = {ecik_ohne[0]}, nicht CIK {_cik_text(cik)}")
    fremd = [i for i in identifier if i[0] != CIK_SCHEMA or not _ist_cik(i[1], cik)]
    if fremd:
        fehler.append(f"Kontext-Identifier ungleich CIK {_cik_text(cik)}: {fremd[:3]}")
    return {"bestanden": not fehler, "text": "; ".join(fehler) or "Konzern = CIK der Firma",
            "identifier": identifier, "ecik_ohne_dimension": ecik_ohne, "mitanmelder": mitanmelder}


def _genauigkeit(decimals: str | None) -> float:
    """`decimals` als Zahl; INF oder fehlend → unendlich (genau)."""
    if decimals is None or decimals.strip().upper() == "INF":
        return math.inf
    return float(int(decimals.strip()))


def _runden(wert: Decimal, genauigkeit: float) -> Decimal:
    """Wert auf `genauigkeit` Nachkommastellen (negativ: Zehnerpotenzen), kaufmännisch (XBRL 2.1, 4.6.7.2)."""
    if math.isinf(genauigkeit):
        return wert
    return wert.quantize(Decimal(1).scaleb(-int(genauigkeit)), rounding=ROUND_HALF_UP)


def doppelte_aufloesen(liste: list[tuple[Decimal, float]]) -> Decimal | None:
    """Wert doppelter Fakten [(Wert, Genauigkeit)]: verträglich, wenn alle auf die kleinste Genauigkeit gerundet gleich
    sind → der genaueste Wert (bei mehreren gleich genauen müssen diese gleich sein); sonst None (verwerfen)."""
    kleinste = min(g for _, g in liste)
    if len({_runden(w, kleinste) for w, _ in liste}) != 1:
        return None
    groesste = max(g for _, g in liste)
    genaueste = {w for w, g in liste if g == groesste}
    return next(iter(genaueste)) if len(genaueste) == 1 else None


@dataclass
class Ergebnis:
    """Fakten im Format von `fakten_tabelle` (leer, wenn die Vorprüfung scheitert) und Meldungen."""
    fakten: pd.DataFrame
    vorpruefung: dict
    meldungen: list[str] = field(default_factory=list)


def _leere_tabelle() -> pd.DataFrame:
    t = pd.DataFrame(columns=SPALTEN)
    for spalte in ("start", "ende", "filed"):
        t[spalte] = pd.to_datetime(t[spalte])
    t["wert"] = pd.to_numeric(t["wert"])
    return t


def fakten_aus_instanz(daten: bytes, cik, begriffe, *, filed, form: str, accn: str) -> Ergebnis:
    """Konzernfakten der genutzten `begriffe` aus der Instanz einer Einreichung der Firma `cik` (Regeln oben)."""
    wurzel = sicher_parsen(daten)
    pruefung = vorpruefung(wurzel, cik)
    if not pruefung["bestanden"]:
        return Ergebnis(_leere_tabelle(), pruefung, [f"{accn}: keine Ergänzung – {pruefung['text']}"])
    kontexte, einheiten = _kontexte(wurzel), _einheiten(wurzel)
    begriffe = frozenset(begriffe)

    def konzern(kontext_id) -> _Kontext | None:
        k = kontexte.get(kontext_id)
        if k is None or k.mit_dimension or k.identifier[0] != CIK_SCHEMA or not _ist_cik(k.identifier[1], cik):
            return None
        return k

    fy = fp = None
    werte: dict[tuple, set] = {}
    meldungen = []
    for t, name, e in _fakten_elemente(wurzel):
        if t == "dei" and name in ("DocumentFiscalYearFocus", "DocumentFiscalPeriodFocus") and konzern(e.get("contextRef")):
            text = (e.text or "").strip()
            if name == "DocumentFiscalYearFocus":
                fy = int(text) if text.isdigit() else None
            else:
                fp = text or None
            continue
        if f"{t}:{name}" not in begriffe or e.get(XSI_NIL) == "true":
            continue
        k = konzern(e.get("contextRef"))
        if k is None or e.get("unitRef") is None:
            continue
        einheit = einheiten.get(e.get("unitRef"))
        if einheit is None:
            meldungen.append(f"{accn}: {t}:{name} mit unbekannter Einheit {e.get('unitRef')} übersprungen")
            continue
        try:
            wert = Decimal((e.text or "").strip())
            genauigkeit = _genauigkeit(e.get("decimals"))
        except (InvalidOperation, ValueError):
            meldungen.append(f"{accn}: {t}:{name} ohne Zahlenwert ({(e.text or '')[:30]!r}) übersprungen")
            continue
        werte.setdefault((t, name, einheit, k.start, k.ende), []).append((wert, genauigkeit))
    zeilen = []
    for (t, name, einheit, start, ende), liste in sorted(werte.items(), key=lambda x: tuple(str(v) for v in x[0])):
        wert = doppelte_aufloesen(liste)
        if wert is None:
            meldungen.append(f"{accn}: {t}:{name} {start or ''}–{ende} widersprüchlich "
                             f"({sorted({str(w) for w, _ in liste})}), verworfen")
            continue
        zeilen.append((t, name, einheit, start, ende, float(wert), filed, form, accn, fy, fp, None))
    if not zeilen:
        return Ergebnis(_leere_tabelle(), pruefung, meldungen)
    tabelle = pd.DataFrame(zeilen, columns=SPALTEN)
    for spalte in ("start", "ende", "filed"):
        tabelle[spalte] = pd.to_datetime(tabelle[spalte])
    tabelle["wert"] = pd.to_numeric(tabelle["wert"], errors="coerce")
    return Ergebnis(tabelle, pruefung, meldungen)


def verkleinern(daten: bytes, begriffe) -> bytes:
    """Verkleinerte Testdatei (tools/sec_instanz_probe.py): alle Fakten der `begriffe` und alle dei-Fakten, mit und ohne
    Dimension, dazu genau die Kontexte und Einheiten, auf die sie verweisen. Präfixe der Namensräume bleiben erhalten."""
    import io

    for ereignis, (praefix, uri) in ET.iterparse(io.BytesIO(daten), events=("start-ns",)):
        if praefix:
            ET.register_namespace(praefix, uri)
    wurzel = sicher_parsen(daten)
    begriffe = frozenset(begriffe)
    behalten = {id(e) for t, name, e in _fakten_elemente(wurzel) if t == "dei" or f"{t}:{name}" in begriffe}
    kontexte = {e.get("contextRef") for e in wurzel if id(e) in behalten}
    einheiten = {e.get("unitRef") for e in wurzel if id(e) in behalten}
    for e in list(wurzel):
        tag = e.tag if isinstance(e.tag, str) else ""
        if tag == f"{{{XBRLI}}}context":
            weg = e.get("id") not in kontexte
        elif tag == f"{{{XBRLI}}}unit":
            weg = e.get("id") not in einheiten
        elif tag.startswith("{http://www.xbrl.org/2003/linkbase}") or tag == f"{{{XBRLI}}}schemaRef":
            weg = False
        else:
            weg = id(e) not in behalten
        if weg:
            wurzel.remove(e)
    return ET.tostring(wurzel, encoding="utf-8", xml_declaration=True)
