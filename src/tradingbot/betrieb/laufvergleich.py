"""Zusätzliche Teile des Protokolls je Lauf (Schritt 2, Freigabe Jakob 23.12.2026; docs/BETRIEB.md, „Protokolldatei je
Lauf“): Meldungen nach Art und Neuheit, geänderte Einstellungen, Bücher mit Änderung seit dem letzten Lauf, Datenstand.

Nur Anzeige aus Laufergebnis, Journal und Vergleichsstand des letzten Laufs. Nichts wird geschätzt: Fehlt ein Kurs oder
ein Vergleich, steht das da, und der Betrag bleibt im Rest.
"""
from __future__ import annotations

import difflib
import json
import re
import threading
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd

from tradingbot import meldung as mld

MAX_STAENDE = 60                                           # so viele frühere Läufe werden höchstens durchsucht
MAX_ZEILEN_DATEI = 200                                     # Änderungen je Einstellungsdatei, der Rest wird gezählt
DIVIDENDEN = {"dividende", "ersatzzahlung", "quellensteuer"}


def _de(x: float | None, stellen: int = 2, vorzeichen: bool = False) -> str:
    if x is None:
        return "–"
    if round(x, stellen) == 0:
        x = 0.0                                            # kein „-0,00“
    t = f"{x:+,.{stellen}f}" if vorzeichen and x else f"{x:,.{stellen}f}"
    return t.replace(",", "§").replace(".", ",").replace("§", ".")


def _genau(betrag: float, kurs: float | None, teiler: float = 1.0, ab: int = 2, bis: int = 8) -> int:
    """Kleinste Zahl Nachkommastellen, mit der `betrag · Kurs / Teiler` aus dem gedruckten Kurs auf den Cent stimmt."""
    if kurs is None:
        return ab
    ziel, s, f = Decimal(f"{betrag * kurs / teiler:.2f}"), Decimal(str(betrag)), Decimal(str(teiler))
    return next((n for n in range(ab, bis)               # nachgerechnet wie von Hand: gedruckter Kurs, kaufmännisch gerundet
                 if (s * Decimal(f"{kurs:.{n}f}") / f).quantize(Decimal("0.01"), ROUND_HALF_UP) == ziel), bis)


def fx_stellen(erg, journal, buecher) -> int:
    """Nachkommastellen für EURUSD (mindestens 4), mit denen jeder USD-Bestand aller Bücher auf den Cent nachrechenbar ist."""
    fx = erg.fx.get("USD")
    if not fx:
        return 4
    werte = [s * erg.kurse_eur[t] * fx for b in buecher for t, s in journal.bestand(b).items() if not t.endswith(".DE") and erg.kurse_eur.get(t)]
    werte += [journal.kasse_je_waehrung(b).get("USD", 0.0) for b in buecher]
    return next((n for n in range(4, 10) if all(f"{w / round(fx, n):.2f}" == f"{w / fx:.2f}" for w in werte)), 10)


def _tag(x) -> str:
    return "–" if x is None else f"{pd.Timestamp(x):%d.%m.%Y}"


# --- Vergleichsstände --------------------------------------------------------------------------------------------------------
def staende(ordner_liste, version: int, ausser: str = "") -> list[dict]:
    """Frühere Vergleichsstände, neuester zuerst, aus dem ersten Ordner, der welche hat (Probe: erst die echten Läufe).
    Unlesbare oder ältere Formate werden übergangen."""
    for ordner in ordner_liste:
        aus = []
        for p in sorted(Path(ordner).glob("*.json"), reverse=True)[:MAX_STAENDE]:
            if p.stem == ausser:
                continue
            try:
                s = json.loads(p.read_text(encoding="utf-8"))
                if s.get("version") == version:
                    aus.append(s | {"ordner": str(ordner)})
            except (OSError, ValueError, AttributeError):
                continue
        if aus:
            return aus
    return []


def bezeichnung(stand: dict) -> str:
    return f"{str(stand.get('lauf', 'Lauf')).split(',')[0]} vom {datetime.fromisoformat(stand['beginn']):%d.%m.%Y %H:%M}"


# --- Zusammenfassung -----------------------------------------------------------------------------------------------------------
def alle_meldungen(erg) -> list[str]:
    """Meldungen des Laufs samt Sofortmeldungen, Datenbefunden und Störung der Risiko-Übersicht, jede einmal."""
    aus = list(erg.meldungen)
    if erg.gestoppt:
        aus.append(mld.fehler(erg.gestoppt))
    aus += [m if mld.art(m) != mld.UNKLAR else mld.hinweis(m) for m in erg.sofort]
    for b, befunde in erg.befunde.items():                 # gleicher Befund mehrerer Titel in einer Zeile, alle Titel genannt
        je_text: dict[str, list[str]] = {}
        for x in befunde:
            titel, trenner, rest = x.partition(": ")
            je_text.setdefault(rest if trenner and " " not in titel else x, []).append(titel if trenner and " " not in titel else "")
        aus += [mld.hinweis(f"Datenprüfung {b}, keine Vorschläge: {text}" + (f" ({len(t)} Titel: {', '.join(t)})" if t[0] else ""))
                for text, t in je_text.items()]
    aus += [m for m in erg.risiko if mld.art(m) == mld.FEHLER]
    einmal: dict[str, str] = {}
    for m in aus:
        einmal.setdefault(str(m), m)
    return list(einmal.values())


# Reihenfolge zählt: Tage, Uhrzeiten, Kennungen, Titel (Großbuchstaben, auch mit Ziffern), übrige Zahlen
_TEILE = re.compile(
    r"(?P<tag>(?<!\d)\d{4}-\d{2}(?:-\d{2})?(?![\d])|(?<!\d)\d{1,2}\.(?:0?[1-9]|1[0-2])\.(?:\d{4})?(?!\d))"
    r"|(?P<zeit>(?<!\d)\d{1,2}:\d{2}(?::\d{2})?)"
    r"|(?P<kennung>(?<![\d.,])\d{6,}(?!\w|[.,]\d)|(?:(?<=Conid )|(?<=CIK )|(?<=Beleg )|(?<=Order ))\d+)"
    r"|(?P<titel>(?<![\w.])[0-9ÄÖÜ]*[A-Z][A-Z0-9ÄÖÜ]*(?:[.-][A-Z]{1,3})?(?!\w))"
    r"|(?P<zahl>(?:(?<!\w)[-+−])?\d+(?:[.,]\d+)*(?!\w))")


def _zerlegt(text: str) -> tuple[str, frozenset, list[re.Match]]:
    """(Wortlaut ohne Titel, Tage und Zahlen; Titel und Tage; laufende Zahlen). Listen fallen zu einem Platzhalter zusammen."""
    teile = list(_TEILE.finditer(text))
    rumpf = re.sub(r"[§#](?:[\s,;:()+·…–-]*[§#])*", "§", _TEILE.sub(lambda m: "#" if m.lastgroup in ("zeit", "zahl") else "§", text))
    return (rumpf, frozenset(m.group() for m in teile if m.lastgroup not in ("zeit", "zahl")),
            [m for m in teile if m.lastgroup in ("zeit", "zahl")])


def eintrag(m: str) -> list:
    """Meldung für den Vergleichsstand: [Art, Text, Thema, betroffene Titel und Tage]."""
    return [mld.art(m), str(m).strip(), getattr(m, "thema", ""), list(getattr(m, "betrifft", ()))]


def _unterschied(alt: str, neu: str) -> str:
    """Alter und neuer Wert der geänderten Zahlen; passt der Aufbau nicht zusammen, der ganze frühere Wortlaut."""
    a, b = _zerlegt(alt)[2], _zerlegt(neu)[2]
    if len(a) != len(b) or _TEILE.sub(lambda m: m.group() if m.lastgroup not in ("zeit", "zahl") else "#", alt) != \
            _TEILE.sub(lambda m: m.group() if m.lastgroup not in ("zeit", "zahl") else "#", neu):
        return f"vorher: {alt}"
    aus = []
    for x, y in zip(a, b):
        if x.group() != y.group():
            davor, danach = neu[:y.start()].split()[-1:], neu[y.end():].split()[:1]
            aus.append(" ".join([w.strip("(),;:") for w in davor] + [f"{x.group()} → {y.group()}"] + [w.strip("(),;:") for w in danach]).strip())
    return "; ".join(aus)


def vergleiche(text: str, thema: str, betrifft, frueher: list[list], heute=()) -> tuple[str, str]:
    """(„neu“ | „gleich“ | „wert“, Unterschied) gegen die Meldungen des letzten Laufs (Jakob 23.12.2026).

    Maßgeblich sind Art der Meldung (Wortlaut ohne Titel, Tage und Zahlen, oder `thema`) und die betroffenen Titel und Tage.
    Kommt ein Titel oder Tag dazu, ist die Meldung neu. Ändert sich nur eine Zahl oder fällt ein Titel weg: „wert“.
    `heute`: was alle Zeilen desselben Themas in diesem Lauf betreffen; nur was dort fehlt, ist entfallen."""
    alle = [(list(e) + ["", []])[1:4] for e in frueher]
    if thema:                                                # Paare Titel/Tag stehen einzeln fest, auch über mehrere Zeilen
        gleiche = [(t, set(bt)) for t, th, bt in alle if th == thema]
        bekannt = set().union(*(bt for _, bt in gleiche))
        if not betrifft or not set(betrifft) <= bekannt:
            return "neu", ""
        weg = sorted(bekannt - set(betrifft) - set(heute))
        return ("wert", "entfallen: " + ", ".join(weg)) if weg else ("gleich", "")
    if any(text == t and set(betrifft) <= set(bt) for t, _, bt in alle):
        return "gleich", ""
    rumpf, titel, _ = _zerlegt(text)
    for t, th, bt in alle:
        rumpf_alt, titel_alt, _ = _zerlegt(t)
        gekuerzt = "…" in text and not betrifft              # gekürzte Liste ohne vollständige Angabe: nie als bekannt werten
        if not th and rumpf == rumpf_alt and titel | set(betrifft) <= titel_alt | set(bt) and not gekuerzt:
            return "wert", _unterschied(t, text)
    return "neu", ""


def zusammenfassung(meldungen, aktionen, letzter: dict | None, sauber=lambda t: t) -> list[str]:
    """Fehler, neue Hinweise und nicht Eingeordnetes oben, darunter Hinweise mit geändertem Wert und ganz unveränderte; nichts
    fällt weg. `aktionen`: (Uhrzeit, Meldung)."""
    frueher = (letzter or {}).get("meldungen", [])
    je: dict[str, list[str]] = {mld.FEHLER: [], mld.HINWEIS: [], mld.UNKLAR: [], "wert": [], "alt": []}
    infos, je_thema = 0, {}
    for m in meldungen:
        if getattr(m, "thema", ""):
            je_thema.setdefault(m.thema, set()).update(m.betrifft)
    for m in meldungen:
        art, text = mld.art(m), sauber(str(m)).strip()
        if art in (mld.INFO, mld.OK):
            infos += 1
            continue
        stand, unterschied = vergleiche(text, getattr(m, "thema", ""), getattr(m, "betrifft", ()), frueher,
                                         je_thema.get(getattr(m, "thema", ""), ()))
        if stand == "wert" and getattr(m, "abgleich", False):    # Abweichung zu IBKR: geänderter Betrag oder Bestand ist immer neu
            stand = "neu"
        if art == mld.FEHLER:
            je[art].append(text + {"neu": "", "gleich": " (auch im letzten Lauf)"}.get(stand, f" (auch im letzten Lauf, Wert geändert: {unterschied})"))
        else:
            je[{"neu": art, "gleich": "alt", "wert": "wert"}[stand]].append(
                text + (" [unklar]" if art == mld.UNKLAR and stand != "neu" else "") + (f" [{unterschied}]" if stand == "wert" else ""))
    for zeit, m in aktionen:
        art = mld.art(m)
        if art in (mld.INFO, mld.OK):
            infos += 1
        else:
            je[art].append(f"{zeit} {sauber(str(m))}")
    z = []
    for titel, art in (("Fehler", mld.FEHLER), ("Neue Hinweise", mld.HINWEIS), ("Unklar (Art noch nicht festgelegt, bitte ansehen)", mld.UNKLAR),
                       ("Hinweise, unverändert, Wert geändert [alt → neu]", "wert"), ("Hinweise, unverändert seit dem letzten Lauf", "alt")):
        z += [f"{titel}: {len(je[art]) or 'keine'}"] + [f"  - {t}" for t in je[art]]
    z.append(f"Infos und bestandene Prüfungen: {infos} (vollständig unten)")
    return z


# --- Einstellungen ------------------------------------------------------------------------------------------------------------
def einstellungen_geaendert(letzter: dict | None, jetzt: dict[str, str], inhalte: dict[str, str], alt_lesen) -> list[str]:
    """Unterschiede der Dateien in config/ zum letzten Lauf. `alt_lesen(summe)`: abgelegter früherer Inhalt oder None."""
    if letzter is None:
        return ["erster Lauf mit Vergleich, ab dem nächsten Lauf stehen hier die Änderungen"]
    alt, z = letzter.get("einstellungen") or {}, []
    for name in sorted(set(alt) | set(jetzt)):
        if alt.get(name) == jetzt.get(name):
            continue
        if name not in alt or name not in jetzt:
            z.append(f"{name}: {'neu' if name not in alt else 'entfernt'}")
            continue
        vorher = alt_lesen(alt[name])
        if vorher is None:
            z.append(f"{name}: geändert, der frühere Inhalt ist nicht abgelegt")
            continue
        d = [x.rstrip() for x in difflib.unified_diff(vorher.splitlines(), inhalte[name].splitlines(), n=0, lineterm="")][2:]
        d = [f"  {x[0]} {x[1:].strip()}" for x in d if x[0] in "+-" and x[1:].strip()]
        z += [f"{name}: geändert"] + (d[:MAX_ZEILEN_DATEI] or ["  nur Leerzeichen oder Leerzeilen"])
        if len(d) > MAX_ZEILEN_DATEI:
            z.append(f"  … {len(d) - MAX_ZEILEN_DATEI} weitere Zeilen, siehe git diff")
    return z or ["keine"]


# --- Bücher --------------------------------------------------------------------------------------------------------------------
def aenderung(journal, buch: str, alt: dict, alt_fx: dict, neu: dict, neu_fx: dict) -> tuple[dict[str, float], float, list[str]]:
    """Änderung des Buchwerts zwischen zwei Ständen in EUR, zerlegt; gibt (Teile, Rest, Gründe für den Rest) zurück.

    Buchwert = Σ_w Kasse_w / f_w + Σ_t Stück_t · K_t / f_w, mit K = Schlusskurs in der Handelswährung, f_w = Einheiten der
    Währung je 1 EUR (0 = letzter Lauf, 1 = heute) und den Ausführungen e (r = ±1, s Stück, Preis P):

        Kurs       = Σ_t s_0 · (K_1 − K_0) / f_1
        Handel     = Σ_e r · s · (K_1 − P) / f_1                   (Ausführungspreis gegen heutigen Schluss)
        Währung    = (Σ_t s_0 · K_0 + Kasse_0) · (1/f_1 − 1/f_0)   plus Tausch gegen den heutigen Devisenkurs
        Gebühren, Dividenden, sonstige Buchungen = neue Buchungen / f_1

    Ist ein Titel ganz verkauft, gibt es kein K_1: Dann zählt die Bewegung bis zum Verkaufspreis als Kurs, Handel ist 0. Die
    Summe ist algebraisch genau die Änderung des Buchwerts. Was sich nicht zuordnen lässt (fehlender Kurs, Stückzahl
    ohne Ausführung geändert, nachträglich berichtigte Buchung, vorläufiger Anspruch), bleibt als Rest stehen.
    Quelle der Bewertung: `Journal.kasse_je_waehrung` und `kasse_bewertet` (Befund 1, 25.11.2026)."""
    f0, f1 = {"EUR": 1.0, **alt_fx}, {"EUR": 1.0, **neu_fx}
    teile = dict.fromkeys(("Kurs", "Handel", "Gebühren", "Dividenden", "Währung", "Sonstige Buchungen"), 0.0)
    gruende: list[str] = []

    def neue(tabelle, spalte, schluessel):
        zeilen = [dict(z) for z in journal.db.execute(f"SELECT * FROM {tabelle} WHERE buch=?", (buch,))]
        bekannt = set(alt[schluessel])
        if bekannt - {z[spalte] for z in zeilen}:
            gruende.append("frühere Buchung nachträglich ersetzt")
        return [z for z in zeilen if z[spalte] not in bekannt]
    je_titel: dict[str, list[tuple[float, float]]] = {}
    waehrung = {t: p["waehrung"] for t, p in {**alt["positionen"], **neu["positionen"]}.items()}
    for a in neue("ausfuehrungen", "exec_id", "ausfuehrungen"):
        w = a["waehrung"] or "EUR"
        waehrung.setdefault(a["ticker"], w)
        je_titel.setdefault(a["ticker"], []).append((a["richtung"] * a["stueck"], a["preis"] if a["preis"] is not None else a["preis_eur"]))
        gw = a["gebuehr_waehrung"] or "EUR"
        teile["Gebühren"] -= (a["gebuehr"] if a["gebuehr"] is not None and gw != "EUR" else a["gebuehr_eur"]) / f1[gw]
    for t in sorted(set(alt["positionen"]) | set(neu["positionen"]) | set(je_titel)):
        p0, p1, handel = alt["positionen"].get(t, {}), neu["positionen"].get(t, {}), je_titel.get(t, [])
        s0, s1, k0, k1, w = p0.get("stueck", 0.0), p1.get("stueck", 0.0), p0.get("kurs"), p1.get("kurs"), waehrung[t]
        if abs(s0 + sum(s for s, _ in handel) - s1) > 1e-6:
            gruende.append(f"{t}: Stückzahl ohne Ausführung geändert (Kapitalmaßnahme oder Berichtigung)")
            continue
        if (s0 and k0 is None) or (s1 and k1 is None) or w not in f0 or w not in f1:
            gruende.append(f"{t}: Kurs fehlt {'im letzten Lauf' if s0 and k0 is None else 'heute'}")
            continue
        if s1:
            teile["Kurs"] += s0 * (k1 - (k0 or 0.0)) / f1[w] if s0 else 0.0
            teile["Handel"] += sum(s * (k1 - p) for s, p in handel) / f1[w]
        else:
            teile["Kurs"] += (-sum(s * p for s, p in handel) - s0 * (k0 or 0.0)) / f1[w]
        teile["Währung"] += s0 * (k0 or 0.0) * (1 / f1[w] - 1 / f0[w])
    for w, b in alt["kasse"].items():
        if w in f0 and w in f1:
            teile["Währung"] += b * (1 / f1[w] - 1 / f0[w])
        elif abs(b) > 1e-9:
            gruende.append(f"Kasse {w}: Devisenkurs fehlt")
    for z in neue("tausche", "exec_id", "tausche"):
        teile["Währung"] += z["betrag_nach"] / f1[z["nach"]] - z["betrag_von"] / f1[z["von"]]
        gw = z["gebuehr_ibkr_waehrung"] if z["gebuehr_ibkr"] is not None else "EUR"
        teile["Gebühren"] -= z["gebuehr_ibkr"] / f1[gw] if gw and gw != "EUR" else z["gebuehr_eur"]
    for z in neue("kassenbuchungen", "beleg_id", "kassenbuchungen"):
        teile["Dividenden" if z["art"] in DIVIDENDEN else "Sonstige Buchungen"] += z["betrag"] / f1[z["waehrung"]]
    if set(neu["massnahmen"]) - set(alt["massnahmen"]):
        gruende.append("Kapitalmaßnahme gebucht")
    return teile, neu["buchwert"] - alt["buchwert"] - sum(teile.values()), list(dict.fromkeys(gruende))


def grund_ohne_vorschlag(erg, journal, buch: str) -> str:
    """Warum das Buch heute keinen Vorschlag hat, nur aus vorhandenen Angaben (Laufergebnis, Journal, Kalender); die
    Signalberechnung bleibt unberührt. Was der Lauf nicht festhält, wird so benannt."""
    from tradingbot.betrieb import buchstopp
    from tradingbot.betrieb.buecher import erster_handelstag_im_monat, quartalsstichtag

    def naechster(tag, bedingung):
        d = pd.Timestamp(tag) + pd.Timedelta(days=1)
        while not bedingung(d):
            d += pd.Timedelta(days=1)
        return _tag(d)
    if erg.gestoppt:
        return "ganzer Lauf gestoppt, siehe oben"
    gest = buchstopp.gestoppt(journal)
    if buch in gest:
        return buchstopp.kurz(buch, gest[buch])
    if befunde := erg.befunde.get(buch):
        return f"Datenprüfung nicht bestanden, {len(befunde)} Befund{'' if len(befunde) == 1 else 'e'} (siehe Zusammenfassung)"
    if buch.startswith("fundamental"):
        for m in erg.meldungen:
            if m.startswith(f"{buch}: ") and m.endswith(", 0 Vorschläge"):
                return m[len(buch) + 2:-len(", 0 Vorschläge")]
            if m.startswith("Fundamental-Bewertung gesperrt") and buch in m:
                return "Fundamental-Bewertung gesperrt, siehe Fehler oben"
    unterwegs = sorted({z["ticker"] for z in journal.unterwegs(buch)})
    if unterwegs:
        return f"Order unterwegs für {', '.join(unterwegs)}"
    if buch.startswith("fundamental"):
        return f"kein Quartalsstichtag; Umschichtung erst mit dem Schluss vom {naechster(erg.nyse, quartalsstichtag)}"
    if buch == "real":
        from tradingbot.betrieb.tageslauf import kasse_frei
        return f"freie Kasse {_de(kasse_frei(journal, buch, erg.fx)[0])} € reicht nicht für ein weiteres Stück zum Limit samt Gebühr"
    if buch == "regime":
        r = erg.regime
        if r.get("risiko_aus") is None:
            return "noch keine Monatsbewertung"
        haelt = journal.bestand(buch).get(r["ticker"], 0.0) > 0
        lage = "Bestand passt zum Zustand" if haelt != bool(r["risiko_aus"]) else "freie Kasse reicht nicht für ein Stück"
        return f"Risiko {'aus' if r['risiko_aus'] else 'an'} (Bewertung {r['monat']}), {lage}; nächste Bewertung am {_tag(r['naechste_bewertung'])}"
    z = journal.zustand(buch).get("nach") or {}
    ohne_order = sorted(t for t, p in (z.get("positionen") or {}).items()
                        if p.get("kauf_tag") is None and p.get("signal_tag") == str(erg.xetra)[:10] and journal.bestand(buch).get(t, 0) <= 0)
    text = f"am Schluss vom {_tag(erg.xetra)} kein Ausstieg ausgelöst, "
    text += (f"Einstiegssignal {', '.join(ohne_order)} ohne Order (Kasse, ganze Stücke oder 1-%-Regel)" if ohne_order else "kein neuer Einstieg")
    if buch == "momentum":
        text += f"; nächste Monatsprüfung am {naechster(erg.xetra, lambda d: erster_handelstag_im_monat('xetra', d))}"
        if offen := z.get("monatspruefung_offen"):
            text += f", noch offen für {', '.join(sorted(offen))}"
    return text


def alter_buchwert(journal, buch: str) -> str | None:
    """Letzter gespeicherter Buchwert mit Datum; gespeichert wird nur, wenn alle Schlusskurse des Laufs da waren."""
    werte = journal.buchwerte(buch)
    if not len(werte):
        return None
    tag = _tag(werte.index[-1])
    text = f"ALT, nicht aktuell: letzter vollständiger Buchwert {_de(float(werte.iloc[-1]))} €, Stand {tag}"
    if any(not t.endswith(".DE") for t in journal.bestand(buch)):
        # Der Buchwert trägt den Xetra-Tag; der US-Tag steht im Ereignis des Laufs, der ihn gespeichert hat
        us = {m.group(1) for (x,) in journal.db.execute("SELECT text FROM ereignisse WHERE art='tageslauf'") if f"'{buch}'" not in x
              and (m := re.search(rf"Xetra {re.escape(tag)}, NYSE (\d\d\.\d\d\.\d{{4}})", x))}
        text += f" (US-Schlusskurse vom {us.pop()})" if len(us) == 1 else ""
    return text


def buch_zeilen(erg, journal, buch: str, technik: bool, neu: dict, frueher: list[dict], stellen_fx: int = 4) -> list[str]:
    """Ein Buch: Kasse je Währung, jede Position, Summe gegen Buchwert, Änderung seit dem letzten bewerteten Lauf."""
    from tradingbot.betrieb.ansicht import positionen_je_buch

    wert = neu["buchwert"]
    z = [f"== {buch}: " + (f"Buchwert {_de(wert)} €" if wert is not None else "heute kein Buchwert") + " =="]
    if wert is None and (alt_text := alter_buchwert(journal, buch)):
        z.append(f"  {alt_text}")
    if not any(bv.vorschlag.buch == buch for bv, _ in erg.vorschlaege):
        try:
            z.append(f"  Kein Vorschlag: {grund_ohne_vorschlag(erg, journal, buch)}")
        except Exception as f:  # noqa: BLE001 – der Grund ist nur Zusatz
            z.append(f"  Kein Vorschlag: Grund nicht bestimmbar ({type(f).__name__})")
    fx = {"EUR": 1.0} | {w: round(x, stellen_fx) for w, x in erg.fx.items()}
    z.append("  Kasse: " + ", ".join(f"{w} {_de(b)}" for w, b in sorted(neu["kasse"].items()))
             + (f"; umgerechnet mit EURUSD {_de(fx['USD'], stellen_fx)}" if "USD" in fx and "USD" in neu["kasse"] else ""))
    positionen = positionen_je_buch(journal, buch, erg, technik=technik)
    if positionen:
        z.append(f"  {'Titel':<10}{'Stück':>7}{'Kurs':>12}      {'vom':<11}{'Wert EUR':>11}{'Einstand gesamt EUR':>21}{'G/V':>9}{'Stop':>10}{'Abstand':>9}  Name")
    for p in positionen:
        boerse = erg.xetra if p.ticker.endswith(".DE") else erg.nyse
        da = p.kurs_eur is not None
        kurs, kurstag = (p.kurs, _tag(boerse)) if da else (erg.letzte_schluesse.get(p.ticker), _tag(erg.kursstand.get(p.ticker)))
        abstand = None if p.stop is None or not p.kurs_eur else 1 - p.stop / p.kurs_eur
        z.append(f"  {p.ticker:<10}{_de(p.stueck, 0 if float(p.stueck).is_integer() else 4):>7}{_de(kurs, _genau(p.stueck, kurs, fx.get(p.waehrung, 1.0))):>12} {p.waehrung:<4} {kurstag:<11}"
                 f"{_de(p.wert_eur):>11}{_de(p.einstand_eur):>21}{'–' if p.gv_proz is None else _de(100 * p.gv_proz, 1, True) + ' %':>9}{_de(p.stop):>10}{'–' if abstand is None else _de(100 * abstand, 1) + ' %':>9}"
                 f"  {p.name}" + ("" if da else " (alter Kurs, nicht bewertet)"))
    try:
        summe = journal.kasse_bewertet(buch, erg.fx) + sum(p.wert_eur for p in positionen)
    except (TypeError, ValueError):
        fehlt = sum(p.wert_eur is None for p in positionen)
        z.append(f"  Summe: nicht berechenbar, {fehlt} von {len(positionen)} Titeln ohne Schluss vom Bewertungstag" if fehlt else
                 "  Summe: nicht berechenbar, Devisenkurs fehlt")
    else:
        z.append(f"  Summe Kasse und Positionen: {_de(summe)} €"
                 + ("" if wert is None else f", Unterschied zum Buchwert {_de(summe - wert)} €"
                    + (" (z. B. vorläufiger Anspruch aus einer Abspaltung)" if abs(summe - wert) >= 0.01 else "")))
    alt = next((s for s in frueher if (s["buecher"].get(buch) or {}).get("buchwert") is not None), None)
    if alt is None:
        z.append("  Änderung: " + ("noch kein früherer Lauf mit Buchwert abgelegt" if frueher else "erster Lauf mit Vergleich"))
    elif wert is None:
        z.append("  Änderung: heute nicht berechenbar")
    else:
        a = alt["buecher"][buch]
        teile, rest, gruende = aenderung(journal, buch, a, alt["fx"], neu, erg.fx)
        z.append(f"  Änderung seit {bezeichnung(alt)}: {_de(wert - a['buchwert'], vorzeichen=True)} €")
        z.append("    " + ", ".join(f"{n} {_de(b, vorzeichen=True)}" for n, b in teile.items() if n != "Sonstige Buchungen" or abs(b) >= 0.005))
        if abs(rest) >= 0.005 or gruende:
            z.append(f"    Rest, nicht trennbar: {_de(rest, vorzeichen=True)}" + f" ({'; '.join(gruende) or 'keine Ursache erkannt, z. B. nachträglich berichtigte Gebühr'})")
    return z


# --- Datenstand -----------------------------------------------------------------------------------------------------------------
def _letzte_zeile(pfad: Path) -> str:
    with pfad.open("rb") as f:
        f.seek(max(0, pfad.stat().st_size - 4096))
        return f.read().decode("utf-8", errors="replace").strip().splitlines()[-1]


def _sicherung(ziel: Path | None, zeitgrenze_s: float = 2.0) -> str:
    """Zeitpunkt der letzten täglichen Sicherung am Ziel; in einem eigenen Thread, damit ein hängendes Laufwerk nichts aufhält."""
    if ziel is None:
        return "Ziel nicht eingerichtet (JOURNAL_BACKUP_DIR)"
    aus = {}

    def lesen():
        try:
            from tradingbot.betrieb.datensicherung import ORDNER, Ablage
            v = Ablage(ziel / ORDNER).verzeichnisse("taeglich")
            aus["text"] = f"{datetime.fromtimestamp(v[-1].stat().st_mtime):%d.%m.%Y %H:%M}, {len(v)} Stände am Ziel" if v else "noch keine"
        except Exception as f:  # noqa: BLE001
            aus["text"] = f"nicht lesbar ({type(f).__name__})"
    t = threading.Thread(target=lesen, daemon=True)
    t.start()
    t.join(zeitgrenze_s)
    return aus.get("text", "Ziel antwortet nicht")


def datenstand(erg, journal, betrieb: dict, ordner: Path | None, sicherungsziel: Path | None, heute: date,
               stellen_fx: int = 4) -> list[str]:
    """Letzter Kurs je Quelle, Lücken, SEC-Stand, Alpha Vantage, letzte Datensicherung, Flex-Token, Wächter."""
    from tradingbot.daten.schicht import lesepfad

    z: list[str] = []

    def zeile(name, f):
        try:
            z.append(f"{name}: {f()}")
        except FileNotFoundError:
            z.append(f"{name}: keine Datei")
        except Exception as e:  # noqa: BLE001 – eine Quelle darf die anderen nicht verdecken
            z.append(f"{name}: nicht lesbar ({type(e).__name__})")

    def kurse(titel, erwartet):
        def text():
            if not titel:
                return "heute nichts geladen"
            aelter = sorted(t for t, d in titel.items() if erwartet is not None and pd.Timestamp(d) < pd.Timestamp(erwartet))
            return (f"{len(titel)} Reihen, neuester Schluss {_tag(max(titel.values()))}, erwartet {_tag(erwartet)}"
                    + (f"; älter: {', '.join(f'{t} ({_tag(titel[t])})' for t in aelter)}" if aelter else ""))
        return text
    stand = erg.kursstand
    zeile("Kurse Xetra (Yahoo)", kurse({t: d for t, d in stand.items() if t.endswith(".DE")}, erg.xetra))
    zeile("Kurse US (Yahoo)", kurse({t: d for t, d in stand.items() if not t.endswith(".DE") and "=" not in t}, erg.nyse))
    zeile("Devisen EURUSD (Yahoo)", lambda: (f"{_de(erg.fx['USD'], stellen_fx)}, " if erg.fx.get("USD") else "kein Tageskurs, letzter ")
          + f"vom {_tag(stand.get('EURUSD=X'))}")

    def luecken():
        from tradingbot.betrieb.kursluecken import ZUSTAND
        offen = journal.zustand(ZUSTAND).get("offen") or []
        return "keine offen" if not offen else f"{len(offen)} offen: " + ", ".join(f"{t} {_tag(d)}" for t, d in offen)
    zeile("Kurslücken", luecken)

    def aus_betrieb(relativ):
        if ordner is None:
            raise FileNotFoundError(relativ)
        return lesepfad(Path(ordner) / relativ)

    def sec():
        s = json.loads(aus_betrieb("cache/sec/STAND.json").read_text(encoding="utf-8"))
        return (f"letzter erfolgreicher Lauf {datetime.fromisoformat(s['letzter_erfolg']):%d.%m.%Y %H:%M}" if s.get("letzter_erfolg")
                else "noch kein erfolgreicher Lauf") + ("" if s.get("erfolgreich") else "; letzter Lauf nicht erfolgreich")
    zeile("SEC-Daten", sec)

    def alpha():
        m = json.loads(_letzte_zeile(aus_betrieb("alphavantage/messung.jsonl")))
        return (f"letzter Abruf {datetime.fromisoformat(m['zeit']):%d.%m.%Y %H:%M} ({m['ticker']}), neuester Tag dort {_tag(m['letzter_tag'])}, "
                f"Schluss vom Abruftag {'da' if m['schluss_da'] else 'noch nicht da'}")
    zeile("Alpha Vantage (Gegenprobe Xetra)", alpha)
    zeile("Letzte Datensicherung (täglich)", lambda: _sicherung(sicherungsziel))

    def token():
        bis = pd.Timestamp(str(betrieb["flex"]["token_gueltig_bis"])).date()
        return f"gültig bis {_tag(bis)} (noch {(bis - heute).days} Tage, laut config/betrieb.yaml)"
    zeile("Flex-Token", token)
    zeile("Wächter (22:25, letzte Prüfung)", lambda: _letzte_zeile(aus_betrieb("waechter.log")).replace("T", " ", 1))
    return z
