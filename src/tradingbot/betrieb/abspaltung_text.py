"""Erweiterte Texterkennung für Abspaltungen (Jakob 22.12.2026, docs/ABSPALTUNGEN.md, Abschnitte 11 und 12): Verhältnis und
Kürzel der Tochter aus den SEC-Meldungen, für Vorwarnung (S5), vorläufigen Anspruch (G1) und Prognose-Universum. Die alte
Erkennung in `abspaltung_anspruch.py` dient nur noch dem Vergleich (tools/abspaltungen_texterkennung_vergleich.py).

Neu gegenüber der alten Erkennung:
- **ADS:** „0.36 DS Smith ADSs for every share of …“. Nennt eine Meldung oder ein Ereignis ADS und Stammaktien, gelten die ADS
  (in den USA gehandelt); Verhältnisse in Stammaktien werden nicht umgerechnet.
- **Ordinary Shares:** „one ordinary share of X for every ten ordinary shares of Y“, „… for every Flex ordinary share“.
- **Bruchteil einer Aktie:** „one-third (1/3) of one share of X for every one share of Y“ = 1/3 (die alte Erkennung liest 1).
- **Kürzel per Erscheinen:** Nasdaq-Kürzel mit fünf Buchstaben und V am Ende (AXMVV, FLEXV) stehen für den Handel per Erscheinen
  bzw. ohne Anspruch und zählen nicht.
- **Art des Verhältnisses:** „erwartet“, wenn der Satz bis zum Verhältnis expected, approximately, estimated, anticipated oder
  assumed nennt, sonst „endgültig“; „definitive/final distribution ratio“ im Satz ist immer endgültig.
- **Einheit des Kurses:** Nennt eine Meldung ADS oder American Depositary Receipts, ist der US-Kurs der Tochter ein ADS-Kurs, sonst ein Stammaktien-Kurs.
  Verhältnis und Kurs müssen dieselbe Einheit haben (`einheit_passt`), sonst kein Anspruch und kein Eintrag.
"""
from __future__ import annotations

import re

from tradingbot.betrieb.abspaltung_anspruch import _ZAHL, MEHRERE, SYMBOL, VERHAELTNIS, _zahl

ERWARTET, ENDGUELTIG = "erwartet", "endgültig"
ADS, AKTIE = "ADS", "Aktie"
ABWEICHUNG_MAX = 0.05            # endgültig gegen erwartet: darüber gehört es eher zu einem anderen Vorgang → unklar

_KLAMMER = r"(?:\(\s*\d+(?:\.\d+)?\s*\)\s+)?"
_ADS = r"(?:ADSs?|American\s+Deposit[ao]ry\s+Shares?)"
_NENNER = r"\s+for\s+(?:every|each)\s+(?:" + _ZAHL + r"\s+" + _KLAMMER + r")?(?:issued\s+and\s+)?(?:outstanding\s+)?"
_EMPFAENGER = r"(?:shares?\b|common\b|(?:[\w&’'-]+\s+){0,3}?ordinary\s+shares?\b)"
_LUECKE = r"(?:(?!\bshares?\b)[^.;]){0,150}?"
WEIT = [re.compile(_ZAHL + r"\s+" + _KLAMMER + r"(?:whole\s+)?(?:(?:ordinary\s+)?shares?|(?P<ads>" + _ADS + r"))\s+of\s+" + _LUECKE + _NENNER + _EMPFAENGER, re.I),
        re.compile(_ZAHL + r"\s+" + _KLAMMER + r"(?:(?!for\b|of\b|shares?\b)[\w&’'.-]+\s+){0,4}?(?:ordinary\s+shares?|(?P<ads>" + _ADS + r"))"
                   + _NENNER + _EMPFAENGER, re.I)]
BRUCHTEIL = re.compile(r"\b(one-half|one-third|one-quarter|one-fourth)\s+(?:\(\s*\d+\s*/?\s*\d+\s*\)\s+)?of\s+$", re.I)
GEGENWERT = re.compile(r"\brepresent(?:s|ing)?\s+$", re.I)           # „each ADS representing 5 ordinary shares“ ist kein Verhältnis
SATZANFANG = re.compile(r"(?<!\bInc)(?<!\bCorp)(?<!\bCo)(?<!\bLtd)(?<!\bBros)(?<!\bNo)(?<!\bp\.m)(?<!\ba\.m)(?<!\bDec)(?<!\bJan)[.;]\s+(?=[A-Z])")
IST_ERWARTET = re.compile(r"\bexpect(?:s|ed)?\b|\bapproximately\b|\bestimated?\b|\banticipate[sd]?\b|\bassum(?:ed|ing)\b", re.I)
IST_ENDGUELTIG = re.compile(r"\b(?:definitive|final)\s+(?:distribution\s+)?ratios?\b", re.I)
# „ADR“ allein zählt nicht: bei Hotels die „average daily rate“ (WYN 2018)
NENNT_ADS = re.compile(r"\bADSs?\b|\bAmerican\s+Deposit[ao]ry\s+(?:Shares?|Receipts?)\b", re.I)
PER_ERSCHEINEN = re.compile(r"^[A-Z]{4}V$")


def _text(text: str) -> str:
    return " ".join(re.sub(r"&#x[0-9a-f]+;", " ", str(text or ""), flags=re.I).split())


def verhaeltnisse(text: str) -> list[dict]:
    """Alle genannten Verhältnisse: {wert (Tochterstücke je Mutteraktie), einheit, art}, jede Kombination einmal. Leer bei zwei
    Töchtern in einem Satz (`MEHRERE`, wie die alte Erkennung)."""
    text = _text(text)
    if MEHRERE.search(text):
        return []
    aus = []
    for muster in (VERHAELTNIS, *WEIT):
        for m in muster.finditer(text):
            davor = text[max(0, m.start() - 400):m.start()]
            if GEGENWERT.search(davor):
                continue
            bruch = BRUCHTEIL.search(davor)
            wert = _zahl(m.group(1)) * (_zahl(bruch.group(1)) if bruch else 1.0) / _zahl(m.groups()[-1])
            satz = SATZANFANG.split(davor)[-1]
            art = ENDGUELTIG if IST_ENDGUELTIG.search(satz) or not IST_ERWARTET.search(satz) else ERWARTET
            v = {"wert": round(wert, 9), "einheit": ADS if m.groupdict().get("ads") else AKTIE, "art": art}
            if wert > 0 and v not in aus:
                aus.append(v)
    return aus


def auswaehlen(liste: list[dict]) -> tuple[dict | None, dict | None]:
    """(geltendes, erwartetes) Verhältnis aus allen Nennungen. ADS vor Stammaktien; endgültig ersetzt erwartet. None, wenn keins
    da ist, mehrere endgültige bzw. (ohne endgültiges) mehrere erwartete verschieden sind oder das endgültige um mehr als 5 %
    vom erwarteten abweicht. Das ersetzte erwartete wird nur mitgegeben, wenn es eindeutig ist."""
    if any(v["einheit"] == ADS for v in liste):
        liste = [v for v in liste if v["einheit"] == ADS]
    je = {art: [v for v in liste if v["art"] == art] for art in (ENDGUELTIG, ERWARTET)}
    eindeutig = {art: x[-1] if len({v["wert"] for v in x}) == 1 else None for art, x in je.items()}
    if not je[ENDGUELTIG]:
        return eindeutig[ERWARTET], eindeutig[ERWARTET]
    g, e = eindeutig[ENDGUELTIG], eindeutig[ERWARTET]
    if g is None or (je[ERWARTET] and all(abs(g["wert"] / v["wert"] - 1) > ABWEICHUNG_MAX for v in je[ERWARTET])):
        return None, e
    return g, e


def symbol(text: str, mutter: str) -> str | None:
    """Börsenkürzel der Tochter; das der Mutter und Kürzel per Erscheinen zählen nicht; None bei keinem oder mehreren."""
    werte = {m.group(1) for m in SYMBOL.finditer(_text(text))} - {mutter, mutter.replace("-", ".")}
    werte = {w for w in werte if not PER_ERSCHEINEN.match(w)}
    return werte.pop() if len(werte) == 1 else None


def angaben(text: str, mutter: str) -> dict:
    """Felder einer Meldung: geltendes Verhältnis mit Einheit und Art (sonst None), Kürzel der Tochter und Einheit ihres US-Kurses."""
    v = auswaehlen(verhaeltnisse(text))[0] or {}
    return {"verhaeltnis": v.get("wert"), "verhaeltnis_einheit": v.get("einheit"), "verhaeltnis_art": v.get("art"),
            "tochter_symbol": symbol(text, mutter), "kurs_einheit": ADS if NENNT_ADS.search(_text(text)) else AKTIE}


def zusammenfassen(eintraege: list[dict]) -> dict:
    """Angaben aller Meldungen zu einer Abspaltung: {verhaeltnis, erwartet} je {wert, einheit, art, quelle} oder None,
    `symbole` (Menge) und `kurs_einheit` (ADS, sobald eine Meldung ADS nennt; None ohne jede Angabe, z. B. alte Einträge)."""
    v = [{"wert": float(e["verhaeltnis"]), "einheit": e.get("verhaeltnis_einheit"), "art": e.get("verhaeltnis_art") or ERWARTET,
          "quelle": f"{e['schluessel']} vom {e['filed']}"} for e in eintraege if e.get("verhaeltnis")]
    gilt, erwartet = auswaehlen(v)
    einheiten = {e["kurs_einheit"] for e in eintraege if e.get("kurs_einheit")}
    return {"verhaeltnis": gilt, "erwartet": erwartet, "genannt": sorted({x["wert"] for x in v}),
            "symbole": {e["tochter_symbol"] for e in eintraege if e.get("tochter_symbol")},
            "kurs_einheit": ADS if ADS in einheiten else AKTIE if einheiten else None}


def einheit_passt(verhaeltnis: dict | None, kurs_einheit: str | None) -> bool:
    """ADS-Verhältnis nur mit ADS-Kurs, Stammaktien-Verhältnis nur mit Stammaktien-Kurs; Unbekanntes passt nie."""
    return bool(verhaeltnis) and verhaeltnis.get("einheit") in (ADS, AKTIE) and verhaeltnis["einheit"] == kurs_einheit


def einheit_text(verhaeltnis: dict, kurs_einheit: str | None) -> str:
    return f"Verhältnis in {verhaeltnis.get('einheit') or 'unbekannter Einheit'}, Kurs der Tochter in {kurs_einheit or 'unbekannter Einheit'}"
