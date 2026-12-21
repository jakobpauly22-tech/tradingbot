"""Walk-forward der Prognose-Engine (docs/PROGNOSE.md 2.4, 2.6, 2.7; Nachtrag 21.12.2026).

Eingang ist ausschließlich die Phase-1-Ablage (Merkmale, Zieltabelle; Prüfsummen über `schnittstelle.lesen`) plus der Rang
des Gesamtscores A (Vergleich 2.6 Nr. 2) aus denselben Ranglisten.

Je Prüf-Stichtag t (25, ab 01.10.2018):
- **Fensterregel (2.7, Entscheidung A vom 21.12.2026):** Training auf allen Stichtagen s, deren Label vor t endet
  (Label-Ende = Eröffnung am nächsten Ausführungstag, beim letzten Stichtag 31.12.2024). Wachsendes Fenster; das Label
  von t − 1 endet erst nach t und fehlt, das erste Training hat 7 Stichtage (10/2016–04/2018).
- **Modell:** logit(p) = β₀ + Σ βₖ rₖ über die sechs Ränge (ohne Regularisierung, `modell.logit_schaetzen`).
- **Vergleiche (2.6):** Grundrate (Anteil y = 1 im Training); je Engine einzeln Platt auf ihrem Rang (Qualität,
  Bewertung, Gesamtscore A, Momentum, Crossover); Kombination k = (r_Q + r_B + r_Mom + r_Cross)/4, Platt. Gleiches
  Fenster, gleiche Sperre.
- Vorhersagen für alle Titel des Modell-Universums am Stichtag (auch ohne Label, für das Portfolio); gewertet wird nur
  mit Label.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

from tradingbot.prognose.modell import logit_schaetzen, platt
from tradingbot.prognose.rang import rang_0_1
from tradingbot.prognose.schnittstelle import lesen

EINZEL = ["qualitaet", "bewertung", "gesamtscore_a", "momentum_12_1", "crossover_abstand"]
KOMBINATION = ["qualitaet", "bewertung", "momentum_12_1", "crossover_abstand"]


def gesamtscore_rang(ranglisten: dict) -> pd.DataFrame:
    """Rang (r − 1)/(N − 1) des Gesamtscores A (`gesamt`) im Modell-Universum je Stichtag (datum, firma, r_gesamtscore_a)."""
    teile = []
    for tag, r in sorted(ranglisten.items()):
        teile.append(pd.DataFrame({"datum": pd.Timestamp(tag), "firma": r["firma"].astype(int).to_numpy(),
                                   "r_gesamtscore_a": rang_0_1(r["gesamt"].reset_index(drop=True)).fillna(0.5).to_numpy()}))
    return pd.concat(teile, ignore_index=True)


def lade_daten(phase1: Path, merkmale: list[str], ranglisten: dict, ende) -> pd.DataFrame:
    """Breite Tabelle je (datum, firma): Ränge r_<merkmal>, r_gesamtscore_a, y, faktor, label_ende, ticker."""
    ziel = lesen(phase1, "ziel", zusatz=True)
    d = ziel[["datum", "firma", "ticker", "y", "faktor", "ende_art", "ausfuehrung", "ausfuehrung_naechste"]].copy()
    d["label_ende"] = pd.to_datetime(d["ausfuehrung_naechste"]).fillna(pd.Timestamp(ende))
    for m in merkmale:
        t = lesen(phase1, m)[["datum", "firma", "rang"]].rename(columns={"rang": f"r_{m}"})
        d = d.merge(t, on=["datum", "firma"], how="left", validate="one_to_one")
    d = d.merge(gesamtscore_rang(ranglisten), on=["datum", "firma"], how="left", validate="one_to_one")
    spalten = [f"r_{m}" for m in merkmale] + ["r_gesamtscore_a"]
    if d[spalten].isna().any().any():
        raise ValueError("Ränge fehlen für Titel der Zieltabelle (Phase-1-Ablage und Ranglisten passen nicht zusammen)")
    d["datum"] = pd.to_datetime(d["datum"])
    return d.sort_values(["datum", "firma"]).reset_index(drop=True)


def trainingsstichtage(daten: pd.DataFrame, prognose_tag) -> list[pd.Timestamp]:
    """Stichtage, deren Label vor dem Prognose-Stichtag endet (Fensterregel 2.7)."""
    ende = daten.groupby("datum")["label_ende"].max()
    return sorted(pd.Timestamp(d) for d, e in ende.items() if e < pd.Timestamp(prognose_tag))


def ein_stichtag(daten: pd.DataFrame, tag, merkmale: list[str], *, toleranz: float, max_iter: int) -> tuple[pd.DataFrame, list[dict]]:
    """Schätzung auf dem Trainingsfenster und Vorhersagen am Stichtag `tag`."""
    tag = pd.Timestamp(tag)
    tage = trainingsstichtage(daten, tag)
    train = daten[daten["datum"].isin(tage) & daten["y"].notna()]
    test = daten[daten["datum"] == tag].copy()
    y = train["y"].to_numpy()
    kopf = {"datum": tag, "training_stichtage": len(tage), "training_von": tage[0], "training_bis": tage[-1], "n": len(train)}
    schaetzungen = []
    r_spalten = [f"r_{m}" for m in merkmale]
    modell = logit_schaetzen(train[r_spalten].to_numpy(), y, merkmale, toleranz=toleranz, max_iter=max_iter)
    test["p_modell"] = modell.vorhersage(test[r_spalten].to_numpy())
    schaetzungen.append({**kopf, "modell": "modell", **modell.als_dict()})
    grundrate = float(y.mean())
    test["p_grundrate"] = grundrate
    schaetzungen.append({**kopf, "modell": "grundrate", "namen": ["grundrate"], "beta": [grundrate]})
    for e in EINZEL:
        s = f"r_{e}"
        er = platt(train[s].to_numpy(), y, e, toleranz=toleranz, max_iter=max_iter)
        test[f"p_{e}"] = er.vorhersage(test[[s]].to_numpy())
        schaetzungen.append({**kopf, "modell": f"einzel_{e}", **er.als_dict()})
    k_train = train[[f"r_{m}" for m in KOMBINATION]].mean(axis=1).to_numpy()
    test["k"] = test[[f"r_{m}" for m in KOMBINATION]].mean(axis=1)
    er = platt(k_train, y, "k", toleranz=toleranz, max_iter=max_iter)
    test["p_kombination"] = er.vorhersage(test[["k"]].to_numpy())
    schaetzungen.append({**kopf, "modell": "kombination_k", **er.als_dict()})
    return test, schaetzungen


def walk_forward(daten: pd.DataFrame, pruef_stichtage: list, merkmale: list[str], *, toleranz: float = 1e-10,
                 max_iter: int = 50) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(Vorhersagen aller Prüf-Stichtage, Schätzungen je Stichtag und Modell)."""
    vorhersagen, schaetzungen = [], []
    for tag in sorted(pd.Timestamp(t) for t in pruef_stichtage):
        v, s = ein_stichtag(daten, tag, merkmale, toleranz=toleranz, max_iter=max_iter)
        vorhersagen.append(v)
        schaetzungen.extend(s)
    return pd.concat(vorhersagen, ignore_index=True), pd.DataFrame(schaetzungen)


def vorwaertsmodell(daten: pd.DataFrame, merkmale: list[str], *, toleranz: float = 1e-10, max_iter: int = 50) -> dict:
    """Modell für das Vorwärtsprotokoll (2.9): geschätzt auf allen Labels bis zum Ende (31.12.2024), eingefroren."""
    train = daten[daten["y"].notna()]
    r_spalten = [f"r_{m}" for m in merkmale]
    modell = logit_schaetzen(train[r_spalten].to_numpy(), train["y"].to_numpy(), merkmale, toleranz=toleranz, max_iter=max_iter)
    k = train[[f"r_{m}" for m in KOMBINATION]].mean(axis=1).to_numpy()
    komb = platt(k, train["y"].to_numpy(), "k", toleranz=toleranz, max_iter=max_iter)
    return {"modell": modell.als_dict(), "kombination_k": komb.als_dict(), "grundrate": float(train["y"].mean()),
            "stichtage": sorted(f"{d:%Y-%m-%d}" for d in train["datum"].unique())}


def pruefsumme_tabelle(t: pd.DataFrame) -> str:
    """Inhaltliche SHA-256 einer Tabelle (unabhängig vom Dateiformat; für den Determinismus-Vergleich)."""
    h = hashlib.sha256()
    h.update(",".join(map(str, t.columns)).encode())
    h.update(pd.util.hash_pandas_object(t.reset_index(drop=True).astype(str), index=True).to_numpy().tobytes())
    return h.hexdigest()


def haelfte(tag, grenze) -> int:
    """1 für Stichtage vor der Grenze (01.10.2021), sonst 2 (2.7: 10/2018–07/2021 und 10/2021–10/2024)."""
    return 1 if pd.Timestamp(tag) < pd.Timestamp(grenze) else 2
