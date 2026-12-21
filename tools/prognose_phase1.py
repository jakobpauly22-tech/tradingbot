r"""Prognose-Engine Phase 1: Merkmale und Zieltabelle über die 33 Stichtage rechnen und ablegen (docs/PROGNOSE.md).

Aufruf:  .venv\Scripts\python tools\prognose_phase1.py [--bericht docs/berichte/<datei>.md]
Ergebnis: daten/prognose/<zeitstempel>_phase1/ (merkmale/*.parquet, ziel.parquet, abdeckung.parquet, plan.parquet,
manifest.json mit SHA-256, handrechnung/*.csv) und der Abdeckungsbericht unter docs/berichte/.

Kein Modell, keine Wertung (Phase 2 startet erst nach Jakobs Freigabe). Tresor bleibt zu: Daten nur bis 31.12.2024.
Prüfungen im Lauf:
- Schnittstelle (`pruefe_tabelle`) mit verfuegbar_ab ≤ Signaltag für jede Zeile.
- Look-ahead der Kursmerkmale auf echten Daten: jede Kursreihe nach dem Signaltag verfälscht, Werte müssen gleich bleiben.
- Fundamental: der verwendete Abschluss (`ende_t`) war am Stichtag gemeldet (Erstmeldung mit diesem Periodenende und
  verfuegbar_ab ≤ Stichtag, Vorgänger-CIKs eingeschlossen); die Aktienzahl des Marktwerts war vor dem Stichtag gemeldet.
- Delisting-Grenzfälle: letzter Kurstag = letzter US-Handelstag vor dem nächsten Ausführungstag (dort rechnet das Label
  die Delisting-Rendite ein, das Kontrollportfolio nicht; Abweichung 3 im Bericht zu Teil 1, Jakob 21.12.2026).
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from tradingbot.backtest.tresor import begrenze
from tradingbot.daten.cache import standard_cache
from tradingbot.daten.kurse import lade_kurse_eur
from tradingbot.daten.sec import cik10, sec_cache
from tradingbot.daten.universum import lade_universum
from tradingbot.engines.fundamental.backtest_daten import lade_kurse_und_delistings
from tradingbot.engines.fundamental.ranglisten import ranglisten_aus_scores
from tradingbot.engines.fundamental.schatten import signal_und_ausfuehrung
from tradingbot.kennzahlen.rendite import total_return_index
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration
from tradingbot.prognose import fundamental as fa
from tradingbot.prognose import kursmerkmale as km
from tradingbot.prognose.rang import fehlend_je_stichtag
from tradingbot.prognose.schnittstelle import ablegen, engine_version, git_stand, pruefsumme_konfiguration
from tradingbot.prognose.ziel import zieltabelle, zusammenfassung

warnings.simplefilter("ignore")

# Fälle der Handrechnung (Jakob 21.12.2026). CTVA 01.10.2019 ist nicht im Modell-Universum (Score „veraltet“: noch kein
# Geschäftsjahr gemeldet); Ersatz: DOW am selben Stichtag (alle drei Kursmerkmale fehlen) und CTVA am ersten Stichtag im
# Universum (01.04.2020, nur Momentum fehlt).
HANDRECHNUNG = [("AAPL", "2020-10-01"), ("CELG", "2019-10-01"), ("CTVA", "2019-10-01"), ("XOM", "2020-04-01"),
                ("DOW", "2019-10-01"), ("CTVA", "2020-04-01")]
MEDIAN_STICHTAG = "2018-10-01"
ENGINE_PFADE = ["src/tradingbot/prognose", "src/tradingbot/engines", "src/tradingbot/kennzahlen", "config/prognose.yaml",
                "config/technik.yaml", "config/fundamental.yaml"]


def _sha_datei(pfad: Path) -> str:
    return hashlib.sha256(Path(pfad).read_bytes()).hexdigest()


def kalender_wie_buch_a(kurse: dict, von, ende, benchmarks: list[str]) -> tuple[pd.DatetimeIndex, pd.DatetimeIndex]:
    """(Kalender, US-Handelstage) wie im Fundamental-Backtest: Vereinigung aller Kurstage der Titel und der Benchmarks
    (SPYI.DE, SXR8.DE, Zusatzbenchmarks); US-Tage = Kurstage der Titel."""
    us = pd.DatetimeIndex(sorted(set().union(*[k.index for k in kurse.values()])))
    kal = us
    for t in benchmarks:
        kal = kal.union(lade_kurse_eur(t, von, ende).index)
    ende = pd.Timestamp(ende)
    return kal[kal <= ende], us[us <= ende]


def verfaelscht(k: pd.DataFrame, signaltag) -> pd.DataFrame:
    """Kursreihe mit Unsinn nach dem Signaltag (Look-ahead-Probe)."""
    k = k.copy()
    spaeter = k.index > pd.Timestamp(signaltag)
    k.loc[spaeter, ["open", "close"]] = k.loc[spaeter, ["open", "close"]] * 3.7 + 11.0
    k.loc[spaeter, "dividende"] = 5.0
    return k


def lookahead_kurse(universum, kurse, signaltage, konfig, technik) -> pd.DataFrame:
    """Je Kursmerkmal: Zahl der Werte und Abweichungen nach Verfälschung der Kurse nach dem Signaltag."""
    zeilen = []
    for name, m in konfig["merkmale"].items():
        if m["quelle"] not in km.RECHNER:
            continue
        rechner, param = km.RECHNER[m["quelle"]], km.parameter(m["quelle"], m, technik)
        werte = abweichungen = 0
        for tag, u in universum.items():
            sig = signaltage[tag]
            for firma in u["firma"]:
                k = kurse.get(f"CIK{int(firma)}")
                if k is None or k.empty:
                    continue
                a, b = rechner(k, sig, **param), rechner(verfaelscht(k, sig), sig, **param)
                werte += int(np.isfinite(a))
                abweichungen += int(not ((np.isnan(a) and np.isnan(b)) or a == b))
        zeilen.append({"merkmal": name, "werte": werte, "abweichungen": abweichungen})
    return pd.DataFrame(zeilen)


def lookahead_fundamental(scores: pd.DataFrame, universum: dict, vorgaenger: dict) -> dict:
    """Abschluss `ende_t` und Aktienzahl des Marktwerts am Stichtag gemeldet? Gibt Zählungen und Beispiele zurück."""
    s = scores.set_index(["stichtag", "firma"])
    gepruefte, ohne_ende, ohne_ende_bsp, aktien_spaet, aktien_bsp = 0, 0, [], 0, []
    cache = {}
    for tag, u in universum.items():
        for firma in u["firma"]:
            firma = int(firma)
            z = s.loc[(tag, firma)]
            if firma not in cache:
                teile = []
                for cik in [firma, *vorgaenger.get(firma, [])]:
                    e, _ = sec_cache().lesen("sec_erstmeldungen", cik10(cik))
                    if e is not None and not e.empty:
                        teile.append(begrenze(e, "verfuegbar_ab")[["ende", "verfuegbar_ab"]])
                cache[firma] = pd.concat(teile) if teile else pd.DataFrame(columns=["ende", "verfuegbar_ab"])
            e = cache[firma]
            gepruefte += 1
            if pd.notna(z["ende_t"]):
                ok = ((pd.to_datetime(e["ende"]) == pd.Timestamp(z["ende_t"])) & (pd.to_datetime(e["verfuegbar_ab"]) <= tag)).any()
                if not ok:
                    ohne_ende += 1
                    ohne_ende_bsp.append(f"{firma} {tag:%Y-%m-%d} ende_t {pd.Timestamp(z['ende_t']):%Y-%m-%d}")
            if pd.notna(z.get("marktwert_aktien_filed")) and pd.Timestamp(z["marktwert_aktien_filed"]) >= tag:
                aktien_spaet += 1
                aktien_bsp.append(f"{firma} {tag:%Y-%m-%d} filed {pd.Timestamp(z['marktwert_aktien_filed']):%Y-%m-%d}")
    return {"gepruefte": gepruefte, "ende_t_nicht_gemeldet": ohne_ende, "ende_t_beispiele": ohne_ende_bsp[:10],
            "aktien_nicht_vor_stichtag": aktien_spaet, "aktien_beispiele": aktien_bsp[:10]}


def delisting_grenzfaelle(ziel: pd.DataFrame, delistings: dict, us_tage: pd.DatetimeIndex) -> pd.DataFrame:
    """Label mit Delisting, dessen letzter Kurstag der letzte US-Handelstag vor dem nächsten Ausführungstag ist."""
    zeilen = []
    for _, z in ziel[ziel["ende_art"] == "delisting"].iterrows():
        dl = delistings[f"CIK{int(z['firma'])}"]
        grenze = z["ausfuehrung_naechste"] if pd.notna(z["ausfuehrung_naechste"]) else None
        vortag = us_tage[us_tage < grenze][-1] if grenze is not None else us_tage[-1]
        zeilen.append({"datum": z["datum"], "firma": z["firma"], "ticker": z["ticker"], "letzter_tag": dl.letzter_tag,
                       "grund": dl.grund, "rendite": dl.rendite, "grenzfall": pd.Timestamp(dl.letzter_tag) == vortag})
    return pd.DataFrame(zeilen, columns=["datum", "firma", "ticker", "letzter_tag", "grund", "rendite", "grenzfall"])


def grund_ausserhalb(ticker: str, tag) -> str:
    """Warum ein Titel am Stichtag nicht im Modell-Universum ist (Mitgliedschaft, Score „veraltet“, Filter)."""
    tab, _ = lade_universum()
    z = tab[tab["ticker"] == ticker]
    if z.empty or z["cik"].isna().all():
        return "Ticker nicht im S&P-500-Universum"
    cik = int(z["cik"].dropna().iloc[0])
    scores, _ = standard_cache().lesen("fundamental", lade_konfiguration("prognose")["modell_universum"]["score_cache"])
    s = scores[(scores["firma"] == cik) & (scores["stichtag"] == pd.Timestamp(tag))]
    if s.empty:
        return f"CIK {cik}: keine Score-Zeile am Stichtag (nicht Mitglied)"
    s = s.iloc[0]
    if bool(s["veraltet"]):
        return f"CIK {cik}: Score veraltet, {s['grund']}"
    return f"CIK {cik}: durch Filter ausgeschlossen ({s['filter_gruende']})"


def handrechnung(ordner: Path, tabellen: dict, ziel: pd.DataFrame, kurse: dict, delistings: dict, plan: pd.DataFrame,
                 universum: dict, technik: dict, konfig: dict) -> list[dict]:
    """CSV je Fall (Kurse mit TRI; Werte mit Zwischenschritten) und die Labels am Median-Stichtag."""
    ordner.mkdir(parents=True, exist_ok=True)
    ergebnis = []
    for ticker, tag in HANDRECHNUNG:
        tag = pd.Timestamp(tag)
        u = universum.get(tag)
        treffer = u[u["ticker"] == ticker] if u is not None else pd.DataFrame()
        if treffer.empty:
            ergebnis.append({"ticker": ticker, "stichtag": tag, "im_universum": False, "grund": grund_ausserhalb(ticker, tag)})
            continue
        firma = int(treffer["firma"].iloc[0])
        p = plan.set_index("stichtag").loc[tag]
        sig = p["signaltag"]
        z = ziel[(ziel["datum"] == tag) & (ziel["firma"] == firma)].iloc[0]
        k = kurse.get(f"CIK{firma}")
        bis = z["ausfuehrung_naechste"] if pd.notna(z["ausfuehrung_naechste"]) else pd.Timestamp(konfig["ziel"]["ende"])
        tri = total_return_index(k)
        ausschnitt = k.loc[sig - pd.Timedelta(days=430):bis, ["open", "close", "dividende"]].copy()
        ausschnitt["tri"] = tri.reindex(ausschnitt.index)
        ausschnitt.index.name = "datum"
        name = f"{ticker}_{tag:%Y-%m-%d}"
        ausschnitt.to_csv(ordner / f"{name}_kurse.csv", sep=";", decimal=",")
        werte = [{"feld": "firma (CIK)", "wert": firma}, {"feld": "signaltag", "wert": f"{sig:%Y-%m-%d}"},
                 {"feld": "ausfuehrung", "wert": f"{z['ausfuehrung']:%Y-%m-%d}"},
                 {"feld": "ausfuehrung_naechste", "wert": "" if pd.isna(z["ausfuehrung_naechste"]) else f"{z['ausfuehrung_naechste']:%Y-%m-%d}"}]
        for merkmal, t in tabellen.items():
            r = t[(t["datum"] == tag) & (t["firma"] == firma)].iloc[0]
            werte += [{"feld": f"{merkmal}: rohwert", "wert": r["score"]}, {"feld": f"{merkmal}: rang", "wert": r["rang"]},
                      {"feld": f"{merkmal}: fehlt", "wert": bool(r["fehlt"])},
                      {"feld": f"{merkmal}: verfuegbar_ab", "wert": f"{pd.Timestamp(r['verfuegbar_ab']):%Y-%m-%d}"}]
        schluss = k["close"].loc[:sig].dropna()
        me = schluss.groupby(schluss.index.to_period("M")).agg(["last"]).assign(tag=schluss.groupby(schluss.index.to_period("M")).apply(lambda s: s.index[-1]))
        m = pd.Period(sig, "M")
        for lag in (2, 13):
            per = m - lag
            if per in me.index:
                werte += [{"feld": f"momentum: Monatsende M−{lag}", "wert": f"{me.loc[per, 'tag']:%Y-%m-%d}"},
                          {"feld": f"momentum: Schluss M−{lag}", "wert": me.loc[per, "last"]}]
        st = technik["strategien"]["crossover"]
        werte += [{"feld": "crossover: Schlusskurse bis Signaltag", "wert": len(schluss)},
                  {"feld": f"crossover: SMA{st['schnell']}", "wert": schluss.iloc[-int(st["schnell"]):].mean() if len(schluss) >= int(st["schnell"]) else ""},
                  {"feld": f"crossover: SMA{st['langsam']}", "wert": schluss.iloc[-int(st["langsam"]):].mean() if len(schluss) >= int(st["langsam"]) else ""}]
        tri_sig = total_return_index(k.loc[:sig][k.loc[:sig, "close"].notna()])
        ren = (tri_sig / tri_sig.shift(1) - 1).iloc[1:].iloc[-int(konfig["merkmale"]["volatilitaet"]["fenster"]):].dropna()
        werte += [{"feld": "volatilitaet: Renditen im Fenster", "wert": len(ren)},
                  {"feld": "volatilitaet: erste Rendite", "wert": f"{ren.index[0]:%Y-%m-%d}" if len(ren) else ""},
                  {"feld": "volatilitaet: letzte Rendite", "wert": f"{ren.index[-1]:%Y-%m-%d}" if len(ren) else ""}]
        dl = delistings.get(f"CIK{firma}")
        werte += [{"feld": "label: ende_art", "wert": z["ende_art"]}, {"feld": "label: faktor", "wert": z["faktor"]},
                  {"feld": "label: median des Stichtags", "wert": z["median"]}, {"feld": "label: y", "wert": z["y"]}]
        if dl is not None:
            werte += [{"feld": "delisting: letzter Kurstag", "wert": f"{pd.Timestamp(dl.letzter_tag):%Y-%m-%d}"},
                      {"feld": "delisting: grund", "wert": dl.grund}, {"feld": "delisting: rendite", "wert": dl.rendite}]
        tabelle = pd.DataFrame(werte)
        tabelle["wert"] = [("" if pd.isna(v) else str(v).replace(".", ",")) if isinstance(v, (float, np.floating)) else v
                           for v in tabelle["wert"]]
        tabelle.to_csv(ordner / f"{name}_werte.csv", sep=";", index=False)
        ergebnis.append({"ticker": ticker, "stichtag": tag, "im_universum": True, "firma": firma, "werte": werte})
    med = ziel[ziel["datum"] == pd.Timestamp(MEDIAN_STICHTAG)].sort_values("faktor")
    med[["ticker", "firma", "ausfuehrung", "ausfuehrung_naechste", "ende_art", "faktor", "median", "y"]].to_csv(
        ordner / f"median_{MEDIAN_STICHTAG}.csv", sep=";", decimal=",", index=False)
    return ergebnis


def _dez(x: float, stellen: int) -> str:
    return f"{x:.{stellen}f}".replace(".", ",")


def _pct(x: float) -> str:
    return f"{100 * x:.1f} %".replace(".", ",")


def bericht(pfad: Path, lauf: Path, manifest: dict, plan: pd.DataFrame, abdeckung: pd.DataFrame, ziel_zf: pd.DataFrame,
            grenz: pd.DataFrame, la_kurse: pd.DataFrame, la_fund: dict, schnitt: dict, faelle: list[dict]) -> None:
    jetzt = datetime.now()
    zeilen = [f"# Prognose-Engine Phase 1: Merkmale, Zieltabelle, Abdeckung ({jetzt:%d.%m.%Y})", "",
              "Auftrag Jakob 21.12.2026 (Teil 2): Kursmerkmale nach 2.4, Look-ahead-Tests aller sechs Merkmale, Lauf über "
              "die 33 Stichtage mit Ablage, Abdeckung, Delisting-Grenzfälle, Handrechnung. **Kein Modell, keine Wertung;** "
              "Phase 2 ist nicht gestartet. Tresor zu (Daten bis 31.12.2024).", "",
              "## Lauf", "",
              f"- Ablage: `{lauf.relative_to(PROJEKT_WURZEL).as_posix()}` (manifest.json mit SHA-256 je Datei)",
              f"- Git: {manifest['git']}; Konfiguration prognose: {manifest['konfiguration_sha']}",
              f"- Score-Cache: `fundamental/{manifest['score_cache']}` (SHA-256 {manifest['score_cache_sha256'][:16]}…)",
              f"- Kurse: USD, {manifest['kurse_titel']} Reihen ab {manifest['kurse_von']}, Delistings {manifest['delistings']}",
              f"- Engine-Versionen: " + "; ".join(f"`{v}`" for v in manifest["engine_versionen"].values()), "",
              "## Stichtage (Signal- und Ausführungstag wie Buch A)", "",
              "| Stichtag | Signaltag | Ausführung | Titel | mit Label | ohne Eröffnung | Delisting | Grundrate |",
              "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    zf = ziel_zf.set_index("datum")
    for _, p in plan.iterrows():
        z = zf.loc[p["stichtag"]]
        zeilen.append(f"| {p['stichtag']:%d.%m.%Y} | {p['signaltag']:%d.%m.%Y} | {p['ausfuehrung']:%d.%m.%Y} | {int(z['titel'])} | "
                      f"{int(z['mit_label'])} | {int(z['ohne_eroeffnung'])} | {int(z['delisting'])} | {_dez(z['grundrate'], 3)} |")
    piv = abdeckung.pivot(index="datum", columns="merkmal", values="anteil_fehlend")
    merkmale = list(piv.columns)
    zeilen += ["", "## Abdeckung: Anteil fehlender Werte je Merkmal und Stichtag (fehlend → Rang 0,5)", "",
               "| Stichtag | " + " | ".join(merkmale) + " |", "| --- |" + " --- |" * len(merkmale)]
    for d, r in piv.iterrows():
        zeilen.append(f"| {d:%d.%m.%Y} | " + " | ".join(_pct(r[m]) for m in merkmale) + " |")
    gesamt = abdeckung.groupby("merkmal").agg(titel=("titel", "sum"), fehlend=("fehlend", "sum"), max_anteil=("anteil_fehlend", "max"))
    zeilen += ["", "| Merkmal | Zeilen | fehlend | Anteil | höchster Anteil an einem Stichtag |", "| --- | --- | --- | --- | --- |"]
    for m, r in gesamt.iterrows():
        zeilen.append(f"| {m} | {int(r['titel'])} | {int(r['fehlend'])} | {_pct(r['fehlend'] / r['titel'])} | {_pct(r['max_anteil'])} |")
    warn = gesamt[gesamt["max_anteil"] > 0.10]
    zeilen += ["", "Warnschwelle 10 % fehlend an einem Stichtag: " +
               ("nirgends überschritten." if warn.empty else "**überschritten** bei " + ", ".join(warn.index) + ".")]
    n_dl = len(grenz)
    zeilen += ["", "## Zieltabelle", "",
               f"- Labels: {int(ziel_zf['mit_label'].sum())} von {int(ziel_zf['titel'].sum())} Zeilen; ohne Eröffnungskurs am "
               f"Ausführungstag: {int(ziel_zf['ohne_eroeffnung'].sum())}; Handelsaussetzung an e' (Schluss V): "
               f"{int(ziel_zf['schluss_ohne_eroeffnung'].sum())}.",
               f"- Grundrate je Stichtag {_dez(ziel_zf['grundrate'].min(), 3)} bis {_dez(ziel_zf['grundrate'].max(), 3)}.",
               f"- Delisting-Labels: {n_dl}" + (f" (Gründe: " + ", ".join(f"{g} {c}" for g, c in grenz["grund"].value_counts().items()) + ")" if n_dl else "") + ".",
               f"- **Delisting-Grenzfälle** (letzter Kurstag = letzter US-Handelstag vor e'; Label rechnet die Delisting-Rendite "
               f"ein, das Kontrollportfolio nicht): **{int(grenz['grenzfall'].sum()) if n_dl else 0}**."]
    if n_dl and grenz["grenzfall"].any():
        zeilen += ["", "| Stichtag | Ticker | letzter Kurstag | Grund | Delisting-Rendite |", "| --- | --- | --- | --- | --- |"]
        for _, g in grenz[grenz["grenzfall"]].iterrows():
            zeilen.append(f"| {g['datum']:%d.%m.%Y} | {g['ticker']} | {pd.Timestamp(g['letzter_tag']):%d.%m.%Y} | {g['grund']} | {_pct(g['rendite'])} |")
    zeilen += ["", "## Look-ahead-Prüfungen", "",
               f"- Schnittstelle: alle {schnitt['zeilen']} Zeilen mit verfuegbar_ab ≤ Signaltag (`pruefe_tabelle`), bestanden.",
               "- Kursmerkmale auf echten Daten (Kurse nach dem Signaltag verfälscht, Wert muss gleich bleiben):"]
    for _, r in la_kurse.iterrows():
        zeilen.append(f"  - {r['merkmal']}: {r['werte']} Werte, **{r['abweichungen']} Abweichungen**")
    zeilen += [f"- Fundamental ({la_fund['gepruefte']} Paare, Vorgänger-CIKs eingeschlossen): Abschluss `ende_t` am Stichtag "
               f"nicht als Erstmeldung bekannt: **{la_fund['ende_t_nicht_gemeldet']}**; Aktienzahl des Marktwerts nicht vor dem "
               f"Stichtag gemeldet: **{la_fund['aktien_nicht_vor_stichtag']}**."]
    for b in la_fund["ende_t_beispiele"] + la_fund["aktien_beispiele"]:
        zeilen.append(f"  - {b}")
    zeilen += ["- Synthetische Tests: `tests/prognose/test_prognose_lookahead.py` (alle sechs Merkmale).", "",
               "## Handrechnung (Dateien unter `handrechnung/` im Lauf-Ordner, Semikolon, Dezimalkomma)", ""]
    for f in faelle:
        if not f["im_universum"]:
            zeilen.append(f"- {f['ticker']} {f['stichtag']:%d.%m.%Y}: **nicht im Modell-Universum** ({f.get('grund', '')}); "
                          "Ersatz unten.")
            continue
        w = {x["feld"]: x["wert"] for x in f["werte"]}
        zeilen.append(f"- {f['ticker']} {f['stichtag']:%d.%m.%Y} (CIK {f['firma']}): Label {w['label: ende_art']}, Faktor "
                      f"{_dez(float(w['label: faktor']), 4)}, y = {int(w['label: y'])}; fehlend: "
                      + (", ".join(k.split(':')[0] for k, v in w.items() if k.endswith(": fehlt") and v) or "keins"))
    zeilen += [f"- Median am {pd.Timestamp(MEDIAN_STICHTAG):%d.%m.%Y}: `median_{MEDIAN_STICHTAG}.csv` (alle Faktoren sortiert).", ""]
    pfad.write_text("\n".join(zeilen) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--bericht", default=None, help="Pfad des Berichts (Standard docs/berichte/<datum>_prognose_phase1_abdeckung.md)")
    arg = a.parse_args(argv)
    kp, kf, kt = lade_konfiguration("prognose"), lade_konfiguration("fundamental"), lade_konfiguration("technik")
    ende = pd.Timestamp(str(kp["ziel"]["ende"]))
    cache = standard_cache()
    scores, _ = cache.lesen("fundamental", kp["modell_universum"]["score_cache"])
    ranglisten, bewertbar = ranglisten_aus_scores(scores, kf)
    stichtage = sorted(ranglisten)
    print(f"{len(stichtage)} Stichtage {stichtage[0]:%d.%m.%Y}–{stichtage[-1]:%d.%m.%Y}")

    universum_tab, _ = lade_universum()
    universum = fa.modell_universum(ranglisten, fa.ticker_aus_mitgliedschaften(universum_tab))
    vorgaenger = fa.vorgaenger_aus_universum(universum_tab)
    firmen = sorted({int(f) for u in universum.values() for f in u["firma"]})
    start = stichtage[0] - pd.Timedelta(days=int(kp["kurse"]["vorlauf_tage"]))
    kurse, delistings, _, _ = lade_kurse_und_delistings(firmen, start, ende, kf, waehrung="USD")
    print(f"Kurse {len(kurse)} von {len(firmen)} Firmen, Delistings {len(delistings)}")
    benchmarks = ["SPYI.DE", "SXR8.DE"] + list(kf["schattenportfolio"].get("zusatzbenchmarks", []))
    kalender, us_tage = kalender_wie_buch_a(kurse, start, ende, benchmarks)
    plan_liste = signal_und_ausfuehrung(stichtage, kalender, us_tage)
    plan = pd.DataFrame(plan_liste, columns=["stichtag", "signaltag", "ausfuehrung"])
    if len(plan) != len(stichtage):
        raise SystemExit("Nicht jeder Stichtag hat Signal- und Ausführungstag")
    signaltage = dict(zip(plan["stichtag"], plan["signaltag"]))

    git = git_stand(ENGINE_PFADE)
    versionen = {e: engine_version(e, kp["version"], {"prognose": kp, "technik": kt["strategien"]} if e != "fundamental" else
                                   {"prognose": kp, "fundamental": kf}, git) for e in ("fundamental", "technik", "markt")}
    schranke, ohne = fa.obere_schranke_verfuegbar(universum, vorgaenger=vorgaenger)
    tabellen = fa.fundamental_merkmale(ranglisten, bewertbar, kp, schranke=schranke, engine_version=versionen["fundamental"],
                                       ticker=fa.ticker_aus_mitgliedschaften(universum_tab))
    tabellen.update(km.kurs_merkmale(universum, kurse, signaltage, kp, kt, versionen))
    tabellen = {n: tabellen[n] for n in kp["merkmale"]}            # Reihenfolge wie in der Konfiguration
    print("Merkmale:", ", ".join(tabellen))

    ziel = zieltabelle(universum, kurse, delistings, plan_liste, ende, anlageklasse=kp["modell_universum"]["anlageklasse"])
    ziel_zf = zusammenfassung(ziel)
    abdeckung = pd.concat([fehlend_je_stichtag(t) for t in tabellen.values()], ignore_index=True)
    grenz = delisting_grenzfaelle(ziel, delistings, us_tage)
    print("Look-ahead Kursmerkmale …")
    la_kurse = lookahead_kurse(universum, kurse, signaltage, kp, kt)
    la_fund = lookahead_fundamental(scores, universum, vorgaenger)
    print(la_kurse.to_string(index=False), la_fund["ende_t_nicht_gemeldet"], la_fund["aktien_nicht_vor_stichtag"])

    zeitstempel = datetime.now().strftime("%Y%m%dT%H%M%S")
    ordner = PROJEKT_WURZEL / kp["ablage"] / f"{zeitstempel}_phase1"
    score_pfad = cache.pfad("fundamental", kp["modell_universum"]["score_cache"])
    manifest = {"lauf": "Prognose Phase 1 (Merkmale und Zieltabelle, ohne Modell)", "git": git,
                "konfiguration_sha": pruefsumme_konfiguration(kp), "score_cache": kp["modell_universum"]["score_cache"],
                "score_cache_sha256": _sha_datei(score_pfad), "kurse_titel": len(kurse), "kurse_von": f"{start:%Y-%m-%d}",
                "kurse_bis": f"{ende:%Y-%m-%d}", "delistings": len(delistings), "engine_versionen": versionen,
                "stichtage": [f"{d:%Y-%m-%d}" for d in stichtage], "schranke_ohne_erstmeldung": ohne,
                "lookahead_kurse": la_kurse.to_dict("records"),
                "lookahead_fundamental": {k: v for k, v in la_fund.items() if not k.endswith("beispiele")},
                "delisting_grenzfaelle": int(grenz["grenzfall"].sum()) if len(grenz) else 0}
    ordner = ablegen(tabellen, ordner, manifest, signaltage=signaltage,
                     zusatz={"ziel": ziel, "plan": plan, "abdeckung": abdeckung, "delistings_label": grenz})
    faelle = handrechnung(ordner / "handrechnung", tabellen, ziel, kurse, delistings, plan, universum, kt, kp)
    pfad = Path(arg.bericht) if arg.bericht else PROJEKT_WURZEL / "docs" / "berichte" / f"{datetime.now():%Y-%m-%d}_prognose_phase1_abdeckung.md"
    bericht(pfad, ordner, manifest, plan, abdeckung, ziel_zf, grenz, la_kurse, la_fund,
            {"zeilen": sum(len(t) for t in tabellen.values())}, faelle)
    print(f"Ablage {ordner}\nBericht {pfad}")
    fehler = int(la_kurse["abweichungen"].sum()) + la_fund["aktien_nicht_vor_stichtag"]
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
