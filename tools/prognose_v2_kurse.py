"""Schritt 2 von Prognose Version 2: Kurse abrufen und Abdeckung zählen (docs/PROGNOSE.md, Nachtrag 23.12.2026 (3)). Keine Kurse in der Ausgabe.

Aufruf:  .venv\\Scripts\\python tools/prognose_v2_kurse.py --vergleich    30 lebende Firmen, Yahoo gegen Tiingo
         ... --plan          Quelle und Symbol je Firma, ohne Abruf
         ... --abruf yahoo   Lebende (fortsetzbar, vorhandene Reihen werden übersprungen)
         ... --abruf tiingo  Ausgeschiedene (fortsetzbar, wartet an der Stundengrenze)
         ... --zaehlung      Abdeckung, fehlende Tage, Abgänge, Handelbarkeit aus der Ablage (ohne Kursabruf)
"""
from __future__ import annotations

import argparse
import json
import logging
import random
import sys
from datetime import date, datetime, timedelta

import pandas as pd

from tradingbot.daten.delisting import delisting_grund_mit_korrektur, einreichungen
from tradingbot.daten.sec import SecClient
from tradingbot.daten.tiingo import TiingoClient, lade_tiingo_liste
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration
from tradingbot.prognose.nur_zaehlen import fehlerausgabe_sperren, fehlerort
from tradingbot.prognose.v2_kurse import Ablage, GrenzeErreicht, Zaehler, abschnitte, deckung, tagesumsatz_median, tiingo_zeile, vergleiche

UNIVERSUM = PROJEKT_WURZEL / "daten" / "prognose" / "v2_universum"
ABLAGE = PROJEKT_WURZEL / "daten" / "prognose" / "v2_kurse"
LEBEND_AB = "2026-06-01"
LIONS_GATE = 929351                    # Umstellung statt Insolvenz: auch die zweite Aktie (LGF.A) führt Yahoo nicht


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


def plan(k: dict) -> pd.DataFrame:
    """Quelle und Symbol je Firma und Reihe aus (a): cik, reihe, name, quelle, symbol, von, bis, status, erster und letzter Stichtag.

    Eine Firma hat mehrere Reihen, wenn eine neue Aktie die alte ablöst (`brueche`). Lebende kommen von Yahoo; führt Yahoo die Aktie
    eines Abschnitts nicht (`luecken_ueber_tiingo`), gilt Tiingo mit derselben Zeitraumprüfung."""
    m = pd.read_csv(UNIVERSUM / "mitglieder.csv", parse_dates=["stichtag"])
    stamm = json.loads((UNIVERSUM / "stammdaten.json").read_text(encoding="utf-8"))
    insider = pd.read_parquet(UNIVERSUM / "emittenten.parquet")
    alt = {x["neu"]: x["alt"] for x in lade_konfiguration("prognose_v2")["nachfolger"]}
    hand = {x["cik"]: x for x in k["symbole"]}
    brueche: dict[int, list] = {}
    for x in k["brueche"]:
        brueche.setdefault(x["cik"], []).append(x["neue_aktie_ab"])
    liste = lade_tiingo_liste(max_alter=timedelta(days=400))
    liste = liste[liste["priceCurrency"] == "USD"].assign(ticker=lambda d: d["ticker"].astype(str).str.upper())
    yahoo, zeilen = dict(lebende()), []
    for cik, g in m.groupby("cik"):
        teile = abschnitte(list(g["stichtag"].sort_values()), brueche.get(cik, []))
        letzte_reihe = len(brueche.get(cik, [])) + 1
        for a in teile:
            s = a["stichtage"]
            z = {"cik": cik, "reihe": a["reihe"], "name": stamm[str(cik)]["name"], "erster": s[0].date(), "letzter": s[-1].date()}
            neue_aktie = len(brueche.get(cik, [])) > 0 and a["reihe"] == letzte_reihe and cik != LIONS_GATE
            if cik in yahoo and (cik not in k["luecken_ueber_tiingo"] or neue_aktie):
                zeilen.append({**z, "quelle": "yahoo", "symbol": yahoo[cik], "status": "gefunden", "von": None, "bis": None})
                continue
            h = hand.get(cik, {})
            if h:
                kandidaten = [h["symbol"]]
            else:
                e = insider[insider["cik"].isin([cik, alt.get(cik, cik)])].sort_values("quartal")
                kandidaten = [x for x in dict.fromkeys(e["ticker"][::-1]) if x and x != "NONE"] + stamm[str(cik)]["ticker"]
            abmeldung = stamm[str(cik)]["abmeldung"] + ([str(a["ende_vor"])] if a["ende_vor"] else [])
            r = tiingo_zeile(kandidaten, liste, s[0], s[-1], abmeldung, toleranz_tage=70 if h.get("bis") else 45)
            grenzen = [x for x in (r["bis"], h.get("bis"), a["ende_vor"] and a["ende_vor"] - timedelta(days=1)) if x]
            zeilen.append({**z, "quelle": "tiingo", **r, "bis": min(grenzen) if r["bis"] else None})
    t = pd.DataFrame(zeilen)
    ABLAGE.mkdir(parents=True, exist_ok=True)
    t.to_csv(ABLAGE / "plan.csv", index=False)
    print("Quelle und Status:", t.groupby(["quelle", "status"]).size().to_dict())
    for r in t[t["status"] != "gefunden"].itertuples():
        print(f"    {r.status}: {r.cik} {r.name}, in (a) {r.erster} bis {r.letzter}")
    d = t[t["symbol"].ne("") & t.duplicated(["quelle", "symbol"], keep=False)]
    print(f"Symbol für mehrere Firmen: {d['symbol'].nunique()} {sorted(d['symbol'].unique())}")
    return t


def abruf(quelle: str, k: dict, ablage: Ablage, client, zaehler: Zaehler) -> int:
    t = plan(k)
    t = t[(t["quelle"] == quelle) & (t["status"] == "gefunden")]
    fehler, fertig = [], 0
    for i, r in enumerate(t.itertuples(), 1):
        try:
            d = ablage.yahoo(r.symbol) if quelle == "yahoo" else ablage.tiingo(r.symbol, client, zaehler, bis=r.bis)
            fertig += 1
            if d.empty:
                fehler.append((r.symbol, "leer"))
        except GrenzeErreicht as f:
            print(f"Angehalten: {f}. Derselbe Aufruf setzt fort.")
            break
        except Exception as f:  # noqa: BLE001
            fehler.append((r.symbol, fehlerort(f)))
        if i % 25 == 0:
            print(f"{datetime.now():%H:%M} {quelle}: {i}/{len(t)}", flush=True)
    s = zaehler.stand()
    print(f"{quelle}: {fertig} von {len(t)} abgelegt, Fehler {len(fehler)}: {fehler}")
    print(f"Tiingo: {s['abrufe_24h']} Abrufe in 24 h, {len(s['titel'])} verschiedene Titel in 31 Tagen")
    return 0 if fertig == len(t) else 1


def zaehlung(ablage: Ablage) -> int:
    """Nur Zählungen aus der Ablage. Handelstage = Tage, an denen mindestens die Hälfte der Yahoo-Reihen einen Kurs hat."""
    t = pd.read_csv(ABLAGE / "plan.csv", keep_default_na=False)
    m = pd.read_csv(UNIVERSUM / "mitglieder.csv", parse_dates=["stichtag"])
    reihen, offen = {}, []
    for r in t[t["status"] == "gefunden"].itertuples():
        bis = date.fromisoformat(r.bis) if r.bis else None
        if not ablage.vorhanden(r.quelle, r.symbol, bis):
            offen.append(r.symbol)
            continue
        reihen[(r.cik, r.reihe)] = ablage.yahoo(r.symbol) if r.quelle == "yahoo" else ablage.tiingo(r.symbol, None, None, bis=bis)
    quelle = {(r.cik, r.reihe): r.quelle for r in t.itertuples()}
    spanne = {(r.cik, r.reihe): (pd.Timestamp(r.erster), pd.Timestamp(r.letzter)) for r in t.itertuples()}
    je_tag = pd.Series(1, index=[x for c, d in reihen.items() if quelle[c] == "yahoo" for x in d.index]).groupby(level=0).sum()
    boerse = pd.DatetimeIndex(je_tag[je_tag >= je_tag.max() / 2].index)
    print(f"Reihen in der Ablage {len(reihen)}, noch nicht abgerufen {len(offen)}, Handelstage {len(boerse)}")

    zeilen, umsatz = [], []
    for (cik, nr), d in reihen.items():
        s = m.loc[(m["cik"] == cik) & m["stichtag"].between(*spanne[(cik, nr)]), "stichtag"]
        z = {"cik": cik, "reihe": nr, "quelle": quelle[(cik, nr)], **deckung(d, list(s))}
        im = boerse[(boerse >= d.index[0]) & (boerse <= d.index[-1])] if len(d) else boerse[:0]
        z["fehlende_tage"] = len(im.difference(d.index))
        z["ende"] = d.index[-1].date() if len(d) else None
        zeilen.append(z)
        umsatz += [(x, tagesumsatz_median(d, x)) for x in s if len(d) and x <= d.index[-1]]
    e = pd.DataFrame(zeilen).merge(t[["cik", "reihe", "name", "symbol"]], on=["cik", "reihe"])
    for q, g in e.groupby("quelle"):
        print(f"{q}: {len(g)} Reihen, Firma-Stichtage {g['stichtage'].sum()}, mit Kurs {g['mit_kurs'].sum()}, Reihe beginnt später {g['davor'].sum()}, "
              f"schon beendet {g['danach'].sum()}, Lücke {g['luecke'].sum()} | leere Reihen {int(g['ende'].isna().sum())} | "
              f"Firmen mit fehlenden Tagen {int((g['fehlende_tage'] > 0).sum())}, Tage {g['fehlende_tage'].sum()}")
    for r in e[(e["davor"] > 0) | (e["luecke"] > 0) | (e["fehlende_tage"] > 5)].itertuples():
        print(f"    {r.quelle} {r.symbol} ({r.cik} {r.name}): beginnt später an {r.davor}, Lücke an {r.luecke} Stichtagen, fehlende Tage {r.fehlende_tage}")

    client, korrekturen, ab = SecClient(), lade_konfiguration("universum_korrekturen").get("delisting") or [], []
    stamm = json.loads((UNIVERSUM / "stammdaten.json").read_text(encoding="utf-8"))
    for r in e[(e["quelle"] == "tiingo") & e["ende"].notna()].itertuples():
        if pd.Timestamp(r.ende) >= boerse[-1]:
            ab.append({"cik": r.cik, "grund": "nach 2024", "luecke": None, "schon_beendet": r.danach})
            continue
        sub = client.submissions(r.cik)[0]
        seiten = [client.submissions_seite(x["name"])[0] for x in sub["filings"].get("files", []) if x["filingTo"] >= str(r.ende - timedelta(days=370))]
        grund, _ = delisting_grund_mit_korrektur(r.symbol, einreichungen(sub, seiten), r.ende, korrekturen=korrekturen, cik=r.cik)
        nahe = [x for x in map(pd.Timestamp, stamm[str(r.cik)]["abmeldung"]) if abs((x - pd.Timestamp(r.ende)).days) <= 45]
        luecke = None if not nahe else int(((boerse > pd.Timestamp(r.ende)) & (boerse < min(nahe))).sum())
        ab.append({"cik": r.cik, "grund": grund, "luecke": luecke, "schon_beendet": r.danach})
    if ab:
        ab = pd.DataFrame(ab)
        ab["laenge"] = ab["luecke"].map(lambda x: "ohne Abmeldung in 45 Tagen" if pd.isna(x) else "0" if x == 0 else "1-5" if x <= 5 else "über 5")
        print("Abgänge nach Grund und Handelstagen zwischen letztem Kurs und Abmeldung:")
        print(pd.crosstab(ab["grund"], ab["laenge"]).to_string())
        ab.to_csv(ABLAGE / "abgaenge.csv", index=False)
    u = pd.DataFrame(umsatz, columns=["stichtag", "umsatz"])
    print(f"Handelbarkeit: Firma-Stichtage ohne 60 Handelstage {int(u['umsatz'].isna().sum())} von {len(u)}")
    h = u.dropna().groupby("stichtag")["umsatz"].agg(firmen="size", median="median", unterstes_zehntel=lambda x: x.quantile(0.1))
    h[["median", "unterstes_zehntel"]] = (h[["median", "unterstes_zehntel"]] / 1e6).round(1)
    h.to_csv(ABLAGE / "handelbarkeit.csv")
    e.to_csv(ABLAGE / "abdeckung.csv", index=False)
    print("Tagesumsatz in Mio. USD:")
    print(h.iloc[::12].to_string())
    return 0


def main(argumente=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--vergleich", action="store_true")
    g.add_argument("--plan", action="store_true")
    g.add_argument("--zaehlung", action="store_true")
    g.add_argument("--abruf", choices=["yahoo", "tiingo"])
    arg = p.parse_args(argumente)
    fehlerausgabe_sperren()
    logging.getLogger("yfinance").setLevel(logging.CRITICAL)
    k = lade_konfiguration("prognose_v2")["kurse"]
    if arg.plan:
        plan(k)
        return 0
    if arg.zaehlung:
        return zaehlung(Ablage(ABLAGE, k["von"], k["bis"]))
    je_stunde = k["tiingo"]["je_stunde_massenabruf" if arg.abruf else "je_stunde"]
    teile = (k, Ablage(ABLAGE, k["von"], k["bis"]), TiingoClient(anfragen_pro_stunde=je_stunde), zaehler_oeffnen(k["tiingo"]))
    return abruf(arg.abruf, *teile) if arg.abruf else vergleich(*teile)


if __name__ == "__main__":
    sys.exit(main())
