"""SEC-Rohdaten für Prognose Version 2 ablegen (docs/PROGNOSE.md, E12). Keine Merkmale, keine Beträge in der Ausgabe. Jeder Schritt ist
fortsetzbar: Was schon liegt, wird übersprungen.

Aufruf:  .venv\\Scripts\\python tools/prognose_v2_rohdaten.py --plan            Was liegt schon, was fehlt (ohne Netz)
         ... --meldungen                 Berichte und 8-K mit Uhrzeit aus den Einreichungslisten (Netz nur für fehlende Listen)
         ... --form4 [--ohne-netz]       Form-3/4/5-Datensätze der SEC, zugeschnitten auf die Firmen
         ... --fakten                    Abschlüsse (companyfacts), eine Firma nach der anderen
         ... --verzoegerung              Handelstage zwischen 8-K und 10-Q/10-K, nur gezählt
         ... --warten-auf <datei>        vorher warten, bis kein Programm diese Sperrdatei hält (Kursabruf und Messung)
"""
from __future__ import annotations

import argparse
import ctypes
import gzip
import hashlib
import json
import sys
import time
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from tradingbot.betrieb.kalender import ist_handelstag
from tradingbot.daten.abruf import DatenFehler
from tradingbot.daten.sec import SecClient, SecGesperrt, cik10
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration
from tradingbot.prognose import v2_rohdaten as v2
from tradingbot.prognose.nur_zaehlen import fehlerausgabe_sperren, fehlerort

UNIVERSUM = PROJEKT_WURZEL / "daten" / "prognose" / "v2_universum"
ABLAGE = PROJEKT_WURZEL / "daten" / "prognose" / "v2_rohdaten"
FORM345 = PROJEKT_WURZEL / "daten" / "cache" / "sec" / "form345"
FORM345_URL = "https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{q}_form345.zip"
FAKTEN_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{c}.json"


def firmen(k: dict) -> list[int]:
    """Alle CIK des Testuniversums, dazu die alten CIK umgegründeter Firmen."""
    neu = {int(c) for c in pd.read_csv(UNIVERSUM / "mitglieder.csv")["cik"]}
    return sorted(neu | {int(z["alt"]) for z in k["nachfolger"] if int(z["neu"]) in neu})


def quartale(r: dict) -> list[str]:
    return [f"{p.year}q{p.quarter}" for p in pd.period_range(r["form4_ab"], r["bis"], freq="Q")]


def _ablegen(pfad: Path, inhalt: bytes) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    teil = pfad.with_name(pfad.name + ".teil")
    teil.write_bytes(inhalt)
    teil.replace(pfad)


def _tabelle(pfad: Path, t: pd.DataFrame) -> None:
    _ablegen(pfad, gzip.compress(t.to_csv(index=False).encode("utf-8"), mtime=0))


def _protokoll(schritt: str, **werte) -> None:
    ABLAGE.mkdir(parents=True, exist_ok=True)
    with open(ABLAGE / "protokoll.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"zeit": datetime.now().isoformat(timespec="seconds"), "schritt": schritt, **werte}) + "\n")


def in_sperrzeit(r: dict, jetzt: datetime) -> bool:
    return r["sperrzeit"][0] <= f"{jetzt:%H:%M}" < r["sperrzeit"][1]


def _pause(r: dict) -> None:
    while in_sperrzeit(r, datetime.now()):
        time.sleep(60)


def warten(sperrdatei: Path) -> None:
    """Wartet, bis die Sperrdatei frei ist. Ändert ihren Inhalt nicht."""
    import msvcrt
    while True:
        with open(sperrdatei, "r+b") as f:
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
                return
            except OSError:
                pass
        time.sleep(30)


def meldungen_ablegen(ciks: list[int], r: dict, client) -> None:
    teile, fehlend = [], 0
    for c in ciks:
        try:
            s, _ = client.submissions(c)
            seiten = [s["filings"]["recent"]] + [client.submissions_seite(x["name"])[0] for x in s["filings"].get("files", [])
                                                 if x.get("filingTo", "9") >= r["meldungen_ab"].isoformat()]
        except SecGesperrt:
            raise
        except DatenFehler:
            fehlend += 1
            continue
        teile.append(v2.meldungen(c, seiten, r["meldungen_ab"], r["bis"]))
    t = pd.concat(teile, ignore_index=True)
    _tabelle(ABLAGE / "meldungen.csv.gz", t)
    zwei = t["items"].fillna("").str.contains(r"\b2\.02\b")
    zahlen = {"firmen": t["cik"].nunique(), "ohne_liste": fehlend, "zeilen": len(t), "acht_k_202": int(zwei.sum()), "firmen_mit_202": t.loc[zwei, "cik"].nunique(),
              "berichte": int(t["form"].isin(v2.BERICHTE).sum())}
    _protokoll("meldungen", **{k: int(x) for k, x in zahlen.items()})
    print("Meldungen:", zahlen)


def form4_ablegen(ciks: list[int], r: dict, client) -> None:
    menge, summe = set(ciks), dict.fromkeys(("einreichungen", "geschaefte", "melder"), 0)
    for q in quartale(r):
        ziel = ABLAGE / "form4"
        if all((ziel / f"{q}_{n}.csv.gz").exists() for n in summe):
            continue
        roh = FORM345 / f"form345_{q}.zip"
        if not roh.exists():
            if client is None:
                print(f"Form 4 {q}: Datei fehlt, später")
                continue
            _pause(r)
            _ablegen(roh, client.bytes_holen(FORM345_URL.format(q=q)))
        with open(roh, "rb") as f:
            teile = v2.form4_auszug(f, menge, r["form4_ab"], r["bis"])
        for n, t in teile.items():
            _tabelle(ziel / f"{q}_{n}.csv.gz", t)
            summe[n] += len(t)
        _protokoll("form4", quartal=q, sha256=hashlib.sha256(roh.read_bytes()).hexdigest(), **{n: len(t) for n, t in teile.items()})
    print("Form 3/4/5, neu abgelegte Zeilen:", summe)


def fakten_ablegen(ciks: list[int], r: dict, client) -> None:
    stand = dict.fromkeys(("neu", "schon da", "nicht gefunden", "fehler"), 0)
    for i, c in enumerate(ciks, 1):
        pfad = ABLAGE / "fakten" / f"CIK{cik10(c)}.json.gz"
        if pfad.exists():
            stand["schon da"] += 1
            continue
        _pause(r)
        try:
            roh = client.bytes_holen(FAKTEN_URL.format(c=cik10(c)))
        except SecGesperrt:
            raise
        except DatenFehler as f:
            gefunden = "404" not in str(f)
            stand["fehler" if gefunden else "nicht gefunden"] += 1
            _protokoll("fakten", cik=c, fehler=fehlerort(f), nicht_gefunden=not gefunden)
            continue
        auszug, werte = v2.fakten_zuschneiden(json.loads(roh), r["fakten_ab"], r["bis"])
        _ablegen(pfad, gzip.compress(json.dumps(auszug).encode("utf-8"), mtime=0))
        _protokoll("fakten", cik=c, sha256=hashlib.sha256(roh).hexdigest(), werte=werte)
        stand["neu"] += 1
        if i % 100 == 0:
            print(f"{datetime.now():%H:%M} Abschlüsse {i}/{len(ciks)}", stand, flush=True)
    print("Abschlüsse:", stand)


def plan(ciks: list[int], r: dict) -> None:
    liegt = sum((ABLAGE / "fakten" / f"CIK{cik10(c)}.json.gz").exists() for c in ciks)
    q = quartale(r)
    print(f"Firmen {len(ciks)} (mit alten CIK) | Abschlüsse abgelegt {liegt} | Form-4-Quartale {len(q)}, Datei fehlt: "
          f"{[x for x in q if not (FORM345 / f'form345_{x}.zip').exists()]} | Meldungen abgelegt: {(ABLAGE / 'meldungen.csv.gz').exists()}")


def verzoegerung_zaehlen(k: dict) -> None:
    m = pd.read_csv(ABLAGE / "meldungen.csv.gz", dtype={"items": str}, keep_default_na=False)
    m["cik"] = m["cik"].replace({int(z["alt"]): int(z["neu"]) for z in k["nachfolger"]})
    tage = np.array([d for d in pd.date_range("2015-09-01", "2024-12-31") if ist_handelstag("nyse", d.date())], dtype="datetime64[ns]")
    v = v2.verzoegerung(m, tage)
    mitglieder = pd.read_csv(UNIVERSUM / "mitglieder.csv", parse_dates=["stichtag"])
    v = v[v["cik"].isin(set(mitglieder["cik"])) & (v["bericht"] >= "2016-04-01")]
    for name, t in (("10-Q", v[v["form"].str.startswith("10-Q")]), ("10-K", v[v["form"].str.startswith("10-K")])):
        x = t["tage"].dropna()
        klassen = pd.cut(x, [-np.inf, 0, 1, 5, 10, 20, np.inf], labels=["0", "1", "2 bis 5", "6 bis 10", "11 bis 20", "über 20"]).value_counts(sort=False)
        print(f"{name}: Berichte {len(t)}, ohne vorherige 8-K {t['tage'].isna().sum()} | Median {x.median():.0f}, 90 % bis {x.quantile(.9):.0f} |",
              {a: f"{100 * n / len(x):.1f} %" for a, n in klassen.items()})
    stand = {"firma_stichtage": len(mitglieder), "fenster_vorbei_bericht_fehlt": 0, "bericht_bekannt": 0, "kein_quartal_unter_63_tagen": 0}
    je_cik = {c: g for c, g in v.groupby("cik")}
    for c, d in zip(mitglieder["cik"], mitglieder["stichtag"].to_numpy(dtype="datetime64[ns]")):
        g, i = je_cik.get(c), np.searchsorted(tage, d)
        if g is not None:
            erste = np.searchsorted(tage, g["meldung"].fillna(g["bericht"]).to_numpy(dtype="datetime64[ns]"))
            vorbei = (erste + 2 <= i) & (erste >= i - 63)              # vorsichtig: Meldung immer nach Börsenschluss gerechnet
            if vorbei.any():
                j = np.flatnonzero(vorbei)[np.argmax(g["quartal"].to_numpy()[vorbei])]
                stand["bericht_bekannt" if g["bericht"].to_numpy(dtype="datetime64[ns]")[j] < d else "fenster_vorbei_bericht_fehlt"] += 1
                continue
        stand["kein_quartal_unter_63_tagen"] += 1
    print("Stichtage:", stand)


def main() -> int:
    p = argparse.ArgumentParser()
    for n in ("plan", "meldungen", "form4", "ohne-netz", "fakten", "verzoegerung"):
        p.add_argument(f"--{n}", action="store_true")
    p.add_argument("--warten-auf", type=Path)
    a = p.parse_args()
    fehlerausgabe_sperren()
    k = lade_konfiguration("prognose_v2")
    r, ciks = k["rohdaten"], firmen(k)
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)         # kein Ruhezustand, solange das Programm läuft
    if a.warten_auf:
        warten(a.warten_auf)
        print(f"{datetime.now():%d.%m. %H:%M:%S} Sperre frei, Start", flush=True)
    if a.plan:
        plan(ciks, r)
    client = None if a.ohne_netz else SecClient()
    if a.meldungen:
        meldungen_ablegen(ciks, r, client or SecClient())
    if a.form4:
        form4_ablegen(ciks, r, client)
    if a.fakten:
        fakten_ablegen(ciks, r, client)
    if a.verzoegerung:
        verzoegerung_zaehlen(k)
    return 0


if __name__ == "__main__":
    sys.exit(main())
