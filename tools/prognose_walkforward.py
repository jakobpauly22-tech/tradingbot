r"""Prognose-Engine: der gewertete Walk-forward-Lauf (docs/PROGNOSE.md 2.4–2.10, Nachtrag 21.12.2026).

Aufruf:
  .venv\Scripts\python tools\prognose_walkforward.py --blind 2     blinder Trockenlauf (Teil A): erste 2 Prüf-Stichtage,
                                                                   nur Zählungen, Konvergenz, Prüfsummen; keine Kennzahl,
                                                                   keine Ablage
  .venv\Scripts\python tools\prognose_walkforward.py --gewertet    der eine gewertete Lauf (Teil B, nur nach Jakobs Okay)

Gewerteter Lauf: Ablage daten/prognose/<zeitstempel>_walkforward/ (Vorhersagen, Schätzungen, Prüfmaße, Portfolios,
Vorwärtsmodell, manifest.json mit SHA-256), Zeilen in daten/prognose/varianten.csv, Bericht unter docs/berichte/.
Ein Lauf, danach wird nichts nachjustiert; der Tresor bleibt zu (Daten bis 31.12.2024).
Code und Festlegungen sind eingefroren (tests/prognose/test_prognose_festlegung.py).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import tempfile
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from tradingbot.backtest.marktdaten import Instrument, Marktdaten
from tradingbot.backtest.simulation import TeilportfolioDefinition, simuliere
from tradingbot.backtest.steuern import Steuerregeln
from tradingbot.daten.cache import standard_cache
from tradingbot.daten.kurse import lade_kurse_eur
from tradingbot.daten.sp500_nachbau import lade_benchmark_sp500_ohne_finanzwerte
from tradingbot.engines.fundamental.backtest_daten import lade_kurse_und_delistings
from tradingbot.engines.fundamental.ranglisten import ranglisten_aus_scores
from tradingbot.engines.fundamental.schatten import FundamentalSchatten, kontrollportfolio
from tradingbot.kennzahlen.rendite import total_return_index
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration
from tradingbot.prognose import auswertung as aw
from tradingbot.prognose import portfolio as pf
from tradingbot.prognose import walkforward as wf
from tradingbot.prognose.schnittstelle import git_stand, pruefsumme_konfiguration

warnings.simplefilter("ignore")

VARIANTE = "Prognose V1: Logit auf sechs Rängen, wachsendes Fenster (Festlegungen 15.12. und 21.12.2026)"
P_SPALTEN = ["p_modell", "p_grundrate", "p_kombination"] + [f"p_{e}" for e in wf.EINZEL]


def sha_datei(pfad: Path) -> str:
    return hashlib.sha256(Path(pfad).read_bytes()).hexdigest()


class Eingang:
    """Geprüfte Eingänge: Phase-1-Ablage, Ranglisten (Score-Cache mit derselben SHA-256 wie in Phase 1), Konfiguration."""

    def __init__(self):
        self.kp, self.kf, self.kb = lade_konfiguration("prognose"), lade_konfiguration("fundamental"), lade_konfiguration("backtest")
        w = self.kp["walkforward"]
        self.phase1 = PROJEKT_WURZEL / w["phase1_lauf"]
        if sha_datei(self.phase1 / "manifest.json") != w["phase1_manifest_sha256"]:
            raise SystemExit("Phase-1-Manifest weicht von der eingefrorenen Prüfsumme ab")
        self.manifest1 = json.loads((self.phase1 / "manifest.json").read_text(encoding="utf-8"))
        cache = standard_cache()
        schluessel = self.manifest1["score_cache"]
        if sha_datei(cache.pfad("fundamental", schluessel)) != self.manifest1["score_cache_sha256"]:
            raise SystemExit("Score-Cache weicht vom Stand der Phase-1-Ablage ab")
        scores, _ = cache.lesen("fundamental", schluessel)
        self.ranglisten, self.bewertbar = ranglisten_aus_scores(scores, self.kf)
        self.ende = pd.Timestamp(str(self.kp["ziel"]["ende"]))
        self.merkmale = list(self.kp["merkmale"])
        self.daten = wf.lade_daten(self.phase1, self.merkmale, self.ranglisten, self.ende)
        stichtage = sorted(self.daten["datum"].unique())
        self.pruef = [pd.Timestamp(d) for d in stichtage if pd.Timestamp(d) >= pd.Timestamp(str(w["pruef_ab"]))]
        if len(self.pruef) != int(w["pruef_stichtage"]):
            raise SystemExit(f"{len(self.pruef)} Prüf-Stichtage statt {w['pruef_stichtage']}")
        erstes = len(wf.trainingsstichtage(self.daten, self.pruef[0]))
        if erstes != int(w["erstes_training_stichtage"]):
            raise SystemExit(f"erstes Training {erstes} Stichtage statt {w['erstes_training_stichtage']}")
        self.sic = {(pd.Timestamp(r.stichtag), int(r.firma)): int(r.sic) for r in self.bewertbar.itertuples()}

    def walk_forward(self, stichtage) -> tuple[pd.DataFrame, pd.DataFrame]:
        n = self.kp["walkforward"]["newton"]
        return wf.walk_forward(self.daten, stichtage, self.merkmale, toleranz=float(n["toleranz"]), max_iter=int(n["max_iter"]))


def portfolios(e: Eingang, vorhersagen: pd.DataFrame, ende) -> dict:
    """Top 20 nach p und Vergleichsportfolio nach k, nach Kosten vor Steuern und mit Steuern; dazu Kontrollportfolio."""
    sp = e.kf["schattenportfolio"]
    firmen = sorted({int(f) for f in vorhersagen["firma"]})
    start = min(vorhersagen["datum"])
    kurse, delistings, fx, _ = lade_kurse_und_delistings(firmen, start, ende, e.kf)
    benchmarks, waehrungen = {}, {t: "USD" for t in kurse}
    for t in ["SPYI.DE", "SXR8.DE"] + list(sp.get("zusatzbenchmarks", [])):
        k = lade_kurse_eur(t, start - pd.Timedelta(days=120), ende)
        benchmarks[t] = k
        waehrungen[t] = k.attrs.get("originalwaehrung", "EUR")
    m = Marktdaten({**kurse, **benchmarks}, waehrungen, {"USD": fx}, delistings=delistings)
    instrumente = [Instrument(t, "aktie") for t in kurse]
    us_tage = pd.DatetimeIndex(sorted(set().union(*[k.index for k in kurse.values()])))
    ergebnis = {}
    for name, spalte in (("top20_p", "p_modell"), ("vergleich_k", "k")):
        rl = pf.ranglisten_nach(vorhersagen, spalte, e.sic)
        for steuer, regeln in (("vor_steuern", Steuerregeln.ohne_steuern()), ("mit_steuern", Steuerregeln.aus_konfig(e.kb))):
            d = TeilportfolioDefinition(name, float(sp["kapital"]), FundamentalSchatten(rl, e.kf, m.kalender, us_tage), instrumente,
                                        art="schatten", steuergruppe=sp["steuergruppe"], rolle="core")
            ergebnis[(name, steuer)] = simuliere([d], m, start, ende, steuern=regeln, konfig=e.kb)[name]
    universum = {pd.Timestamp(t): g.assign(ticker="CIK" + g["firma"].astype(int).astype(str))
                 for t, g in vorhersagen.groupby("datum")}
    kontroll, _ = kontrollportfolio(universum, kurse, m.kalender, delistings, float(sp["kapital"]), ende, us_tage)
    ergebnis["kontroll"] = kontroll
    ergebnis["msci_acwi_imi"] = total_return_index(m.kurse["SPYI.DE"])
    ergebnis["kalender"] = m.kalender
    return ergebnis


def blind(e: Eingang, n: int) -> int:
    """Trockenlauf ohne Kennzahlen: Schätzung zweimal (Determinismus), Portfolio-Simulation durchlaufen lassen."""
    stichtage = e.pruef[:n]
    v1, s1 = e.walk_forward(stichtage)
    v2, s2 = e.walk_forward(stichtage)
    h1, h2 = wf.pruefsumme_tabelle(v1), wf.pruefsumme_tabelle(v2)
    hs1, hs2 = wf.pruefsumme_tabelle(s1.astype(str)), wf.pruefsumme_tabelle(s2.astype(str))
    print(f"Blinder Trockenlauf: {n} Prüf-Stichtage ({', '.join(f'{d:%d.%m.%Y}' for d in stichtage)}); keine Kennzahlen.")
    for tag in stichtage:
        s = s1[s1["datum"] == tag]
        v = v1[v1["datum"] == tag]
        print(f"- {tag:%d.%m.%Y}: Training {int(s['training_stichtage'].iloc[0])} Stichtage "
              f"({pd.Timestamp(s['training_von'].iloc[0]):%d.%m.%Y}–{pd.Timestamp(s['training_bis'].iloc[0]):%d.%m.%Y}), "
              f"n = {int(s['n'].iloc[0])}; Schätzungen {len(s)}, Newton-Schritte "
              f"{', '.join(str(int(x)) for x in s['iterationen'].dropna())}; Vorhersagen {len(v)} Titel, davon mit Label "
              f"{int(v['y'].notna().sum())}; p in (0, 1) und endlich: {bool(np.isfinite(v[P_SPALTEN]).all().all() and ((v[P_SPALTEN] > 0) & (v[P_SPALTEN] < 1)).all().all())}")
    print(f"Determinismus Vorhersagen: {'gleich' if h1 == h2 else 'VERSCHIEDEN'} (SHA-256 {h1[:16]}…)")
    print(f"Determinismus Schätzungen: {'gleich' if hs1 == hs2 else 'VERSCHIEDEN'} (SHA-256 {hs1[:16]}…)")
    naechste = e.daten.loc[e.daten["datum"] == stichtage[-1], "label_ende"].max()
    p = portfolios(e, v1, naechste)
    for (name, steuer), r in ((k, v) for k, v in p.items() if isinstance(k, tuple)):
        print(f"- Simulation {name} {steuer}: {len(r.werte)} Tage, {len(r.trades)} Trades, Wertreihe endlich: "
              f"{bool(np.isfinite(r.werte['wert']).all())}")
    print(f"- Kontrollportfolio: {len(p['kontroll'])} Tage")
    with tempfile.TemporaryDirectory() as tmp:            # Schreibprobe der Ablage, danach gelöscht
        ablage(Path(tmp) / "probe", {"vorhersagen": v1, "schaetzungen": s1.astype(str)}, {}, {"lauf": "blind"})
        print(f"- Ablage-Probe: {len(list((Path(tmp) / 'probe').iterdir()))} Dateien geschrieben und gelöscht")
    return 0 if h1 == h2 and hs1 == hs2 else 1


def ablage(ordner: Path, tabellen: dict, dateien_json: dict, manifest: dict) -> Path:
    """Tabellen als Parquet, JSON-Dateien, manifest.json mit SHA-256 je Datei; bestehender Ordner → Fehler."""
    ordner.mkdir(parents=True, exist_ok=False)
    pruef = {}
    for name, t in tabellen.items():
        pfad = ordner / f"{name}.parquet"
        t.reset_index(drop=False if isinstance(t.index, pd.DatetimeIndex) else True).to_parquet(pfad, index=False)
        pruef[pfad.name] = sha_datei(pfad)
    for name, inhalt in dateien_json.items():
        pfad = ordner / f"{name}.json"
        pfad.write_text(json.dumps(inhalt, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        pruef[pfad.name] = sha_datei(pfad)
    (ordner / "manifest.json").write_text(json.dumps({**manifest, "dateien": pruef}, ensure_ascii=False, indent=2, default=str),
                                          encoding="utf-8")
    return ordner


def regime_je_stichtag(pfad: Path, sha: str, stichtage) -> pd.Series:
    """Regime V1 je Stichtag: Zustand `risiko_aus` am letzten Monatsende vor dem Stichtag (nur Diagnose, 2.4)."""
    if sha_datei(pfad) != sha:
        raise SystemExit("Regime-Verlauf weicht von der eingefrorenen Prüfsumme ab")
    v = pd.read_csv(pfad, parse_dates=["monatsende"]).set_index("monatsende")["risiko_aus"]
    return pd.Series({pd.Timestamp(t): v[v.index < pd.Timestamp(t)].iloc[-1] for t in stichtage})


def auswerten(vorhersagen: pd.DataFrame, grenze, kostensatz: float, kriterien: dict, regime: pd.Series | None) -> dict:
    """Alle Prüfmaße (ohne Portfolio) gesamt und je Hälfte; Kriterium (a)."""
    d = vorhersagen[vorhersagen["y"].notna()].copy()
    d["haelfte"] = [wf.haelfte(t, grenze) for t in d["datum"]]
    teile = {"gesamt": d, "haelfte_1": d[d["haelfte"] == 1], "haelfte_2": d[d["haelfte"] == 2]}
    masse = []
    for teil, x in teile.items():
        for s in P_SPALTEN:
            _, ic = aw.rang_ic(x, s)
            masse.append({"teil": teil, "prognose": s, "n": len(x), "log_loss": aw.log_loss(x["y"], x[s]),
                          "brier": aw.brier(x["y"], x[s]), "ic_mittel": ic["mittel"], "ic_t": ic["t_wert"],
                          "ic_anteil_positiv": ic["anteil_positiv"]})
    ic_je_tag, _ = aw.rang_ic(d, "p_modell")
    krit_a = aw.kriterium_a(d, max_abweichung_pp=float(kriterien["a_max_abweichung_pp"]), klassen=int(kriterien["a_klassen"]))
    kal_k = aw.kalibrierung(d, "p_kombination", klassen=int(kriterien["a_klassen"]))
    tmf = {s: aw.top_minus_flop(d, s, kostensatz=kostensatz) for s in ("p_modell", "k")}
    tilt = {s: aw.tilt(d, s) for s in ("p_modell", "k")}
    regime_ic = None
    if regime is not None:
        ic = ic_je_tag.to_frame("ic").assign(risiko_aus=regime.reindex(ic_je_tag.index).to_numpy())
        regime_ic = ic.groupby("risiko_aus")["ic"].agg(["mean", "count"]).reset_index()
    return {"masse": pd.DataFrame(masse), "ic_je_tag": ic_je_tag, "kriterium_a": krit_a, "kalibrierung_k": kal_k,
            "top_minus_flop": tmf, "tilt": tilt, "regime_ic": regime_ic, "beobachtungen": d}


def zusammenfassung_halbjahre(tabelle: pd.DataFrame, spalte: str, grenze) -> dict:
    h = np.array([wf.haelfte(t, grenze) for t in tabelle["datum"]])
    return {"gesamt": aw.verkettet(tabelle[spalte]), "haelfte_1": aw.verkettet(tabelle.loc[h == 1, spalte]),
            "haelfte_2": aw.verkettet(tabelle.loc[h == 2, spalte])}


def _p(x: float) -> str:
    return f"{100 * x:.2f} %".replace(".", ",")


def _z(x: float, n: int = 4) -> str:
    return f"{x:.{n}f}".replace(".", ",")


def bericht_text(a: dict, port: dict, kennz: dict, krit: dict, schaetzungen: pd.DataFrame, vorwaerts: dict, meta: dict) -> str:
    """Bericht als Markdown (alle Zahlen aus dem Lauf; keine Wertung außer den eingefrorenen Kriterien)."""
    ja = lambda b: "**erfüllt**" if b else "**verfehlt**"  # noqa: E731
    ka = a["kriterium_a"]
    ll = ka["log_loss"]
    z = [f"# Prognose-Engine: gewerteter Walk-forward-Lauf ({meta['datum']})", "",
         f"Variante: {VARIANTE}. Ablage `{meta['ablage']}`, Git {meta['git']}, Phase-1-Eingang `{meta['phase1']}`. "
         "Ein Lauf, nichts nachjustiert; Tresor zu (Daten bis 31.12.2024).", "",
         "## Urteil (Kriterien 2.8, eingefroren)", "",
         "| Kriterium | Wert | Vergleich | Ergebnis |", "| --- | --- | --- | --- |",
         f"| (a) Log-Loss < Grundrate | {_z(ll['p_modell'])} | {_z(ll['p_grundrate'])} | {ja(ll['p_modell'] < ll['p_grundrate'])} |",
         f"| (a) Log-Loss < kalibrierte Kombination k | {_z(ll['p_modell'])} | {_z(ll['p_kombination'])} | {ja(ll['p_modell'] < ll['p_kombination'])} |",
         f"| (a) Kalibrierung: größte Abweichung ≤ 5 Pp. | {_z(ka['max_abweichung_pp'], 2)} Pp. | 5 Pp. | {ja(ka['max_abweichung_pp'] <= 5.0)} |",
         f"| (b) Hälfte 1: Top 20 nach p > Vergleichsportfolio (p.a.) | {_p(kennz['top20_p']['haelfte_1'])} | {_p(kennz['vergleich_k']['haelfte_1'])} | {ja(kennz['top20_p']['haelfte_1'] > kennz['vergleich_k']['haelfte_1'])} |",
         f"| (b) Hälfte 2: Top 20 nach p > Vergleichsportfolio (p.a.) | {_p(kennz['top20_p']['haelfte_2'])} | {_p(kennz['vergleich_k']['haelfte_2'])} | {ja(kennz['top20_p']['haelfte_2'] > kennz['vergleich_k']['haelfte_2'])} |",
         f"| (c) Top 20 nach p ≥ S&P 500 ohne Finanzwerte (EUR, p.a.) | {_p(kennz['top20_p']['ganz'])} | {_p(kennz['index']['ganz'])} | {ja(krit['c'])} |",
         "", f"**Gesamt: (a) {ja(ka['erfuellt'])}, (b) {ja(krit['b'])}, (c) {ja(krit['c'])} → "
         + ("bestanden: Schattenbuch „prognose“ (Phase 4) nach Jakobs Entscheidung.**" if ka["erfuellt"] and krit["b"] and krit["c"]
            else "nicht bestanden: nur Bericht, kein Schattenbuch, kein Umbau auf denselben Daten (2.8).**"), "",
         "## Prüfmaße (außerhalb der Stichprobe)", "",
         "| Teil | Prognose | n | Log-Loss | Brier | IC Mittel | IC t | IC > 0 |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in a["masse"].itertuples():
        z.append(f"| {r.teil} | {r.prognose} | {r.n} | {_z(r.log_loss)} | {_z(r.brier)} | {_z(r.ic_mittel)} | {_z(r.ic_t, 2)} | {_p(r.ic_anteil_positiv)} |")
    z += ["", "## Kalibrierung (10 Klassen gleicher Besetzung)", "", "| Klasse | n | p Modell | y beobachtet | Abweichung Pp. | p k | y (k) | Abw. k |",
          "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r, q in zip(ka["kalibrierung"].itertuples(), a["kalibrierung_k"].itertuples()):
        z.append(f"| {r.klasse} | {r.n} | {_z(r.p_mittel)} | {_z(r.y_mittel)} | {_z(r.abweichung_pp, 2)} | {_z(q.p_mittel)} | {_z(q.y_mittel)} | {_z(q.abweichung_pp, 2)} |")
    z += ["", "## Portfolios (10.000 €, Regeln von Buch A)", "",
          "| Reihe | p.a. ganz | p.a. Hälfte 1 | p.a. Hälfte 2 |", "| --- | --- | --- | --- |"]
    for name, titel in (("top20_p", "Top 20 nach p, nach Kosten, vor Steuern"), ("vergleich_k", "Vergleichsportfolio (Top 20 nach k), nach Kosten, vor Steuern"),
                        ("top20_p_steuern", "Top 20 nach p, nach laufenden Steuern (Information)"),
                        ("vergleich_k_steuern", "Vergleichsportfolio, nach laufenden Steuern (Information)"),
                        ("index", "S&P 500 ohne Finanzwerte (EUR)"), ("kontroll", "Kontrollportfolio Buch A (Information, ohne Kosten)"),
                        ("msci", "MSCI ACWI IMI (SPYI.DE, Information)")):
        k = kennz[name]
        z.append(f"| {titel} | {_p(k['ganz'])} | {_p(k['haelfte_1'])} | {_p(k['haelfte_2'])} |")
    z += ["", f"Hälftengrenze: Schluss des Ausführungstags {meta['grenze_tag']} (Stichtag 01.10.2021). Trades: Top 20 {meta['trades_p']}, "
          f"Vergleich {meta['trades_k']}.", "",
          "## Diagnosen (ohne Erfolgskriterium, gezählt in varianten.csv)", ""]
    for s, titel in (("p_modell", "Modell p"), ("k", "Kombination k")):
        t = a["top_minus_flop"][s]
        z.append(f"- Top-minus-Flop-Quintil {titel}: vor Kosten verkettet {_p(aw.verkettet(t['differenz_vor_kosten']))}, "
                 f"nach Kosten {_p(aw.verkettet(t['differenz_nach_kosten']))}, Mittel je Quartal {_p(t['differenz_vor_kosten'].mean())}.")
    for s, titel in (("p_modell", "Tilt p"), ("k", "Tilt k")):
        t = a["tilt"][s]
        hz = meta["tilt"][s]
        z.append(f"- {titel}: gesamt {_p(hz['tilt']['gesamt'])} gegen Gleichgewichtung {_p(hz['gleich']['gesamt'])} "
                 f"(Hälfte 1 {_p(hz['tilt']['haelfte_1'])} / {_p(hz['gleich']['haelfte_1'])}, Hälfte 2 {_p(hz['tilt']['haelfte_2'])} / "
                 f"{_p(hz['gleich']['haelfte_2'])}); aktiver Anteil im Mittel {_p(t['aktiver_anteil'].mean())}.")
    ht = meta["tilt"]
    z.append(f"- Tilt p − Tilt k gesamt: {_p((1 + ht['p_modell']['tilt']['gesamt']) / (1 + ht['k']['tilt']['gesamt']) - 1)} (relativ).")
    if a["regime_ic"] is not None:
        for r in a["regime_ic"].itertuples():
            z.append(f"- Rang-IC des Modells bei Regime risiko_aus = {r.risiko_aus}: Mittel {_z(r.mean)} über {r.count} Stichtage.")
    z += ["", "## Schätzungen", "", f"Modell je Prüf-Stichtag: Datei `schaetzungen.parquet`. Vorwärtsmodell (alle Labels bis 31.12.2024, "
          f"{len(vorwaerts['stichtage'])} Stichtage): β = " + ", ".join(f"{n} {_z(b)}" for n, b in zip(vorwaerts["modell"]["namen"], vorwaerts["modell"]["beta"])) + ".",
          "", f"Determinismus: Walk-forward zweimal gerechnet, Prüfsummen {'gleich' if meta['deterministisch'] else 'VERSCHIEDEN'}.", ""]
    letzte = schaetzungen[schaetzungen["modell"] == "modell"].iloc[-1]
    z.append(f"Letzte Walk-forward-Schätzung ({pd.Timestamp(letzte['datum']):%d.%m.%Y}): " +
             ", ".join(f"{n} {_z(b)} (SE {_z(s)})" for n, b, s in zip(letzte["namen"], letzte["beta"], letzte["standardfehler"])) + ".")
    return "\n".join(z) + "\n"


def varianten_zeilen(pfad: Path, zeilen: list[dict]) -> None:
    felder = ["datum", "variante", "art", "git", "lauf", "kriterium_a", "kriterium_b", "kriterium_c", "anlass"]
    neu = not pfad.exists()
    pfad.parent.mkdir(parents=True, exist_ok=True)
    with pfad.open("a", encoding="utf-8", newline="") as datei:
        w = csv.DictWriter(datei, fieldnames=felder)
        if neu:
            w.writeheader()
        for z in zeilen:
            w.writerow({f: z.get(f, "") for f in felder})


def gewertet(e: Eingang) -> int:
    w = e.kp["walkforward"]
    v, s = e.walk_forward(e.pruef)
    v2, s2 = e.walk_forward(e.pruef)
    deterministisch = (wf.pruefsumme_tabelle(v) == wf.pruefsumme_tabelle(v2)
                       and wf.pruefsumme_tabelle(s.astype(str)) == wf.pruefsumme_tabelle(s2.astype(str)))
    if not deterministisch:
        raise SystemExit("Walk-forward nicht deterministisch – Lauf abgebrochen, nichts abgelegt")
    n = w["newton"]
    vorwaerts = wf.vorwaertsmodell(e.daten, e.merkmale, toleranz=float(n["toleranz"]), max_iter=int(n["max_iter"]))
    grenze = pd.Timestamp(str(w["haelfte_grenze"]))
    kostensatz = float(e.kb["kosten"]["spread"]["aktie"]) + float(e.kb["kosten"]["slippage"])
    dg = w["diagnosen"]
    regime = regime_je_stichtag(PROJEKT_WURZEL / dg["regime_verlauf"], dg["regime_verlauf_sha256"], e.pruef)
    a = auswerten(v, grenze, kostensatz, w["kriterien"], regime)

    port = portfolios(e, v, e.ende)
    grenze_tag = pd.Timestamp(v.loc[v["datum"] == grenze, "ausfuehrung"].iloc[0])
    tage = port[("top20_p", "vor_steuern")].wert.index
    def auf_tage(r):  # noqa: E306
        return r.reindex(tage.union(r.index)).ffill().reindex(tage).dropna()
    reihen = {"top20_p": port[("top20_p", "vor_steuern")].wert, "vergleich_k": port[("vergleich_k", "vor_steuern")].wert,
              "top20_p_steuern": port[("top20_p", "mit_steuern")].wert_nach_steuern,
              "vergleich_k_steuern": port[("vergleich_k", "mit_steuern")].wert_nach_steuern,
              "index": auf_tage(lade_benchmark_sp500_ohne_finanzwerte()["index_eur"]), "kontroll": auf_tage(port["kontroll"]),
              "msci": auf_tage(port["msci_acwi_imi"])}
    kennz = {n_: pf.renditen_je_haelfte(r, grenze_tag) for n_, r in reihen.items()}
    krit = pf.kriterien_b_c(kennz["top20_p"], kennz["vergleich_k"], kennz["index"])
    tilt_meta = {s_: {"tilt": zusammenfassung_halbjahre(a["tilt"][s_], "rendite_tilt", grenze),
                      "gleich": zusammenfassung_halbjahre(a["tilt"][s_], "rendite_gleich", grenze)} for s_ in ("p_modell", "k")}

    git = git_stand()
    jetzt = datetime.now()
    ordner = PROJEKT_WURZEL / e.kp["ablage"] / f"{jetzt:%Y%m%dT%H%M%S}_walkforward"
    meta = {"datum": f"{jetzt:%d.%m.%Y}", "ablage": ordner.relative_to(PROJEKT_WURZEL).as_posix(), "git": git,
            "phase1": w["phase1_lauf"], "grenze_tag": f"{grenze_tag:%d.%m.%Y}", "deterministisch": deterministisch,
            "trades_p": len(port[("top20_p", "vor_steuern")].trades), "trades_k": len(port[("vergleich_k", "vor_steuern")].trades),
            "tilt": tilt_meta}
    werte = pd.DataFrame(reihen)
    ablage(ordner, {"vorhersagen": v, "schaetzungen": s.astype({c: str for c in ("namen", "beta", "standardfehler") if c in s}),
                    "masse": a["masse"], "kalibrierung_modell": a["kriterium_a"]["kalibrierung"], "kalibrierung_k": a["kalibrierung_k"],
                    "ic_je_stichtag": a["ic_je_tag"].to_frame("ic"), "top_minus_flop_p": a["top_minus_flop"]["p_modell"],
                    "top_minus_flop_k": a["top_minus_flop"]["k"], "tilt_p": a["tilt"]["p_modell"], "tilt_k": a["tilt"]["k"],
                    "wertreihen": werte, "trades_top20_p": port[("top20_p", "vor_steuern")].trades,
                    "trades_vergleich_k": port[("vergleich_k", "vor_steuern")].trades},
           {"vorwaertsmodell": vorwaerts, "kennzahlen": {"renditen": kennz, "kriterien": {**krit, "a": a["kriterium_a"]["erfuellt"]},
                                                         "log_loss": a["kriterium_a"]["log_loss"]}},
           {"lauf": "Prognose Walk-forward (gewertet)", "variante": VARIANTE, "git": git,
            "konfiguration_sha": pruefsumme_konfiguration(e.kp), "phase1_manifest_sha256": w["phase1_manifest_sha256"],
            "pruef_stichtage": [f"{d:%Y-%m-%d}" for d in e.pruef], "deterministisch": deterministisch})
    lauf = ordner.name
    zeitpunkt = jetzt.isoformat(timespec="seconds")
    varianten_zeilen(PROJEKT_WURZEL / e.kp["ablage"] / "varianten.csv", [
        {"datum": zeitpunkt, "variante": VARIANTE, "art": "gewertet", "git": git, "lauf": lauf, "kriterium_a": a["kriterium_a"]["erfuellt"],
         "kriterium_b": krit["b"], "kriterium_c": krit["c"], "anlass": "einziger gewerteter Lauf (Phase 3 laut PROGNOSE.md)"},
        *({"datum": zeitpunkt, "variante": d_, "art": "diagnose", "git": git, "lauf": lauf} for d_ in
          ("Tilt 2.10 (p und k)", "Top-minus-Flop-Quintil (p und k)", "Rang-IC nach Regime V1"))])
    pfad = PROJEKT_WURZEL / "docs" / "berichte" / f"{jetzt:%Y-%m-%d}_prognose_walkforward.md"
    pfad.write_text(bericht_text(a, port, kennz, krit, s, vorwaerts, meta), encoding="utf-8")
    print(f"Ablage {ordner}\nBericht {pfad}")
    return 0


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description="Prognose-Engine: Walk-forward (blind oder gewertet)")
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument("--blind", type=int, metavar="N", help="blinder Trockenlauf auf den ersten N Prüf-Stichtagen")
    g.add_argument("--gewertet", action="store_true", help="der eine gewertete Lauf (nur nach Jakobs ausdrücklichem Okay)")
    arg = a.parse_args(argv)
    e = Eingang()
    if arg.blind is not None:
        return blind(e, arg.blind)
    return gewertet(e)


if __name__ == "__main__":
    sys.exit(main())
