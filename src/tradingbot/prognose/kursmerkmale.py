"""Kursmerkmale der Prognose-Engine (docs/PROGNOSE.md 2.4, Merkmale 3, 4, 6; Vorab-Festlegung 15.12.2026).

Generisch je Kursreihe (Tageskerzen mit `close` und `dividende`, splitbereinigt, Handelswährung), also für jede
Anlageklasse gleich. Jede Funktion schneidet die Reihe selbst auf den Signaltag ab: Werte nach dem Signaltag ändern das
Ergebnis nie (Look-ahead-Test `tests/prognose/test_prognose_lookahead.py`). `verfuegbar_ab` ist der Signaltag (Schluss).

3. Momentum 12−1 (`indikatoren.momentum_12_1`, Parameter der ETF-Engine, config/technik.yaml `strategien.momentum`):
       MOM = C(Ende M−2) / C(Ende M−13) − 1,   M = Monat des Signaltags, Monatsende = letzter Handelstag mit Kurs
   fehlt bei weniger als 13 abgeschlossenen Monatsenden.
4. Crossover-Abstand (`indikatoren.sma`, Parameter `strategien.crossover` 50/200):
       X = SMA50 / SMA200 − 1   am letzten Kurstag bis zum Signaltag
   fehlt bei weniger als 200 Schlusskursen.
6. Volatilität (config/prognose.yaml `merkmale.volatilitaet`):
       σ = Standardabweichung (Stichprobe, n − 1) der täglichen Renditen r_t = TRI_t / TRI_{t−1} − 1 des Total-Return-Index
           (`kennzahlen.rendite.total_return_index`) über die letzten 252 Handelstage der Reihe bis zum Signaltag
   fehlt bei weniger als 200 Renditen im Fenster. Nicht annualisiert (für den Rang unerheblich).
Quellen: Jegadeesh/Titman (1993); wissen/05_Asset_Management_und_Hedgefonds.md, Abschnitt „Technische Indikatoren“;
wissen/04 (Volatilität als Standardabweichung der Renditen).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from tradingbot.engines.technik.indikatoren import momentum_12_1, sma
from tradingbot.kennzahlen.rendite import total_return_index


def _bis(k: pd.DataFrame | pd.Series, signaltag) -> pd.DataFrame | pd.Series:
    return k.loc[:pd.Timestamp(signaltag)]


def momentum_am(k: pd.DataFrame, signaltag, monate: int = 12, ohne_letzte: int = 1) -> float:
    """Momentum 12−1 am Signaltag; NaN bei zu kurzer Reihe. Der Signaltag selbst wird als Tag des laufenden Monats
    angehängt (ohne Wert), damit auch ein Titel ohne Kurs am Signaltag den Monat M richtig bestimmt."""
    tag = pd.Timestamp(signaltag)
    schluss = _bis(k["close"], tag).dropna()
    if schluss.empty:
        return np.nan
    if schluss.index[-1] != tag:
        schluss = pd.concat([schluss, pd.Series([np.nan], index=[tag])])
        schluss = schluss.ffill()      # nur der laufende Monat M, der nie zählt
    wert = momentum_12_1(schluss, monate, ohne_letzte).iloc[-1]
    return float(wert) if pd.notna(wert) else np.nan


def crossover_abstand_am(k: pd.DataFrame, signaltag, schnell: int = 50, langsam: int = 200) -> float:
    """SMA_schnell / SMA_langsam − 1 am letzten Kurstag bis zum Signaltag; NaN bei weniger als `langsam` Kursen."""
    schluss = _bis(k["close"], signaltag).dropna()
    if len(schluss) < langsam:
        return np.nan
    return float(sma(schluss, schnell).iloc[-1] / sma(schluss, langsam).iloc[-1] - 1.0)


def volatilitaet_am(k: pd.DataFrame, signaltag, fenster: int = 252, min_renditen: int = 200) -> float:
    """Standardabweichung (n − 1) der Tagesrenditen des TRI über die letzten `fenster` Handelstage bis zum Signaltag."""
    kerzen = _bis(k, signaltag)
    kerzen = kerzen[kerzen["close"].notna()]
    if len(kerzen) < 2:
        return np.nan
    tri = total_return_index(kerzen)
    renditen = (tri / tri.shift(1) - 1.0).iloc[1:].iloc[-fenster:].dropna()
    if len(renditen) < min_renditen:
        return np.nan
    return float(renditen.std(ddof=1))


RECHNER = {"momentum_12_1": momentum_am, "crossover_abstand": crossover_abstand_am, "volatilitaet": volatilitaet_am}


def parameter(quelle: str, merkmal_konfig: dict, technik_konfig: dict) -> dict:
    """Parameter je Kursmerkmal: Momentum und Crossover aus config/technik.yaml (ETF-Engine), Volatilität aus
    config/prognose.yaml."""
    st = technik_konfig["strategien"]
    if quelle == "momentum_12_1":
        return {"monate": int(st["momentum"]["monate"]), "ohne_letzte": int(st["momentum"]["ohne_letzte_monate"])}
    if quelle == "crossover_abstand":
        return {"schnell": int(st["crossover"]["schnell"]), "langsam": int(st["crossover"]["langsam"])}
    if quelle == "volatilitaet":
        return {"fenster": int(merkmal_konfig["fenster"]), "min_renditen": int(merkmal_konfig["min_renditen"])}
    raise ValueError(f"unbekanntes Kursmerkmal {quelle!r}")


def rohwerte(universum: dict, kurse: dict, signaltage: dict, quelle: str, param: dict,
             schluessel=lambda firma: f"CIK{int(firma)}") -> pd.DataFrame:
    """Rohwerte (datum, firma, score, verfuegbar_ab = Signaltag) eines Kursmerkmals für alle Titel des Universums."""
    rechner = RECHNER[quelle]
    zeilen = []
    for tag, u in sorted(universum.items()):
        tag = pd.Timestamp(tag)
        sig = pd.Timestamp(signaltage[tag])
        for firma in u["firma"]:
            k = kurse.get(schluessel(firma))
            wert = np.nan if k is None or k.empty else rechner(k, sig, **param)
            zeilen.append({"datum": tag, "firma": firma, "score": wert, "verfuegbar_ab": sig})
    return pd.DataFrame(zeilen, columns=["datum", "firma", "score", "verfuegbar_ab"])


def kurs_merkmale(universum: dict, kurse: dict, signaltage: dict, konfig_prognose: dict, technik_konfig: dict,
                  engine_versionen: dict[str, str], schluessel=lambda firma: f"CIK{int(firma)}") -> dict[str, pd.DataFrame]:
    """Score-Tabellen (2.3) für alle Merkmale mit einer Quelle aus `RECHNER` (Engines technik und markt)."""
    from tradingbot.prognose.rang import score_tabelle

    anlageklasse = konfig_prognose["modell_universum"]["anlageklasse"]
    fehlend = float(konfig_prognose["rang"]["fehlend"])
    tabellen = {}
    for name, m in konfig_prognose["merkmale"].items():
        if m["quelle"] not in RECHNER:
            continue
        roh = rohwerte(universum, kurse, signaltage, m["quelle"], parameter(m["quelle"], m, technik_konfig), schluessel)
        tabellen[name] = score_tabelle(universum, roh, merkmal=name, anlageklasse=anlageklasse,
                                       engine_version=engine_versionen[m["engine"]], fehlend=fehlend)
    return tabellen
