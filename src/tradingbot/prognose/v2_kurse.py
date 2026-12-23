"""Kurse für Prognose Version 2 (docs/PROGNOSE.md, Nachtrag 23.12.2026 (3)): eigene Ablage, Tiingo-Zähler, Quellenvergleich.

Nur Abruf und Abdeckung: Kein Rückgabewert der Vergleichsfunktion ist ein Kurs oder eine Rendite. Alles endet am 31.12.2024 (Tresor)."""
from __future__ import annotations

import gzip
import json
import os
import time
from datetime import date
from pathlib import Path

import pandas as pd

from tradingbot.backtest.tresor import begrenze, pruefe_kein_betriebsmodus, pruefe_zeitraum
from tradingbot.daten import kurse as yahoo
from tradingbot.daten import tiingo

TAG_S, MONAT_S = 86400, 31 * 86400


class GrenzeErreicht(RuntimeError):
    """Tages- oder Monatsgrenze von Tiingo erreicht; der Abruf lässt sich später fortsetzen."""


class Zaehler:
    """Zählt Tiingo-Abrufe je Tag (24 h) und verschiedene Titel je Monat (31 Tage), angehängt an eine Datei. Die Stundengrenze
    führt TiingoClient über alle Werkzeuge gemeinsam (anfragen.json)."""

    def __init__(self, datei: Path, je_tag: int, titel_je_monat: int, uhr=time.time):
        self.datei, self.je_tag, self.titel_je_monat, self.uhr = Path(datei), je_tag, titel_je_monat, uhr

    def _zeilen(self) -> list[dict]:
        return [json.loads(z) for z in self.datei.read_text(encoding="utf-8").splitlines() if z] if self.datei.exists() else []

    def stand(self) -> dict:
        jetzt = self.uhr()
        z = [x for x in self._zeilen() if jetzt - x["zeit"] < MONAT_S]
        return {"abrufe_24h": sum(jetzt - x["zeit"] < TAG_S and not x.get("vorher") for x in z), "titel": {x["ticker"] for x in z}}

    def pruefen(self, ticker: str) -> None:
        s = self.stand()
        if s["abrufe_24h"] >= self.je_tag:
            raise GrenzeErreicht(f"Tagesgrenze {self.je_tag} erreicht")
        if ticker.lower() not in s["titel"] and len(s["titel"]) >= self.titel_je_monat:
            raise GrenzeErreicht(f"Monatsgrenze {self.titel_je_monat} verschiedene Titel erreicht")

    def eintragen(self, ticker: str, *, zeit: float | None = None, vorher: bool = False) -> None:
        self.datei.parent.mkdir(parents=True, exist_ok=True)
        with self.datei.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"zeit": zeit or self.uhr(), "ticker": ticker.lower(), **({"vorher": True} if vorher else {})}) + "\n")


class Ablage:
    """Kursreihen je Quelle, Ticker und Zeitraum. Was abgelegt ist, wird nicht erneut geholt; so lässt sich ein Abbruch fortsetzen."""

    def __init__(self, wurzel: Path, von: date, bis: date):
        pruefe_zeitraum(bis)
        self.wurzel, self.von, self.bis = Path(wurzel), von, bis

    def _datei(self, quelle: str, ticker: str, von: date, bis: date) -> Path:
        return self.wurzel / quelle / f"{ticker.lower().replace('/', '_')}_{von:%Y%m%d}_{bis:%Y%m%d}.json.gz"

    def vorhanden(self, quelle: str, ticker: str, bis: date | None = None) -> bool:
        return self._datei(quelle, ticker, self.von, min(bis or self.bis, self.bis)).exists()

    def _speichern(self, datei: Path, inhalt) -> None:
        datei.parent.mkdir(parents=True, exist_ok=True)
        teil = datei.with_suffix(".teil")
        with gzip.open(teil, "wt", encoding="utf-8") as f:
            json.dump(inhalt, f)
        os.replace(teil, datei)

    def _spanne(self, von, bis) -> tuple[date, date]:
        von, bis = max(von or self.von, self.von), min(bis or self.bis, self.bis)
        pruefe_zeitraum(bis)
        pruefe_kein_betriebsmodus("Abruf für Prognose Version 2")
        return von, bis

    def tiingo(self, ticker: str, client, zaehler: Zaehler, von: date | None = None, bis: date | None = None) -> pd.DataFrame:
        von, bis = self._spanne(von, bis)
        datei = self._datei("tiingo", ticker, von, bis)
        if not datei.exists():
            zaehler.pruefen(ticker)
            zaehler.eintragen(ticker)                        # vor dem Abruf: auch ein gescheiterter zählt bei Tiingo
            roh = client._holen(f"{tiingo.TIINGO_API}/{ticker.lower()}/prices",
                                {"startDate": str(von), "endDate": str(bis), "resampleFreq": "daily"})
            self._speichern(datei, [z for z in roh if z["date"][:10] <= str(bis)])
        with gzip.open(datei, "rt", encoding="utf-8") as f:
            return begrenze(tiingo.normalisieren(json.load(f)))

    def yahoo(self, ticker: str, abrufer=yahoo.yfinance_abruf) -> pd.DataFrame:
        von, bis = self._spanne(None, None)
        datei = self._datei("yahoo", ticker, von, bis)
        if not datei.exists():
            d = begrenze(yahoo.ohne_schluss_trennen(yahoo.normalisieren(abrufer(ticker, von, bis)[0]))[0])
            self._speichern(datei, {"tage": [str(t.date()) for t in d.index], **{s: d[s].tolist() for s in yahoo.SPALTEN}})
        with gzip.open(datei, "rt", encoding="utf-8") as f:
            r = json.load(f)
        return pd.DataFrame({s: r[s] for s in yahoo.SPALTEN}, index=pd.DatetimeIndex(r["tage"], name="datum"), dtype=float)


def _ereignis_weicht_ab(a: pd.Series, b: pd.Series, toleranz: float) -> pd.Series:
    """Tage, an denen ein Ereignis nur in einer Reihe steht oder um mehr als `toleranz` abweicht."""
    gross = pd.concat([a.abs(), b.abs()], axis=1).max(axis=1)
    return (gross > 0) & ((a - b).abs() > toleranz * gross)


def vergleiche(y: pd.DataFrame, t: pd.DataFrame, *, toleranz_schluss: float, toleranz_dividende: float, anteil_auffaellig: float) -> dict:
    """Zählt abweichende Tage zweier Reihen im Bot-Format nach Art (Regeln: docs/PROGNOSE.md, Nachtrag 23.12.2026 (3))."""
    tage, beide = y.index.union(t.index), y.index.intersection(t.index)
    if y.empty or t.empty:
        return {"tage": len(tage), "auffaellig": True, "anteil": 1.0, "ohne_quelle": "yahoo" if y.empty else "tiingo", "schluss": 0,
                "schluss_wegen_split": 0, "fehlt_yahoo": len(tage) - len(y), "fehlt_tiingo": len(tage) - len(t), "split": 0, "dividende": 0,
                "umgerechnet": False}
    faktor = float((y.loc[beide, "close"] / t.loc[beide, "close"]).iloc[-20:].median()) if len(beide) else 1.0
    umgerechnet = abs(faktor - 1) > toleranz_schluss
    if umgerechnet:
        t = t.assign(close=t["close"] * faktor, dividende=t["dividende"] * faktor)
    a, b = y.loc[beide], t.loc[beide]
    schluss = (a["close"] / b["close"] - 1).abs() > toleranz_schluss
    split = _ereignis_weicht_ab(a["split"].where(a["split"] != 1, 0), b["split"].where(b["split"] != 1, 0), toleranz_schluss)
    dividende = _ereignis_weicht_ab(a["dividende"], b["dividende"], toleranz_dividende)
    letzter = split[split].index.max() if split.any() else None
    fehlt = tage.difference(beide)
    ab = int((schluss | split | dividende).sum()) + len(fehlt)
    return {"tage": len(tage), "auffaellig": ab / len(tage) > anteil_auffaellig, "anteil": ab / len(tage), "ohne_quelle": "",
            "schluss": int(schluss.sum()), "schluss_wegen_split": int(schluss[schluss.index < letzter].sum()) if letzter is not None else 0,
            "fehlt_yahoo": len(tage.difference(y.index)), "fehlt_tiingo": len(tage.difference(t.index)), "split": int(split.sum()),
            "dividende": int(dividende.sum()), "umgerechnet": umgerechnet}


def tiingo_zeile(kandidaten: list[str], liste: pd.DataFrame, erster, letzter, abmeldungen: list[str]) -> dict:
    """Tiingo-Symbol mit Zeitraum für eine ausgeschiedene Firma; ein Kürzel allein genügt nie (wiederverwendete Ticker).

    `liste`: ticker, startDate, endDate (US-Dollar). Verlangt wird Beginn bis 10 Tage nach dem ersten Stichtag und ein Ende, das zur
    Abmeldung bei der SEC passt (45 Tage) oder den letzten Stichtag erreicht. Rückgabe {status, symbol, von, bis}; status: gefunden |
    vor_erstem_stichtag (Handel endete vorher) | nicht_gefunden."""
    erster, letzter = pd.Timestamp(erster), pd.Timestamp(letzter)
    ab = [pd.Timestamp(x) for x in abmeldungen]
    treffer, vorher = [], False
    for r in liste[liste["ticker"].isin({k.upper().replace(".", "-") for k in kandidaten})].itertuples():
        if pd.isna(r.startDate) or pd.isna(r.endDate):
            continue
        abstand = min((abs((r.endDate - x).days) for x in ab), default=9999)
        if r.startDate <= erster and r.endDate < erster and (erster - r.endDate).days <= 120:
            vorher = True
        elif r.startDate <= erster + pd.Timedelta(days=10) and r.endDate >= erster and (abstand <= 45 or r.endDate >= letzter):
            treffer.append((abstand > 45, abstand, r.ticker, r.startDate.date(), r.endDate.date()))
    if treffer:
        _, _, symbol, von, bis = min(treffer)
        return {"status": "gefunden", "symbol": symbol, "von": von, "bis": bis}
    return {"status": "vor_erstem_stichtag" if vorher else "nicht_gefunden", "symbol": "", "von": None, "bis": None}


def deckung(reihe: pd.DataFrame, stichtage: list) -> dict:
    """Nur Zählung je Firma: Stichtage mit Kurs, davor (Reihe beginnt später), danach (Reihe schon zu Ende), Lücke dazwischen."""
    s = pd.DatetimeIndex(stichtage)
    if reihe.empty:
        return {"stichtage": len(s), "mit_kurs": 0, "davor": len(s), "danach": 0, "luecke": 0}
    da = s.isin(reihe.index)
    return {"stichtage": len(s), "mit_kurs": int(da.sum()), "davor": int((s < reihe.index[0]).sum()), "danach": int((s > reihe.index[-1]).sum()),
            "luecke": int((~da & (s >= reihe.index[0]) & (s <= reihe.index[-1])).sum())}


def tagesumsatz_median(reihe: pd.DataFrame, stichtag, tage: int = 60) -> float | None:
    """Handelbarkeit: Median von Schluss mal Stückzahl der letzten `tage` Handelstage vor dem Stichtag; None bei weniger als `tage`."""
    r = reihe[reihe.index < pd.Timestamp(stichtag)].iloc[-tage:]
    return float((r["close"] * r["volume"]).median()) if len(r) == tage else None
