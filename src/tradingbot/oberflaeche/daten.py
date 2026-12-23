"""Seitendaten der neuen Oberfläche (Jakob 23.12.2026, docs/OBERFLAECHE.md, Schritt 1): fertige Texte und Reihen als JSON-fähige
Struktur. Die Webseite rechnet nichts.

Renditen, Positionen, Ampel und Vorschläge kommen aus betrieb/ansicht.py, der Grund ohne Vorschlag aus betrieb/laufvergleich.py,
die Rückkauf-Grenze aus betrieb/ausfuehrung_messung.py, die Einsprüche aus betrieb/einspruch.py, die Umschichtung aus
betrieb/umschichtung.py. Neu gerechnet wird nur die Verlaufslinie; ihr letzter Wert ist die Rendite aus `ansicht`.
Alle Funktionen lesen nur."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

import pandas as pd

from tradingbot import meldung as mld
from tradingbot.betrieb import ansicht
from tradingbot.oberflaeche import fundamental
from tradingbot.oberflaeche.texte import ERKLAERUNGEN, buchtext

FARBNAMEN = {ansicht.GRUEN: "gruen", ansicht.GELB: "gelb", ansicht.ROT: "rot", ansicht.GRAU: "grau", ansicht.ORANGE: "gelb"}
WELT_ETF = "SPYI.DE"
ANZAHL_STOPS = 3
MONATE = ("Jan.", "Feb.", "März", "Apr.", "Mai", "Juni", "Juli", "Aug.", "Sept.", "Okt.", "Nov.", "Dez.")
WOCHENTAGE = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")


# --- Darstellung ------------------------------------------------------------------------------------------------------------
def zahl(x, stellen: int = 0, vorzeichen: bool = False) -> str:
    if x is None or pd.isna(x):
        return "–"
    text = f"{abs(x):,.{stellen}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    null = not text.strip("0,.")
    return ("" if null else "−" if x < 0 else "+" if vorzeichen else "") + text


def euro(x, stellen: int = 0, vorzeichen: bool = False) -> str:
    return "–" if x is None or pd.isna(x) else f"{zahl(x, stellen, vorzeichen)} €"


def geld(x, waehrung: str, stellen: int = 2) -> str:
    return "–" if x is None or pd.isna(x) else f"{zahl(x, stellen)} {({'EUR': '€', 'USD': '$'}).get(waehrung, waehrung)}"


def prozent(x, stellen: int = 1, vorzeichen: bool = True) -> str:
    return "–" if x is None or pd.isna(x) else f"{zahl(100 * x, stellen, vorzeichen)} %"


_ENGLISCH = re.compile(r"(?<![\d.,])\d{1,3}(?:,\d{3})+\.\d{1,2}(?![\d.])")
_PUNKT = re.compile(r"(?<![\d.,])(\d+)\.(\d{1,2})(?![\d.]|,\d)")


def einheitlich(x):
    """Zahlen in Texten des Bots einheitlich schreiben (Jakob 23.12.2026): Komma, Leerzeichen vor %, echtes Minus. Datum und
    Tausenderpunkte bleiben. Nur für diese Oberfläche; gilt für alle Texte einer Struktur."""
    if isinstance(x, str):
        x = _ENGLISCH.sub(lambda m: m.group(0).replace(",", "X").replace(".", ",").replace("X", "."), x)
        x = _PUNKT.sub(r"\1,\2", x)
        return re.sub(r"(?<![\w.,\-])-(?=\d)", "−", re.sub(r"(?<=\d)%", " %", x))
    if isinstance(x, dict):
        return {k: einheitlich(v) for k, v in x.items()}
    return [einheitlich(v) for v in x] if isinstance(x, (list, tuple)) else x


def tag(d, *, jahr: bool = False) -> str:
    if d is None:
        return "–"
    d = pd.Timestamp(d)
    return f"{d.day}. {MONATE[d.month - 1]}" + (f" {d.year}" if jahr else "")


def richtung(x) -> str:
    """plus | minus | neutral, für die Farbe; gerundete Null ist neutral."""
    return "neutral" if x is None or pd.isna(x) or abs(x) < 0.0005 else "plus" if x > 0 else "minus"


_PFAD = re.compile(r"(?:\b[A-Za-z]:[\\/]|\\\\)[^\s\"„“”<>|;,)]+")


def ohne_pfade(x):
    """Vollständige Pfade auf den letzten Teil kürzen, in allen Texten einer Struktur."""
    if isinstance(x, str):
        return _PFAD.sub(lambda m: re.split(r"[\\/]", m.group(0).rstrip("\\/."))[-1] or "Ordner", x)
    if isinstance(x, dict):
        return {k: ohne_pfade(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [ohne_pfade(v) for v in x]
    return x


def _klassen() -> dict[str, str]:
    from tradingbot.konfiguration import lade_konfiguration

    return {e["ticker"]: e["klasse"] for e in lade_konfiguration("technik")["universum"]["etfs"]}


def kurzname(ticker: str) -> str:
    """„Aktien Japan“ für die ETFs der Liste, sonst der Name ohne Kürzel."""
    if ticker == WELT_ETF:
        return "Welt-ETF"
    return _klassen().get(ticker) or re.sub(r"\s*\([^()]*\)$", "", ansicht.anzeigename(ticker)) or ticker


# --- Verlauf ----------------------------------------------------------------------------------------------------------------
def verlauf_buch(werte: pd.Series, einz: pd.Series) -> pd.Series:
    """TWR-Index des Buchs (Start 1,0) mit denselben Eingaben wie `ansicht.rendite_seit_messbeginn`.
    Formel: Index_t = Π (1 + r_s), r_t = (V_t − E_t) / V_{t−1} − 1 (kennzahlen.performance.zeitgewichtete_rendite;
    wissen/02, Rendite und Risiko)."""
    from tradingbot.kennzahlen.performance import zeitgewichtete_rendite

    if not len(einz):
        return pd.Series(dtype=float)
    start = einz.index.min()
    w = pd.Series(werte.to_numpy(dtype=float), index=pd.to_datetime(werte.index)) if len(werte) else pd.Series(dtype=float)
    erster = pd.Series({start: float(einz.loc[start])})
    w = w[w.index > start] if len(w) else w
    reihe = pd.concat([erster, w]).sort_index() if len(w) else erster
    return zeitgewichtete_rendite(reihe, einz.reindex(reihe.index).fillna(0.0))


def verlauf_welt(spyi: pd.Series | None, einz: pd.Series, tage) -> pd.Series:
    """Welt-ETF ab dem Schluss am Start des Buchs, Kauf und Halten ohne Kosten. Ohne Entnahmen ist die TWR einer Anlage in einen
    einzigen Titel der Kursverlauf K_t / K_0, unabhängig von weiteren Einzahlungen. Tage ohne eigenen Schluss bleiben leer."""
    if spyi is None or not len(spyi) or not len(einz):
        return pd.Series(dtype=float)
    k = spyi.dropna().sort_index()
    k.index = pd.to_datetime(k.index).tz_localize(None).normalize()
    start = einz.index.min()
    if not len(k.loc[:start]):
        return pd.Series(dtype=float)
    basis = float(k.loc[:start].iloc[-1])
    punkte = {start: 1.0} | {t: float(k.loc[t]) / basis for t in pd.to_datetime(list(tage)) if t > start and t in k.index}
    return pd.Series(punkte).sort_index()


def _punkte(s: pd.Series) -> list[list]:
    return [[f"{t:%Y-%m-%d}", round(100 * (float(x) - 1), 4)] for t, x in s.items() if pd.notna(x)]


# --- Bücher -----------------------------------------------------------------------------------------------------------------
def _satz(s) -> str:
    return s.text


def _kasse_text(k, frei: float | None) -> str:
    teile = [geld(b, w) for w, b in sorted(k.kasse.items())]
    text = f"Freie Kasse {euro(frei)}" if frei is not None else "Kasse"
    if len(teile) > 1 or frei is None:
        text += f" ({' und '.join(teile)})" if frei is not None else f" {' und '.join(teile)}"
    if k.reserviert:
        text += ", davon reserviert " + " und ".join(geld(b, w) for w, b in sorted(k.reserviert.items()))
    return text


def _position(p, technik: bool) -> dict:
    luft = None if p.stop is None or not p.kurs_eur else 1 - p.stop / p.kurs_eur
    voll = p.name or p.ticker
    kurz = kurzname(p.ticker)
    return {"titel": kurz, "zusatz": voll if voll != kurz else ansicht.kuerzel(p.ticker), "stueck": zahl(p.stueck, 0 if float(p.stueck).is_integer() else 4),
            "kaufkurs": geld(p.kaufkurs, p.waehrung), "kurs": geld(p.kurs, p.waehrung) if p.kurs is not None else "fehlt",
            "wert": euro(p.wert_eur), "anteil": prozent(p.anteil, vorzeichen=False), "anteil_zahl": None if p.anteil is None else round(p.anteil, 4),
            "gewinn": prozent(p.gv_proz), "gewinn_eur": euro(p.gv_eur, vorzeichen=True), "richtung": richtung(p.gv_proz),
            "gekauft": tag(p.gekauft_am) if p.gekauft_am else "–", "stop": geld(p.stop, "EUR") if p.stop is not None else ("fehlt" if technik else "kein Stop"),
            "luft": prozent(luft, vorzeichen=False) if luft is not None else ("–" if technik else "kein Stop"), "luft_zahl": luft}


def _massnahmen(journal, buch: str) -> dict:
    """Stopp, Quittungen und Kapitalmaßnahmen, die auf Jakob warten."""
    from tradingbot.betrieb import buchstopp, kapitalmassnahmen as km

    e = buchstopp.gestoppt(journal).get(buch)
    return {"stopp": None if e is None else {"text": buchstopp.kurz(buch, e), "quittierbar": bool(e.get("abweichung_weg"))},
            "bestaetigen": [{"beleg": m["beleg_id"], "text": m["text"], "bestaetigbar": bool(m["bestaetigbar"])} for m in km.bestaetigung_offen(journal, buch)],
            "flex_split": [{"beleg": b, "text": f"Split {v['ticker']} {zahl(float(v['r']), 4).rstrip('0').rstrip(',')} aus Flex übernehmen"}
                           for b, v in sorted(km.flex_split_offen(journal, buch).items())],
            "form8937": [{"beleg": m["beleg_id"], "text": m["text"]} for m in km.form8937_offen(journal, buch)]}


def buch(k, erg, journal, bk: dict, cashflow: dict | None = None, meldungen=None) -> dict:
    """Ein Buch für Bücherseite und Detailseite. `k`: ansicht.BuchKarte; `cashflow`: Ablage aus oberflaeche/cashflow.laden;
    `meldungen`: Ticker → Nachrichten und offizielle Meldungen (Steuerung.meldungen_zu), None = nicht zeigen."""
    from tradingbot.oberflaeche import cashflow as cf
    from tradingbot.betrieb.laufvergleich import alter_buchwert, grund_ohne_vorschlag
    from tradingbot.kennzahlen.performance import max_drawdown

    t = buchtext(k.buch)
    werte, einz = journal.buchwerte(k.buch), ansicht.einzahlungen(journal, k.buch)
    linie = verlauf_buch(werte, einz)
    welt = verlauf_welt(erg.spyi, einz, linie.index)
    heute = (getattr(erg, "buchwerte", None) or {}).get(k.buch)
    try:
        frei = journal.kasse_bewertet(k.buch, getattr(erg, "fx", {}) or {})
    except ValueError:
        frei = None                                          # Devisenkurs fehlt: Beträge je Währung statt einer falschen Summe
    unterschied = None if k.rendite is None or k.rendite_spyi is None else k.rendite - k.rendite_spyi
    rueckgang = float(max_drawdown(linie)["max_drawdown"]) if len(linie) > 1 else None
    vorschlaege = [bv.vorschlag.id for bv, _ in erg.vorschlaege if bv.vorschlag.buch == k.buch]
    try:
        grund = "" if vorschlaege else grund_ohne_vorschlag(erg, journal, k.buch)
    except Exception as f:  # noqa: BLE001 – der Grund ist nur Zusatz
        grund = f"Grund nicht bestimmbar ({type(f).__name__})"
    alt = None if heute is not None or k.wert is None else alter_buchwert(journal, k.buch)
    return {
        "id": k.buch, "name": t.name, "kurz": t.kurz, "echt": k.art == "real", "wert": euro(k.wert), "wert_alt": alt, "wert_tag": tag(k.wert_tag),
        "wert_modell": euro(k.wert_modell, 2), "wert_genau": euro(k.wert, 2),
        "rendite": prozent(k.rendite), "rendite_richtung": richtung(k.rendite), "welt": prozent(k.rendite_spyi),
        "unterschied": "–" if unterschied is None else f"{zahl(100 * unterschied, 1, True)} Punkte", "unterschied_richtung": richtung(unterschied),
        "rueckgang": prozent(rueckgang), "kasse": euro(frei), "kasse_text": _kasse_text(k, frei),
        "kasse_anteil": None if frei is None or not k.wert else round(max(0.0, frei / k.wert), 4),
        "start": f"seit {tag(k.messbeginn, jahr=True)}, Start mit {euro(k.budget)}" if k.messbeginn else "noch nicht gestartet",
        "linie": _punkte(linie), "linie_welt": _punkte(welt),
        "ziel": _satz(t.ziel), "regeln": [[n, _satz(s)] for n, s in t.regeln], "wissen": [_satz(s) for s in t.wissen],
        "positionen": [_position(p, k.technik) for p in k.positionen], "technik": k.technik,
        "offene": [{"text": f"{({'KAUF': 'Kaufen', 'VERKAUF': 'Verkaufen'}).get(z['art'], 'Tauschen')}: {zahl(z['stueck'])} × {kurzname(z['ticker'])}",
                    "limit": "ohne Limit" if z["limit"] is None else f"Limit {geld(z['limit'], z['waehrung'])}",
                    "status": "unklar, bitte in IBKR prüfen" if z["status"] == "unbestaetigt" else "wartet auf Ausführung", "order": str(z["order_id"] or "")}
                   for z in k.offene],
        "firmen": [{"titel": kurzname(p.ticker), **cf.firma(cashflow, p.ticker)} for p in k.positionen] if k.buch.startswith("fundamental") else [],
        "meldungen": [{"titel": kurzname(p.ticker), **meldungen(p.ticker)} for p in k.positionen] if meldungen else [],
        "zusatz": einheitlich(k.zusatz), "risiko": einheitlich(k.risiko),
        "vorschlaege": len(vorschlaege), "grund": einheitlich(grund), "sammel": bk.get("freigabe") != "einzeln", **_massnahmen(journal, k.buch)}


# --- Umschichtung (Lesemodul von Fenster 1) -----------------------------------------------------------------------------------
def umschichtung(erg, journal, betrieb: dict, jetzt: datetime) -> dict[str, dict]:
    """Hinweiszeile je Buch: Stand live aus betrieb/umschichtung.py (nach einer Freigabe verschwindet sie), dazu der ausführliche Text
    des Laufs. Schreibt nichts (`umschichtung.meldungen` würde den Ablauf der Frist im Journal festhalten und wird hier nie gerufen)."""
    from tradingbot.betrieb import umschichtung as um

    aus: dict[str, dict] = {}
    frueh, t = um.zu_frueh(jetzt, betrieb), um.termin(jetzt, betrieb)
    texte = {b: next((str(m) for m in getattr(erg, "umschichtung", []) if f"Umschichtung {b} " in m), "") for b in um.buecher(betrieb)}
    if frueh:
        return {b: {"text": f"Umschichtung heute, aber erst ab {t.beginn:%H:%M} Uhr.", "genauer": frueh, "art": "fehler"} for b in texte}
    if t is None:
        return {}
    uhr = jetzt.replace(tzinfo=None) if jetzt.tzinfo is None else jetzt.astimezone(um.BERLIN).replace(tzinfo=None)
    frist = f"letzte Frist {tag(t.frist, jahr=True)}, 24 Uhr"
    for s in um.staende(journal.db, betrieb, t, jetzt):
        if uhr.date() > t.frist:
            if texte[s.buch]:                                # nur im Lauf, der den Ablauf meldet
                aus[s.buch] = {"text": "Umschichtung verfallen.", "genauer": texte[s.buch], "art": "fehler"}
        elif s.erledigt:
            if s.unterwegs:
                aus[s.buch] = {"text": f"Umschichtung läuft: {s.ausgefuehrt} ausgeführt, {s.unterwegs} unterwegs.", "genauer": "", "art": "info"}
        elif not s.gerechnet:
            aus[s.buch] = {"text": f"Umschichtung steht aus, {frist}.", "genauer": texte[s.buch], "art": "fehler"}
        elif s.freigebbar:
            aus[s.buch] = {"text": f"Umschichtung noch nicht freigegeben: {s.text()}. Freigeben bis heute 24 Uhr, {frist}.", "genauer": texte[s.buch], "art": "hinweis"}
        else:
            was = f"{s.text()} nicht freigegeben" if s.offen else f"{s.verkauf_gescheitert} Verkäufe nicht ausgeführt"
            aus[s.buch] = {"text": f"Umschichtung steht aus, {frist} ({was}).", "genauer": texte[s.buch], "art": "fehler"}
    return aus


def namen_verbinden(namen: list[str]) -> str:
    """„Fundamental A und B“, sonst „X, Y und Z“."""
    if len(namen) > 1 and all(" " in n for n in namen) and len({n.rsplit(" ", 1)[0] for n in namen}) == 1:
        namen = [namen[0], *[n.rsplit(" ", 1)[1] for n in namen[1:]]]
    return namen[0] if len(namen) == 1 else f"{', '.join(namen[:-1])} und {namen[-1]}"


def zusammenfassen(paare: list[tuple[str, dict]]) -> list[dict]:
    """Gleicher Hinweis für mehrere Bücher: ein Kasten, Einzelheiten je Buch darunter. `paare`: (Buchname, {text, art, genauer})."""
    gruppen: dict[tuple, list] = {}
    for name, h in paare:
        gruppen.setdefault((h["text"], h["art"]), []).append((name, h.get("genauer") or ""))
    return [{"text": f"{namen_verbinden([n for n, _ in g])}: {text}", "art": art, "einzeln": [[n, x] for n, x in g if x]} for (text, art), g in gruppen.items()]


# --- Kästen unter der Tabelle -------------------------------------------------------------------------------------------------
def seit_letztem_lauf(erg, journal, betrieb: dict, letzter: dict | None) -> dict:
    """Käufe, Verkäufe und Dividenden, die im Stand des letzten Laufs noch fehlten, dazu die Datenlücken von heute.
    `letzter`: Vergleichsstand aus betrieb/laufvergleich.staende."""
    from tradingbot.betrieb.laufvergleich import DIVIDENDEN

    zeilen: list[str] = []
    if letzter is None:
        kopf = "Es gibt noch keinen früheren Lauf zum Vergleichen."
    else:
        kopf = f"Verglichen mit dem Lauf vom {tag(letzter['beginn'])}, {datetime.fromisoformat(letzter['beginn']):%H:%M} Uhr."
        for b in betrieb["buecher"]:
            alt = letzter["buecher"].get(b)
            if alt is None:
                continue
            je: dict[tuple[int, str], float] = {}
            for z in journal.db.execute("SELECT exec_id, richtung, ticker, stueck FROM ausfuehrungen WHERE buch=? ORDER BY zeit, exec_id", (b,)):
                if z["exec_id"] not in set(alt["ausfuehrungen"]):
                    je[z["richtung"], z["ticker"]] = je.get((z["richtung"], z["ticker"]), 0.0) + z["stueck"]
            for r, verb in ((1, "gekauft"), (-1, "verkauft")):
                teile = [f"{zahl(s)} × {kurzname(t)}" for (x, t), s in je.items() if x == r]
                if teile:
                    zeilen.append(f"{buchtext(b).name} hat {_liste(teile)} {verb}.")
            div: dict[tuple[str, str], float] = {}
            for z in journal.db.execute("SELECT beleg_id, art, ticker, waehrung, betrag FROM kassenbuchungen WHERE buch=?", (b,)):
                if z["beleg_id"] not in set(alt["kassenbuchungen"]) and z["art"] in DIVIDENDEN:
                    div[z["ticker"] or "", z["waehrung"]] = div.get((z["ticker"] or "", z["waehrung"]), 0.0) + z["betrag"]
            zeilen += [f"{buchtext(b).name} hat von {kurzname(t)} {geld(x, w)} Dividende bekommen, nach Quellensteuer." for (t, w), x in div.items()]
    luecken = [str(m) for m in getattr(erg, "kurse", [])]
    return {"kopf": kopf, "zeilen": zeilen, "luecken": luecken,
            "leer": "" if zeilen or luecken or letzter is None else "Keine Käufe, Verkäufe, Dividenden oder Datenlücken."}


def _liste(teile: list[str]) -> str:
    return teile[0] if len(teile) == 1 else ", ".join(teile[:-1]) + " und " + teile[-1]


def naechste_stops(karten) -> list[dict]:
    offen = [(1 - p.stop / p.kurs_eur, k.buch, p) for k in karten for p in k.positionen if p.stop is not None and p.kurs_eur]
    return [{"titel": kurzname(p.ticker), "buch": buchtext(b).name, "luft": prozent(x, vorzeichen=False), "gerissen": x < 0}
            for x, b, p in sorted(offen, key=lambda z: z[0])[:ANZAHL_STOPS]]


def termine(jetzt: datetime, betrieb: dict) -> list[dict]:
    """Nächste Termine aus dem Handelskalender: Tageslauf, Regime-Bewertung, Monatsprüfung Momentum, Umschichtung."""
    from tradingbot.betrieb.buecher import erster_handelstag_im_monat, quartalsstichtag
    from tradingbot.betrieb.kalender import ist_handelstag
    from tradingbot.betrieb.regimebuch import naechste_bewertung

    heute = jetzt.date()

    def naechster(bedingung) -> date:
        d = heute + timedelta(days=1)
        while not bedingung(d):
            d += timedelta(days=1)
        return d
    aus = [(naechster(lambda d: ist_handelstag("xetra", d)), "Nächster Tageslauf")]
    if "regime" in betrieb["buecher"]:
        aus.append((naechste_bewertung(heute).date(), "Regime prüft die Lage"))
    if "momentum" in betrieb["buecher"]:
        aus.append((naechster(lambda d: erster_handelstag_im_monat("xetra", d)), "Momentum prüft das Jahresplus"))
    if any(b.startswith("fundamental") for b in betrieb["buecher"]):
        aus.append((naechster(quartalsstichtag), "Fundamental-Bücher schichten um"))
    return [{"tag": tag(d), "text": t} for d, t in sorted(aus, key=lambda x: x[0])]


# --- Ampel, Risiko, Kopf ------------------------------------------------------------------------------------------------------
def ampel(erg, journal, betrieb: dict, *, probe: bool, gateway: dict, jetzt: datetime) -> list[dict]:
    return [{"name": la.name, "farbe": FARBNAMEN.get(la.farbe, "grau"), "text": la.text}
            for la in ansicht.ampel(erg, journal, betrieb, probe=probe, gateway=gateway, jetzt=jetzt)]


def risiko(erg) -> dict | None:
    stichtag, bloecke = ansicht.risiko_gesamt(erg)
    return {"stichtag": stichtag or "–", "bloecke": einheitlich([[n, z] for n, z in bloecke])} if bloecke else None


def lage(erg, buecher: list[dict]) -> dict:
    """Ein Satz unter der Überschrift: Was ist heute los?"""
    gestoppt = [b["name"] for b in buecher if b["stopp"]]
    if erg.gestoppt:
        return {"art": "fehler", "text": "Der Lauf ist gestoppt. Es kann nichts gesendet werden.", "genauer": str(erg.gestoppt)}
    if gestoppt:
        return {"art": "fehler", "text": f"Gestoppt: {_liste(gestoppt)}. Die übrigen Bücher laufen weiter.", "genauer": ""}
    if erg.abgleich == "ok":
        return {"art": "ok", "text": "Bestände und Kasse stimmen mit Interactive Brokers überein.", "genauer": ""}
    return {"art": "hinweis", "text": "Bestände und Kasse sind noch nicht mit Interactive Brokers abgeglichen.", "genauer": ""}


def kopf(erg, *, probe: bool, vorschau: bool = False) -> dict:
    j = erg.jetzt
    return {"datum": f"{WOCHENTAGE[j.weekday()]}, {j.day}. {_monat(j.month)}",
            "konto": "Paper-Konto", "uhr": f"{j:%H:%M}",
            "band": "VORSCHAU, SENDET NIE" if vorschau else "PROBE, SENDET NIE" if probe else ""}


def _monat(m: int) -> str:
    return ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember")[m - 1]


def buecherseite(erg, journal, betrieb: dict, *, letzter: dict | None, jetzt: datetime, cashflow: dict | None = None, meldungen=None) -> dict:
    """Alles für Bücher- und Buchseite. Ein Fehler in einem Teil verdeckt die anderen nicht."""
    from tradingbot.oberflaeche import cashflow as cf

    fehler: list[str] = []

    def teil(name, f, ersatz):
        try:
            return f()
        except Exception as e:  # noqa: BLE001 – Anzeige darf nie den Lauf blockieren
            fehler.append(f"{name} nicht verfügbar ({type(e).__name__})")
            return ersatz
    karten = teil("Übersicht der Bücher", lambda: ansicht.buchuebersicht(journal, betrieb, erg), [])
    buecher = [b for k in karten if (b := teil(f"Buch {buchtext(k.buch).name}", lambda k=k: buch(k, erg, journal, betrieb["buecher"][k.buch], cashflow, meldungen), None))]
    hinweise = teil("Stand der Umschichtung", lambda: umschichtung(erg, journal, betrieb, jetzt), {})
    for b in buecher:
        b["umschichtung"] = h = hinweise.get(b["id"])
        if h and b["grund"].startswith("kein Quartalsstichtag"):   # sonst stünde hier erst der Termin im nächsten Quartal
            b["grund"] = h["text"]
    return {"lage": lage(erg, buecher), "buecher": buecher, "fehler": fehler,
            "buchhinweise": zusammenfassen([(b["name"], b["umschichtung"]) for b in buecher if b["umschichtung"]]),
            "alte_werte": [h["text"] for h in zusammenfassen([(b["name"], {"text": f"Wert vom {b['wert_tag']}, für den Tag des Laufs fehlen Kurse.", "art": ""})
                                                             for b in buecher if b["wert_alt"]])],
            "seit": teil("Seit dem letzten Lauf", lambda: seit_letztem_lauf(erg, journal, betrieb, letzter), {"kopf": "", "zeilen": [], "luecken": [], "leer": "Nicht verfügbar."}),
            "stops": teil("Abstand zu den Stops", lambda: naechste_stops(karten), []), "termine": teil("Termine", lambda: termine(jetzt, betrieb), []),
            "risiko": teil("Risiko-Übersicht", lambda: risiko(erg), None), "erklaerungen": {**ERKLAERUNGEN, **fundamental.erklaerungen(), **cf.ERKLAERUNGEN},
            "umschichtung": [str(m) for m in getattr(erg, "umschichtung", []) if mld.art(m) in (mld.FEHLER, mld.HINWEIS)]}
