"""Prüft Bot-Anhang-Dateien (Schema 1.1 und 1.2) aus dem Briefing-Archiv.

Format 1.2 (Freigabe Jakob 23.12.2026): docs/NEWS.md, Abschnitt 2.11. Für 1.1 gelten die Regeln unverändert.

Aufruf: python tools/pruefe_bot_anhang.py <Datei oder Ordner> [...]
Beendet sich mit Code 1, wenn eine Datei Fehler enthält.
"""
import datetime as dt
import json
import pathlib
import re
import sys

ENUM = {
    "region": {"USA", "Eurozone", "Deutschland", "UK", "China", "Japan", "Schwellenländer", "Welt"},
    "ereignistyp": {"Earnings", "M&A", "Zinsentscheid", "Konjunkturdaten", "Regulierung", "Politik", "Rohstoffe", "Sonstiges"},
    "richtung": {"positiv", "negativ", "neutral"},
    "wirkungsdauer": {"Tage", "Wochen", "Monate"},
}
FELDER_NACHRICHT = ["titel", "anlage", "ticker", "region", "ereignistyp", "richtung", "staerke",
                    "wirkungsdauer", "quelle", "quellen", "block_id", "item_key", "story_id"]
VERSIONEN = ("1.1", "1.2")
EREIGNISTYP_1_2 = {"Earnings", "Prognoseänderung", "M&A", "Analystenurteil", "Rating", "Führung", "Rechtsstreit", "Kapitalmaßnahme", "Produkt",
                   "Zinsentscheid", "Konjunkturdaten", "Regulierung", "Politik", "Rohstoffe", "Sonstiges"}
ENUM_1_2 = {
    "art": {"Ereignis", "Kursbewegung", "Meinung"},
    "boerse": {"US", "DE", "UK", "FR", "CH", "NL", "IT", "ES", "JP", "HK", "CN", "KR", "TW", "IN", "CA", "AU", "Andere", None},
    "neuheit": {"neu", "Fortsetzung"},
    "ueberraschung": {"besser", "schlechter", "wie erwartet", None},
}
FELDER_NACHRICHT_1_2 = ["art", "firma", "boerse", "neuheit", "zuerst_block", "ueberraschung", "erwartung"]
ERWARTUNG_MAX = 120
FORTSETZUNG_TAGE = 7
FELDER_TERMIN = ["datum", "ereignis", "region", "bedeutung"]
DATUM = re.compile(r"^\d{4}-\d{2}-\d{2}$")
BLOCK_ID = re.compile(r"^(\d{4}-\d{2}-\d{2})_\d{4}$")
ITEM_KEY = re.compile(r"^(s\d+-i\d+(-b\d+)?|e\d+)(-d\d+)?$")   # -dN: von der Übernahme eindeutig gemachte Dublette


def _ist_text(x):
    return isinstance(x, str) and bool(x.strip())


def _pruefe_meldung_1_2(n, bloecke, tag):
    """Fehler einer Meldung in den Feldern, die es erst ab 1.2 gibt; je Eintrag der Text nach `nachrichten[i]`."""
    fehlt = [k for k in FELDER_NACHRICHT_1_2 if k not in n]
    if fehlt:
        return [f": Feld {k} fehlt" for k in fehlt]
    fehler = [f".{k} = {n[k]!r}" for k, erlaubt in ENUM_1_2.items() if n[k] not in erlaubt]
    for k in ("firma", "ticker", "erwartung"):
        if n.get(k) is not None and not _ist_text(n[k]):
            fehler.append(f".{k} ist weder Text noch null")
    if n.get("ticker") is not None and (n["firma"] is None or n["boerse"] is None):
        fehler.append(": ticker gesetzt, aber firma oder boerse fehlt")
    if n["firma"] is None and (n.get("ticker") is not None or n["boerse"] is not None):
        fehler.append(": firma ist null, dann müssen ticker und boerse null sein")
    block = BLOCK_ID.match(str(n["zuerst_block"]))
    if n["neuheit"] == "neu" and n["zuerst_block"] not in bloecke:
        fehler.append(".zuerst_block nicht in bloecke, obwohl neuheit neu ist")
    if n["neuheit"] == "Fortsetzung" and not (block and 1 <= (tag - dt.date.fromisoformat(block[1])).days <= FORTSETZUNG_TAGE):
        fehler.append(f".zuerst_block {n['zuerst_block']!r} liegt nicht in den {FORTSETZUNG_TAGE} Tagen davor, obwohl neuheit Fortsetzung ist")
    if (n["ueberraschung"] is None) != (n["erwartung"] is None):
        fehler.append(": ueberraschung und erwartung müssen beide gesetzt oder beide null sein")
    if isinstance(n["erwartung"], str) and len(n["erwartung"]) > ERWARTUNG_MAX:
        fehler.append(f".erwartung hat {len(n['erwartung'])} Zeichen, erlaubt sind {ERWARTUNG_MAX}")
    return fehler


def pruefe(d):
    fehler = []
    for k in ["schema_version", "datum", "erstellt_um", "bloecke", "nachrichten", "makro_kalender"]:
        if k not in d:
            fehler.append(f"Feld fehlt: {k}")
    if fehler:
        return fehler
    if d["schema_version"] not in VERSIONEN:
        fehler.append(f"schema_version {d['schema_version']!r} statt '1.1' oder '1.2'")
    neu = d["schema_version"] == "1.2"
    enum = {**ENUM, "ereignistyp": EREIGNISTYP_1_2} if neu else ENUM
    if neu:
        fehler += [f"{k} fehlt oder ist kein Text" for k in ("modell", "prompt_version") if not _ist_text(d.get(k))]
    tag = dt.date.fromisoformat(d["datum"])
    erstellt = dt.datetime.fromisoformat(d["erstellt_um"])
    if erstellt.tzinfo is None:
        fehler.append("erstellt_um ohne Zeitzone")
    for i, n in enumerate(d["nachrichten"]):
        for k in FELDER_NACHRICHT:
            if k not in n:
                fehler.append(f"nachrichten[{i}]: Feld {k} fehlt")
        for k, erlaubt in enum.items():
            if n.get(k) not in erlaubt:
                fehler.append(f"nachrichten[{i}].{k} = {n.get(k)!r}")
        if not (isinstance(n.get("staerke"), int) and 1 <= n["staerke"] <= 3):
            fehler.append(f"nachrichten[{i}].staerke = {n.get('staerke')!r}")
        if n.get("quelle") is not None and not str(n["quelle"]).startswith("https://"):
            fehler.append(f"nachrichten[{i}].quelle ist keine https-URL")
        if not isinstance(n.get("quellen"), list) or not n["quellen"]:
            fehler.append(f"nachrichten[{i}].quellen leer")
        if n.get("block_id") not in d["bloecke"]:
            fehler.append(f"nachrichten[{i}].block_id nicht in bloecke")
        if not ITEM_KEY.match(str(n.get("item_key", ""))):
            fehler.append(f"nachrichten[{i}].item_key = {n.get('item_key')!r}")
        if neu:
            fehler += [f"nachrichten[{i}]{f}" for f in _pruefe_meldung_1_2(n, d["bloecke"], tag)]
    for i, t in enumerate(d["makro_kalender"]):
        for k in FELDER_TERMIN:
            if k not in t:
                fehler.append(f"makro_kalender[{i}]: Feld {k} fehlt")
        if not DATUM.match(str(t.get("datum", ""))):
            fehler.append(f"makro_kalender[{i}].datum hat kein Format JJJJ-MM-TT")
        elif not 1 <= (dt.date.fromisoformat(t["datum"]) - tag).days <= 7:
            fehler.append(f"makro_kalender[{i}].datum {t['datum']} liegt nicht in den 7 Folgetagen")
        if not (isinstance(t.get("bedeutung"), int) and 1 <= t["bedeutung"] <= 3):
            fehler.append(f"makro_kalender[{i}].bedeutung = {t.get('bedeutung')!r}")
    return fehler


# Warnstufe (23.11.2026): Die Datei ist nutzbar, aber etwas fällt auf.
BEKANNTE_QUELLE_BIS = dt.date(2026, 10, 30)   # bis dahin ist `quelle` bei Sammelmeldungen (item_key mit -b) teils falsch


def warnungen(d):
    """Auffälligkeiten einer gültigen Datei (Aufruf nur, wenn `pruefe` keine Fehler fand)."""
    hinweise = []
    tag = dt.date.fromisoformat(d["datum"])
    spaet = (dt.datetime.fromisoformat(d["erstellt_um"]).date() - tag).days
    if spaet > 1:
        hinweise.append(f"nachgeholt: erstellt_um {spaet} Tage nach dem Datum (im Backtest erst ab erstellt_um nutzbar)")
    if not d["nachrichten"]:
        hinweise.append("keine Nachrichten")
    if not d["makro_kalender"]:
        hinweise.append("kein Makro-Kalender")
    schluessel = [(n["block_id"], n["item_key"]) for n in d["nachrichten"]]   # item_key gilt nur innerhalb eines Blocks
    doppelt = sorted({f"{b}/{k}" for b, k in schluessel if schluessel.count((b, k)) > 1})
    if doppelt:
        hinweise.append(f"doppelte item_key im selben Block: {', '.join(doppelt)}")
    if tag <= BEKANNTE_QUELLE_BIS and any("-b" in n["item_key"] for n in d["nachrichten"]):
        hinweise.append("bekannte Einschränkung: quelle bei Sammelmeldungen (-b) teils falsch")
    return hinweise


def pruefe_datei(pfad):
    """Prüft eine Datei und liefert (status, gruende); status ist 'gültig', 'Warnung' oder 'ungültig'.

    Ergänzt `pruefe` um alles, was nur mit dem Dateinamen oder mit der Datei als Ganzes prüfbar ist: lesbares JSON,
    Dateiname JJJJ-MM-TT.json, Datum im Dateinamen = `datum` im Inhalt, `erstellt_um` nicht vor dem Datum."""
    pfad = pathlib.Path(pfad)
    try:
        d = json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:   # ValueError umfasst JSONDecodeError und UnicodeDecodeError
        return "ungültig", [f"nicht lesbar: {e}"]
    if not isinstance(d, dict):
        return "ungültig", ["Datei ist kein JSON-Objekt"]
    try:
        fehler = pruefe(d)
    except (ValueError, TypeError, AttributeError, KeyError) as e:   # z. B. Datum oder Zeitstempel im falschen Format
        return "ungültig", [f"Struktur nicht prüfbar: {type(e).__name__}: {e}"]
    if not DATUM.match(pfad.stem):
        fehler.append(f"Dateiname {pfad.name} ist nicht JJJJ-MM-TT.json")
    elif d.get("datum") != pfad.stem:
        fehler.append(f"Dateiname {pfad.stem} passt nicht zu datum {d.get('datum')!r} im Inhalt")
    if not fehler and dt.datetime.fromisoformat(d["erstellt_um"]).date() < dt.date.fromisoformat(d["datum"]):
        fehler.append("erstellt_um liegt vor dem Datum")
    if fehler:
        return "ungültig", fehler
    hinweise = warnungen(d)
    return ("Warnung", hinweise) if hinweise else ("gültig", [])


def dateien(argumente):
    for a in argumente:
        p = pathlib.Path(a)
        yield from (sorted(p.glob("*.json")) if p.is_dir() else [p])


if __name__ == "__main__":
    fehlerhaft = 0
    for pfad in dateien(sys.argv[1:] or ["daten/briefings"]):
        status, gruende = pruefe_datei(pfad)
        fehlerhaft += status == "ungültig"
        try:
            d = json.loads(pfad.read_text(encoding="utf-8"))
            zaehlung = f" · {len(d.get('nachrichten', []))} Nachrichten · {len(d.get('makro_kalender', []))} Termine"
        except (OSError, ValueError, AttributeError):
            zaehlung = ""
        marke = {"gültig": "OK", "Warnung": "WARNUNG", "ungültig": "FEHLER"}[status]
        print(f"{pfad.name}: {marke}{zaehlung}")
        for g in gruende:
            print("   ", g)
    sys.exit(1 if fehlerhaft else 0)
