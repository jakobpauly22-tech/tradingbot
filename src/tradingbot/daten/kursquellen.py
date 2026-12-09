"""Kursquelle je Mitgliedschaft im Universum und Plausibilitätsprüfung der Kursreihe.

Regel (Entscheidung Jakob 02.11.2026, Survivorship-Schutz):
- Heute noch gelistet (CIK in der SEC-Tickerliste): yfinance mit dem passenden heutigen Ticker der Stammaktie.
- Nicht mehr gelistet: Tiingo. Den Tiingo-Ticker bestimmt die Tickerliste von Tiingo: gleicher (früherer) Ticker oder
  Ticker mit Insolvenz-Suffix „Q“, Kurse ab spätestens Beginn des relevanten Zeitraums und Ende passend zum
  Indexabgang. Es wird nicht geraten: ohne passenden Kandidaten bleibt die Quelle leer und wird gezählt.

Plausibilität: Börsenwert = Schlusskurs × ausstehende Aktien (SEC, point-in-time) muss für ein S&P-500-Mitglied
zwischen 0,5 Mrd. und 10 Bio. USD liegen. So fällt eine falsche Aktie (gleicher Ticker, andere Firma) auf.
"""
from __future__ import annotations

import re

import pandas as pd

AB = pd.Timestamp("2012-01-01")


def yahoo_ticker(ticker: str) -> str:
    """Yahoo schreibt Aktiengattungen mit Bindestrich: BRK.B → BRK-B."""
    return ticker.replace(".", "-").strip().split(" ")[0]


def _ist_stammaktie(ticker: str) -> bool:
    """Grobe Erkennung von Vorzugsaktien, Optionsscheinen, Units und Rechten an der Endung mit Trennzeichen
    (z.B. CTA-PB, BRK-WS). Ohne Trennzeichen ist nichts erkennbar (PRU ist eine Stammaktie, PFH eine Anleihe);
    deshalb hat der eigene Ticker der Mitgliedschaft immer Vorrang."""
    return not re.search(r"-(P[A-Z]?|PR[A-Z]?|WS?|U|R)$", ticker)


def _ohne_gattung(name: str) -> str:
    """Gattungszusatz entfernen („dish network class a“ → „dish network“); sonst drückt er die Wortüberdeckung."""
    return re.sub(r"\s*\b(class|series|cl)\s+[a-z]\b", "", name).strip()


def kursquelle(zeile, sec_ticker: dict[int, list[str]], tiingo_liste: pd.DataFrame | None) -> dict:
    """Bestimmt {quelle, symbol, hinweis} für eine Mitgliedschaft (Zeile aus lade_universum)."""
    if pd.isna(zeile["cik"]):
        return {"quelle": None, "symbol": None, "kurs_ab": pd.NaT, "quelle_hinweis": "keine CIK"}
    eigene = [yahoo_ticker(t) for t in (zeile["ticker"], zeile.get("ticker_frueher")) if isinstance(t, str)]
    heutige = [yahoo_ticker(t) for t in sec_ticker.get(int(zeile["cik"]), [])]
    stamm = [t for t in heutige if _ist_stammaktie(t)]
    if stamm:
        gleich = [t for t in eigene if t in stamm]
        return {"quelle": "yfinance", "symbol": gleich[0] if gleich else stamm[0], "kurs_ab": pd.NaT,
                "quelle_hinweis": None if gleich else "heutiger Ticker weicht ab"}
    if tiingo_liste is None:
        return {"quelle": None, "symbol": None, "kurs_ab": pd.NaT, "quelle_hinweis": "nicht mehr gelistet, Tiingo-Liste fehlt"}

    beginn = max(zeile["von"], AB) if pd.notna(zeile["von"]) else AB
    ende = zeile["bis"] if pd.notna(zeile["bis"]) else pd.Timestamp.today().normalize()
    varianten = set()
    for t in eigene:
        basis = t.replace("-", "")
        varianten |= {t, basis, basis + "Q", t + "Q"}
    # Tiingo markiert manche Aktien als ETF (z.B. LLL, HOT); die Börsenwert-Prüfung fängt Fehlgriffe ab.
    # Tiingo-Kurse nicht mehr gelisteter Titel beginnen teils erst 2016: ein später Beginn ist kein Ausschluss,
    # die Lücke wird als `kurs_ab` ausgewiesen und im Bericht als Rest-Bias gezählt.
    kandidaten = tiingo_liste[
        tiingo_liste["ticker"].str.upper().isin(varianten)
        & tiingo_liste["assetType"].isin(["Stock", "ETF"]) & (tiingo_liste["priceCurrency"] == "USD")
        & (tiingo_liste["startDate"] <= ende)
        & (tiingo_liste["endDate"] >= ende - pd.Timedelta(days=30))
        & (tiingo_liste["endDate"] >= beginn)
    ]
    if kandidaten.empty:
        return {"quelle": None, "symbol": None, "kurs_ab": pd.NaT, "quelle_hinweis": "kein passender Tiingo-Ticker"}
    # bevorzugt: als Aktie geführt, Kursende nahe am Indexabgang (Delisting), dann die längste Historie
    kandidaten = kandidaten.assign(etf=kandidaten["assetType"] == "ETF", abstand=(kandidaten["endDate"] - ende).abs(),
                                   laenge=kandidaten["endDate"] - kandidaten["startDate"])
    beste = kandidaten.sort_values(["etf", "abstand", "laenge"], ascending=[True, True, False]).iloc[0]
    hinweise = []
    if len(kandidaten) > 1:
        hinweise.append("mehrere Tiingo-Kandidaten")
    if beste["startDate"] > beginn + pd.Timedelta(days=30):
        hinweise.append(f"Tiingo-Kurse erst ab {beste['startDate'].date()}")
    return {"quelle": "tiingo", "symbol": beste["ticker"], "kurs_ab": beste["startDate"],
            "quelle_hinweis": "; ".join(hinweise) or None}


def name_passt(meta_name: str | None, kandidaten: list[str]) -> bool:
    """Passt der Name aus den Kurs-Metadaten zu einem der bekannten Namen der Firma?

    Vergleich der normalisierten Namen (ohne Rechtsform- und Gattungszusätze wie „Class A“): gleich, gleich
    ohne Leerzeichen, oder Wortmengen-Überdeckung (Jaccard) strikt über 50 %. Bewusst streng: „Beam Therapeutics“
    gegen „Beam“ ergibt genau 50 % und passt nicht. Ohne Namen in den Metadaten passt nichts.
    """
    from tradingbot.daten.universum import name_normalisieren

    m = _ohne_gattung(name_normalisieren(meta_name)) if isinstance(meta_name, str) else ""
    if not m:
        return False
    worte_m = set(m.split())
    for k in kandidaten:
        n = _ohne_gattung(name_normalisieren(k))
        if not n:
            continue
        if n == m or n.replace(" ", "") == m.replace(" ", ""):
            return True
        worte_n = set(n.split())
        if len(worte_m & worte_n) / len(worte_m | worte_n) > 0.5:
            return True
    return False


def pruefe_abdeckung(kurse: pd.DataFrame, von, bis, *, datenende=None, toleranz_tage: int = 10, min_abdeckung: float = 0.9) -> dict:
    """Deckt die Kursreihe den relevanten Mitgliedszeitraum ab (ab 2012, bis zum Tag vor dem Indexabgang)?

    Erster Kurs höchstens `toleranz_tage` nach Beginn, letzter Kurs höchstens `toleranz_tage` vor Ende, dazwischen
    mindestens `min_abdeckung` der Werktage mit Kurs. Bei heutigen Mitgliedern ist das Ende `datenende`
    (Standard: heute vor 7 Tagen). Ergebnis: {ok, grund, kurs_von, kurs_bis, abdeckung}.

    Eintritt nach dem Datenende (heutiges Mitglied, erst wenige Tage im Index, z. B. SN ab 02.12.2026 bei Datenende
    01.12.2026; Jakob 09.12.2026): Das Fenster wäre leer. Geprüft wird dann die Abdeckung über die 12 Monate vor dem
    Eintritt bis zum Datenende (gleiche Schwellen), denn die Bewertung braucht Historie; der letzte Kurs darf höchstens
    `toleranz_tage` vor dem Datenende liegen.
    """
    beginn = max(pd.Timestamp(von), AB) if pd.notna(von) else AB
    if pd.notna(bis):
        ende = pd.Timestamp(bis) - pd.Timedelta(days=1)
    else:
        ende = pd.Timestamp(datenende) if datenende is not None else pd.Timestamp.today().normalize() - pd.Timedelta(days=7)
        if ende < beginn:                                  # Eintritt nach dem Datenende: 12 Monate vor dem Eintritt
            beginn = beginn - pd.DateOffset(months=12)
    if kurse is None or len(kurse) == 0:
        return {"ok": False, "grund": "keine Kurse", "kurs_von": pd.NaT, "kurs_bis": pd.NaT, "abdeckung": 0.0}
    kurs_von, kurs_bis = kurse.index.min(), kurse.index.max()
    toleranz = pd.Timedelta(days=toleranz_tage)
    ergebnis = {"kurs_von": kurs_von, "kurs_bis": kurs_bis}
    if kurs_von > beginn + toleranz:
        return {**ergebnis, "ok": False, "abdeckung": None, "grund": f"Kurse erst ab {kurs_von.date()}, Mitgliedschaft relevant ab {beginn.date()}"}
    if kurs_bis < ende - toleranz:
        return {**ergebnis, "ok": False, "abdeckung": None, "grund": f"Kurse nur bis {kurs_bis.date()}, Mitgliedschaft bis {ende.date()}"}
    werktage = len(pd.bdate_range(beginn, ende))
    abdeckung = len(kurse.loc[beginn:ende]) / max(werktage, 1)
    if abdeckung < min_abdeckung:
        return {**ergebnis, "ok": False, "abdeckung": abdeckung, "grund": f"nur {abdeckung:.0%} der Werktage mit Kurs"}
    return {**ergebnis, "ok": True, "abdeckung": abdeckung, "grund": None}


def pruefe_kursreihe(kurse: pd.DataFrame, meta_name: str | None, kandidaten_namen: list[str], von, bis, **optionen) -> dict:
    """Regel (Jakob 02.11.2026): Eine Kursreihe zählt nur, wenn sie den Mitgliedszeitraum abdeckt und der Firmenname aus
    den Metadaten passt. Sonst keine Kurse; im Backtest greift dann die Rückfall-Regel, und der Fall wird markiert.

    Gilt für Tiingo und yfinance gleichermaßen (wiederverwendete Ticker liefern sonst Kurse einer anderen Firma).
    """
    abdeckung = pruefe_abdeckung(kurse, von, bis, **optionen)
    if not abdeckung["ok"]:
        return {**abdeckung, "name_meta": meta_name, "name_ok": None}
    if not name_passt(meta_name, kandidaten_namen):
        grund = "kein Firmenname in den Metadaten" if not isinstance(meta_name, str) or not meta_name.strip() else \
            f"Name „{meta_name}“ passt nicht zu {sorted(set(kandidaten_namen))[:3]}"
        return {**abdeckung, "ok": False, "grund": grund, "name_meta": meta_name, "name_ok": False}
    return {**abdeckung, "name_meta": meta_name, "name_ok": True}


def yahoo_name(symbol: str, cache_datei=None) -> str | None:
    """Firmenname laut Yahoo (longName, ersatzweise shortName); gecacht in daten/cache/namen/yahoo.json."""
    import json
    import warnings
    from pathlib import Path

    from tradingbot.konfiguration import PROJEKT_WURZEL

    datei = Path(cache_datei or PROJEKT_WURZEL / "daten" / "cache" / "namen" / "yahoo.json")
    from tradingbot.daten.schicht import lesepfad, schreibpfad

    namen = json.loads(lesepfad(datei).read_text(encoding="utf-8")) if lesepfad(datei).exists() else {}   # Befund 20
    if symbol not in namen:
        import yfinance as yf

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                info = yf.Ticker(symbol).info or {}
            except Exception:  # Yahoo-Fehler: Name unbekannt, Prüfung schlägt dann fehl (markiert)
                info = {}
        namen[symbol] = info.get("longName") or info.get("shortName")
        datei = schreibpfad(datei)
        datei.parent.mkdir(parents=True, exist_ok=True)
        datei.write_text(json.dumps(namen, ensure_ascii=False, indent=0), encoding="utf-8")
    return namen[symbol]


def plausibel(kurse: pd.DataFrame, aktien: pd.Series, von, bis, *, min_usd=5e8, max_usd=1e13) -> dict:
    """Prüft Abdeckung und Börsenwert einer Kursreihe für den relevanten Teil einer Mitgliedschaft.

    `aktien`: ausstehende Aktien (SEC) mit Datum als Index, splitbereinigt wie die Kurse.
    Ergebnis: {abdeckung (Anteil Werktage mit Kurs), boersenwert_median, ok, grund}.
    """
    beginn = max(pd.Timestamp(von), AB) if pd.notna(von) else AB
    ende = pd.Timestamp(bis) - pd.Timedelta(days=1) if pd.notna(bis) else kurse.index.max() if len(kurse) else beginn
    werktage = pd.bdate_range(beginn, ende)
    im_zeitraum = kurse.loc[beginn:ende] if len(kurse) else kurse
    abdeckung = len(im_zeitraum) / max(len(werktage), 1)
    wert = None
    if len(im_zeitraum) and len(aktien):
        a = aktien.sort_index().reindex(im_zeitraum.index, method="ffill")
        wert = float((im_zeitraum["close"] * a).dropna().median()) if a.notna().any() else None
    if abdeckung < 0.9:
        return {"abdeckung": abdeckung, "boersenwert_median": wert, "ok": False, "grund": f"nur {abdeckung:.0%} der Werktage mit Kurs"}
    if wert is not None and not (min_usd <= wert <= max_usd):
        return {"abdeckung": abdeckung, "boersenwert_median": wert, "ok": False, "grund": f"Börsenwert {wert/1e9:.2f} Mrd. USD unplausibel"}
    return {"abdeckung": abdeckung, "boersenwert_median": wert, "ok": True, "grund": None if wert is not None else "keine Aktienzahl zur Prüfung"}


# --- Prüfung je Mitgliedschaft (aus tools/kurse_universum.py, seit 18.11.2026 auch für neue Mitglieder im Betrieb) ------
def vorgaenger_ciks(zeile) -> list[int]:
    """Vorgänger-CIKs; aus dem Parquet-Cache kommen sie als NumPy-Array (dessen Wahrheitswert ist mehrdeutig)."""
    liste = zeile.get("vorgaenger_ciks") if hasattr(zeile, "get") else zeile["vorgaenger_ciks"]
    return [] if liste is None or (not hasattr(liste, "__len__") and pd.isna(liste)) else [int(c) for c in list(liste)]


def bekannte_namen(zeile, sec_client) -> list[str]:
    """Indexname plus alle SEC-Namen der CIK und ihrer Vorgänger (für den Namensabgleich)."""
    from tradingbot.daten.universum import sec_namen_einer_cik

    namen = [zeile["name"]]
    ciks = ([int(zeile["cik"])] if pd.notna(zeile["cik"]) else []) + vorgaenger_ciks(zeile)
    for cik in ciks:
        try:
            namen += sec_namen_einer_cik(cik, sec_client)
        except Exception:  # fehlende Submissions: dann nur der Indexname
            pass
    return [n for n in namen if isinstance(n, str) and n]


def pruefe_mitgliedschaft(i, r, *, sec_client, tiingo, datenende, yahoo_namen_datei=None) -> dict:
    """Statuseintrag einer Mitgliedschaft nach der Prüfregel (Jakob 02.11.2026, pruefe_kursreihe): Kurse laden, Abdeckung
    des Mitgliedszeitraums, Firmenname aus den Metadaten. `r` enthält die Spalten aus kursquelle (quelle, symbol,
    quelle_hinweis). Fehler beim Laden werden im Eintrag vermerkt (Feld `fehler`), nicht geworfen."""
    from tradingbot.daten.kurse import lade_kurse

    eintrag = {"index": i, "ticker": r["ticker"], "name": r["name"], "von": r["von"], "bis": r["bis"], "quelle": r["quelle"],
               "symbol": r["symbol"], "quelle_hinweis": r["quelle_hinweis"], "erster_kurs": None, "letzter_kurs": None,
               "name_meta": None, "gueltig": False, "grund": None, "fehler": None}
    try:
        if r["quelle"] == "yfinance":
            k = lade_kurse(r["symbol"], "2011-01-01")
        elif r["quelle"] == "tiingo":
            k = tiingo.historie(r["symbol"])
        else:
            k = None
        if k is not None and len(k):
            eintrag["erster_kurs"], eintrag["letzter_kurs"] = k.index.min().date(), k.index.max().date()
        abdeckung = pruefe_abdeckung(k, r["von"], r["bis"], datenende=datenende)
        if not abdeckung["ok"]:
            eintrag["grund"] = abdeckung["grund"] if r["quelle"] else r["quelle_hinweis"]
        else:
            meta_name = (yahoo_name(r["symbol"], yahoo_namen_datei) if r["quelle"] == "yfinance"
                         else tiingo.metadaten(r["symbol"]).get("name"))
            p = pruefe_kursreihe(k, meta_name, bekannte_namen(r, sec_client), r["von"], r["bis"], datenende=datenende)
            eintrag.update({"name_meta": meta_name, "gueltig": bool(p["ok"]), "grund": p["grund"]})
    except Exception as fehler:  # einzelne Fehler protokollieren, Lauf fortsetzen
        eintrag["fehler"] = f"{type(fehler).__name__}: {str(fehler)[:120]}"
        eintrag["grund"] = "Fehler beim Laden"
    return eintrag
