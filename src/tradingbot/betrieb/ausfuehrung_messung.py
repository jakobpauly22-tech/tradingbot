"""Messung von Whipsaw, Fehlausbruch und Limit-Ausführung (docs/BETRIEB.md, Quartals-Review, Nachtrag 22.12.2026, W1–W3,
L1, L2). Reine Messung ohne Wirkung auf Regeln, Vorschläge oder Orders; das Quartals-Review ruft sie nur lesend auf.

- **W1 Whipsaw:** Ein Verkauf bringt den Bestand eines Titels auf 0, der nächste Kauf desselben Titels im selben Buch folgt
  nach höchstens N = 20 Handelstagen. Kosten = Gebühren + implizite Kosten + verpasste Rendite
  (Stück_ein · (Eröffnung_ein − Eröffnung_aus)).
- **W2 Fehlausbruch:** Ein Kauf eröffnet aus Bestand 0, nach höchstens N Handelstagen ist der Bestand wieder 0.
  Kosten = Gebühren + implizite Kosten − realisierte Rendite (Σ Verkäufe Stück · Eröffnung − Σ Käufe Stück · Eröffnung).
- Implizite Kosten je Order: Kauf Stück · (Preis − Eröffnung), Verkauf Stück · (Eröffnung − Preis). Fehlt eine
  Eröffnung, rechnet die Rendite mit Ausführungspreisen (enthält dann die impliziten Kosten), markiert „ohne Eröffnung“.
- Abstand = Zahl der Handelstage d mit Tag₁ < d ≤ Tag₂ (Xetra für `.DE`, sonst NYSE).

Dieselben Funktionen laufen auf den Orders aus dem Journal und auf `trades.csv` der Referenzläufe (Backtest-Erwartungswert).
"""
from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

import numpy as np
import pandas as pd

from tradingbot.betrieb.kalender import ist_handelstag

N_HANDELSTAGE = 20
INFO_BIS = 63                                 # Wiedereinstiege nach 21–63 Tagen nur als Information
EPS = 1e-9
SPALTEN = ["buch", "ticker", "tag", "richtung", "stueck", "preis", "eroeffnung", "gebuehr", "angenommen", "ref"]


def boerse(ticker: str) -> str:
    return "xetra" if str(ticker).endswith(".DE") else "nyse"


@lru_cache(maxsize=None)
def _ist_tag(platz: str, d: date) -> bool:
    return ist_handelstag(platz, d)


def handelstage_zwischen(d1, d2, platz: str = "xetra") -> int:
    """Zahl der Handelstage d mit d1 < d ≤ d2."""
    a, b = pd.Timestamp(d1).date(), pd.Timestamp(d2).date()
    n, d = 0, a + timedelta(days=1)
    while d <= b:
        n += _ist_tag(platz, d)
        d += timedelta(days=1)
    return n


def naechster_handelstag(d, platz: str) -> date:
    x = pd.Timestamp(d).date() + timedelta(days=1)
    while not _ist_tag(platz, x):
        x += timedelta(days=1)
    return x


# --- Orders -----------------------------------------------------------------------------------------------------------
def _eroeffnung(kurse, ticker: str, tag) -> float:
    k = kurse(ticker) if kurse else None
    t = pd.Timestamp(tag)
    if k is None or "open" not in k or t not in k.index:
        return float("nan")
    o = float(k.loc[t, "open"])
    return o if np.isfinite(o) and o > 0 else float("nan")


def orders_aus_journal(a: pd.DataFrame, kurse) -> pd.DataFrame:
    """Ausführungen (mit Spalte `tag` = Ausführungstag) → eine Zeile je Order (`order_ref`) und Tag. Preis in
    Handelswährung (`preis`, sonst `preis_eur`), Eröffnung aus dem Kurscache, Gebühren in EUR."""
    if a is None or not len(a):
        return pd.DataFrame(columns=SPALTEN)
    zeilen = []
    for (buch, ref, tag), g in a.groupby(["buch", "order_ref", "tag"], sort=False):
        preise = g["preis"].where(g["preis"].notna(), g["preis_eur"]) if "preis" in g else g["preis_eur"]
        stueck = float(g["stueck"].sum())
        preis = float((preise.astype(float) * g["stueck"]).sum() / stueck) if stueck else float("nan")
        ticker = str(g["ticker"].iloc[0])
        angenommen = bool(g["gebuehr_angenommen"].fillna(0).astype(int).any()) if "gebuehr_angenommen" in g else False
        zeilen.append({"buch": buch, "ticker": ticker, "tag": pd.Timestamp(tag), "richtung": int(g["richtung"].iloc[0]),
                       "stueck": stueck, "preis": preis, "eroeffnung": _eroeffnung(kurse, ticker, tag),
                       "gebuehr": float(g["gebuehr_eur"].sum()), "angenommen": angenommen, "ref": ref})
    return pd.DataFrame(zeilen, columns=SPALTEN).sort_values(["buch", "ticker", "tag", "richtung"]).reset_index(drop=True)


def orders_aus_backtest(trades: pd.DataFrame, buch: str = "backtest") -> pd.DataFrame:
    """`trades.csv` eines Referenzlaufs → Orders (Ausführung = ausfuehrungspreis, Eröffnung = eroeffnung)."""
    if trades is None or not len(trades):
        return pd.DataFrame(columns=SPALTEN)
    t = trades[trades["stueck"] > 0]
    df = pd.DataFrame({"buch": buch, "ticker": t["ticker"].astype(str), "tag": pd.to_datetime(t["datum"]),
                       "richtung": t["richtung"].astype(int), "stueck": t["stueck"].astype(float),
                       "preis": t["ausfuehrungspreis"].astype(float), "eroeffnung": t["eroeffnung"].astype(float),
                       "gebuehr": t["gebuehr"].astype(float), "angenommen": False, "ref": None})
    return df.sort_values(["buch", "ticker", "tag", "richtung"]).reset_index(drop=True)


# --- Fälle ------------------------------------------------------------------------------------------------------------
def _implizit(o) -> float:
    return o["stueck"] * ((o["preis"] - o["eroeffnung"]) if o["richtung"] > 0 else (o["eroeffnung"] - o["preis"]))


def _whipsaw(aus, ein, abstand: int) -> dict:
    mit = np.isfinite(aus["eroeffnung"]) and np.isfinite(ein["eroeffnung"])
    gebuehren = aus["gebuehr"] + ein["gebuehr"]
    implizit = _implizit(aus) + _implizit(ein) if mit else float("nan")
    rendite = ein["stueck"] * ((ein["eroeffnung"] - aus["eroeffnung"]) if mit else (ein["preis"] - aus["preis"]))
    kosten = gebuehren + (implizit if mit else 0.0) + rendite
    kurswert = ein["stueck"] * ein["preis"]
    return {"art": "whipsaw", "buch": ein["buch"], "ticker": ein["ticker"], "von": aus["tag"], "bis": ein["tag"],
            "abstand": abstand, "stueck_aus": aus["stueck"], "preis_aus": aus["preis"], "stueck_ein": ein["stueck"],
            "preis_ein": ein["preis"], "gebuehren": gebuehren, "implizit": implizit, "rendite": rendite, "kosten": kosten,
            "kurswert": kurswert, "kosten_bp": kosten / kurswert * 1e4 if kurswert else float("nan"),
            "ohne_eroeffnung": not mit, "angenommen": bool(aus["angenommen"] or ein["angenommen"])}


def _fehlausbruch(runde: list, abstand: int) -> dict:
    mit = all(np.isfinite(o["eroeffnung"]) for o in runde)
    gebuehren = sum(o["gebuehr"] for o in runde)
    implizit = sum(_implizit(o) for o in runde) if mit else float("nan")
    feld = "eroeffnung" if mit else "preis"
    rendite = sum(o["stueck"] * o[feld] * (-o["richtung"]) for o in runde)          # Verkäufe +, Käufe −
    kosten = gebuehren + (implizit if mit else 0.0) - rendite
    kurswert = sum(o["stueck"] * o["preis"] for o in runde if o["richtung"] > 0)
    kauf = [o for o in runde if o["richtung"] > 0]
    verk = [o for o in runde if o["richtung"] < 0]
    return {"art": "fehlausbruch", "buch": runde[0]["buch"], "ticker": runde[0]["ticker"], "von": runde[0]["tag"],
            "bis": runde[-1]["tag"], "abstand": abstand, "stueck_aus": sum(o["stueck"] for o in verk),
            "preis_aus": verk[-1]["preis"], "stueck_ein": sum(o["stueck"] for o in kauf), "preis_ein": kauf[0]["preis"],
            "gebuehren": gebuehren, "implizit": implizit, "rendite": rendite, "kosten": kosten, "kurswert": kurswert,
            "kosten_bp": kosten / kurswert * 1e4 if kurswert else float("nan"), "ohne_eroeffnung": not mit,
            "angenommen": any(o["angenommen"] for o in runde)}


def faelle(orders: pd.DataFrame, n: int = N_HANDELSTAGE, *, stichtag=None) -> dict:
    """Whipsaw- und Fehlausbruch-Fälle, Ausstiege, Einstiege, Abstände der Wiedereinstiege und offene Beobachtungen.
    `stichtag`: für „offen“ (Ausstieg bzw. Einstieg vor weniger als n Handelstagen, noch ohne Gegenstück)."""
    whipsaw, fehl, aus_tage, ein_tage, abstaende, offen_w, offen_f = [], [], [], [], [], [], []
    for (buch, ticker), g in orders.groupby(["buch", "ticker"], sort=True):
        platz = boerse(ticker)
        bestand, letzter_aus, runde = 0.0, None, []
        for _, o in g.iterrows():
            vor = bestand
            bestand += o["richtung"] * o["stueck"]
            if o["richtung"] > 0:
                if abs(vor) < EPS:
                    ein_tage.append((buch, ticker, o["tag"]))
                    if letzter_aus is not None:
                        d = handelstage_zwischen(letzter_aus["tag"], o["tag"], platz)
                        abstaende.append((buch, ticker, o["tag"], d))
                        if d <= n:
                            whipsaw.append(_whipsaw(letzter_aus, o, d))
                    letzter_aus, runde = None, [o]
                else:
                    runde.append(o)
            else:
                runde.append(o)
                if abs(bestand) < EPS:
                    aus_tage.append((buch, ticker, o["tag"]))
                    if runde and runde[0]["richtung"] > 0:
                        d = handelstage_zwischen(runde[0]["tag"], o["tag"], platz)
                        if d <= n:
                            fehl.append(_fehlausbruch(runde, d))
                    letzter_aus, runde = o, []
        if stichtag is not None:
            if letzter_aus is not None and handelstage_zwischen(letzter_aus["tag"], stichtag, platz) < n:
                offen_w.append((buch, ticker, letzter_aus["tag"]))
            if runde and abs(bestand) > EPS and handelstage_zwischen(runde[0]["tag"], stichtag, platz) < n:
                offen_f.append((buch, ticker, runde[0]["tag"]))
    spalten = ["art", "buch", "ticker", "von", "bis", "abstand", "stueck_aus", "preis_aus", "stueck_ein", "preis_ein",
               "gebuehren", "implizit", "rendite", "kosten", "kurswert", "kosten_bp", "ohne_eroeffnung", "angenommen"]
    return {"whipsaw": pd.DataFrame(whipsaw, columns=spalten), "fehlausbruch": pd.DataFrame(fehl, columns=spalten),
            "ausstiege": pd.DataFrame(aus_tage, columns=["buch", "ticker", "tag"]),
            "einstiege": pd.DataFrame(ein_tage, columns=["buch", "ticker", "tag"]),
            "abstaende": pd.DataFrame(abstaende, columns=["buch", "ticker", "tag", "abstand"]),
            "offen_whipsaw": pd.DataFrame(offen_w, columns=["buch", "ticker", "tag"]),
            "offen_fehlausbruch": pd.DataFrame(offen_f, columns=["buch", "ticker", "tag"])}


def im_zeitraum(df: pd.DataFrame, spalte: str, von, bis) -> pd.DataFrame:
    if df is None or not len(df):
        return df
    t = pd.to_datetime(df[spalte])
    return df[(t >= pd.Timestamp(von)) & (t <= pd.Timestamp(bis))]


def je_100(faelle_anzahl: int, basis: int) -> float:
    return faelle_anzahl / basis * 100 if basis else float("nan")


def fenster_anzahl(f: pd.DataFrame, fenster) -> pd.Series:
    """Fälle je Fenster (d0, d1] des Referenzlaufs (Zuordnung nach `bis`)."""
    t = pd.to_datetime(f["bis"]) if len(f) else pd.Series(dtype="datetime64[ns]")
    return pd.Series([int(((t > d0) & (t <= d1)).sum()) for d0, d1 in fenster], dtype=float)


# --- Limits (L1) und Gültigkeit (L2) ------------------------------------------------------------------------------------
def _schluss_bis(kurse, ticker: str, tag) -> float:
    k = kurse(ticker) if kurse else None
    if k is None or "close" not in k:
        return float("nan")
    c = k.loc[k.index <= pd.Timestamp(tag), "close"].dropna().sort_index()
    return float(c.iloc[-1]) if len(c) else float("nan")


def _tageswerte(kurse, ticker: str, tag) -> tuple[float, float, float]:
    k = kurse(ticker) if kurse else None
    t = pd.Timestamp(tag)
    if k is None or t not in k.index:
        return float("nan"), float("nan"), float("nan")
    z = k.loc[t]
    return tuple(float(z[s]) if s in z and pd.notna(z[s]) else float("nan") for s in ("open", "low", "close"))


GESENDET = ("ausgefuehrt", "verfallen", "abgelehnt")


def limit_kaeufe(v: pd.DataFrame, orders: pd.DataFrame, kurse) -> pd.DataFrame:
    """Je Kauf mit Limit (ohne Devisentausch): Status, Ausführung, Abstand zum Limit, genutzter Puffer, Eröffnung über
    Limit; bei verfallenen Käufen Tief und Schluss des Gültigkeitstags gegen das Limit (L1)."""
    if v is None or not len(v):
        return pd.DataFrame()
    k = v[(v["richtung"] > 0) & v["limit_preis"].notna() & (v["art"] != "fx")]
    zeilen = []
    for _, z in k.iterrows():
        ticker, limit, status = str(z["ticker"]), float(z["limit_preis"]), str(z["status"])
        ref = f"{z['buch']}:{z['id']}"
        o = orders[orders["ref"] == ref] if len(orders) else orders
        schluss = _schluss_bis(kurse, ticker, z["signaltag"])
        erg = {"buch": z["buch"], "ticker": ticker, "signaltag": z["signaltag"], "status": status, "limit": limit,
               "tif": z.get("tif") if isinstance(z.get("tif"), str) else "OPG", "gesendet": status in GESENDET and pd.notna(z["order_id"]),
               "schluss_signaltag": schluss, "preis": float("nan"), "tag": None, "abstand_bp": float("nan"),
               "puffer_bp": float("nan"), "eroeffnung": float("nan"), "eroeffnung_ueber_limit": None,
               "tief_bp": float("nan"), "schluss_bp": float("nan")}
        if len(o):
            st = float(o["stueck"].sum())
            preis = float((o["preis"] * o["stueck"]).sum() / st)
            tag = pd.Timestamp(o["tag"].min())
            erg.update(preis=preis, tag=tag, abstand_bp=(limit / preis - 1) * 1e4,
                       puffer_bp=(preis / schluss - 1) * 1e4 if np.isfinite(schluss) and schluss > 0 else float("nan"))
        elif erg["gesendet"]:
            erg["tag"] = pd.Timestamp(naechster_handelstag(z["signaltag"], boerse(ticker)))
        if erg["tag"] is not None and erg["gesendet"]:
            eroeff, tief, schl = _tageswerte(kurse, ticker, erg["tag"])
            erg["eroeffnung"] = eroeff
            erg["eroeffnung_ueber_limit"] = None if not np.isfinite(eroeff) else bool(eroeff > limit)
            if status == "verfallen":
                erg["tief_bp"] = (tief / limit - 1) * 1e4 if np.isfinite(tief) else float("nan")
                erg["schluss_bp"] = (schl / limit - 1) * 1e4 if np.isfinite(schl) else float("nan")
        zeilen.append(erg)
    return pd.DataFrame(zeilen)


def eroeffnung_nach_gueltigkeit(orders: pd.DataFrame, v: pd.DataFrame) -> pd.DataFrame:
    """Je Order: Abweichung Preis gegen Eröffnung in bp, Richtung und Gültigkeit (DAY oder OPG, aus `vorschlaege.tif`)."""
    if orders is None or not len(orders):
        return pd.DataFrame(columns=["richtung", "tif", "bp"])
    tif = {f"{z['buch']}:{z['id']}": (z["tif"] if isinstance(z.get("tif"), str) else "OPG") for _, z in v.iterrows()} if len(v) else {}
    o = orders[orders["eroeffnung"].notna()]
    return pd.DataFrame({"richtung": o["richtung"], "tif": [tif.get(r, "unbekannt") for r in o["ref"]],
                         "bp": (o["preis"] / o["eroeffnung"] - 1) * 1e4})
