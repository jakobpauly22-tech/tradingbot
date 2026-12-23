"""Schritt 2 von Prognose Version 2: Kurse abrufen und Abdeckung zählen (docs/PROGNOSE.md, Nachtrag 23.12.2026 (3)). Keine Kurse in der Ausgabe.

Aufruf:  .venv\\Scripts\\python tools/prognose_v2_kurse.py --vergleich    30 lebende Firmen, Yahoo gegen Tiingo
"""
from __future__ import annotations

import argparse
import json
import logging
import random
import sys
from datetime import datetime

import pandas as pd

from tradingbot.daten.sec import SecClient
from tradingbot.daten.tiingo import TiingoClient
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration
from tradingbot.prognose.nur_zaehlen import fehlerausgabe_sperren, fehlerort
from tradingbot.prognose.v2_kurse import Ablage, GrenzeErreicht, Zaehler, vergleiche

UNIVERSUM = PROJEKT_WURZEL / "daten" / "prognose" / "v2_universum"
ABLAGE = PROJEKT_WURZEL / "daten" / "prognose" / "v2_kurse"
LEBEND_AB = "2026-06-01"


def zaehler_oeffnen(k: dict) -> Zaehler:
    """Zähler; beim ersten Mal mit den Titeln, die andere Werkzeuge in den letzten 31 Tagen bei Tiingo geholt haben (Dateizeit)."""
    z = Zaehler(ABLAGE / "tiingo_abrufe.jsonl", k["je_tag"], k["titel_je_monat"] - k["reserve_titel"])
    if not z.datei.exists():
        jetzt = datetime.now().timestamp()
        for f in (PROJEKT_WURZEL / "daten" / "cache" / "tiingo").rglob("*.*"):
            if f.parent.name != "tiingo" and jetzt - f.stat().st_mtime < 31 * 86400:
                z.eintragen(f.name.split(".")[0], zeit=f.stat().st_mtime, vorher=True)
    return z


def lebende() -> list[tuple[int, str]]:
    """(CIK, erster Ticker) aller Firmen aus (a), die heute berichten und an NYSE oder Nasdaq notieren."""
    stamm = json.loads((UNIVERSUM / "stammdaten.json").read_text(encoding="utf-8"))
    client, aus = SecClient(), []
    for cik in sorted(pd.read_csv(UNIVERSUM / "mitglieder.csv")["cik"].unique()):
        d = stamm[str(cik)]
        if d and d["ticker"] and d["berichte"] and d["berichte"][-1] >= LEBEND_AB:
            boersen = client.submissions(int(cik))[0].get("exchanges") or []
            if boersen and str(boersen[0]).upper() in ("NYSE", "NASDAQ"):
                aus.append((int(cik), d["ticker"][0]))
    return aus


def vergleich(k: dict, ablage: Ablage, client, zaehler: Zaehler) -> int:
    v = k["vergleich"]
    grund = lebende()
    auswahl = sorted(random.Random(v["startwert"]).sample(grund, v["firmen"]))
    zeilen = []
    for cik, ticker in auswahl:
        z = {"cik": cik, "ticker": ticker, "fehler": ""}
        reihen = {}
        for quelle, holen in (("yahoo", lambda: ablage.yahoo(ticker)), ("tiingo", lambda: ablage.tiingo(ticker, client, zaehler))):
            try:
                reihen[quelle] = holen()
            except GrenzeErreicht:
                raise
            except Exception as f:  # noqa: BLE001
                z["fehler"] += f"{quelle}: {fehlerort(f)} "
                reihen[quelle] = pd.DataFrame(columns=["close", "split", "dividende"], index=pd.DatetimeIndex([]), dtype=float)
        zeilen.append({**z, **vergleiche(reihen["yahoo"], reihen["tiingo"], **{s: v[s] for s in ("toleranz_schluss", "toleranz_dividende", "anteil_auffaellig")})})
    t = pd.DataFrame(zeilen)
    t.to_csv(ABLAGE / "vergleich.csv", index=False)
    print(f"Grundgesamtheit {len(grund)} lebende Firmen aus (a), Auswahl {len(t)}")
    print(t.assign(anteil=(100 * t["anteil"]).round(2)).to_string(index=False))
    n = int(t["auffaellig"].sum())
    print(f"Auffällig: {n} von {len(t)}, erlaubt {v['hoechstens_auffaellig']} → " + ("Massenabruf wie geplant" if n <= v["hoechstens_auffaellig"] else "STOPP"))
    s = zaehler.stand()
    print(f"Tiingo: {s['abrufe_24h']} Abrufe in 24 h, {len(s['titel'])} verschiedene Titel in 31 Tagen")
    return 0 if n <= v["hoechstens_auffaellig"] else 2


def main(argumente=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--vergleich", action="store_true", required=True)
    p.parse_args(argumente)
    fehlerausgabe_sperren()
    logging.getLogger("yfinance").setLevel(logging.CRITICAL)
    k = lade_konfiguration("prognose_v2")["kurse"]
    return vergleich(k, Ablage(ABLAGE, k["von"], k["bis"]), TiingoClient(anfragen_pro_stunde=k["tiingo"]["je_stunde"]), zaehler_oeffnen(k["tiingo"]))


if __name__ == "__main__":
    sys.exit(main())
