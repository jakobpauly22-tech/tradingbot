"""Zusätzliche Teile des Protokolls je Lauf (Schritt 2, Freigabe Jakob 23.12.2026; docs/BETRIEB.md, „Protokolldatei je
Lauf“): Meldungen nach Art und Neuheit, geänderte Einstellungen, Bücher mit Änderung seit dem letzten Lauf, Datenstand.

Nur Anzeige aus Laufergebnis, Journal und Vergleichsstand des letzten Laufs. Nichts wird geschätzt: Fehlt ein Kurs oder
ein Vergleich, steht das da, und der Betrag bleibt im Rest.
"""
from __future__ import annotations

import difflib
import json
import threading
from datetime import date, datetime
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


def zusammenfassung(meldungen, aktionen, letzter: dict | None, sauber=lambda t: t) -> list[str]:
    """Fehler, neue Hinweise und nicht Eingeordnetes oben, unveränderte darunter; nichts fällt weg. `aktionen`: (Uhrzeit, Meldung)."""
    frueher = {t for _, t in (letzter or {}).get("meldungen", [])}
    je: dict[str, list[str]] = {mld.FEHLER: [], mld.HINWEIS: [], mld.UNKLAR: [], "alt": []}
    infos = 0
    for m in meldungen:
        art, text = mld.art(m), sauber(str(m)).strip()
        if art in (mld.INFO, mld.OK):
            infos += 1
        elif art == mld.FEHLER:
            je[art].append(text + (" (auch im letzten Lauf)" if text in frueher else ""))
        else:
            je["alt" if text in frueher else art].append(text + (" [unklar]" if art == mld.UNKLAR and text in frueher else ""))
    for zeit, m in aktionen:
        art = mld.art(m)
        if art in (mld.INFO, mld.OK):
            infos += 1
        else:
            je[art].append(f"{zeit} {sauber(str(m))}")
    z = []
    for titel, art in (("Fehler", mld.FEHLER), ("Neue Hinweise", mld.HINWEIS), ("Unklar (Art noch nicht festgelegt, bitte ansehen)", mld.UNKLAR),
                       ("Hinweise, unverändert seit dem letzten Lauf", "alt")):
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


def buch_zeilen(erg, journal, buch: str, technik: bool, neu: dict, frueher: list[dict]) -> list[str]:
    """Ein Buch: Kasse je Währung, jede Position, Summe gegen Buchwert, Änderung seit dem letzten bewerteten Lauf."""
    from tradingbot.betrieb.ansicht import positionen_je_buch

    wert = neu["buchwert"]
    z = [f"== {buch}: " + (f"Buchwert {_de(wert)} €" if wert is not None else "heute kein Buchwert") + " =="]
    z.append("  Kasse: " + ", ".join(f"{w} {_de(b)}" for w, b in sorted(neu["kasse"].items())))
    positionen = positionen_je_buch(journal, buch, erg, technik=technik)
    if positionen:
        z.append(f"  {'Titel':<10}{'Stück':>7}{'Kurs':>12}      {'vom':<11}{'Wert EUR':>11}{'Einstand':>11}{'Stop':>10}{'Abstand':>9}  Name")
    for p in positionen:
        boerse = erg.xetra if p.ticker.endswith(".DE") else erg.nyse
        da = p.kurs_eur is not None
        kurs, kurstag = (p.kurs, _tag(boerse)) if da else (erg.letzte_schluesse.get(p.ticker), _tag(erg.kursstand.get(p.ticker)))
        abstand = None if p.stop is None or not p.kurs_eur else 1 - p.stop / p.kurs_eur
        z.append(f"  {p.ticker:<10}{_de(p.stueck, 0 if float(p.stueck).is_integer() else 4):>7}{_de(kurs):>12} {p.waehrung:<4} {kurstag:<11}"
                 f"{_de(p.wert_eur):>11}{_de(p.einstand_eur):>11}{_de(p.stop):>10}{'–' if abstand is None else _de(100 * abstand, 1) + ' %':>9}"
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
        z.append(f"  Änderung: heute nicht berechenbar; letzter Buchwert {_de(alt['buecher'][buch]['buchwert'])} € ({bezeichnung(alt)})")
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


def datenstand(erg, journal, betrieb: dict, ordner: Path | None, sicherungsziel: Path | None, heute: date) -> list[str]:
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
    zeile("Devisen EURUSD (Yahoo)", lambda: (f"{_de(erg.fx['USD'], 4)}, " if erg.fx.get("USD") else "kein Tageskurs, letzter ")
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
