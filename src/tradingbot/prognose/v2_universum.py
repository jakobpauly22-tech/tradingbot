"""Universum von Prognose Version 2: mittelgroße US-Firmen je Monatsstichtag (docs/PROGNOSE.md, Nachtrag 23.12.2026 (2)).

Nur damals bekanntes Wissen: Bestand des iShares Russell 1000 ETF aus der letzten SEC-Meldung mit Meldedatum vor dem Stichtag.
Dieses Modul enthält nur die Regeln (ohne Netz); Abruf und Zählung macht tools/prognose_v2_universum.py. Kurse, Renditen und Merkmale
kommen hier nicht vor; der Fondswert dient nur dem Rang."""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as et
from datetime import date

import pandas as pd

from tradingbot.betrieb.kalender import ist_handelstag
from tradingbot.daten.universum import name_normalisieren

NS = {"n": "http://www.sec.gov/edgar/nport"}
_LEER = re.compile(r"[\s\u00a0\u2000-\u200f\u202f\u2060\ufeff]+")
_GATTUNG = re.compile(r"\b(?:class|cl|series|ser) [a-z]\b|\b(?:nvs|sbi|adr|npv|common stock|new|lp units?)\b")
_FUSSNOTE = re.compile(r"(?:\s*\([a-z]\)(?:\s*,?\s*\([a-z]\))*|[a-j](?:,[a-j])*)$")
_UMBRUCH = re.compile(r"(?i)(?:class [a-z]|nvs\b|international inc|inc\.|series [a-z]|siriusxm)")


class MeldungUnlesbar(ValueError):
    """Bestandsliste nicht gefunden oder Summe passt nicht."""


# --- Meldungen lesen ----------------------------------------------------------------------------------------------------------
def nport_lesen(inhalt: bytes) -> tuple[date, pd.DataFrame]:
    """N-PORT (XML): Berichtsstichtag und Aktienpositionen (name, wert, cusip)."""
    r = et.fromstring(inhalt)
    zeilen = [{"name": s.findtext("n:name", "", NS).strip(), "titel": s.findtext("n:title", "", NS).strip(),
               "wert": float(s.findtext("n:valUSD", "0", NS)), "cusip": s.findtext("n:cusip", "", NS).strip()}
              for s in r.iter(f"{{{NS['n']}}}invstOrSec") if s.findtext("n:assetCat", "", NS) == "EC"]
    return date.fromisoformat(r.findtext(".//n:repPdDate", namespaces=NS)), pd.DataFrame(zeilen)


def _zeilen(text: str) -> list[str]:
    t = re.sub(r"[\r\n]+", " ", text)
    t = re.sub(r"(?i)</tr>|</(?:p|div|h\d)>|<br[^>]*>", "\n", t)
    t = re.sub(r"(?i)</td>", "\t", t)
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    aus = []
    for z in t.split("\n"):
        felder = [f for f in (_LEER.sub(" ", x).strip() for x in z.split("\t")) if f and f not in ("$", "%", "|")]
        if felder:
            aus.append("\t".join(felder))
    return aus


def _zahlen(felder: list[str]) -> list[float] | None:
    """Alle Felder als Zahlen, sonst None."""
    aus = []
    for f in felder:
        f = f.replace("$", "").strip()
        if not f:
            continue
        if not re.fullmatch(r"\d{1,3}(?:,\d{3})*", f):
            return None
        aus.append(float(f.replace(",", "")))
    return aus


def bestandsliste_lesen(text: str, fonds: str = "russell 1000 etf", mindestens: int = 900) -> pd.DataFrame:
    """N-Q, N-CSR und N-CSRS (HTML): vollständige Bestandsliste des Fonds (name, wert).

    Berichte können vorn nur eine Kurzfassung enthalten („Other securities“), die volle Liste steht dann im Anhang (Item 6). Genommen
    wird die erste Liste mit mindestens `mindestens` Positionen. Prüfung: Summe der Positionen = gedruckte Summe der Aktien."""
    z = _zeilen(text)
    kopf = re.compile(r"(?i)ishares.{0,3}\s*" + re.escape(fonds))
    for a, x in enumerate(z):
        if not kopf.fullmatch(x) or not any(re.match(r"(?i)common stocks", y) for y in z[a:a + 14]):
            continue
        e = next((m for m in range(a, len(z)) if re.match(r"(?i)total common stocks", z[m])), None)
        if e is None:
            break
        positionen, name = [], None
        for y in z[a:e]:
            felder = y.split("\t")
            zahlen = _zahlen(felder)
            if zahlen is not None:
                if len(zahlen) == 2 and name:
                    positionen.append((name, zahlen[1]))
                name = None
            elif name and len(felder) == 1 and (name.endswith(",") or _UMBRUCH.match(y)):
                name = f"{name} {y}"                              # Name in eine zweite Zeile umbrochen
            else:
                rest = _zahlen(felder[1:]) if len(felder) > 1 else None
                if rest and len(rest) == 2:
                    positionen.append((felder[0], rest[1]))
                    name = None
                else:
                    name = felder[0]
        if len(positionen) < mindestens:
            continue
        summen = [s for y in z[e:e + 4] for s in (_zahlen(y.split("\t")) or []) if s > 1e6]
        ist = sum(w for _, w in positionen)
        if not summen or abs(ist - summen[0]) > 1000:
            raise MeldungUnlesbar(f"Summe der {len(positionen)} Positionen passt nicht zur gedruckten Summe")
        return pd.DataFrame(positionen, columns=["name", "wert"])
    raise MeldungUnlesbar("keine vollständige Bestandsliste gefunden")


# --- Namen ------------------------------------------------------------------------------------------------------------------------
def namensschluessel(name: str) -> str:
    """Vergleichsschlüssel: Rechtsform, Gattung und Leerzeichen entfernt."""
    n = re.sub(r"[/\\][A-Za-z. ]{2,14}(?:[/\\]|$|(?=,))", " ", name)              # Zusätze wie /DE/, \\DE\\, /The, /United States
    n = re.sub(r"(?i)public limited company", "plc", re.sub(r"(?i)\bintl\b", "international", n))
    k = _GATTUNG.sub(" ", _LEER.sub(" ", re.sub(r"[^a-z0-9 ]", " ", n.lower().replace("(the)", " ").replace("&", " and ").replace("'", "").replace("’", "").replace(".", ""))))
    return name_normalisieren(k).replace(" ", "")


def ohne_fussnote(name: str) -> str:
    """„U.S. Cellular Corp.a,b“ → „U.S. Cellular Corp.“; nur als zweiter Versuch, da auch echte Endbuchstaben fallen könnten."""
    if re.search(r"(?i)\binc$", name):
        return name
    return _FUSSNOTE.sub("", name).strip()


# --- Regeln ------------------------------------------------------------------------------------------------------------------------
def stichtage(erster: date, letzter: date) -> list[date]:
    """Erster NYSE-Handelstag jedes Monats von `erster` bis `letzter`."""
    aus = []
    for m in pd.period_range(erster, letzter, freq="M"):
        aus.append(next(d.date() for d in pd.date_range(m.start_time, m.end_time) if ist_handelstag("nyse", d.date())))
    return aus


def letzte_meldung(meldungen: pd.DataFrame, stichtag: date) -> pd.Series:
    """Jüngste Meldung (nach Berichtsstichtag) mit Meldedatum vor dem Stichtag."""
    bekannt = meldungen[meldungen["gemeldet"] < stichtag]
    if bekannt.empty:
        raise ValueError("keine Meldung vor dem Stichtag")
    return bekannt.sort_values(["stand", "gemeldet"]).iloc[-1]


def raenge(bestand: pd.DataFrame) -> pd.Series:
    """Rang je Firma (Spalte `firma`) nach der Summe ihrer Gattungen, 1 = größte; Gleichstand nach Firmenschlüssel."""
    s = bestand.groupby("firma")["wert"].sum().reset_index().sort_values(["wert", "firma"], ascending=[False, True])
    return pd.Series(range(1, len(s) + 1), index=s["firma"].to_numpy())


def band(bisher: set, rang: pd.Series, aufnahme: int, verbleib: int) -> set:
    """Rangspanne mit Puffer: neu ab `aufnahme`, wer dabei ist, bleibt bis `verbleib`."""
    return {f for f, r in rang.items() if r >= aufnahme or (f in bisher and r >= verbleib)}


def sp500_bis(intervalle: pd.DataFrame, beginn, stichtag=None, nachfolger: dict[int, int] | None = None) -> set[int]:
    """CIKs (mit Vorgängern), die an einem Tag von `beginn` bis `stichtag` im S&P 500 waren (von ≤ Tag < bis); ohne Stichtag: jemals ab Beginn.
    `nachfolger` {alte CIK: neue CIK}: Eine umgegründete Firma behält ihre S&P-500-Vergangenheit."""
    b = pd.Timestamp(beginn)
    t = intervalle[intervalle["bis"].isna() | (intervalle["bis"] > b)]
    if stichtag is not None:
        t = t[t["von"].isna() | (t["von"] <= pd.Timestamp(stichtag))]
    aus = {int(c) for c in t["cik"].dropna()}
    if "vorgaenger_ciks" in t:
        aus |= {int(c) for v in t["vorgaenger_ciks"] if v is not None and not isinstance(v, float) for c in list(v)}
    return {(nachfolger or {}).get(c, c) for c in aus}
