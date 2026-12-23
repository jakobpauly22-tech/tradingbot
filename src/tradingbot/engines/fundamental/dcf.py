"""DCF auf den Free Cash Flow nach Zinsen, nur als Anzeige (Plan freigegeben von Jakob 23.12.2026, docs/OBERFLAECHE.md, Teil 3).

Der Free Cash Flow nach docs/PROGNOSE.md, E3, ist nach Zinsen und gehört den Eigentümern. Deshalb Eigenkapitalkosten statt WACC, und der
Barwert ist direkt der Wert des Eigenkapitals: Schulden werden nicht abgezogen, Kasse nicht addiert, denn Zinsen und Zinserträge stecken
schon im Cashflow (Flow to Equity, wissen/01, Abschnitt 15; Annahme: Nettoneuverschuldung 0). Regeln vor der ersten Rechnung
festgelegt (config/fundamental.yaml `dcf`, config/cashflow_anzeige.yaml `dcf`), danach nicht anpassen."""
from __future__ import annotations

import pandas as pd

from tradingbot.kennzahlen.performance import beta as marktbeta

# Gründe ohne DCF, in dieser Reihenfolge geprüft
FCF_FEHLT, FCF_NEGATIV, FCF_SCHWANKT, UMSATZ_FEHLT, MARKTWERT_FEHLT, BETA_FEHLT, ZINS_ZU_NAH = (
    "Free Cash Flow fehlt", "Free Cash Flow nicht positiv", "Free Cash Flow schwankt stark", "Umsatz fehlt", "Marktwert fehlt",
    "zu wenige Kurse für das Beta", "Diskontsatz zu nah am ewigen Wachstum")


def wachstumspfad(g: float, g_ewig: float, jahre: int, auslauf: int) -> list[float]:
    """Jahre 1 bis `jahre` mit g, danach in `auslauf` gleichen Schritten auf g_ewig (im letzten Jahr erreicht)."""
    return [g] * jahre + [g + (g_ewig - g) * k / auslauf for k in range(1, auslauf + 1)]


def eigenkapitalwert(fcf0: float, r: float, g: float, g_ewig: float, *, jahre: int = 5, auslauf: int = 5) -> float:
    """E_0 = Σ_{t=1..T} FCF_t / (1 + r)^t + FCF_T · (1 + g_ewig) / (r − g_ewig) / (1 + r)^T mit FCF_t = FCF_{t−1} · (1 + g_t), T = 10.

    Annahmen: Zahlungen jeweils am Jahresende, erste in einem Jahr, r > g_ewig. Endwert nach Gordon (wissen/01, Abschnitte 1 und 12);
    ohne Auslaufphase dieselbe Rechnung wie `two_stage_ddm` in tests/musterloesungen/referenz.py."""
    if not r > g_ewig:
        raise ValueError("Der Diskontsatz muss über dem ewigen Wachstum liegen")
    wert, fcf, t = 0.0, fcf0, 0
    for t, g_t in enumerate(wachstumspfad(g, g_ewig, jahre, auslauf), start=1):
        fcf *= 1 + g_t
        wert += fcf / (1 + r) ** t
    return wert + fcf * (1 + g_ewig) / (r - g_ewig) / (1 + r) ** t


def implied_growth_mehrphasig(marktwert: float, fcf0: float, r: float, g_ewig: float, *, unten: float, oben: float, jahre: int = 5,
                              auslauf: int = 5) -> tuple[float | None, str]:
    """Wachstum der Jahre 1 bis 5, bei dem E_0 dem Marktwert entspricht (Kalibrierung an Marktwerte, wissen/01, Abschnitt 12).

    E_0 steigt streng mit g, also Intervallhalbierung. Rückgabe (g, "") oder (None, "unter" | "ueber") außerhalb von [unten, oben]."""
    f = lambda g: eigenkapitalwert(fcf0, r, g, g_ewig, jahre=jahre, auslauf=auslauf) - marktwert  # noqa: E731
    if f(unten) > 0:
        return None, "unter"
    if f(oben) < 0:
        return None, "ueber"
    a, b = unten, oben
    for _ in range(60):
        m = (a + b) / 2
        a, b = (m, b) if f(m) < 0 else (a, m)
    return (a + b) / 2, ""


def monatsrenditen(kurse: pd.DataFrame, stichtag) -> pd.Series:
    """Gesamtrendite je abgeschlossenem Monat vor dem Stichtag: Π (C_t + D_t) / C_{t−1} − 1. `kurse`: close splitbereinigt, dividende."""
    k = kurse[kurse["close"].notna()].sort_index()
    ende = pd.Timestamp(stichtag).to_period("M")
    k = k[pd.DatetimeIndex(k.index).to_period("M") < ende]
    index = ((k["close"] + k["dividende"].fillna(0.0)) / k["close"].shift(1)).fillna(1.0).cumprod()
    stand = index.groupby(pd.DatetimeIndex(k.index).to_period("M")).last()
    r = stand / stand.shift(1) - 1
    luecke = pd.Series(stand.index, index=stand.index).map(lambda p: p.ordinal).diff() != 1      # nur aufeinanderfolgende Monate
    return r[~luecke].dropna()


def beta_angepasst(aktie: pd.Series, markt: pd.Series, *, monate: int, mindestens: int, gewicht: float) -> tuple[float | None, int]:
    """β = Cov(r_i, r_M) / Var(r_M) über die letzten `monate` Monate, dann w · β + (1 − w) · 1 (Anpassung Richtung 1, wissen/01,
    Abschnitt 6). Rückgabe (Beta oder None, Zahl der gemeinsamen Monate). Verwendet werden Renditen nur hier, gespeichert wird das Beta."""
    d = pd.concat({"i": aktie, "m": markt}, axis=1).sort_index().loc[lambda x: x["m"].notna()].tail(monate).dropna()
    if len(d) < mindestens:
        return None, len(d)
    c = d.cov()
    return gewicht * marktbeta(c.loc["i", "m"], c.loc["m", "m"]) + (1 - gewicht), len(d)


def umsatzwachstum(umsatz: list[float | None], jahre: int) -> tuple[float | None, int]:
    """Mittleres Wachstum p. a. (U_0 / U_n)^(1/n) − 1 über n = 2 bis `jahre` lückenlose Jahre. `umsatz[0]` = letztes Geschäftsjahr."""
    n = 0
    while n < min(jahre, len(umsatz) - 1) and umsatz[n + 1] is not None and umsatz[n + 1] > 0:
        n += 1
    if n < 2 or umsatz[0] is None or not umsatz[0] > 0:
        return None, 0
    return (umsatz[0] / umsatz[n]) ** (1 / n) - 1, n


def spanne(*, fcf: list[float | None], umsatz: list[float | None], marktwert: float | None, kurs: float, beta: float | None, rf: float,
           grund: dict, regeln: dict) -> dict:
    """DCF-Spanne je Aktie und Implied Growth, oder {"grund": …}. `grund`: config/fundamental.yaml `dcf`, `regeln`: `dcf` der Anzeige.

    Startwert = Umsatz_0 · Mittel(FCF_j / Umsatz_j, j = 0, 1, 2); Diskontsatz r = r_f + β · MRP; Wert je Aktie = E_0 / Marktwert · Kurs."""
    if len(fcf) < 3 or any(x is None for x in fcf[:3]):
        return {"grund": FCF_FEHLT}
    if min(fcf[:3]) <= 0:
        return {"grund": FCF_NEGATIV}
    g_umsatz, n = umsatzwachstum(umsatz, regeln["umsatz_jahre"])
    if g_umsatz is None:
        return {"grund": UMSATZ_FEHLT}
    margen = [f / u for f, u in zip(fcf[:3], umsatz[:3])]
    if max(margen) > regeln["margen_verhaeltnis_max"] * min(margen):
        return {"grund": FCF_SCHWANKT}
    if marktwert is None or not marktwert > 0:
        return {"grund": MARKTWERT_FEHLT}
    if beta is None:
        return {"grund": BETA_FEHLT}
    g_ewig, deckel, dg, dr = grund["langfristiges_wachstum"], grund["wachstum_deckel"], regeln["spanne_wachstum"], regeln["spanne_diskontsatz"]
    r = rf + beta * grund["marktrisikopraemie"]
    if r - dr - g_ewig < regeln["abstand_min"]:
        return {"grund": ZINS_ZU_NAH}
    g = min(max(g_umsatz, regeln["wachstum_untergrenze"]), deckel)
    fcf0, phasen = umsatz[0] * sum(margen) / 3, {"jahre": grund["wachstum_jahre"], "auslauf": regeln["auslauf_jahre"]}
    je_aktie = lambda zins, w: eigenkapitalwert(fcf0, zins, w, g_ewig, **phasen) / marktwert * kurs  # noqa: E731
    implied, ausserhalb = implied_growth_mehrphasig(marktwert, fcf0, r, g_ewig, unten=regeln["implied_unten"], oben=regeln["implied_oben"], **phasen)
    return {"grund": None, "vorsichtig": je_aktie(r + dr, g - dg), "mittel": je_aktie(r, g), "optimistisch": je_aktie(r - dr, min(g + dg, deckel)),
            "implied": implied, "implied_ausserhalb": ausserhalb, "diskontsatz": r, "beta": beta, "rf": rf, "wachstum": g, "umsatzwachstum": g_umsatz,
            "umsatz_jahre": n, "fcf_start": fcf0}
