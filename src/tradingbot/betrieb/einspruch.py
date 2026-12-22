"""Einspruch-Protokoll (Jakob 22.12.2026; Festlegungen E1–E6 in docs/BETRIEB.md, Quartals-Review, Nachtrag Einspruch-Protokoll,
vor Code und Zahlen committet in 2469c1b).

Jakob vermerkt, welche Vorschläge er mit echtem Geld abgelehnt hätte. Reines Protokoll: eigene Datei
`daten/betrieb/einsprueche.jsonl` (nur anhängend, SHA-Kette wie `prognose_vorwaerts.ungeprueft_lesen`), keine Wirkung auf
Vorschlag, Urteil, Freigabe, Order, Bestand oder Journal. Die Auswertung liest nur und gehört zum Quartals-Review.

Vorzeichen überall: positiv = Der Einspruch hätte Geld gespart.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from tradingbot.betrieb import ausfuehrung_messung as am
from tradingbot.betrieb.kalender import boerse_von, ist_handelstag

DATEI = "einsprueche.jsonl"
BEGINN = date(2026, 12, 22)                    # E4: Gruppe „ohne Einspruch“ erst ab diesem Signaltag
SONSTIGES = "Sonstiges"
GRUENDE = ("Signal unplausibel", "Kosten", "Nachricht oder Ereignis", "Datenfehler vermutet", "Klumpen",
           "Kein Verkauf im Rücksetzer", SONSTIGES)
EINSPRUCH, RUECKNAHME = "einspruch", "ruecknahme"
G_EINSPRUCH, G_OHNE, G_NACHTRAEGLICH = "einspruch", "ohne", "nachtraeglich"
OEFFNUNG = {"xetra": (time(9, 0), ZoneInfo("Europe/Berlin")), "nyse": (time(9, 30), ZoneInfo("America/New_York"))}
BEWERTET, OFFEN, NICHT_BEWERTBAR, NICHT_AUSGEFUEHRT = "bewertet", "offen", "nicht bewertbar", "nicht ausgeführt"


def _zeit(x, zone: str) -> pd.Timestamp:
    """Zeitstempel mit Zeitzone; ohne Angabe gilt `zone` (Ausführungen: UTC, sonst Berlin)."""
    t = pd.Timestamp(str(x))
    return t.tz_localize(zone) if t.tzinfo is None else t


def grenze(erstellt, ticker: str) -> datetime:
    """E3: erste Börseneröffnung nach der Erstellung des Vorschlags (Xetra für `.DE`, sonst NYSE)."""
    platz = boerse_von(ticker)
    uhr, zone = OEFFNUNG[platz]
    t = _zeit(erstellt, "Europe/Berlin").tz_convert(zone).to_pydatetime()
    d = t.date()
    while not (ist_handelstag(platz, d) and datetime.combine(d, uhr, zone) > t):
        d += timedelta(days=1)
    return datetime.combine(d, uhr, zone)


# --- Protokoll (E1–E3) --------------------------------------------------------------------------------------------------------
class Protokoll:
    """Datei der Einsprüche. `datei` ist der Pfad im Betriebsbereich; in einer Probe schreibt die Probe-Schicht."""

    def __init__(self, datei: Path):
        self.datei = Path(datei)

    def saetze(self) -> list[dict]:
        from tradingbot.betrieb.prognose_vorwaerts import ungeprueft_lesen
        from tradingbot.daten.schicht import lesepfad

        return ungeprueft_lesen(lesepfad(self.datei))

    def _anhaengen(self, satz: dict) -> None:
        from tradingbot.betrieb.prognose_vorwaerts import _ungeprueft_anhaengen
        from tradingbot.daten.schicht import lesepfad, schreibpfad

        _ungeprueft_anhaengen(lesepfad(self.datei), schreibpfad(self.datei), [satz])

    def stand(self) -> dict[str, dict]:
        return stand(self.saetze())

    def eintragen(self, vorschlag, grund: str, text: str, jetzt: datetime, *, vermerk: str = "") -> str:
        """`vorschlag`: Zeile des Journals (id, buch, ticker, art, richtung, stueck, signaltag, erstellt, status)."""
        v, text = dict(vorschlag), " ".join(str(text or "").split())
        if grund not in GRUENDE:
            raise ValueError("Einspruch: bitte einen Grund auswählen")
        if grund == SONSTIGES and not text:
            raise ValueError("Einspruch: „Sonstiges“ braucht eine kurze Begründung")
        if v["art"] == "fx" or v.get("status") == "veto":
            raise ValueError("Einspruch: nicht bei Veto oder Devisentausch")
        g = grenze(v["erstellt"], v["ticker"])
        jetzt = _zeit(jetzt.isoformat(), "Europe/Berlin").to_pydatetime()
        self._anhaengen({"art": EINSPRUCH, "vorschlag": v["id"], "buch": v["buch"], "ticker": v["ticker"], "richtung": int(v["richtung"]),
                         "stueck": float(v["stueck"]), "signaltag": str(v["signaltag"])[:10], "grund": grund, "text": text,
                         "zeit": jetzt.isoformat(timespec="seconds"), "grenze": g.isoformat(timespec="seconds"), "vermerk": vermerk})
        return f"Einspruch vermerkt (nur Protokoll, ohne Wirkung): {_kurz(v)}, {grund}" + (", nachträglich" if jetzt >= g else "")

    def zuruecknehmen(self, vorschlag_id: str, jetzt: datetime) -> str:
        e = self.stand().get(vorschlag_id)
        if e is None or e["zurueckgenommen"]:
            raise ValueError("Einspruch: nichts zurückzunehmen")
        jetzt = _zeit(jetzt.isoformat(), "Europe/Berlin").to_pydatetime()
        self._anhaengen({"art": RUECKNAHME, "vorschlag": vorschlag_id, "zeit": jetzt.isoformat(timespec="seconds")})
        spaet = jetzt >= datetime.fromisoformat(e["grenze"])
        return f"Einspruch zurückgenommen: {_kurz(e)}" + (" – nach der Börseneröffnung, er zählt weiter" if spaet else "")


def _kurz(v: dict) -> str:
    return f"{v['buch']} {'Kauf' if int(v['richtung']) > 0 else 'Verkauf'} {float(v['stueck']):g} {v['ticker']}"


def stand(saetze: list[dict], ausgefuehrt: dict[str, pd.Timestamp] | None = None) -> dict[str, dict]:
    """Je Vorschlag der geltende Einspruch (E1, E3): Zeit des ersten nicht zurückgenommenen, letzter Grund und Text,
    `nachtraeglich`, `zurueckgenommen` (Zeit der Rücknahme ab der Grenze, der Einspruch zählt weiter) oder None.
    `ausgefuehrt`: erste Ausführung je Vorschlag; war sie früher als die Eröffnung, gilt sie als Grenze."""
    aus: dict[str, dict] = {}
    for s in saetze:
        i = s["vorschlag"]
        if s["art"] == EINSPRUCH:
            if i in aus:
                aus[i] = {**aus[i], "grund": s["grund"], "text": s["text"], "vermerk": s.get("vermerk") or aus[i]["vermerk"], "zurueckgenommen": None}
            else:
                g = min([_zeit(s["grenze"], "Europe/Berlin")] + ([ausgefuehrt[i]] if ausgefuehrt and i in ausgefuehrt else []))
                aus[i] = {**s, "grenze": g.isoformat(), "nachtraeglich": _zeit(s["zeit"], "Europe/Berlin") >= g, "zurueckgenommen": None}
        elif i in aus:
            if _zeit(s["zeit"], "Europe/Berlin") < _zeit(aus[i]["grenze"], "Europe/Berlin"):
                del aus[i]
            else:
                aus[i]["zurueckgenommen"] = s["zeit"]
    return aus


# --- Auswertung (E4, E5) --------------------------------------------------------------------------------------------------------
def _tag_nach(tag, n: int, platz: str) -> date:
    d = pd.Timestamp(tag).date()
    for _ in range(n):
        d = am.naechster_handelstag(d, platz)
    return d


def _split_zwischen(k, von, bis) -> bool:
    if k is None or "split" not in k:
        return False
    s = k.loc[(k.index > pd.Timestamp(von)) & (k.index <= pd.Timestamp(bis)), "split"].fillna(0.0).astype(float)
    return bool(((s != 0.0) & (s != 1.0)).any())


def _fall(o, danach: pd.DataFrame, bestand: float, kurse, fx: float, stichtag, n: int) -> dict:
    """E5 für eine Order `o`; `danach`: spätere Orders desselben Titels im Buch, `bestand`: Bestand nach `o`.
    Gegenstück: beim Verkauf der nächste Kauf, beim Kauf die Order, die den Bestand auf 0 bringt."""
    platz, s, p0 = am.boerse(o["ticker"]), float(o["stueck"]), float(o["preis"])
    gegen = None
    for _, x in danach.iterrows():
        bestand += x["richtung"] * x["stueck"]
        if (o["richtung"] < 0 and x["richtung"] > 0) or (o["richtung"] > 0 and abs(bestand) < am.EPS):
            gegen = x if am.handelstage_zwischen(o["tag"], x["tag"], platz) <= n else None
            break
    ende = pd.Timestamp(gegen["tag"]) if gegen is not None else pd.Timestamp(_tag_nach(o["tag"], n, platz))
    aus = {"von": o["tag"], "bis": ende, "gegenstueck": gegen is not None, "wert": np.nan, "wert_bp": np.nan, "abgleich": ""}
    if gegen is None and ende > pd.Timestamp(stichtag):
        return {**aus, "stand": OFFEN}
    k = kurse(o["ticker"]) if kurse else None
    if gegen is not None:
        p1 = float(gegen["preis"])
    else:
        p1 = float(k.loc[ende, "close"]) if k is not None and ende in k.index else np.nan
    if not (np.isfinite(p0) and np.isfinite(p1) and p0 > 0) or _split_zwischen(k, o["tag"], ende):
        return {**aus, "stand": NICHT_BEWERTBAR}
    gebuehr = float(o["gebuehr"]) + (float(gegen["gebuehr"]) * min(1.0, s / float(gegen["stueck"])) if gegen is not None else 0.0)
    wert = -o["richtung"] * s * (p1 - p0) * fx + gebuehr
    return {**aus, "stand": BEWERTET, "wert": wert, "wert_bp": wert / (s * p0 * fx) * 1e4}


def _abgleich(o, f: dict, faelle: dict | None) -> dict:
    """Abgleich mit W1/W2: Kosten des Whipsaw- bzw. Fehlausbruch-Falls übernehmen statt neu rechnen (gleiches Vorzeichen)."""
    if faelle is None or f["stand"] != BEWERTET:
        return f
    art, stueck, name = ("whipsaw", "stueck_aus", "W1") if o["richtung"] < 0 else ("fehlausbruch", "stueck_ein", "W2")
    w = faelle[art]
    w = w[(w["ticker"] == o["ticker"]) & (w["von"] == o["tag"]) & ((w[stueck] - o["stueck"]).abs() < am.EPS)] if len(w) else w
    if not len(w):
        return f
    return {**f, "wert": float(w.iloc[0]["kosten"]), "wert_bp": float(w.iloc[0]["kosten_bp"]), "abgleich": name}


def auswerten(buch: str, saetze: list[dict], vorschlaege: pd.DataFrame, ausfuehrungen: pd.DataFrame, orders: pd.DataFrame,
              kurse, stichtag, *, faelle: dict | None = None, n: int = am.N_HANDELSTAGE) -> pd.DataFrame:
    """Je Order des Buchs mit Einspruch oder in der Vergleichsgruppe eine Zeile, dazu Einsprüche ohne Ausführung.
    `orders`: `am.orders_aus_journal` des Buchs bis zum Stichtag; `faelle`: `am.faelle` (nur Bücher mit W1/W2)."""
    spalten = ["vorschlag", "buch", "ticker", "richtung", "gruppe", "grund", "text", "vermerk", "zeit", "zurueckgenommen", "stand",
               "status", "von", "bis", "gegenstueck", "wert", "wert_bp", "abgleich"]
    v = {z["id"]: z for _, z in vorschlaege.iterrows()} if len(vorschlaege) else {}
    erste, fx = {}, {}
    for ref, g in ausfuehrungen.groupby("order_ref") if len(ausfuehrungen) else ():
        erste[str(ref).split(":", 1)[-1]] = min(_zeit(z, "UTC") for z in g["zeit"])
        m = g["preis"].notna() if "preis" in g else pd.Series(False, index=g.index)
        fx[ref] = float((g["preis_eur"] * g["stueck"])[m].sum() / (g["preis"] * g["stueck"])[m].sum()) if m.any() else 1.0
    einsprueche = {i: e for i, e in stand(saetze, erste).items() if e["buch"] == buch}
    zeilen, gesehen = [], set()
    for _, g in orders.groupby("ticker", sort=True) if len(orders) else ():
        g, bestand = g.reset_index(drop=True), 0.0
        for i, o in g.iterrows():
            bestand += o["richtung"] * o["stueck"]
            vid = str(o["ref"]).split(":", 1)[-1]
            e, z = einsprueche.get(vid), v.get(vid)
            if e is None and (z is None or date.fromisoformat(str(z["signaltag"])[:10]) < BEGINN):
                continue
            gesehen.add(vid)
            f = _abgleich(o, _fall(o, g.iloc[i + 1:], bestand, kurse, fx.get(o["ref"], 1.0), stichtag, n), faelle)
            gruppe = G_OHNE if e is None else G_NACHTRAEGLICH if e["nachtraeglich"] else G_EINSPRUCH
            zeilen.append({"vorschlag": vid, "buch": buch, "ticker": o["ticker"], "richtung": int(o["richtung"]), "gruppe": gruppe,
                           **{x: (e or {}).get(x) or "" for x in ("grund", "text", "vermerk", "zeit", "zurueckgenommen")},
                           "status": "ausgefuehrt", **f})
    for vid, e in einsprueche.items():
        if vid not in gesehen and date.fromisoformat(e["signaltag"]) <= pd.Timestamp(stichtag).date():
            zeilen.append({"vorschlag": vid, "buch": buch, "ticker": e["ticker"], "richtung": e["richtung"],
                           "gruppe": G_NACHTRAEGLICH if e["nachtraeglich"] else G_EINSPRUCH, "grund": e["grund"], "text": e["text"],
                           "vermerk": e["vermerk"], "zeit": e["zeit"], "zurueckgenommen": e["zurueckgenommen"] or "",
                           "stand": NICHT_AUSGEFUEHRT, "status": str(v[vid]["status"]) if vid in v else "unbekannt",
                           "von": pd.Timestamp(e["signaltag"]), "bis": pd.NaT, "gegenstueck": False, "wert": np.nan, "wert_bp": np.nan,
                           "abgleich": ""})
    return pd.DataFrame(zeilen, columns=spalten)
