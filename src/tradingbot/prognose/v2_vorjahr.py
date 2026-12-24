"""Zählung für Prognose Version 2 (docs/PROGNOSE.md, E3 „Vergleichbares Vorjahr“): Weicht der Vorjahreswert im Jahresbericht des Jahres t
deutlich vom zuerst gemeldeten Wert ab? Nur Anzahlen: Beträge und Richtung bleiben in dieser Datei und werden nie zurückgegeben.
Keine Signale, keine Ergebnisse. Das ist keine Datenkorrektur, der Bot nutzt diese Datei nicht."""
from __future__ import annotations

import pandas as pd

from tradingbot.backtest.tresor import pruefe_zeitraum

FORMULARE = ("10-K", "10-KT", "20-F", "40-F")
JAHR = (350, 380)
# Posten des Vorjahres, die in ΔROA, ΔLEVER, ΔLIQUID, ΔMARGIN und ΔTURN eingehen (engines/fundamental/scores.py). Der operative Cashflow fehlt,
# weil Piotroski ihn nur für das Jahr t nutzt; die Aktienzahl fehlt, weil EQ_OFFER schon denselben Bericht nutzt.
POSTEN = ("umsatz", "umsatzkosten", "bruttoergebnis", "jahresueberschuss", "bilanzsumme", "langfristige_finanzschulden", "umlaufvermoegen",
          "kurzfristige_verbindlichkeiten")
DAUER = ("umsatz", "umsatzkosten", "bruttoergebnis", "jahresueberschuss")
FUER_JAHR = ("umsatz", "jahresueberschuss", "operativer_cashflow")


def zeilen(fakten: list[dict], begriffe: dict[str, list[str]], bis) -> pd.DataFrame:
    """Jahres- und Stichtagswerte aus Jahresberichten bis `bis`: posten, rang, ende, dauer, filed, accn, wert."""
    pruefe_zeitraum(bis)
    aus = []
    for f in fakten:
        for posten, liste in begriffe.items():
            for rang, name in enumerate(liste):
                raum, _, begriff = name.partition(":")
                for w in f.get("facts", {}).get(raum, {}).get(begriff, {}).get("units", {}).get("USD", []):
                    if w.get("val") is not None and str(w.get("form", "")).removesuffix("/A") in FORMULARE and w["filed"] <= str(bis):
                        aus.append((posten, rang, w["end"], w.get("start"), w["filed"], w["accn"], float(w["val"])))
    t = pd.DataFrame(aus, columns=["posten", "rang", "ende", "start", "filed", "accn", "wert"])
    for s in ("ende", "start", "filed"):
        t[s] = pd.to_datetime(t[s])
    tage = (t["ende"] - t["start"]).dt.days
    return t[t["start"].isna() | tage.between(*JAHR)].assign(dauer=t["start"].notna()).drop(columns="start")


def _erster(t: pd.DataFrame):
    """Regel des Bots: zuerst gemeldet, bei gleichem Tag der vorrangige Begriff."""
    return None if t.empty else t.sort_values(["filed", "rang", "accn"]).iloc[0]


def _abweichung(alt: float, neu: float) -> float:
    return 0.0 if alt == neu else float("inf") if alt == 0 else abs(neu - alt) / abs(alt)


def vergleiche(t: pd.DataFrame, grenzen: tuple[float, ...]) -> pd.DataFrame:
    """Je Geschäftsjahr t und Posten eine Zeile: ende, bericht (Meldetag), posten, status und je Grenze ein Ja/Nein.

    status: „verglichen“, „gleicher Bericht“ (Vorjahr dort zum ersten Mal gemeldet), „nicht im Bericht“ oder „fehlt“ (Posten in t oder t−1 nie
    gemeldet). `anderer_begriff`: Der zuerst gemeldete Wert stammt aus einem anderen Begriff. Zeile „bilanzsumme_t2“: Steht die Bilanzsumme von
    vor zwei Jahren im selben Bericht? Beträge und Richtung sind nicht enthalten."""
    aus = []
    jahre = t[t["posten"].isin(FUER_JAHR) & t["dauer"]]
    enden = sorted(jahre["ende"].unique())
    vor = lambda e: next((x for x in reversed(enden) if JAHR[0] <= (e - x).days <= JAHR[1]), None)  # noqa: E731
    for ende in enden:
        bericht = _erster(jahre[jahre["ende"] == ende])
        # Der Bericht muss das Jahr t als jüngstes enthalten, sonst ist t selbst nur Vergleichszahl (z.B. erster Bericht nach dem Börsengang)
        if vor(ende) is None or jahre.loc[jahre["accn"] == bericht["accn"], "ende"].max() != ende:
            continue
        vj, dort = vor(ende), t[t["accn"] == bericht["accn"]]
        for posten in POSTEN:
            p = t[(t["posten"] == posten) & (t["dauer"] == (posten in DAUER))]
            jetzt, erst = _erster(p[(p["accn"] == bericht["accn"]) & (p["ende"] == ende)]), _erster(p[(p["ende"] == vj) & (p["filed"] <= bericht["filed"])])
            z = {"ende": ende, "bericht": bericht["filed"], "posten": posten, "status": "fehlt", "anderer_begriff": False,
                 **{f"ueber_{g:g}": False for g in grenzen}}
            if jetzt is not None and erst is not None:
                neu = p[(p["accn"] == bericht["accn"]) & (p["ende"] == vj) & (p["rang"] == jetzt["rang"])]
                if neu.empty:
                    z["status"] = "nicht im Bericht"
                elif erst["accn"] == bericht["accn"]:
                    z["status"] = "gleicher Bericht"
                else:
                    a = _abweichung(erst["wert"], neu["wert"].iloc[0])
                    z.update(status="verglichen", anderer_begriff=bool(erst["rang"] != jetzt["rang"]), **{f"ueber_{g:g}": a > g for g in grenzen})
            aus.append(z)
        vvj = vor(vj)
        da = vvj is not None and ((dort["posten"] == "bilanzsumme") & (dort["ende"] == vvj)).any()
        aus.append({"ende": ende, "bericht": bericht["filed"], "posten": "bilanzsumme_t2", "status": "im Bericht" if da else "nicht im Bericht",
                    "anderer_begriff": False, **{f"ueber_{g:g}": False for g in grenzen}})
    return pd.DataFrame(aus, columns=["ende", "bericht", "posten", "status", "anderer_begriff", *(f"ueber_{g:g}" for g in grenzen)])


def geltendes_jahr(jahre: pd.DataFrame, stichtag, monate: int = 15):
    """Jüngstes Geschäftsjahr (Spalten ende, bericht), dessen Bericht vor dem Stichtag gemeldet und dessen Ende höchstens `monate` alt ist."""
    if jahre.empty:                                          # ohne Zeilen fehlt der Datumstyp
        return None
    d = pd.Timestamp(stichtag)
    g = jahre[(jahre["bericht"] + pd.Timedelta(days=1) <= d) & (jahre["ende"] >= d - pd.DateOffset(months=monate))]
    return None if g.empty else g["ende"].max()
