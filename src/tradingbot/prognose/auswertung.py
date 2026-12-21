"""Prüfmaße und Erfolgskriterium (a) der Prognose-Engine (docs/PROGNOSE.md 2.5, 2.8, 2.10, Nachtrag 21.12.2026).

Alle Maße außerhalb der Stichprobe, nur über Titel mit Label (y nicht leer).

- Log-Loss  = −(1/n) Σ [y ln p + (1 − y) ln(1 − p)]      (p auf [1e−15, 1 − 1e−15] begrenzt)
- Brier     = (1/n) Σ (p − y)²
- Kalibrierung: Beobachtungen nach p aufsteigend sortiert (Gleichstand: Stichtag, dann Firma), in 10 Klassen gleicher
  Besetzung geteilt (np.array_split: die ersten n mod 10 Klassen haben eine Beobachtung mehr); je Klasse
  Abweichung = 100 · (Mittel y − Mittel p) in Prozentpunkten.
- Rang-IC: Spearman je Stichtag zwischen p und Faktor F (gleichwertig mit der Überrendite F − Median, Rangkorrelation
  ist verschiebungsfrei); Mittel, t = Mittel / (s / √T), Anteil positiver Stichtage.
- Top-minus-Flop: je Stichtag Titel nach p absteigend (Gleichstand: Firma), in 5 Gruppen (array_split); gleich gewichtete
  Rendite F − 1 von Top- und Flop-Quintil. Kosten (Nachtrag 21.12.2026, E): 2 · Umschlag · (halber Spread Aktie +
  Slippage) je Bein, Umschlag = Σ max(wₜ − wₜ₋₁, 0) bei Gleichgewichtung (Aufbau im ersten Quartal = 1). Nur Diagnose.
- Tilt (2.10): wᵢ = (1/N)(1 + (rangᵢ − 0,5)), rang = (Rang − 1)/(N − 1) aus p bzw. k; R = Σ wᵢ Fᵢ − 1, aktiver Anteil
  ½ Σ |wᵢ − 1/N|. Nur Diagnose.
- Kriterium (a): Log-Loss Modell < Grundrate und < kalibrierte Kombination k (ganzer Zeitraum) und keine der 10 Klassen
  weicht mehr als 5 Pp. ab.
Quellen: wissen/09 (Ökonometrie: Rangkorrelation, t-Test); Brier (1950); Grinold/Kahn (Informationskoeffizient).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from tradingbot.prognose.rang import rang_0_1

EPS = 1e-15


def log_loss(y, p) -> float:
    y, p = np.asarray(y, dtype=float), np.clip(np.asarray(p, dtype=float), EPS, 1 - EPS)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def brier(y, p) -> float:
    y, p = np.asarray(y, dtype=float), np.asarray(p, dtype=float)
    return float(np.mean((p - y) ** 2))


def spearman(a, b) -> float:
    """Rangkorrelation nach Spearman (Durchschnittsränge, dann Pearson der Ränge)."""
    ra = pd.Series(a, dtype=float).rank(method="average").to_numpy()
    rb = pd.Series(b, dtype=float).rank(method="average").to_numpy()
    if len(ra) < 2 or ra.std() == 0 or rb.std() == 0:
        return float("nan")
    return float(np.corrcoef(ra, rb)[0, 1])


def kalibrierung(daten: pd.DataFrame, spalte_p: str, *, klassen: int = 10) -> pd.DataFrame:
    """Zuverlässigkeitsklassen gleicher Besetzung (`daten` mit datum, firma, y, `spalte_p`)."""
    d = daten.sort_values(["datum", "firma"]).reset_index(drop=True)
    reihenfolge = np.argsort(d[spalte_p].to_numpy(), kind="stable")
    zeilen = []
    for i, idx in enumerate(np.array_split(reihenfolge, klassen), start=1):
        p, y = d[spalte_p].to_numpy()[idx], d["y"].to_numpy()[idx]
        zeilen.append({"klasse": i, "n": len(idx), "p_mittel": float(p.mean()), "y_mittel": float(y.mean()),
                       "abweichung_pp": float(100 * (y.mean() - p.mean()))})
    return pd.DataFrame(zeilen)


def rang_ic(daten: pd.DataFrame, spalte_p: str) -> tuple[pd.Series, dict]:
    """(IC je Stichtag, Zusammenfassung mit mittel, t_wert, anteil_positiv, stichtage)."""
    ic = daten.groupby("datum").apply(lambda g: spearman(g[spalte_p], g["faktor"]), include_groups=False)
    n = int(ic.notna().sum())
    mittel = float(ic.mean())
    s = float(ic.std(ddof=1)) if n > 1 else float("nan")
    return ic, {"mittel": mittel, "t_wert": mittel / (s / np.sqrt(n)) if n > 1 and s > 0 else float("nan"),
                "anteil_positiv": float((ic > 0).mean()), "stichtage": n}


def top_minus_flop(daten: pd.DataFrame, spalte_p: str, *, kostensatz: float, gruppen: int = 5) -> pd.DataFrame:
    """Je Stichtag: Rendite Top- und Flop-Quintil, Umschlag, Kosten, Differenz vor und nach Kosten."""
    zeilen, vorher = [], {"top": set(), "flop": set()}
    for tag, g in sorted(daten.groupby("datum"), key=lambda x: x[0]):
        g = g.sort_values([spalte_p, "firma"], ascending=[False, True])
        teile = np.array_split(np.arange(len(g)), gruppen)
        z = {"datum": tag}
        for bein, idx in (("top", teile[0]), ("flop", teile[-1])):
            titel = set(g["firma"].iloc[idx])
            alt = vorher[bein]
            w_neu = 1.0 / len(titel)
            w_alt = 1.0 / len(alt) if alt else 0.0
            umschlag = sum(max(w_neu - (w_alt if f in alt else 0.0), 0.0) for f in titel)
            z[f"rendite_{bein}"] = float(g["faktor"].iloc[idx].mean() - 1.0)
            z[f"umschlag_{bein}"] = float(umschlag)
            z[f"kosten_{bein}"] = float(2.0 * umschlag * kostensatz)
            vorher[bein] = titel
        z["differenz_vor_kosten"] = z["rendite_top"] - z["rendite_flop"]
        z["differenz_nach_kosten"] = (z["rendite_top"] - z["kosten_top"]) - (z["rendite_flop"] - z["kosten_flop"])
        zeilen.append(z)
    return pd.DataFrame(zeilen)


def tilt(daten: pd.DataFrame, spalte: str) -> pd.DataFrame:
    """Rang-Tilt nach 2.10 je Stichtag: Rendite Tilt, Gleichgewichtung, aktiver Anteil."""
    zeilen = []
    for tag, g in sorted(daten.groupby("datum"), key=lambda x: x[0]):
        n = len(g)
        rang = rang_0_1(g[spalte].reset_index(drop=True))
        w = (1.0 / n) * (1.0 + (rang.to_numpy() - 0.5))
        f = g["faktor"].to_numpy()
        zeilen.append({"datum": tag, "n": n, "summe_gewichte": float(w.sum()), "rendite_tilt": float(w @ f - 1.0),
                       "rendite_gleich": float(f.mean() - 1.0), "aktiver_anteil": float(0.5 * np.abs(w - 1.0 / n).sum())})
    return pd.DataFrame(zeilen)


def verkettet(renditen: pd.Series) -> float:
    """Π (1 + R) − 1."""
    return float(np.prod(1.0 + np.asarray(renditen, dtype=float)) - 1.0)


def kriterium_a(daten: pd.DataFrame, *, max_abweichung_pp: float = 5.0, klassen: int = 10) -> dict:
    """Kriterium (a) über alle Prüfbeobachtungen mit Label (Spalten p_modell, p_grundrate, p_kombination)."""
    ll = {s: log_loss(daten["y"], daten[s]) for s in ("p_modell", "p_grundrate", "p_kombination")}
    kal = kalibrierung(daten, "p_modell", klassen=klassen)
    max_abw = float(kal["abweichung_pp"].abs().max())
    erfuellt = ll["p_modell"] < ll["p_grundrate"] and ll["p_modell"] < ll["p_kombination"] and max_abw <= max_abweichung_pp
    return {"log_loss": ll, "max_abweichung_pp": max_abw, "kalibrierung": kal, "erfuellt": bool(erfuellt)}
