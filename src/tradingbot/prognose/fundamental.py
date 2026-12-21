"""Adapter Fundamental-Engine → Score-Schnittstelle (docs/PROGNOSE.md 2.3, 2.4 Merkmale 1, 2, 5; Nachtrag 18.12.2026).

Quelle ist der Score-Cache `fundamental/<score_cache>` (config/prognose.yaml, heute
`scores_eq_offer_marktwert_roh_bewertung`). Das Modell-Universum je Stichtag ist das gefilterte Universum von Buch A
(`ranglisten_aus_scores`, 2.2). Nur dieser Adapter kennt CIK und Cache; Rang und Ablage sind generisch.

Merkmale (Rohwert → Rang im Modell-Universum, aufsteigend):
1. qualitaet  = `qualitaet` aus `gesamtscore()` (½ Rang Piotroski + ½ Rang −Accruals je SIC-Gruppe)
2. bewertung  = `bewertung` aus `gesamtscore()` (½ Rang E/P + ½ Rang EBIT/EV je SIC-Gruppe)
5. groesse    = `marktwert` des Caches (Marktwert EK am Stichtag in USD, Aktienzahl ab `filed`)
`qualitaet` und `bewertung` sind im Cache Gruppenränge; 2.4 verlangt den Rang im ganzen Modell-Universum, deshalb
wird hier über alle Titel des Stichtags neu gerankt.

`verfuegbar_ab` (Jakob 21.12.2026, Frage a): obere Schranke = jüngstes `verfuegbar_ab` (Handelstag nach `filed`) unter
den SEC-Erstmeldungen der Firma mit `verfuegbar_ab` ≤ Stichtag (dieselbe Regel, nach der die Scores gebaut sind,
`daten/sec.py`). Der Score-Cache selbst führt kein `filed`. Größe: der Stichtag (Schlusskurs des letzten Kurstags bis
zum Stichtag, Aktienzahl vor dem Stichtag bekannt). Erstmeldungen der Vorgänger-CIKs zählen mit (Holding-Umbauten);
ohne Erstmeldungen gilt der Stichtag (gezählt).
"""
from __future__ import annotations

from typing import Callable

import pandas as pd

MERKMALE_FUNDAMENTAL = {"qualitaet", "bewertung", "marktwert"}


def ticker_aus_mitgliedschaften(relevant: pd.DataFrame | None) -> Callable[[int, pd.Timestamp], str]:
    """Ticker einer Firma am Stichtag aus den S&P-500-Mitgliedschaften (Spalten cik, ticker, von, bis):
    Zeile mit von ≤ Tag < bis (leer = offen), sonst die jüngste Zeile mit von ≤ Tag, sonst „CIK<nr>“. Nur Anzeige."""
    if relevant is None or relevant.empty:
        return lambda firma, tag: f"CIK{int(firma)}"
    r = relevant[relevant["cik"].notna()].copy()
    r["cik"] = r["cik"].astype(int)
    r["von"] = pd.to_datetime(r["von"])
    r["bis"] = pd.to_datetime(r["bis"])
    je_firma = {c: g.sort_values("von", na_position="first") for c, g in r.groupby("cik")}

    def ticker(firma, tag) -> str:
        g = je_firma.get(int(firma))
        tag = pd.Timestamp(tag)
        if g is None:
            return f"CIK{int(firma)}"
        ab = g["von"].isna() | (g["von"] <= tag)
        offen = ab & (g["bis"].isna() | (tag < g["bis"]))
        if offen.any():
            return str(g[offen]["ticker"].iloc[-1])
        if ab.any():
            return str(g[ab]["ticker"].iloc[-1])
        return f"CIK{int(firma)}"

    return ticker


def modell_universum(ranglisten: dict, ticker: Callable[[int, pd.Timestamp], str] | None = None) -> dict:
    """Stichtag → DataFrame (firma, ticker) des gefilterten Universums (Buch A)."""
    ticker = ticker or (lambda firma, tag: f"CIK{int(firma)}")
    ergebnis = {}
    for tag, r in sorted(ranglisten.items()):
        tag = pd.Timestamp(tag)
        firmen = [int(f) for f in r["firma"]]
        ergebnis[tag] = pd.DataFrame({"firma": firmen, "ticker": [ticker(f, tag) for f in firmen]})
    return ergebnis


def lese_erstmeldungen_cache(firma) -> pd.DataFrame | None:
    """SEC-Erstmeldungen einer Firma nur aus dem lokalen Cache (kein Abruf), auf die Tresorgrenze begrenzt."""
    from tradingbot.backtest.tresor import begrenze
    from tradingbot.daten.sec import cik10, sec_cache

    tabelle, _ = sec_cache().lesen("sec_erstmeldungen", cik10(firma))
    return None if tabelle is None else begrenze(tabelle, "verfuegbar_ab")


def vorgaenger_aus_universum(universum_tabelle: pd.DataFrame | None) -> dict[int, list[int]]:
    """CIK → Vorgänger-CIKs aus dem eingefrorenen Universum (Spalte `vorgaenger_ciks`, `kursquellen.vorgaenger_ciks`).
    Holding-Umbauten (z. B. DIS 2019, XOM, SKYD) führen eine neue CIK; die Scores davor beruhen auf den Meldungen der
    Vorgänger, deshalb zählen deren Erstmeldungen für die obere Schranke mit."""
    from tradingbot.daten.kursquellen import vorgaenger_ciks

    if universum_tabelle is None or universum_tabelle.empty:
        return {}
    ergebnis: dict[int, list[int]] = {}
    for _, z in universum_tabelle[universum_tabelle["cik"].notna()].iterrows():
        liste = ergebnis.setdefault(int(z["cik"]), [])
        liste.extend(c for c in vorgaenger_ciks(z) if c not in liste and c != int(z["cik"]))
    return {k: v for k, v in ergebnis.items() if v}


def obere_schranke_verfuegbar(universum: dict, lese_erstmeldungen=lese_erstmeldungen_cache,
                              vorgaenger: dict[int, list[int]] | None = None) -> tuple[dict, int]:
    """(firma, Stichtag) → jüngstes `verfuegbar_ab` ≤ Stichtag unter den Erstmeldungen der Firma und ihrer Vorgänger
    (`vorgaenger_aus_universum`); dazu die Anzahl der Paare ohne Erstmeldung (dort gilt der Stichtag)."""
    schranke, ohne = {}, 0
    firmen = sorted({int(f) for u in universum.values() for f in u["firma"]})
    verfuegbar = {}
    for firma in firmen:
        tage = []
        for cik in [firma, *(vorgaenger or {}).get(firma, [])]:
            e = lese_erstmeldungen(cik)
            if e is not None and not e.empty:
                tage.append(pd.to_datetime(e["verfuegbar_ab"]).dropna())
        verfuegbar[firma] = (pd.DatetimeIndex(pd.concat(tage).unique()).sort_values() if tage else pd.DatetimeIndex([]))
    for tag, u in universum.items():
        tag = pd.Timestamp(tag)
        for firma in u["firma"]:
            v = verfuegbar[int(firma)]
            bekannt = v[v <= tag]
            if len(bekannt):
                schranke[(int(firma), tag)] = bekannt[-1]
            else:
                schranke[(int(firma), tag)] = tag
                ohne += 1
    return schranke, ohne


def rohwerte(ranglisten: dict, bewertbar: pd.DataFrame, schranke: dict) -> dict[str, pd.DataFrame]:
    """Rohwerte je Merkmal (Spalten datum, firma, score, verfuegbar_ab) aus Ranglisten und Cache-Zeilen.

    `bewertbar`: zweiter Rückgabewert von `ranglisten_aus_scores` (Spalten stichtag, firma, marktwert)."""
    q, b = [], []
    for tag, r in sorted(ranglisten.items()):
        tag = pd.Timestamp(tag)
        for firma, qual, bew in zip(r["firma"], r["qualitaet"], r["bewertung"]):
            v = schranke.get((int(firma), tag), tag)
            q.append({"datum": tag, "firma": int(firma), "score": float(qual), "verfuegbar_ab": v})
            b.append({"datum": tag, "firma": int(firma), "score": float(bew), "verfuegbar_ab": v})
    mw = bewertbar[["stichtag", "firma", "marktwert"]].rename(columns={"stichtag": "datum", "marktwert": "score"}).copy()
    mw["datum"] = pd.to_datetime(mw["datum"])
    mw["firma"] = mw["firma"].astype(int)
    mw["score"] = mw["score"].astype(float)
    mw["verfuegbar_ab"] = mw["datum"]
    return {"qualitaet": pd.DataFrame(q), "bewertung": pd.DataFrame(b), "marktwert": mw}


def fundamental_merkmale(ranglisten: dict, bewertbar: pd.DataFrame, konfig_prognose: dict, *, schranke: dict,
                         engine_version: str, ticker=None) -> dict[str, pd.DataFrame]:
    """Score-Tabellen (2.3) für alle Merkmale mit `engine: fundamental` aus config/prognose.yaml."""
    from tradingbot.prognose.rang import score_tabelle

    universum = modell_universum(ranglisten, ticker)
    roh = rohwerte(ranglisten, bewertbar, schranke)
    anlageklasse = konfig_prognose["modell_universum"]["anlageklasse"]
    fehlend = float(konfig_prognose["rang"]["fehlend"])
    tabellen = {}
    for name, m in konfig_prognose["merkmale"].items():
        if m["engine"] != "fundamental":
            continue
        if m["quelle"] not in MERKMALE_FUNDAMENTAL:
            raise ValueError(f"Merkmal {name}: unbekannte Quelle {m['quelle']!r} der Fundamental-Engine")
        tabellen[name] = score_tabelle(universum, roh[m["quelle"]], merkmal=name, anlageklasse=anlageklasse,
                                       engine_version=engine_version, fehlend=fehlend)
    return tabellen
