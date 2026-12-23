"""Vorwarnung Abspaltung (S5, Teil von A5) und Prüfung der Kursreihe der Mutter (S6). Abspaltungen-Plan, Jakob 07.12.2026,
docs/ABSPALTUNGEN.md (Festlegungen 4–6).

**S5 Vorwarnung.** Der SEC-Lauf (tools/sec_aktualisieren.py, wöchentlich mit --wenn-faellig) prüft die Ziele, die der
Tageslauf ablegt (Bestand aller Bücher, Top 40 der Ranglisten A und B; Datei `abspaltung/ziele.json`):
- 8-K der Mutter (8-K, 8-K/A) im Fenster: Hauptdokument und Pressemitteilungen (EX-99.x) mit Abspaltungsbezug
  (`ABSPALTUNG`); daraus der erwartete Verteilungstag (`termin_aus_text`), falls lesbar.
- Form 10-12B/10-12G (auch /A) der Tochter: tägliche Formularliste der SEC (daily-index), Dokument nennt den Namen der
  Mutter in der Nähe von „distribution“, „spin-off“ oder „separation“.
Fenster: ab dem letzten Abruf minus 3 Tage, höchstens 60 Tage zurück. Ergebnis in `abspaltung/vorwarnungen.json`
(Einträge bleiben 180 Tage). Der Tageslauf meldet Einträge zu heutigen Zielen mit erwartetem Termin.

**Regel 5 (Festlegung 5).** Ex-Tag = erster NYSE-Handelstag nach dem erwarteten Verteilungstag (vorsichtig: bei einer
Verteilung vor Börsenbeginn ist der Ex-Tag schon der Verteilungstag; dann greift die Regel einen Tag später). Hielt ein
Buch die Mutter vor dem Ex-Tag und liegt 3 Xetra-Handelstage nach dem Ex-Tag kein Flex-Beleg SO für die Mutter vor
(erkannt oder gebucht, Stichtag ±10 Tage um den Termin), wird das Buch gestoppt (betrieb/buchstopp.py, Kategorie „ohne
Beleg“) mit Meldung. Danach entscheidet Jakob: Eintrag in `config/betrieb.yaml` `abspaltung_vorwarnung_quittiert`
(Schlüssel = Accession-Nummer der Vorwarnung) hebt die Regel für diese Vorwarnung auf; den Buchstopp quittiert er in der
Oberfläche. Werte von Hand gibt es nicht; der Scheinverlust bleibt dokumentiert.

**S6 Kursreihe der Mutter (Festlegung 6).** Für jede Abspaltung laut Flex (erkannt oder gebucht, Stichtag in den letzten
30 Tagen): Ereignis der Kursreihe der Mutter bis 3 Handelstage um den Stichtag? Ohne Ereignis Meldung (APTV-Muster). Mit
Ereignis: erwarteter Faktor f_erw = (C_M + r · C_T) / C_M mit den Schlusskursen von Mutter und Tochter am ersten
gemeinsamen Handelstag ab dem Ereignis (r = Tochter-Aktien je Mutter-Aktie), bei einem Flex-Split der Mutter am selben Tag
mal dessen Verhältnis. Weicht der Yahoo-Faktor um mehr als die Toleranz (`config/betrieb.yaml`
`abspaltung_kursreihe_toleranz`) ab: Meldung „unplausibel“. Keine Bereinigung.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta

import pandas as pd

from tradingbot import meldung as mld
from tradingbot.daten.abruf import DatenFehler, VoruebergehenderFehler
from tradingbot.daten.sec import SecGesperrt

ZIELE = "abspaltung/ziele.json"
VARIANTEN = ("A", "B")                                   # Ranglisten von Fundamental A und B
VORWARNUNGEN = "abspaltung/vorwarnungen.json"
TOP = 40
FENSTER_MAX_TAGE = 60
UEBERLAPPUNG_TAGE = 3
AUFBEWAHREN_TAGE = 180
REGEL5_XETRA_TAGE = 3
FLEX_FENSTER_TAGE = 10
S6_TAGE = 30
MELDEN_NACH_TERMIN_TAGE = 10
MELDEN_OHNE_TERMIN_TAGE = 90
VERALTET_TAGE = 8
LUECKE_MAX_WERKTAGE = 2          # mehr fehlende Werktage am Stück: Meldung (Jakob 14.12.2026)
INDEX_ALTER_MAX_WERKTAGE = 3     # jüngster vorhandener Index älter: Meldung
MELDUNG = "MELDUNG: "

ABSPALTUNG = re.compile(r"spin[- ]?off|spin-?co\b|separation and distribution|distribution of (?:all|\d+(?:\.\d+)?%) of the "
                        r"(?:issued and )?outstanding|pro rata (?:distribution|dividend) of|tax-free distribution", re.I)
ANKUENDIGUNG = re.compile(r"record date|distribution date|expected to|intends? to|will (?:be )?"
                          r"(?:distribut|complet|effect|separat|spin)|form 10\b|registration statement", re.I)
MUTTER_UMFELD = re.compile(r"spin[- ]?off|separation|distribution of .{0,80}?(?:shares|common stock)", re.I | re.S)
FORM10 = re.compile(r"^10-12[BG](?:/A)?$")
MONATE = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august", "september",
                                       "october", "november", "december"), 1)}
DATUM = re.compile(r"\b(" + "|".join(MONATE) + r")\s+(\d{1,2}),?\s+(\d{4})", re.I)


# --- Texte ----------------------------------------------------------------------------------------------------------------
def bereinigt(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"&#\d+;|&nbsp;|&amp;|&[a-z]+;", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def dokumente(roh: str, typen=("8-K", "EX-99")) -> list[dict]:
    """Dokumente einer vollständigen Einreichung (<accn>.txt), nur die Typen mit diesen Anfängen, als bereinigter Text."""
    aus = []
    for m in re.finditer(r"<DOCUMENT>(.*?)</DOCUMENT>", roh, re.S | re.I):
        dok = m.group(1)
        typ = re.search(r"<TYPE>\s*([^\s<]+)", dok, re.I)
        typ = typ.group(1).upper() if typ else ""
        if any(typ.startswith(t) for t in typen):
            aus.append({"typ": typ, "text": bereinigt(dok.split(">", 1)[-1] if typ else dok)})
    return aus


def termin_aus_text(text: str, ab: date | None = None) -> date | None:
    """Erwarteter Verteilungstag: ein Datum, vor dem (bis 120 Zeichen) als nächstes Stichwort „distribut…“ steht (nicht
    „record“), oder dem „, the distribution date“ folgt; nur Daten ab `ab`. Mehrere: das späteste. Sonst None."""
    kandidaten = []
    for m in DATUM.finditer(text):
        try:
            d = date(int(m.group(3)), MONATE[m.group(1).lower()], int(m.group(2)))
        except ValueError:
            continue
        if ab is not None and d < ab:
            continue
        davor = text[max(0, m.start() - 120):m.start()].lower()
        danach = text[m.end():m.end() + 40].lower()
        stichworte = [(davor.rfind(w), w) for w in ("distribut", "record", "spin-off", "spin off", "spinoff", "completed", "effective")]
        naechstes = max(stichworte)
        if re.match(r"\s*,?\s*the distribution date", danach) or (naechstes[0] >= 0 and naechstes[1] == "distribut"):
            kandidaten.append(d)
    return max(kandidaten) if kandidaten else None


def ausschnitt(text: str, m: re.Match, breite: int = 200) -> str:
    return text[max(0, m.start() - breite):m.end() + breite]


def name_kern(name: str) -> str:
    """„HONEYWELL INTERNATIONAL INC /DE/“ → „HONEYWELL INTERNATIONAL“ (Rechtsform und Zusätze ab)."""
    n = re.sub(r"/[A-Z]{2}/?|[.,]", " ", str(name or "").upper())
    worte = [w for w in n.split() if w not in {"INC", "CORP", "CORPORATION", "CO", "COMPANY", "LTD", "PLC", "LLC", "HOLDINGS",
                                              "GROUP", "THE", "NV", "SA", "AG", "LP"}]
    return " ".join(worte)


def nennt_mutter(text: str, kern: str) -> re.Match | None:
    """Name der Mutter als ganze Wörter in der Nähe (±300 Zeichen) von spin-off, separation oder „distribution of … shares/
    common stock“ (nicht bloß „distributions“ eines Fonds)."""
    if not kern:
        return None
    for m in re.finditer(r"\b" + re.escape(kern).replace(r"\ ", r"\s+") + r"\b", text, re.I):
        umfeld = text[max(0, m.start() - 300):m.end() + 300]
        if MUTTER_UMFELD.search(umfeld):
            return m
    return None


def ankuendigung(text: str) -> re.Match | None:
    """Abspaltungsbezug mit Ankündigung in der Nähe (±400 Zeichen): ein Rückblick auf eine abgeschlossene Abspaltung
    (z. B. im Quartalsbericht) zählt nicht."""
    for m in ABSPALTUNG.finditer(text):
        if ANKUENDIGUNG.search(text[max(0, m.start() - 400):m.end() + 400]):
            return m
    return None


def sec_feiertag(d: date) -> bool:
    """EDGAR geschlossen (US-Bundesfeiertag): NYSE-Feiertage ohne Karfreitag, dazu Columbus Day und Veterans Day."""
    from tradingbot.betrieb.kalender import _beobachtet, _nter_wochentag, feiertage

    ostern_freitag = {x for x in feiertage("nyse", d.year) if x.month in (3, 4) and x.weekday() == 4}
    tage = (feiertage("nyse", d.year) - ostern_freitag) | {_nter_wochentag(d.year, 10, 0, 2), _beobachtet(date(d.year, 11, 11))}
    return d in tage


# --- Abruf (SEC-Lauf) -----------------------------------------------------------------------------------------------------
def fenster(letzter_bis: str | None, heute: date) -> tuple[date, date]:
    frueh = heute - timedelta(days=FENSTER_MAX_TAGE)
    if not letzter_bis:
        return frueh, heute
    return max(frueh, date.fromisoformat(letzter_bis) - timedelta(days=UEBERLAPPUNG_TAGE)), heute


def acht_k_pruefen(client, cik: int, symbol: str, seit: date, bis: date, fehler: list[str]) -> list[dict]:
    try:
        subs, _ = client.submissions(int(cik))
    except SecGesperrt:
        raise
    except Exception as f:  # noqa: BLE001
        fehler.append(f"Einreichungsliste {symbol} (CIK {cik}): {type(f).__name__}")
        return []
    r = subs.get("filings", {}).get("recent", {})
    aus = []
    for form, filed, accn in zip(r.get("form", []), r.get("filingDate", []), r.get("accessionNumber", [])):
        if not str(form).startswith("8-K") or not (seit.isoformat() <= filed <= bis.isoformat()):
            continue
        url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accn.replace('-', '')}/{accn}.txt"
        try:
            doks = dokumente(client.text_holen(url))
        except SecGesperrt:
            raise
        except Exception as f:  # noqa: BLE001
            fehler.append(f"8-K {symbol} {accn}: {type(f).__name__}")
            continue
        for d in doks:
            m = ankuendigung(d["text"])
            if m:
                from tradingbot.betrieb.abspaltung_text import angaben

                alles = " ".join(x["text"] for x in doks)
                termin = termin_aus_text(alles, ab=date.fromisoformat(filed))
                aus.append({"schluessel": accn, "cik": int(cik), "symbol": symbol, "quelle": "8-K der Mutter", "form": form,
                            "filed": filed, "termin": termin.isoformat() if termin else None, "tochter": None,
                            **angaben(alles, symbol),
                            "ausschnitt": ausschnitt(d["text"], m)[:500], "url": url})
                break
    return aus


def tagesliste(client, tag: date) -> list[dict]:
    """Form-10-Einreichungen eines Tages aus https://www.sec.gov/Archives/edgar/daily-index/ (form.JJJJMMTT.idx)."""
    q = (tag.month - 1) // 3 + 1
    url = f"https://www.sec.gov/Archives/edgar/daily-index/{tag.year}/QTR{q}/form.{tag:%Y%m%d}.idx"
    aus = []
    for zeile in client.text_holen(url).splitlines():
        teile = re.split(r"\s{2,}", zeile.strip())
        if len(teile) >= 5 and FORM10.match(teile[0]):
            aus.append({"form": teile[0], "name": teile[1], "cik": int(teile[2]), "filed": teile[3], "datei": teile[4]})
    return aus


def form10_pruefen(client, ziele: dict[str, dict], seit: date, bis: date, fehler: list[str],
                   tage: dict[date, bool] | None = None) -> list[dict]:
    """Form-10-Einreichungen der Ziele. `tage` (optional) wird je geprüftem Werktag mit True (Indexdatei vorhanden) oder
    False (fehlt) gefüllt. Ein 403 oder 404 auf einer daily-index-Datei zählt als fehlender Tag (die SEC antwortet auf nicht
    vorhandene Objekte unter /Archives/ mit 403 AccessDenied, Befund 13.12.2026); ein 403 auf einem Dokument bleibt ein
    harter Abbruch."""
    kerne = {s: name_kern(z.get("name")) for s, z in ziele.items() if z.get("name")}
    aus, d = [], seit
    while d < bis:                                    # heutige Liste erscheint erst abends; die Überlappung holt sie nach
        if d.weekday() < 5 and not sec_feiertag(d):
            try:
                liste = tagesliste(client, d)
                vorhanden = True
            except SecGesperrt:                       # 403 auf der Indexdatei: Tag fehlt
                liste, vorhanden = [], False
            except VoruebergehenderFehler as f:
                fehler.append(f"Formularliste {d}: {type(f).__name__}")
                liste, vorhanden = [], False
            except DatenFehler as f:
                if "HTTP 404" not in str(f):
                    fehler.append(f"Formularliste {d}: {type(f).__name__}")
                liste, vorhanden = [], False
            except Exception as f:  # noqa: BLE001
                fehler.append(f"Formularliste {d}: {type(f).__name__}")
                liste, vorhanden = [], False
            if tage is not None:
                tage[d] = vorhanden
            for e in liste:
                url = f"https://www.sec.gov/Archives/{e['datei']}"
                try:
                    text = bereinigt(client.text_holen(url)[:3_000_000])
                except SecGesperrt:
                    raise
                except Exception as f:  # noqa: BLE001
                    fehler.append(f"{e['form']} {e['name']}: {type(f).__name__}")
                    continue
                for symbol, kern in kerne.items():
                    m = nennt_mutter(text[:600_000], kern)
                    if m:
                        filed = pd.Timestamp(e["filed"]).date()
                        from tradingbot.betrieb.abspaltung_text import angaben

                        termin = termin_aus_text(text[:600_000], ab=filed)
                        aus.append({"schluessel": e["datei"].rsplit("/", 1)[-1].removesuffix(".txt"), "cik": int(ziele[symbol]["cik"]),
                                    "symbol": symbol, "quelle": "Form 10 der Tochter", "form": e["form"], "filed": filed.isoformat(),
                                    "termin": termin.isoformat() if termin else None, "tochter": e["name"],
                                    **angaben(text[:600_000], symbol),
                                    "ausschnitt": ausschnitt(text, m)[:500], "url": url})
        d += timedelta(days=1)
    return aus


def index_schutzgrenze(tage: dict[date, bool]) -> tuple[list[str], date | None]:
    """Schutzgrenze (Jakob 14.12.2026): (Meldungen, erster Tag der Lücke). Meldung, wenn mehr als LUECKE_MAX_WERKTAGE Werktage am
    Stück fehlen oder der jüngste vorhandene Index mehr als INDEX_ALTER_MAX_WERKTAGE Werktage zurückliegt (gezählt werden die
    geprüften Werktage danach; der heutige Tag wird nicht geprüft). Die Meldung darf nie ausbleiben."""
    if not tage:
        return [], None
    tage_sortiert = sorted(tage)
    meldungen, ab, lauf, start = [], None, 0, None
    for d in tage_sortiert:
        if tage[d]:
            lauf, start = 0, None
            continue
        lauf, start = lauf + 1, start or d
        if lauf == LUECKE_MAX_WERKTAGE + 1:
            ab = start if ab is None else min(ab, start)
    vorhanden = [d for d in tage_sortiert if tage[d]]
    juengster = vorhanden[-1] if vorhanden else None
    rueckstand = sum(1 for d in tage_sortiert if juengster is None or d > juengster)
    if ab is not None or rueckstand > INDEX_ALTER_MAX_WERKTAGE:
        seit = ab or next(d for d in tage_sortiert if juengster is None or d > juengster)
        ab = ab or seit
        letzter = f"jüngster vorhandener Index {juengster:%d.%m.%Y}" if juengster else "kein Index im Fenster vorhanden"
        meldungen.append(f"{MELDUNG}Vorwarnung Abspaltung: daily-index fehlt seit {seit:%d.%m.%Y} ({letzter}, "
                         f"{rueckstand} Werktage ohne Index am Ende); Form-10-Prüfung lückenhaft, nächster Start versucht es erneut")
    return meldungen, ab


def abrufen(client, heute: date | None = None) -> tuple[dict, list[str]]:
    """Ein Abruf im SEC-Lauf (Betriebsmodus; Probe: Schicht). Liest die Ziele, schreibt die Vorwarnungen. (Stand, Zeilen).
    Zeilen mit „MELDUNG: “ gehen per Telegram. `erfolgreich` im Stand steuert die eigene Fälligkeit (Jakob 14.12.2026): nach
    Abbruch oder Schutzgrenze ist die Vorwarnung beim nächsten Start der Aufgabe wieder fällig."""
    heute = heute or date.today()
    ziele = lies(ZIELE) or {}
    alt = lies(VORWARNUNGEN) or {}
    titel = ziele.get("titel") or {}
    if not titel:
        return alt, ["Vorwarnung Abspaltung: keine Ziele (der Tageslauf hat noch keine abgelegt) – nicht geprüft"]
    seit, bis = fenster(alt.get("bis"), heute)
    fehler: list[str] = []
    neu = []
    tage: dict[date, bool] = {}
    try:
        for symbol, z in sorted(titel.items()):
            neu += acht_k_pruefen(client, z["cik"], symbol, seit, bis, fehler)
        neu += form10_pruefen(client, titel, seit, bis, fehler, tage)
    except SecGesperrt as f:                         # HTTP 403 auf Einreichungsliste oder Dokument: keine weiteren Anfragen
        text = f"Vorwarnung Abspaltung abgebrochen: {f}"
        schreibe(VORWARNUNGEN, {**alt, "stand": alt.get("stand") or datetime.now().isoformat(timespec="seconds"),
                                "eintraege": alt.get("eintraege", []), "erfolgreich": False,
                                "letzter_versuch": datetime.now().isoformat(timespec="seconds"), "abbruch": text})
        return alt, [MELDUNG + text]
    fehlend = sorted(d for d, v in tage.items() if not v)
    schutz, luecke_ab = index_schutzgrenze(tage)
    grenze = (heute - timedelta(days=AUFBEWAHREN_TAGE)).isoformat()
    eintraege = {(e["schluessel"], e["symbol"]): e for e in alt.get("eintraege", []) if e["filed"] >= grenze}
    for e in neu:
        eintraege[(e["schluessel"], e["symbol"])] = e
    bis_stand = bis if luecke_ab is None else max(seit, luecke_ab) - timedelta(days=1)   # nächster Lauf beginnt vor der Lücke
    jetzt = datetime.now().isoformat(timespec="seconds")
    stand = {"stand": jetzt, "seit": seit.isoformat(), "bis": bis_stand.isoformat(),
             "ziele_stand": ziele.get("stand"), "anzahl_ziele": len(titel), "fehler": fehler,
             "fehlende_indextage": [d.isoformat() for d in fehlend], "erfolgreich": not schutz, "letzter_versuch": jetzt,
             "letzter_erfolg": jetzt if not schutz else alt.get("letzter_erfolg"),
             "eintraege": sorted(eintraege.values(), key=lambda e: (e["filed"], e["symbol"]))}
    schreibe(VORWARNUNGEN, stand)
    zeilen = [f"Vorwarnung Abspaltung: {len(titel)} Ziele (Stand {ziele.get('stand')}; {top_stand_text(ziele)}), Fenster {seit} bis {bis}, neu {len(neu)}, "
              f"gespeichert {len(eintraege)}, Abruffehler {len(fehler)}, fehlende Indextage {len(fehlend)}"]
    zeilen += [f"  VORWARNUNG: {text_eintrag(e)}" for e in neu]
    zeilen += [f"  Hinweis: daily-index fehlt für {d:%d.%m.%Y} (403/404), Tag übersprungen" for d in fehlend[:20]]
    zeilen += [f"  Abruffehler: {f}" for f in fehler[:20]]
    zeilen += schutz
    return stand, zeilen


def fehlschlag_vermerken(text: str) -> None:
    """Unerwarteter Fehler im Abruf (Aufrufer fängt ihn): `erfolgreich` False, damit die Vorwarnung wieder fällig ist."""
    alt = lies(VORWARNUNGEN) or {}
    jetzt = datetime.now().isoformat(timespec="seconds")
    schreibe(VORWARNUNGEN, {**alt, "stand": alt.get("stand") or jetzt, "eintraege": alt.get("eintraege", []),
                            "erfolgreich": False, "letzter_versuch": jetzt, "abbruch": text})


def ist_faellig(stand: dict | None) -> tuple[bool, str]:
    """Eigene Fälligkeit der Vorwarnung: fällig, wenn es keinen Stand gibt oder der letzte Abruf nicht erfolgreich war.
    Ein Stand aus der Zeit vor dem Feld `erfolgreich` gilt als erfolgreich."""
    if not stand:
        return True, "noch kein Abruf der Vorwarnung"
    if stand.get("erfolgreich", True) is False:
        return True, f"letzter Abruf nicht erfolgreich ({str(stand.get('letzter_versuch', '?'))[:16]})"
    return False, "letzter Abruf erfolgreich"


def meldungen_aus_zeilen(zeilen: list[str]) -> list[str]:
    """Die Zeilen mit „MELDUNG: “ (ohne Präfix) – das geht per Telegram."""
    return [z[len(MELDUNG):] for z in zeilen if z.startswith(MELDUNG)]


# --- Ablage ---------------------------------------------------------------------------------------------------------------
def lies(relativ: str) -> dict | None:
    from tradingbot.betrieb.speicher import betriebspfad
    from tradingbot.daten.schicht import lesepfad

    p = lesepfad(betriebspfad(relativ))
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def schreibe(relativ: str, inhalt: dict):
    from tradingbot.betrieb.speicher import betriebspfad
    from tradingbot.daten.schicht import schreibpfad

    p = schreibpfad(betriebspfad(relativ))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(inhalt, ensure_ascii=False, indent=1), encoding="utf-8")


def ziele_bilden(bestaende: dict[str, dict[str, float]], top: dict[str, list[str]], cik_je_symbol: dict[str, int],
                 name_je_cik: dict[int, str], tag, top_stand: dict[str, str | None] | None = None) -> dict:
    """Ziele für den SEC-Lauf: Bestand aller Bücher (ohne Xetra-Titel) und Top 40 je Rangliste, mit CIK und Name.
    `top_stand`: Tag der Bewertung je Rangliste (None = unbekannt); ohne Angabe gilt `tag`."""
    titel: dict[str, dict] = {}
    for buch, b in sorted(bestaende.items()):
        for t, s in b.items():
            if abs(s) > 1e-9 and t in cik_je_symbol:
                titel.setdefault(t, {"cik": int(cik_je_symbol[t]), "gruende": []})["gruende"].append(f"Bestand {buch}")
    for name, liste in sorted(top.items()):
        for t in liste[:TOP]:
            if t in cik_je_symbol:
                titel.setdefault(t, {"cik": int(cik_je_symbol[t]), "gruende": []})["gruende"].append(f"Top {TOP} {name}")
    for z in titel.values():
        z["name"] = name_je_cik.get(z["cik"])
    stand = str(pd.Timestamp(tag).date())
    return {"stand": stand, "top_stand": {v: (top_stand or {}).get(v, stand) for v in sorted(top)}, "titel": titel}


def top_aus(ziele: dict | None, variante: str) -> list[str]:
    """Top 40 einer Rangliste („A“ oder „B“) aus der abgelegten Zielliste."""
    return [t for t, z in ((ziele or {}).get("titel") or {}).items() if f"Top {TOP} {variante}" in z.get("gruende", [])]


def top_uebernehmen(top: dict[str, list[str]], alt: dict | None, tag) -> tuple[dict[str, list[str]], dict[str, str | None]]:
    """Je Rangliste getrennt (Jakob 23.12.2026): heute bewertet → neue Liste mit heutigem Stand, sonst die alte Liste mit ihrem alten
    Stand (None, wenn die alte Datei ihn noch nicht nennt). Gibt (Listen, Stand je Liste); `top` bleibt unverändert."""
    listen, stand = {}, {}
    for v in VARIANTEN:
        if top.get(v):
            listen[v], stand[v] = list(top[v]), str(pd.Timestamp(tag).date())
        else:
            listen[v], stand[v] = top_aus(alt, v), ((alt or {}).get("top_stand") or {}).get(v)
    return listen, stand


def top_ergaenzen(ziele: dict, variante: str, titel: dict[str, dict], tag) -> dict:
    """Zielliste mit neuer Top 40 einer Rangliste (`titel`: Symbol → cik, name) und deren Stand; alles andere bleibt. Verweigert, wenn die
    vorhandene Liste denselben oder einen neueren Stand hat. Nur für tools/vorwarnung_ziele_ergaenzen.py."""
    stand, vorhanden = str(pd.Timestamp(tag).date()), (ziele.get("top_stand") or {}).get(variante)
    if vorhanden and vorhanden >= stand and top_aus(ziele, variante):
        raise ValueError(f"Top {TOP} {variante} hat schon den Stand {vorhanden}")
    grund, neu = f"Top {TOP} {variante}", {}
    for t, z in ziele["titel"].items():
        gruende = [g for g in z["gruende"] if g != grund]
        if gruende or t in titel:
            neu[t] = {**z, "gruende": gruende}
    for t, z in list(titel.items())[:TOP]:
        neu.setdefault(t, {"cik": int(z["cik"]), "gruende": [], "name": z["name"]})["gruende"].append(grund)
    return {**ziele, "top_stand": {**{v: None for v in VARIANTEN}, **(ziele.get("top_stand") or {}), variante: stand}, "titel": neu}


def top_stand_text(ziele: dict | None) -> str:
    """„Top 40 A fehlt, B vom 07.12.2026 (39 Titel)“ – Alter der Listen für Meldung, SEC-Protokoll und US-Nachtrag."""
    teile = []
    for v in VARIANTEN:
        n, tag = len(top_aus(ziele, v)), ((ziele or {}).get("top_stand") or {}).get(v)
        teile.append(f"{v} fehlt" if not n else f"{v} vom {pd.Timestamp(tag):%d.%m.%Y} ({n} Titel)" if tag else f"{v} mit unbekanntem Alter ({n} Titel)")
    return f"Top {TOP} " + ", ".join(teile)


def top_meldungen(ziele: dict) -> list[str]:
    """Meldung im Tageslauf, wenn eine Liste übernommen wurde oder fehlt. Nur Anzeige, ohne Einfluss auf Vorschläge."""
    if all(top_aus(ziele, v) and (ziele.get("top_stand") or {}).get(v) == ziele["stand"] for v in VARIANTEN):
        return []
    text = f"Vorwarnung Abspaltung: {top_stand_text(ziele)}"
    if all(top_aus(ziele, v) for v in VARIANTEN):
        return [mld.info(f"{text}; heute nicht neu bewertete Listen sind übernommen")]
    return [mld.hinweis(f"{text}; ohne Liste prüft die Vorwarnung nur gehaltene Titel, bis das Buch wieder bewertet wird")]


# --- Tageslauf ------------------------------------------------------------------------------------------------------------
def text_eintrag(e: dict) -> str:
    termin = f"erwarteter Verteilungstag {pd.Timestamp(e['termin']):%d.%m.%Y}" if e.get("termin") else "Termin nicht lesbar"
    tochter = f", Tochter {e['tochter']}" if e.get("tochter") else ""
    if e.get("tochter_symbol") or e.get("verhaeltnis"):
        tochter += f" ({e.get('tochter_symbol') or 'Symbol ?'}, Verhältnis {e['verhaeltnis']:.6g}{_zusatz(e)})" if e.get("verhaeltnis") else \
            f" ({e['tochter_symbol']}, Verhältnis ?)"
    return f"{e['symbol']} – {e['quelle']} {e['form']} vom {pd.Timestamp(e['filed']):%d.%m.%Y} ({e['schluessel']}{tochter}); {termin}"


def _zusatz(e: dict) -> str:
    """„ ADS, erwartet“ hinter dem Verhältnis; Stammaktien und endgültig bleiben ohne Zusatz."""
    return (" ADS" if e.get("verhaeltnis_einheit") == "ADS" else "") + (", erwartet" if e.get("verhaeltnis_art") == "erwartet" else "")


def ex_tag(termin) -> date:
    from tradingbot.betrieb.kalender import ist_handelstag

    d = pd.Timestamp(termin).date() + timedelta(days=1)
    while not ist_handelstag("nyse", d):
        d += timedelta(days=1)
    return d


def ex_tag_aus_vorwarnung(stand: dict | None, symbol: str, tag) -> tuple[date, str] | None:
    """Rückfall für den Ex-Tag einer gebuchten Abspaltung ohne Yahoo-Ereignis (APTV-Muster, Jakob 08.12.2026): Vorwarnungen
    zur Mutter mit Verteilungstag höchstens FLEX_FENSTER_TAGE um den Stichtag des Belegs (wie Regel 5), die jüngste
    Einreichung; Ex-Tag nach `ex_tag` (erster NYSE-Handelstag nach dem Verteilungstag). Gibt (Ex-Tag, Quelle) oder None."""
    stichtag = pd.Timestamp(tag).date()
    passend = [e for e in (stand or {}).get("eintraege", []) if e.get("symbol") == symbol and e.get("termin")
               and abs((date.fromisoformat(e["termin"]) - stichtag).days) <= FLEX_FENSTER_TAGE]
    if not passend:
        return None
    e = max(passend, key=lambda x: (x["filed"], x["termin"]))
    ex = ex_tag(e["termin"])
    return ex, (f"Vorwarnung {e['schluessel']} ({e['quelle']} {e['form']} vom {pd.Timestamp(e['filed']):%d.%m.%Y}, Verteilungstag "
                f"{pd.Timestamp(e['termin']):%d.%m.%Y}, Ex-Tag = erster NYSE-Handelstag danach)")


def xetra_tage_nach(tag: date, heute: date) -> int:
    from tradingbot.betrieb.kalender import ist_handelstag

    n, d = 0, tag + timedelta(days=1)
    while d <= heute:
        n += ist_handelstag("xetra", d)
        d += timedelta(days=1)
    return n


def abgesagt(e: dict, liste: list[dict] | None) -> dict | None:
    """Eintrag aus `config/betrieb.yaml` `abspaltung_abgesagt` (Jakob 21.12.2026: mutter, datum, grund), der diese Vorwarnung
    beendet: gleiche Mutter, Vorwarnung eingereicht bis zum Datum der Absage. Sonst None."""
    for a in liste or []:
        if str(a.get("mutter")) == e.get("symbol") and str(e.get("filed")) <= str(a.get("datum")):
            return a
    return None


def relevant(stand: dict | None, ziele: dict | None, heute: date, abgesagt_liste: list[dict] | None = None) -> list[dict]:
    """Vorwarnungen zu heutigen Zielen: Termin ab heute − 10 Tage, ohne Termin eingereicht in den letzten 90 Tagen; abgesagte
    (`abspaltung_abgesagt`) nicht."""
    if not stand or not ziele:
        return []
    titel = ziele.get("titel") or {}
    aus = []
    for e in stand.get("eintraege", []):
        if e["symbol"] not in titel or abgesagt(e, abgesagt_liste):
            continue
        if e.get("termin"):
            if date.fromisoformat(e["termin"]) >= heute - timedelta(days=MELDEN_NACH_TERMIN_TAGE):
                aus.append(e)
        elif date.fromisoformat(e["filed"]) >= heute - timedelta(days=MELDEN_OHNE_TERMIN_TAGE):
            aus.append(e)
    return aus


def meldungen(stand: dict | None, ziele: dict | None, heute: date, quittiert: list[dict],
              abgesagt_liste: list[dict] | None = None) -> list[str]:
    if not stand:
        return [mld.hinweis("Vorwarnung Abspaltung: noch kein Abruf im SEC-Lauf")]
    aus = []
    alter = (heute - pd.Timestamp(stand.get("letzter_erfolg") or stand["stand"]).date()).days
    if alter > VERALTET_TAGE:
        aus.append(mld.hinweis(f"Vorwarnung Abspaltung veraltet: letzter Abruf {pd.Timestamp(stand.get('letzter_erfolg') or stand['stand']):%d.%m.%Y} ({alter} Tage)"))
    q = {x["schluessel"] for x in quittiert or []}
    gruende = (ziele or {}).get("titel") or {}
    je = {}
    for e in relevant(stand, ziele, heute, abgesagt_liste):
        je.setdefault(e["symbol"], []).append(e)
    for symbol, liste in sorted(je.items()):
        mit_termin = [e for e in liste if e.get("termin")]
        e = max(mit_termin, key=lambda x: (x["filed"], x["termin"])) if mit_termin else max(liste, key=lambda x: x["filed"])
        weitere = f" (+{len(liste) - 1} weitere Einreichungen)" if len(liste) > 1 else ""
        aus.append(mld.hinweis(f"Vorwarnung Abspaltung: {text_eintrag(e)}{weitere}; {', '.join(gruende.get(symbol, {}).get('gruende', []))}"
                               + (" – quittiert" if e["schluessel"] in q else "")))
    return aus


def regel5(journal, buecher: list[str], stand: dict | None, ziele: dict | None, heute: date, quittiert: list[dict],
           flex_abspaltungen: dict[str, list[str]], abgesagt_liste: list[dict] | None = None) -> list[tuple[str, str, str]]:
    """Festlegung 5: (Buch, Titel, Text) je zu stoppendem Buch; abgesagte Abspaltungen nicht."""
    q = {x["schluessel"] for x in quittiert or []}
    aus = []
    for e in relevant(stand, ziele, heute, abgesagt_liste):
        if not e.get("termin") or e["schluessel"] in q:
            continue
        ex = ex_tag(e["termin"])
        n = xetra_tage_nach(ex, heute)
        if n < REGEL5_XETRA_TAGE:
            continue
        termin = date.fromisoformat(e["termin"])
        if any(abs((pd.Timestamp(t).date() - termin).days) <= FLEX_FENSTER_TAGE for t in flex_abspaltungen.get(e["symbol"], [])):
            continue
        for b in buecher:
            if abs(journal.bestand_vor(b, ex.isoformat()).get(e["symbol"], 0.0)) > 1e-9:
                aus.append((b, e["symbol"], f"Abspaltung angekündigt ({text_eintrag(e)}), Ex-Tag {ex:%d.%m.%Y}, {n} Xetra-Handelstage "
                                            f"danach kein Flex-Beleg SO – Buch gestoppt (Festlegung 5); Entscheidung Jakob: Vorwarnung "
                                            f"{e['schluessel']} in config/betrieb.yaml abspaltung_vorwarnung_quittiert eintragen, "
                                            "dann den Stopp in der Oberfläche quittieren"))
    return aus


def kursreihe_mutter_pruefen(journal, kurse_laden, heute: date, toleranz: float, *, bis=None, vorwarnungen=None) -> list[str]:
    """S6: Meldungen zu Abspaltungen laut Flex (erkannt oder gebucht, Stichtag in den letzten 30 Tagen). Seit 08.12.2026
    (Jakob) mit demselben Ex-Tag und denselben unbereinigten Kursen wie die Einstandsaufteilung (`km.ex_tag_kurse`)."""
    from tradingbot.betrieb import kapitalmassnahmen as km
    from tradingbot.daten.kapitalmassnahmen_historie import ereignistag_nahe

    aus = []
    splits = km.splits_mit_verhaeltnis(journal)
    for k in journal.massnahmen("buch=? AND art=? AND status NOT IN ('abgelehnt')", (km.KONTO, "abspaltung")):
        if not k["tag"] or pd.Timestamp(k["tag"]).date() < heute - timedelta(days=S6_TAGE):
            continue
        mutter_info = km.mutter_aus_beschreibung(k["beschreibung"])
        posten = journal.massnahme_posten(k["beleg_id"])
        mutter = next((p["ticker"] for p in posten if mutter_info and p["symbol"] == mutter_info[0] and p["ticker"]), None)
        tochter = km.tochter_des_belegs(posten, mutter, k["beschreibung"])
        r = km.abspaltung_verhaeltnis(k["beschreibung"])
        kopf = f"Kursreihe der Mutter {mutter or '?'} (Abspaltung {k['beleg_id']} am {pd.Timestamp(k['tag']):%d.%m.%Y})"
        if not mutter:
            aus.append(mld.hinweis(f"{kopf}: Mutter nicht lesbar – nicht geprüft"))
            continue
        try:
            km_kurse = kurse_laden(mutter, bis or heute, "aktie_usd")
        except Exception as f:  # noqa: BLE001
            aus.append(mld.hinweis(f"{kopf}: Kurse nicht ladbar ({type(f).__name__}) – nicht geprüft"))
            continue
        split = km_kurse["split"].fillna(0) if "split" in km_kurse.columns else pd.Series(0.0, index=km_kurse.index)
        tag = ereignistag_nahe(km_kurse, split, k["tag"])
        if tag is None:
            if int(km_kurse.index.searchsorted(pd.Timestamp(k["tag"]))) >= len(km_kurse.index):
                continue                                                  # Ex-Tag noch nicht in der Reihe
            rf = ex_tag_aus_vorwarnung(vorwarnungen, mutter, k["tag"]) if vorwarnungen else None
            aus.append(mld.hinweis(f"{kopf}: ohne Yahoo-Ereignis bis 3 Handelstage um den Stichtag (APTV-Muster) – Buchwert, Marktwert und "
                                   "VaR mit Scheinverlust am Ex-Tag" + (f" {rf[0]:%d.%m.%Y} ({rf[1]})" if rf else "")
                                   + "; keine Bereinigung (Festlegung 6)"))
            continue
        f = float(split.loc[tag])
        if r is None or not tochter:
            aus.append(mld.hinweis(f"{kopf}: Yahoo-Ereignis am {tag:%d.%m.%Y} Faktor {f:g}; Verhältnis oder Tochter nicht lesbar – nicht prüfbar"))
            continue
        try:
            gemeinsam, grund = km.ex_tag_kurse(km_kurse, kurse_laden(tochter, bis or heute, "aktie_usd"), k["tag"])
        except Exception as fe:  # noqa: BLE001
            gemeinsam, grund = None, type(fe).__name__
        if gemeinsam is None:
            aus.append(mld.hinweis(f"{kopf}: Yahoo-Ereignis am {tag:%d.%m.%Y} Faktor {f:g}; keine Schlusskurse am Ex-Tag ({grund}) – nicht prüfbar"))
            continue
        d, c_m, c_t, _ = gemeinsam
        s = 1.0
        for sp in splits:
            if mutter in sp["titel"] and abs((pd.Timestamp(sp["tag"]) - pd.Timestamp(k["tag"])).days) <= 3:
                s *= float(sp["r"])
        erwartet = s * (c_m + r * c_t) / c_m
        abw = f / erwartet - 1
        if abs(abw) > toleranz:
            aus.append(f"{kopf}: Yahoo-Faktor {f:g} am {tag:%d.%m.%Y} unplausibel – erwartet {erwartet:.4g} aus Schlusskursen "
                       f"{mutter} {c_m:.2f} und {tochter} {c_t:.2f} am Ex-Tag {d:%d.%m.%Y} (unbereinigt), r {r:g}" + (f", Split {s:g}" if s != 1 else "")
                       + f" (Abweichung {abw:+.1%}, Toleranz {toleranz:.0%}); keine Bereinigung (Festlegung 6)")
    return aus
