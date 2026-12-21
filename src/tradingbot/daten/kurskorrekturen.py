"""Versionierte Korrekturschicht für Kursreihen (Abspaltungen S8b, Entscheidung Jakob 21.12.2026).

Die Korrektur überschreibt den Kurscache nicht. Sie wirkt nur, wenn ein Aufrufer ausdrücklich eine Version anfordert
(`sp500_nachbau.lade_firmendaten(..., kurskorrektur=1)`). Ohne Angabe bleibt alles wie bisher; Prognose V1 und c3
bleiben damit exakt reproduzierbar. Einträge in `config/kurskorrekturen.yaml`; eine veröffentlichte Version wird nie
geändert (Prüfsummen-Test), Ergänzungen kommen in eine neue Version.

Rechenweg je Eintrag (Ex-Tag t einer Abspaltung, an dem die Reihe einen falschen oder keinen Faktor führt):
    R_soll = (C_Mutter,roh(t) · s + Σ r_j · C_Tochter_j,roh(t)) / C_Mutter,roh(t−1) − 1
    R_reihe = (P(t) + D(t)) / P(t−1) − 1                         (Reihe wie geladen, bereinigt)
    ΔD = (R_soll − R_reihe) · P(t−1)                               zusätzliche (auch negative) Ausschüttung am Ex-Tag
s = Reverse-Split am selben Tag (neue Aktien je alte), r_j = Tochteraktien je Mutteraktie laut SEC-Beleg. Damit ist die
Gesamtrendite am Ex-Tag die nachgerechnete (Tochter zum Schlusskurs des Ex-Tags reinvestiert); Schlusskurse und damit
Marktwerte bleiben unverändert, wie bei `buche_abspaltungen` (c1). Quelle: kennzahlen.rendite.simple_return (wissen/02,
Abschnitt 2); Herleitung und Handrechnung je Fall: docs/berichte/2026-12-21_abspaltungen_s8b.md.

Schutz: Die Reihe muss am Vortag und am Ex-Tag die im Eintrag festgehaltenen Werte zeigen (relative Toleranz 1e-6);
sonst `DatenkorrekturPasstNicht` (lauter Abbruch, z. B. nach einer Erneuerung des Caches).
"""
from __future__ import annotations

import hashlib
import json

import pandas as pd

TOLERANZ = 1e-6


def soll_rendite(e: dict) -> float:
    """Nachgerechnete Gesamtrendite am Ex-Tag aus unbereinigten Schlusskursen (Formel im Modulkopf)."""
    wert = float(e["mutter_roh"]) * float(e.get("reverse_split", 1.0)) + sum(
        float(t["verhaeltnis"]) * float(t["kurs_roh"]) for t in e["toechter"])
    return wert / float(e["vortag_roh"]) - 1


def lade_version(version: int, konfig: dict | None = None) -> dict:
    """Einträge einer Version als {CIK: [Eintrag, …]}; unbekannte Version ist ein Fehler."""
    from tradingbot.konfiguration import lade_konfiguration

    konfig = konfig or lade_konfiguration("kurskorrekturen")
    versionen = {int(k): v for k, v in (konfig.get("versionen") or {}).items()}
    if int(version) not in versionen:
        raise KeyError(f"Kurskorrektur Version {version} gibt es nicht (vorhanden: {sorted(versionen)})")
    je: dict[int, list] = {}
    for e in versionen[int(version)]["eintraege"]:
        je.setdefault(int(e["cik"]), []).append(dict(e))
    return je


def pruefsumme_version(version: int, konfig: dict | None = None) -> str:
    """SHA-256 der Einträge einer Version (kanonisches JSON), für den Prüfsummen-Test."""
    from tradingbot.konfiguration import lade_konfiguration

    konfig = konfig or lade_konfiguration("kurskorrekturen")
    v = {int(k): x for k, x in konfig["versionen"].items()}[int(version)]
    return hashlib.sha256(json.dumps(v["eintraege"], sort_keys=True, default=str).encode("utf-8")).hexdigest()


def _gleich(a: float, b: float) -> bool:
    return abs(a - b) <= TOLERANZ * max(1.0, abs(b))


def buche_kurskorrekturen(k: pd.DataFrame, eintraege: list) -> pd.DataFrame:
    """Korrektur ΔD am Ex-Tag in der Spalte `dividende` (Formel im Modulkopf). Liegt der Ex-Tag außerhalb der Reihe
    oder ist er ihr erster Tag, bleibt die Reihe unverändert; fehlt er innerhalb oder passen die Werte nicht: Abbruch."""
    from tradingbot.daten.sp500_nachbau import DatenkorrekturPasstNicht

    k = k.copy()
    if "dividende" not in k.columns:
        k["dividende"] = 0.0
    for e in eintraege:
        tag = pd.Timestamp(str(e["datum"]))
        if k.empty or tag <= k.index.min() or tag > k.index.max():
            continue
        if tag not in k.index:
            raise DatenkorrekturPasstNicht(f"{e['ticker']}: Ex-Tag {tag.date()} fehlt in der Kursreihe (Kurskorrektur)")
        i = k.index.get_loc(tag)
        p_vor, p_ex = float(k["close"].iloc[i - 1]), float(k["close"].iloc[i])
        d_ex = float(k["dividende"].iloc[i] or 0.0)
        if not (_gleich(p_vor, float(e["reihe_vortag"])) and _gleich(p_ex, float(e["reihe_ex"]))
                and _gleich(d_ex, float(e.get("reihe_dividende_ex", 0.0)))):
            raise DatenkorrekturPasstNicht(
                f"{e['ticker']} {tag.date()}: Reihe zeigt Vortag {p_vor}, Ex {p_ex}, Dividende {d_ex} statt "
                f"{e['reihe_vortag']}, {e['reihe_ex']}, {e.get('reihe_dividende_ex', 0.0)} (Kurskorrektur passt nicht)")
        r_reihe = (p_ex + d_ex) / p_vor - 1
        k.iloc[i, k.columns.get_loc("dividende")] = d_ex + (soll_rendite(e) - r_reihe) * p_vor
    return k
