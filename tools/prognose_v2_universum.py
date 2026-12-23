"""Universum von Prognose Version 2 aufbauen und zählen (docs/PROGNOSE.md, Nachtrag 23.12.2026 (2)).

Nur Zugehörigkeit, Meldedaten und Anzahlen; keine Kurse, Renditen oder Merkmale. Quelle ist allein die SEC, Rohdaten im SEC-Cache.
Ablage: daten/prognose/v2_universum/ (Zuordnung, Mitglieder je Stichtag, Zählung).

Aufruf:  .venv\\Scripts\\python tools/prognose_v2_universum.py            alles (nutzt den Cache)
         ... --offen     zusätzlich alle offenen Namen
         ... --pruefen   zusätzlich Gattungen, Umbenennungen, Ticker, CUSIP und S&P-500-Abgleich
"""
from __future__ import annotations

import argparse
import collections
import csv
import io
import json
import re
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from tradingbot.daten.abruf import DatenFehler
from tradingbot.daten.sec import SecClient
from tradingbot.daten.universum import ist_finanzwert, lade_sec_namen, lade_universum, sic_am, sic_historie
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration
from tradingbot.prognose import v2_universum as v2
from tradingbot.prognose.nur_zaehlen import fehlerausgabe_sperren, fehlerort

ABLAGE = PROJEKT_WURZEL / "daten" / "prognose" / "v2_universum"
ROH = PROJEKT_WURZEL / "daten" / "cache" / "sec"
FORM345 = "https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{q}_form345.zip"
BERICHTE = {"10-K", "10-K405", "10-KT", "10-Q", "10-QT", "20-F", "40-F"}
LEBEND_AB = "2026-06-01"                         # periodischer Bericht seitdem = heute noch berichtspflichtig


def _roh(pfad: Path, url: str, client) -> bytes:
    if not pfad.exists():
        pfad.parent.mkdir(parents=True, exist_ok=True)
        inhalt = client.bytes_holen(url)
        teil = pfad.with_suffix(".teil")
        teil.write_bytes(inhalt)
        teil.replace(pfad)
    return pfad.read_bytes()


# --- 1 Meldungen --------------------------------------------------------------------------------------------------------------
def _meldung(auftrag) -> tuple[dict, pd.DataFrame]:
    m, cik = auftrag
    ordner = f"https://www.sec.gov/Archives/edgar/data/{cik}/"
    client = SecClient()
    if m["art"] == "N-PORT":
        roh = _roh(ROH / "fonds" / f"{m['accn']}.xml", f"{ordner}{m['accn'].replace('-', '')}/primary_doc.xml", client)
        stand, t = v2.nport_lesen(roh)
    else:
        text = _roh(ROH / "fonds" / f"{m['accn']}.txt", f"{ordner}{m['accn']}.txt", client).decode("utf-8", "replace")
        t = v2.bestandsliste_lesen(text)
        s = re.search(r"CONFORMED PERIOD OF REPORT:\s*(\d{8})", text[:20000]).group(1)
        stand = date(int(s[:4]), int(s[4:6]), int(s[6:]))
        t["cusip"] = ""
    return {"stand": stand, "gemeldet": m["gemeldet"], "art": m["art"], "accn": m["accn"]}, t[["name", "wert", "cusip"]]


def meldungen_laden(k: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    auftraege = [(dict(m), k["universum"]["fonds_cik"]) for m in k["meldungen"]]
    with ProcessPoolExecutor(6) as p:
        teile = list(p.map(_meldung, auftraege))
    meldungen = pd.DataFrame([m for m, _ in teile])
    return meldungen, pd.concat([t.assign(stand=m["stand"]) for m, t in teile], ignore_index=True)


# --- 2 Namen → Firmen ---------------------------------------------------------------------------------------------------------
def _form345(q: str) -> collections.Counter:
    csv.field_size_limit(10**8)
    aus = collections.Counter()
    with zipfile.ZipFile(ROH / "form345" / f"form345_{q}.zip") as z, z.open("SUBMISSION.tsv") as f:
        for x in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", errors="replace"), delimiter="\t"):
            if x["ISSUERCIK"].strip().isdigit():
                aus[(int(x["ISSUERCIK"]), x["ISSUERNAME"].strip(), x["ISSUERTRADINGSYMBOL"].strip().upper(), q)] += 1
    return aus


def emittenten_laden(client) -> pd.DataFrame:
    """Emittenten der Insider-Meldungen 2016q2–2024q4 (cik, name, ticker, quartal, anzahl)."""
    pfad = ABLAGE / "emittenten.parquet"
    if pfad.exists():
        return pd.read_parquet(pfad)
    quartale = [f"{j}q{i}" for j in range(2016, 2025) for i in range(1, 5) if (j, i) >= (2016, 2)]
    for q in quartale:
        _roh(ROH / "form345" / f"form345_{q}.zip", FORM345.format(q=q), client)
    with ProcessPoolExecutor(6) as p:
        zaehler = sum(p.map(_form345, quartale), collections.Counter())
    t = pd.DataFrame([(*s, n) for s, n in zaehler.items()], columns=["cik", "name", "ticker", "quartal", "anzahl"])
    t.to_parquet(pfad)
    return t


class Stamm:
    """Stammdaten je CIK aus den SEC-Einreichungslisten (mit Zusatzseiten ab 2015)."""

    def __init__(self, client):
        self.client, self.pfad = client, ABLAGE / "stammdaten.json"
        self.daten = {int(c): d for c, d in json.loads(self.pfad.read_text(encoding="utf-8")).items()} if self.pfad.exists() else {}

    def laden(self, ciks) -> None:
        with ThreadPoolExecutor(8) as p:
            neu = list(p.map(self._einer, sorted(set(ciks) - set(self.daten))))
        if neu:
            self.pfad.write_text(json.dumps(self.daten, ensure_ascii=False), encoding="utf-8")

    def _einer(self, cik: int) -> None:
        try:
            s, _ = self.client.submissions(cik)
            seiten = [s["filings"]["recent"]] + [self.client.submissions_seite(x["name"])[0] for x in s["filings"].get("files", [])
                                                 if x.get("filingTo", "") >= "2015-06-01"]
            berichte = sorted(d for t in seiten for d, f in zip(t["filingDate"], t["form"]) if f in BERICHTE)
            abmeldung = sorted(d for t in seiten for d, f in zip(t["filingDate"], t["form"]) if f in ("25", "25-NSE", "15-12B", "15-12G", "15-15D"))
            self.daten[cik] = {"name": s.get("name", ""), "sic": int(s["sic"]) if str(s.get("sic") or "").isdigit() else None,
                               "ticker": list(s.get("tickers") or []), "berichte": berichte, "abmeldung": abmeldung,
                               "frueher": [x.get("name", "") for x in s.get("formerNames", [])]}
        except (DatenFehler, KeyError, ValueError):
            self.daten[cik] = None

    def verbinden(self, nachfolger: dict[int, int]) -> None:
        """Berichte und Abmeldungen der alten CIK zur neuen Firma (nur im Speicher); eine Abmeldung der alten CIK zählt nicht."""
        self.laden([*nachfolger, *nachfolger.values()])
        for alt, neu in nachfolger.items():
            self.daten[neu] = {**self.daten[neu], "berichte": sorted(self.daten[neu]["berichte"] + self.daten[alt]["berichte"])}

    def berichtet_um(self, cik: int, stand: date, tage: int = 200) -> int | None:
        """Abstand (Tage) des nächsten periodischen Berichts zum Stand, None ohne Bericht im Fenster."""
        d = self.daten.get(cik)
        if not d:
            return None
        a = [abs((date.fromisoformat(b) - stand).days) for b in d["berichte"]]
        return min(a) if a and min(a) <= tage else None

    def lebt(self, cik: int) -> bool:
        d = self.daten.get(cik)
        return bool(d and d["berichte"] and d["berichte"][-1] >= LEBEND_AB)


def zuordnen(bestand: pd.DataFrame, emittenten: pd.DataFrame, namen: pd.DataFrame, stamm: Stamm, hand: list) -> pd.DataFrame:
    """Je Stand und Name: cik, weg (hand | insider | verzeichnis | cusip) oder offen mit den Kandidaten."""
    emittenten = emittenten.assign(schluessel=emittenten["name"].map(v2.namensschluessel))
    insider: dict[str, set] = {s: set(g) for s, g in emittenten.groupby("schluessel")["cik"]}
    paare = bestand[["stand", "name", "cusip"]].drop_duplicates()
    schluessel = {n: [x for x in dict.fromkeys((v2.namensschluessel(n), v2.namensschluessel(v2.ohne_fussnote(n)))) if x]
                  for n in paare["name"].unique()}
    gesucht = {x for s in schluessel.values() for x in s}
    kompakt = namen["norm"].str.replace(" ", "", regex=False)
    verzeichnis: dict[str, set] = {}
    grob = namen[kompakt.str[:6].isin({s[:6] for s in gesucht})]
    for s, c in zip(grob["name"].map(v2.namensschluessel), grob["cik"]):
        if s in gesucht:
            verzeichnis.setdefault(s, set()).add(int(c))
    kand = {n: ({c for x in s for c in insider.get(x, ())}, {c for x in s for c in verzeichnis.get(x, ())}) for n, s in schluessel.items()}
    stamm.laden({c for a, b in kand.values() for c in (a if a else b if len(b) <= 12 else ())} | {h["cik"] for h in hand})
    hand_nach = {n: [h for h in hand if v2.namensschluessel(h["name"]) in s] for n, s in schluessel.items()}
    zeilen = []
    for stand, name, cusip in paare.itertuples(index=False):
        h = [x for x in hand_nach.get(name, ()) if x.get("ab", stand) <= stand <= x.get("bis", stand)]
        cik, weg, offen = (h[0]["cik"], "hand", "") if h else (None, "offen", "")
        if not h:
            for weg_neu, menge in zip(("insider", "verzeichnis"), kand[name]):
                aktiv = {c: stamm.berichtet_um(c, stand) for c in menge}
                aktiv = {c: a for c, a in aktiv.items() if a is not None}
                if len(aktiv) == 1:
                    cik, weg = next(iter(aktiv)), weg_neu
                    break
                offen += f"{weg_neu}: {sorted(aktiv) or sorted(menge)[:5]} "
                if aktiv:                                        # mehrere Firmen gleichen Namens: nie raten
                    break
        zeilen.append((stand, name, cusip, cik, weg, offen))
    t = pd.DataFrame(zeilen, columns=["stand", "name", "cusip", "cik", "weg", "kandidaten"]).astype({"cik": "Int64"})
    # gleiche CUSIP mit genau einer bekannten Firma: dieselbe Aktie unter anderer Schreibweise
    bekannt = t[t["cik"].notna() & (t["cusip"].str.len() == 9)].groupby("cusip")["cik"].agg(["nunique", "first"])
    bekannt = bekannt.loc[bekannt["nunique"] == 1, "first"]
    m = t["cik"].isna() & t["cusip"].isin(bekannt.index)
    ueber = [c if stamm.berichtet_um(int(c), s) is not None else None for c, s in zip(t.loc[m, "cusip"].map(bekannt), t.loc[m, "stand"])]
    t.loc[m, "cik"] = pd.array(ueber, dtype="Int64")
    t.loc[m & t["cik"].notna(), "weg"] = "cusip"
    return t


# --- 3 SIC zum Stichtag -------------------------------------------------------------------------------------------------------
def sic_laden(ciks, client) -> dict[int, list]:
    """SIC-Historie aus den 10-K-Köpfen; eigener Cache, der abgenommene von Version 1 bleibt unberührt."""
    pfad = ABLAGE / "sic_historie.csv"
    bekannt: dict[int, list] = {}
    if pfad.exists():
        t = pd.read_csv(pfad, parse_dates=["gueltig_ab"])
        for c, g in t.groupby("cik"):
            bekannt[int(c)] = [(d, int(s)) for d, s in zip(g["gueltig_ab"], g["sic"]) if pd.notna(s)]

    def einer(c):
        try:
            return c, [(d, s) for d, s in sic_historie(c, client, pd.Timestamp("2015-06-01")) if s is not None]
        except DatenFehler as f:
            print(f"  SIC-Historie fehlt für CIK {c}: {fehlerort(f)}")
            return c, None

    fehlend = sorted(set(ciks) - set(bekannt))
    for i in range(0, len(fehlend), 100):                        # in Paketen ablegen, damit ein Abbruch nichts verliert
        with ThreadPoolExecutor(8) as p:
            bekannt.update({c: h for c, h in p.map(einer, fehlend[i:i + 100]) if h is not None})
        pd.DataFrame([(c, d, s) for c, h in sorted(bekannt.items()) for d, s in (h or [(pd.NaT, None)])],
                     columns=["cik", "gueltig_ab", "sic"]).to_csv(pfad, index=False)
        print(f"  SIC {min(i + 100, len(fehlend))}/{len(fehlend)}", flush=True)
    return bekannt


# --- 4 Stichtage --------------------------------------------------------------------------------------------------------------
def aufbauen(k: dict, meldungen: pd.DataFrame, bestand: pd.DataFrame, intervalle: pd.DataFrame, sic: dict, stamm: Stamm,
             nachfolger: dict[int, int]):
    r = k["universum"]
    beginn, spanne = r["sp500_ab"], tuple(r["finanzwerte_sic"])
    jemals = v2.sp500_bis(intervalle, beginn, None, nachfolger)
    zeilen, mitglieder, drin, letzte = [], [], set(), None
    for tag in v2.stichtage(r["erster_stichtag"], r["letzter_stichtag"]):
        m = v2.letzte_meldung(meldungen, tag)
        if m["accn"] != letzte:
            rang = v2.raenge(bestand[bestand["stand"] == m["stand"]])
            drin, letzte = v2.band(drin, rang, r["rang_aufnahme"], r["rang_verbleib"]), m["accn"]
        firmen = {f for f in drin if isinstance(f, int)}
        art, ohne10k = {}, set()
        for f in firmen:
            code = sic_am(sic.get(f, []), tag)
            if code is None:
                code = (stamm.daten.get(f) or {}).get("sic")
                ohne10k.add(f)
            art[f] = ist_finanzwert(code, spanne)
        nicht_fin = {f for f in firmen if art[f] is False}
        a = nicht_fin - v2.sp500_bis(intervalle, beginn, tag, nachfolger)
        b = nicht_fin - v2.sp500_bis(intervalle, tag, tag, nachfolger)
        c = nicht_fin - jemals
        # Bericht und Abmeldung: letzte Abmeldung vor dem Stichtag und danach kein Bericht mehr
        weg = {f for f in a if (d := stamm.daten[f]) and d["abmeldung"] and d["berichte"] and d["berichte"][-1] < str(tag)
               and any(d["berichte"][-1] <= x < str(tag) for x in d["abmeldung"])}
        zeilen.append({"stichtag": tag, "stand": m["stand"], "gemeldet": m["gemeldet"],
                       "weitergefuehrt": m["stand"] < r["luecke_stand"] <= tag - timedelta(days=60),
                       "firmen_im_band": len(drin), "ohne_zuordnung": len(drin) - len(firmen), "finanzwerte": sum(v is True for v in art.values()),
                       "sic_unbekannt": sum(v is None for v in art.values()), "sic_heutig": len(ohne10k & nicht_fin),
                       "a": len(a), "b": len(b), "c": len(c), "a_spaeter_sp500": len(a & jemals),
                       "a_heute_ausgeschieden": sum(not stamm.lebt(f) for f in a), "a_schon_abgemeldet": len(weg)})
        mitglieder += [(tag, f, int(rang[f])) for f in sorted(a)]
    return pd.DataFrame(zeilen), pd.DataFrame(mitglieder, columns=["stichtag", "cik", "rang"])


# --- 5 Prüfungen der Zuordnung ------------------------------------------------------------------------------------------------
def pruefen(k: dict, bestand: pd.DataFrame, emittenten: pd.DataFrame, intervalle: pd.DataFrame, mitglieder: pd.DataFrame, stamm: Stamm) -> None:
    """Gattungen, Umbenennungen, Nachfolger-CIK, wiederverwendete Ticker, gleiche CUSIP und S&P-500-Abgleich über Namen und Ticker."""
    m = bestand[bestand["rang"] >= k["universum"]["rang_verbleib"]]
    je_firma = m.groupby("firma").agg(weg=("weg", lambda s: "hand" if "hand" in set(s) else s.iloc[-1])).reset_index()
    je_firma["lebt"] = [stamm.lebt(f) if isinstance(f, int) else None for f in je_firma["firma"]]
    print("Firmen ab Rang 451 nach Weg der Zuordnung und lebend:", je_firma.groupby(["weg", "lebt"], dropna=False).size().to_dict())
    g = m.groupby(["stand", "firma"]).size()
    print(f"Mehrere Gattungen: {g[g > 1].index.get_level_values('firma').nunique()} Firmen, höchstens {g.max()} Positionen je Firma")
    m = m[m["cik"].notna()].assign(schluessel=lambda d: d["name"].map(lambda n: v2.namensschluessel(v2.ohne_fussnote(n))))
    print(f"Mehrere Schreibweisen oder Umbenennung: {(m.groupby('cik')['schluessel'].nunique() > 1).sum()} Firmen")
    c = m[m["cusip"].str.len() == 9].groupby("cusip")["cik"].nunique()
    print(f"Gleiche CUSIP bei verschiedenen CIK: {(c > 1).sum()}")
    for x in c[c > 1].index:
        print("    ", x, m[m["cusip"] == x].groupby("cik")["name"].last().to_dict())
    relevant = {int(x) for x in m["cik"]}
    e = emittenten[emittenten["cik"].isin(relevant) & emittenten["ticker"].str.fullmatch(r"[A-Z]{1,5}")]
    e = e[e["ticker"] != "NONE"].groupby(["ticker", "cik"]).agg(von=("quartal", "min"), bis=("quartal", "max"), n=("anzahl", "sum")).reset_index()
    e = e[e["n"] >= 3]
    mehrfach = e[e["ticker"].duplicated(keep=False)]
    print(f"Ticker bei mehreren CIK: {mehrfach['ticker'].nunique()}")
    for tk, t in mehrfach.groupby("ticker"):
        print(f"    {tk}: " + "; ".join(f"{x.cik} {(stamm.daten.get(x.cik) or {}).get('name', '?')} {x.von}–{x.bis}" for x in t.itertuples()))
    # S&P-500-Abgleich unabhängig von der CIK: Mitglieder der Regel (a), deren Ticker oder Name im Zeitraum im S&P 500 stand
    beginn = pd.Timestamp(k["universum"]["sp500_ab"])
    sp = intervalle[intervalle["bis"].isna() | (intervalle["bis"] > beginn)]
    print(f"S&P-500-Einträge ab 10/2016 ohne CIK: {sp['cik'].isna().sum()} {sorted(sp[sp['cik'].isna()]['ticker'])}")
    spanne = mitglieder.groupby("cik")["stichtag"].agg(["min", "max"])
    ticker_von = e.groupby("cik")["ticker"].agg(set).to_dict()
    schl = m.groupby("cik")["schluessel"].agg(set).to_dict()
    for s in sp.itertuples():
        for f, z in spanne.iterrows():
            von = s.von if pd.notna(s.von) else beginn
            namensgleich = v2.namensschluessel(s.name) in schl.get(f, ())
            if von <= pd.Timestamp(z["max"]) and (namensgleich or s.ticker in ticker_von.get(f, ())):
                print(f"    S&P-Verdacht: {s.ticker} {s.name} {von.date()}–{s.bis} ↔ {f} {(stamm.daten.get(f) or {}).get('name')} {ticker_von.get(f)} dabei {z['min']}–{z['max']}")


def main(argumente=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--offen", action="store_true")
    p.add_argument("--pruefen", action="store_true")
    arg = p.parse_args(argumente)
    fehlerausgabe_sperren()
    k = lade_konfiguration("prognose_v2")
    ABLAGE.mkdir(parents=True, exist_ok=True)
    client = SecClient()
    meldungen, bestand = meldungen_laden(k)
    for m in meldungen.itertuples():
        print(f"  Stand {m.stand}, gemeldet {m.gemeldet} ({m.art}): {(bestand['stand'] == m.stand).sum()} Positionen")
    ohne = {v2.namensschluessel(x["name"]) for x in k["ohne_handel"]}
    bestand = bestand[~bestand["name"].map(v2.namensschluessel).isin(ohne)].reset_index(drop=True)
    stamm = Stamm(client)
    emittenten = emittenten_laden(client)
    zuordnung = zuordnen(bestand, emittenten, lade_sec_namen(), stamm, list(k["zuordnung"]))
    zuordnung.to_csv(ABLAGE / "zuordnung.csv", index=False)
    bestand = bestand.merge(zuordnung[["stand", "name", "cusip", "cik", "weg"]], on=["stand", "name", "cusip"], how="left")
    nachfolger = {int(x["alt"]): int(x["neu"]) for x in k["nachfolger"]}
    bestand["cik"] = bestand["cik"].replace(nachfolger)
    bestand["firma"] = [int(c) if pd.notna(c) else "offen:" + v2.namensschluessel(v2.ohne_fussnote(n)) for c, n in zip(bestand["cik"], bestand["name"])]
    bestand["rang"] = -1
    for stand, g in bestand.groupby("stand"):
        bestand.loc[g.index, "rang"] = g["firma"].map(v2.raenge(g))
    bestand.drop(columns=["wert"]).to_csv(ABLAGE / "bestand_rang.csv", index=False)   # nur der Rang, keine Fondswerte
    print("Zuordnung ab Rang 451:", bestand[bestand["rang"] >= 451]["weg"].value_counts().to_dict())
    offen = bestand[(bestand["cik"].isna()) & (bestand["rang"] >= 451)]
    print(f"Offen ab Rang 451: {len(offen)} Positionen, {offen['firma'].nunique()} Namen")
    if arg.offen:
        for f, g in offen.groupby("firma"):
            kan = zuordnung[(zuordnung["name"] == g["name"].iloc[-1])]["kandidaten"].iloc[-1]
            print(f"    {g['name'].iloc[-1]} | {g['stand'].min()}–{g['stand'].max()} ({len(g)}) | Rang {g['rang'].min()} | {kan}")
    ciks = {f for f in bestand[bestand["rang"] >= 451]["firma"] if isinstance(f, int)}
    stamm.laden(ciks)
    stamm.verbinden(nachfolger)
    for h in k["zuordnung"]:                                          # Firma ohne SIC bei der SEC: Eintrag von Hand
        if "sic" in h:
            stamm.daten[h["cik"]]["sic"] = h["sic"]
    sic = sic_laden(ciks | set(nachfolger), client)
    for alt, neu in nachfolger.items():
        sic[neu] = sorted(sic.get(alt, []) + sic.get(neu, []))
    intervalle, _ = lade_universum()
    zaehlung, mitglieder = aufbauen(k, meldungen, bestand, intervalle, sic, stamm, nachfolger)
    zaehlung.to_csv(ABLAGE / "zaehlung.csv", index=False)
    mitglieder.to_csv(ABLAGE / "mitglieder.csv", index=False)
    print(zaehlung.drop(columns=["stand"]).to_string(index=False))
    ohne_sic = zaehlung[zaehlung["sic_unbekannt"] > 0]
    if len(ohne_sic):
        print(f"ACHTUNG: an {len(ohne_sic)} Stichtagen Firmen ohne SIC, dort weder gezählt noch ausgeschlossen: "
              f"{sorted(f for f in ciks if not sic.get(f) and not (stamm.daten.get(f) or {}).get('sic'))}")
    if arg.pruefen:
        pruefen(k, bestand, emittenten, intervalle, mitglieder, stamm)
    return 0


if __name__ == "__main__":
    sys.exit(main())
