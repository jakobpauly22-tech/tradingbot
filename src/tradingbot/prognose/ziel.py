"""Zieltabelle der Prognose-Engine (docs/PROGNOSE.md 2.1 mit Präzisierung 21.12.2026).

Je Stichtag und Titel des Modell-Universums der Faktor F von der Eröffnung am Ausführungstag e bis zur Eröffnung am
nächsten Ausführungstag e' (wie Kontrollportfolio und Kriterium b), Dividenden reinvestiert:

    F = TRI(V) / TRI(e) · C(e) / O(e) · O(e') / C(V),    V = letzter Kurstag vor e'
    y = 1, wenn F > Median aller F des Stichtags; sonst 0 (Gleichstand mit dem Median: 0)

Sonderfälle (Art in Spalte `ende_art`):
- `schluss_ende`: kein e' bis zum Ende (letzter Stichtag; e' läge im Tresor) → F bis zum Schluss am letzten Kurstag ≤ Ende
  (31.12.2024), ohne O(e')/C(V), wie das Kontrollportfolio im letzten Quartal.
- `schluss_ohne_eroeffnung`: kein Eröffnungskurs an e' (Handelsaussetzung) → F endet zum Schluss von V.
- `delisting`: letzter Kurstag L vor e' (bzw. vor dem Ende) → F = TRI(L)/TRI(e) · C(e)/O(e) · (1 + Delisting-Rendite),
  Rendite nach der bestehenden Regel (daten/delisting.py: Übernahme 0 %, sonst −30 %, Shumway 1997).
- kein Eröffnungskurs an e → kein Label (F und y leer, `ende_art` = `ohne_eroeffnung`); zählt nicht zum Median.
Rechnung in der Handelswährung (USD): Der EUR/USD-Faktor ist für alle Titel gleich und ändert die Reihenfolge nicht.

Annahmen: Dividende am Ex-Tag zum Schluss reinvestiert, ohne Steuern und Kosten (`kennzahlen.rendite.total_return_index`);
nach einem Delisting Kasse ohne Zins bis e'. Quelle: docs/PROGNOSE.md 2.1; Rendite wie `engines.fundamental.schatten`
(`haltefaktor`, `kontrollportfolio`); wissen/02 (Rendite, Total Return).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from tradingbot.kennzahlen.rendite import total_return_index

ZIEL_SPALTEN = ["datum", "firma", "ticker", "anlageklasse", "signaltag", "ausfuehrung", "ausfuehrung_naechste", "ende_art",
                "faktor", "median", "y"]


def label_faktor(k: pd.DataFrame, e, naechste, ende, delisting=None, tri: pd.Series | None = None) -> tuple[float | None, str]:
    """(Faktor F, Art des Endes) eines Titels; F None bei fehlendem Eröffnungskurs an e.

    `k`: Tageskerzen (open, close, dividende) in der Handelswährung, `naechste`: nächster Ausführungstag oder None,
    `ende`: letzter erlaubter Datentag, `delisting`: Objekt mit `letzter_tag` und `rendite` oder None."""
    e, ende = pd.Timestamp(e), pd.Timestamp(ende)
    naechste = None if naechste is None or pd.Timestamp(naechste) > ende else pd.Timestamp(naechste)
    k = k.loc[:ende]
    if e not in k.index or not k.loc[e, "open"] > 0:
        return None, "ohne_eroeffnung"
    tri = total_return_index(k) if tri is None else tri.loc[:ende]
    einstieg = float(k.loc[e, "close"]) / float(k.loc[e, "open"])
    grenze = naechste if naechste is not None else ende + pd.Timedelta(days=1)
    if delisting is not None and pd.Timestamp(delisting.letzter_tag) < grenze and pd.Timestamp(delisting.letzter_tag) >= e:
        l_tag = pd.Timestamp(delisting.letzter_tag)
        return float(tri.loc[:l_tag].iloc[-1] / tri.loc[e]) * einstieg * (1.0 + float(delisting.rendite)), "delisting"
    if naechste is None:
        return float(tri.iloc[-1] / tri.loc[e]) * einstieg, "schluss_ende"
    vor = k.index[k.index < naechste]
    v_tag = vor[-1]
    f = float(tri.loc[v_tag] / tri.loc[e]) * einstieg
    if naechste in k.index and k.loc[naechste, "open"] > 0:
        return f * float(k.loc[naechste, "open"]) / float(k.loc[v_tag, "close"]), "eroeffnung_naechste"
    return f, "schluss_ohne_eroeffnung"


def zieltabelle(universum: dict, kurse: dict, delistings: dict, plan: list[tuple], ende, *, anlageklasse: str,
                schluessel=lambda firma: f"CIK{int(firma)}") -> pd.DataFrame:
    """Zieltabelle über alle Stichtage.

    `universum`: Stichtag → DataFrame (firma, ticker); `kurse`/`delistings`: je Schlüssel (`schluessel(firma)`, für
    US-Aktien „CIK<nr>“); `plan`: Liste (Stichtag, Signaltag, Ausführungstag) aus `schatten.signal_und_ausfuehrung` mit
    dem Kalender von Buch A; `ende`: letzter Datentag (31.12.2024). Stichtage des Universums ohne Plan-Eintrag sind ein
    Fehler (sie würden still fehlen)."""
    from tradingbot.backtest.tresor import pruefe_zeitraum

    pruefe_zeitraum(ende)                                  # Tresor: Labels nie über die Datengrenze hinaus
    ende = pd.Timestamp(ende)
    plan = sorted((pd.Timestamp(d), pd.Timestamp(s), pd.Timestamp(e)) for d, s, e in plan)
    je_tag = {d: (s, e) for d, s, e in plan}
    fehlt = sorted(set(pd.Timestamp(t) for t in universum) - set(je_tag))
    if fehlt:
        raise ValueError(f"kein Ausführungstag für Stichtag(e) {[f'{d:%Y-%m-%d}' for d in fehlt]}")
    ausf = [e for _, _, e in plan]
    tri_cache: dict[str, pd.Series] = {}
    zeilen = []
    for tag, u in sorted(universum.items()):
        tag = pd.Timestamp(tag)
        s, e = je_tag[tag]
        i = ausf.index(e)
        naechste = ausf[i + 1] if i + 1 < len(ausf) and ausf[i + 1] <= ende else None
        for firma, ticker in zip(u["firma"], u["ticker"]):
            key = schluessel(firma)
            k = kurse.get(key)
            if k is None or k.empty:
                f, art = None, "ohne_eroeffnung"
            else:
                if key not in tri_cache:
                    tri_cache[key] = total_return_index(k.loc[:ende])
                f, art = label_faktor(k, e, naechste, ende, delistings.get(key), tri_cache[key])
            zeilen.append({"datum": tag, "firma": firma, "ticker": ticker, "anlageklasse": anlageklasse, "signaltag": s,
                           "ausfuehrung": e, "ausfuehrung_naechste": naechste if naechste is not None else pd.NaT,
                           "ende_art": art, "faktor": np.nan if f is None else f})
    t = pd.DataFrame(zeilen, columns=[c for c in ZIEL_SPALTEN if c not in ("median", "y")])
    t["median"] = t.groupby("datum")["faktor"].transform("median")
    t["y"] = np.where(t["faktor"].isna(), np.nan, (t["faktor"] > t["median"]).astype(float))
    return t[ZIEL_SPALTEN]


def zusammenfassung(ziel: pd.DataFrame) -> pd.DataFrame:
    """Je Stichtag: Titel, mit Label, ohne Eröffnungskurs, Delistings, Grundrate (Anteil y = 1), Median des Faktors."""
    g = ziel.groupby("datum")
    return pd.DataFrame({
        "titel": g.size(),
        "mit_label": g["y"].count(),
        "ohne_eroeffnung": g["ende_art"].apply(lambda s: int((s == "ohne_eroeffnung").sum())),
        "delisting": g["ende_art"].apply(lambda s: int((s == "delisting").sum())),
        "schluss_ohne_eroeffnung": g["ende_art"].apply(lambda s: int((s == "schluss_ohne_eroeffnung").sum())),
        "grundrate": g["y"].mean(),
        "median_faktor": g["median"].first(),
    }).reset_index()
