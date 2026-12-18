"""Jahresabschlüsse je Firma, wie sie am Stichtag bekannt waren (point-in-time).

Grundlage sind die SEC-Erstmeldungen (daten/sec.py): je Konzept und Periode der zuerst gemeldete Wert, bekannt ab dem
Handelstag nach der Einreichung. Je Firma wird einmal eine feste Tabelle aller Jahreswerte gebaut (jahreswerte_firma);
je Stichtag wird daraus nur gefiltert (abschluesse_am). Vorgänger-CIKs (z.B. Google → Alphabet) werden zusammengelegt.

Ableitungen für Posten, die viele Firmen nicht einzeln melden (Abdeckungsprüfung Sitzung 1), jeweils markiert:
- Bruttoergebnis = Umsatz − Umsatzkosten
- Vertriebs- und Verwaltungskosten = Vertriebskosten + Verwaltungskosten
- Verbindlichkeiten = Bilanzsumme − Eigenkapital inklusive Minderheiten
- EBIT (operatives Ergebnis) = Ergebnis vor Steuern + Zinsaufwand
- kurzfristige Finanzschulden = kurzfristiger Teil langfristiger Schulden + kurzfristige Kredite
- langfristige Finanzschulden fehlen → 0 (schuldenfreie Firmen melden den Posten oft nicht)
Aktualität: Das letzte Geschäftsjahr muss höchstens 15 Monate vor dem Stichtag enden (config), sonst nicht bewertbar.
Vollmachtsformulare (K1, Jakob 07.12.2026): Erstmeldungen aus Formularen der Schedule-14A- und 14C-Familie gehen nicht
in die Jahreswerte ein (ist_vollmachtsformular).

Datenkorrektur Bewertung (Jakob 18.12.2026, config `bewertung_korrektur`, nur mit `korrektur=`):
- Begriffe für langfristige Schulden und Zinsaufwand hinten an die Listen angehängt (feste Rangfolge).
- Ergebnis vor Steuern fehlt → Jahresüberschuss + Ertragsteuern (Näherung, markiert).
- Kein Zinsaufwand → EBIT = Ergebnis vor Steuern − Zinssaldo (Näherung, markiert; negativer Saldo = Aufwand).
- Langfristige Finanzschulden ohne Begriff der Rangfolge → 0 nur, wenn im Jahr kein Begriff aus `meldet_schulden` mit
  Wert ≠ 0 vorliegt (auch kein kurzfristiger); sonst fehlen sie (kein EV, kein EBIT/EV).
- Jahreswerte nur aus 10-K/10-KT/20-F/40-F (auch „/A“) oder mit fp = FY; 12-Monats-Werte aus 10-Q zählen nicht.
"""
from __future__ import annotations

import re

import pandas as pd

from tradingbot.daten.sec import erstmeldungen, kennzahl_jahreswerte

JAHRESDAUER = (350, 380)                     # wie daten.sec.kennzahl_jahreswerte (Standard `jahresdauer`)
DAUER_FUER_GJ = ("umsatz", "jahresueberschuss", "operativer_cashflow")   # aus diesen ergeben sich die Geschäftsjahre

# Schedule 14A (Vollmachtsunterlagen) und Schedule 14C (Informationsschreiben) der SEC, jeweils Grundform ohne „/A“:
# endgültig (DEF…), vorläufig (PRE…), zusätzlich (DEFA, DFAN), Fusion (…M…), überarbeitet (…R…), Gegenkandidaten (…C…),
# Nicht-Management (…N…, DFRN, PRRN) sowie Mitteilungen zu befreiten Aufforderungen (PX14A6G, PX14A6N).
VOLLMACHTSFORMULAR = re.compile(r"^(?:(?:DEF|DEFA|DEFM|DEFR|DEFC|DEFN|DFAN|DFRN|PRE|PREM|PRER|PREC|PREN|PRRN) ?14[AC]"
                                r"|PX14A6[GN])$")


def ist_vollmachtsformular(form: pd.Series) -> pd.Series:
    """Maske: Formular gehört (nach Abschneiden von „/A“) zur Schedule-14A- oder 14C-Familie (K1, Jakob 07.12.2026).

    Anlass Befund DEF 14A (docs/berichte/2026-12-01_def14a_befund.md): Die Tabelle „Pay versus Performance“ im DEF 14A
    wiederholt einzelne Zahlen des 10-K (meist den Jahresüberschuss). Als Erstmeldung machte eine solche Zahl ein ganzes
    Geschäftsjahr „bekannt“ (Clorox: GJ 2026 nur aus dem DEF 14A vom 07.10.2026, lückenhaftes Jahr t). Berichtigungen
    (z.B. „DEF 14A/A“) sind ebenfalls ausgeschlossen. 8-K und 20-F bleiben (point-in-time korrekte Abschlüsse).
    """
    grundform = form.fillna("").astype(str).str.strip().str.upper().str.replace(r"/A$", "", regex=True)
    return grundform.str.match(VOLLMACHTSFORMULAR)


def zusammenlegen(erstmeldungen_je_cik: list[pd.DataFrame]) -> pd.DataFrame:
    """Erstmeldungen mehrerer CIKs (Firma und Vorgänger) zu einer Tabelle; je Periode gilt die früheste Meldung."""
    teile = [e.drop(columns=["verfuegbar_ab"], errors="ignore") for e in erstmeldungen_je_cik if e is not None and len(e)]
    if not teile:
        return pd.DataFrame()
    return erstmeldungen(pd.concat(teile, ignore_index=True))


MELDET_SCHULDEN = "meldet_schulden"         # interne Kennzahl der Datenkorrektur Bewertung: 1 = Schuldenbegriff ≠ 0 gemeldet


def definitionen_mit_korrektur(definitionen: dict, korrektur: dict | None) -> dict:
    """Kennzahl-Definitionen mit der Datenkorrektur Bewertung (Jakob 18.12.2026): zusätzliche Begriffe hinten an die
    Listen, zusätzliche Kennzahlen (Ertragsteuern, Zinssaldo). Ohne `korrektur` unverändert."""
    if not korrektur:
        return definitionen
    neu = {k: {**d, "konzepte": list(d["konzepte"])} for k, d in definitionen.items()}
    for name, konzepte in (korrektur.get("zusaetzliche_konzepte") or {}).items():
        neu[name]["konzepte"] += [k for k in konzepte if k not in neu[name]["konzepte"]]
    for name, d in (korrektur.get("zusaetzliche_kennzahlen") or {}).items():
        neu[name] = {**d, "konzepte": list(d["konzepte"])}
    return neu


def ist_jahreswert_formular(form: pd.Series, fp: pd.Series | None, formulare) -> pd.Series:
    """Maske: Formular aus `formulare` (nach Abschneiden von „/A“) oder fp = FY (Datenkorrektur Bewertung, 18.12.2026)."""
    grundform = form.fillna("").astype(str).str.strip().str.upper().str.replace(r"/A$", "", regex=True)
    ok = grundform.isin([f.upper() for f in formulare])
    if fp is not None:
        ok |= fp.fillna("").astype(str).str.strip().str.upper().eq("FY")
    return ok


def jahreswerte_firma(erst: pd.DataFrame, definitionen: dict, *, korrektur: dict | None = None) -> pd.DataFrame:
    """Alle Jahreswerte einer Firma im Langformat: kennzahl, ende, wert, bekannt_ab, konzept, rang.

    Jeder Kandidatenbegriff wird einzeln aufgenommen (rang = Position in der Liste). Welcher Wert gilt, entscheidet erst
    abschluesse_am am Stichtag: der zuerst gemeldete unter den dann bekannten (Erstmeldungs-Regel), bei gleichem Datum der
    vorrangige Begriff. So zählt z.B. bei Walmart das Ergebnis vor Steuern 2019 aus dem 10-K vom März 2020, auch wenn ein
    vorrangiger Begriff erst im 10-K von 2022 auftaucht.

    Rechenweg (Laufzeit, Jakob 19.11.2026): dasselbe Ergebnis wie je Kennzahl und Begriff
    `daten.sec.kennzahl_jahreswerte(erst, {**d, "konzepte": [begriff]}, "2100-01-01")`, aber die Tabelle wird je Firma nur
    einmal zerlegt: Masken „Jahreswert“ (Dauer 350–380 Tage) und „Stichtagswert an einem Geschäftsjahresende“ einmal für
    alle Zeilen, Zeilen je (Taxonomie, Begriff, Einheit) einmal gruppiert. Je Geschäftsjahresende gilt wie dort die erste
    Zeile in der Reihenfolge der Erstmeldungen (stabile Sortierung nach Ende). Gleichheit mit dem alten Weg prüft
    tests/engines/test_jahreswerte_firma.py.

    K1 (Jakob 07.12.2026): Erstmeldungen aus Vollmachtsformularen (ist_vollmachtsformular) werden vorher entfernt; sie
    machen weder einen Wert noch ein Geschäftsjahr bekannt. Bis 31.12.2024 gibt es keine solche Erstmeldung (Gegenprobe
    aller 782 Firmen im Entwicklungs-Cache), der Backtest bleibt unverändert.

    `korrektur` (config `bewertung_korrektur`, Datenkorrektur Bewertung 18.12.2026): erweiterte Begriffe, Jahreswerte nur aus
    Jahresformularen oder fp = FY, zusätzlich je Geschäftsjahresende die Zeilen `meldet_schulden` (je Begriff 1.0 bei Wert ≠ 0,
    sonst 0.0), ausgewertet in abschluesse_am.
    """
    import numpy as np

    from tradingbot.backtest.tresor import begrenze

    erst = begrenze(erst, "filed")               # Tresor: nur Einreichungen bis zur Datumsgrenze
    spalten = ["kennzahl", "ende", "wert", "bekannt_ab", "konzept", "rang"]
    zeilen = []
    if erst is None or len(erst) == 0:
        return pd.DataFrame(zeilen, columns=spalten)
    if "form" in erst.columns:
        erst = erst[~ist_vollmachtsformular(erst["form"]).to_numpy()]
    bekannt = erst[erst["verfuegbar_ab"] <= pd.Timestamp("2100-01-01")]
    taxonomie, begriff = bekannt["taxonomie"].to_numpy(object), bekannt["konzept"].to_numpy(object)
    einheit = bekannt["einheit"].to_numpy(object)
    ende = bekannt["ende"].to_numpy()
    wert, filed = bekannt["wert"].to_numpy(), bekannt["filed"].to_numpy()
    mit_start = bekannt["start"].notna().to_numpy()
    tage = (bekannt["ende"] - bekannt["start"]).dt.days
    jahr = mit_start & tage.between(*JAHRESDAUER).to_numpy()                        # sec._ist_jahr
    if korrektur and "form" in bekannt.columns:                                     # keine 12-Monats-Werte aus 10-Q
        jahr &= ist_jahreswert_formular(bekannt["form"], bekannt["fp"] if "fp" in bekannt.columns else None,
                                        korrektur.get("jahreswert_formulare", ["10-K", "10-KT", "20-F", "40-F"])).to_numpy()
    definitionen = definitionen_mit_korrektur(definitionen, korrektur)
    am_gj_ende = ~mit_start & np.isin(ende, np.unique(ende[jahr]))                    # sec.geschaeftsjahresenden
    gruppen: dict[tuple, list[int]] = {}
    for i, schluessel in enumerate(zip(taxonomie, begriff, einheit)):
        gruppen.setdefault(schluessel, []).append(i)
    for name, d in definitionen.items():
        art = d["art"]
        if art == "letzter":
            continue
        if art not in ("dauer", "stichtag"):
            raise ValueError(f"Unbekannte Art {art!r}")
        maske = jahr if art == "dauer" else am_gj_ende
        for rang, konzept in enumerate(d["konzepte"]):
            tax, _, kon = konzept.partition(":")
            stellen = np.array([i for i in gruppen.get((tax, kon, d["einheit"]), ()) if maske[i]], dtype=int)
            if not len(stellen):
                continue
            stellen = stellen[np.argsort(ende[stellen], kind="stable")]
            _, erste = np.unique(ende[stellen], return_index=True)              # erste Zeile je Geschäftsjahresende
            for i in stellen[np.sort(erste)]:
                zeilen.append((name, pd.Timestamp(ende[i]), float(wert[i]), pd.Timestamp(filed[i]) + pd.Timedelta(days=1),
                               begriff[i], rang))
    if korrektur:                                     # alle Zeilen je Begriff (nicht nur die erste), Auswertung am Stichtag
        for rang, konzept in enumerate(korrektur.get("meldet_schulden") or []):
            tax, _, kon = konzept.partition(":")
            for i in gruppen.get((tax, kon, "USD"), ()):
                if am_gj_ende[i]:
                    zeilen.append((MELDET_SCHULDEN, pd.Timestamp(ende[i]), float(wert[i] != 0),
                                   pd.Timestamp(filed[i]) + pd.Timedelta(days=1), begriff[i], rang))
    return pd.DataFrame(zeilen, columns=spalten)


def abschluesse_am(werte: pd.DataFrame, stichtag, *, jahre: int = 3, aktualitaet_monate: int = 15,
                    korrektur: bool = False) -> tuple[pd.DataFrame, dict]:
    """Die letzten `jahre` Geschäftsjahre, die am Stichtag bekannt waren, im Breitformat (Zeile 0 = jüngstes Jahr t).

    Gibt (Tabelle, Info) zurück. Info: ende_t, veraltet (bool), abgeleitet (Liste „kennzahl@jahr“), grund, naeherung
    (Liste „art@jahr“, nur mit `korrektur`: ebit_zinssaldo, ergebnis_vor_steuern_aus_jahresueberschuss).
    `korrektur`: Ableitungen der Datenkorrektur Bewertung; `werte` muss dann mit jahreswerte_firma(..., korrektur=...) gebaut sein.
    Ein Geschäftsjahr gilt als bekannt, wenn Umsatz, Jahresüberschuss oder operativer Cashflow dafür bekannt sind.
    """
    tag = pd.Timestamp(stichtag)
    bekannt = werte[werte["bekannt_ab"] <= tag]
    gj = sorted(bekannt.loc[bekannt["kennzahl"].isin(DAUER_FUER_GJ), "ende"].unique(), reverse=True)
    if not gj:
        return pd.DataFrame(), {"ende_t": None, "veraltet": True, "abgeleitet": [], "grund": "kein Geschäftsjahr bekannt",
                                "naeherung": []}
    # nur aufeinanderfolgende Geschäftsjahre (Abstand 300–430 Tage), höchstens `jahre`
    reihe = [pd.Timestamp(gj[0])]
    for e in gj[1:]:
        if len(reihe) == jahre:
            break
        if 300 <= (reihe[-1] - pd.Timestamp(e)).days <= 430:
            reihe.append(pd.Timestamp(e))
    im_jahr = bekannt[bekannt["ende"].isin(reihe)]
    schulden = im_jahr[im_jahr["kennzahl"] == MELDET_SCHULDEN].groupby("ende")["wert"].max()   # irgendein Begriff ≠ 0
    im_jahr = im_jahr[im_jahr["kennzahl"] != MELDET_SCHULDEN]
    tabelle = (im_jahr.sort_values(["bekannt_ab", "rang"])
               .drop_duplicates(["kennzahl", "ende"], keep="first").pivot(index="ende", columns="kennzahl", values="wert"))
    tabelle = tabelle.reindex(reihe)
    naeherung: list[str] = []
    if korrektur:
        tabelle[MELDET_SCHULDEN] = schulden.reindex(reihe).fillna(0.0)
    tabelle, abgeleitet = _ableiten(tabelle, korrektur=korrektur, naeherung=naeherung)
    if korrektur:
        tabelle = tabelle.drop(columns=[MELDET_SCHULDEN])
    veraltet = (tag - reihe[0]).days > aktualitaet_monate * 30.44
    info = {"ende_t": reihe[0], "veraltet": veraltet, "abgeleitet": abgeleitet, "naeherung": naeherung,
            "grund": f"letztes Geschäftsjahr {reihe[0].date()} älter als {aktualitaet_monate} Monate" if veraltet else None}
    return tabelle, info


def _spalte(t: pd.DataFrame, name: str) -> pd.Series:
    return t[name] if name in t.columns else pd.Series(float("nan"), index=t.index)


def _ableiten(t: pd.DataFrame, *, korrektur: bool = False, naeherung: list[str] | None = None) -> tuple[pd.DataFrame, list[str]]:
    """Ableitungen (Moduldoku). Mit `korrektur` (Datenkorrektur Bewertung, Jakob 18.12.2026):

        Ergebnis vor Steuern = Jahresüberschuss + Ertragsteuern          (nur wenn es fehlt; Näherung: Jahresüberschuss
                                                                          nach Minderheiten und aufgegebenen Bereichen)
        EBIT = Ergebnis vor Steuern + Zinsaufwand                         (wie bisher)
        EBIT = Ergebnis vor Steuern − Zinssaldo                           (nur ohne Zinsaufwand; Näherung: Zinserträge
                                                                          fallen aus dem EBIT; negativer Saldo = Aufwand)
        langfristige Finanzschulden = 0 nur ohne gemeldeten Schuldenbegriff ≠ 0 (`meldet_schulden`), sonst fehlend.

    Quelle: wissen/01 (EBIT, Unternehmenswert), Diagnose docs/berichte/2026-12-17_diagnose_vollstaendigkeit.md.
    Die Näherungen stehen zusätzlich in `naeherung` („art@jahr“).
    """
    t = t.copy()
    markiert: list[str] = []
    naeherung = naeherung if naeherung is not None else []

    def setzen(name, ersatz):
        alt = _spalte(t, name)
        fehlt = alt.isna() & ersatz.notna()
        if fehlt.any():
            t[name] = alt.where(~fehlt, ersatz)
            markiert.extend(f"{name}@{e.date()}" for e in t.index[fehlt])
        elif name not in t.columns:
            t[name] = alt
        return fehlt

    setzen("bruttoergebnis", _spalte(t, "umsatz") - _spalte(t, "umsatzkosten"))
    setzen("vertriebs_verwaltungskosten", _spalte(t, "vertriebskosten") + _spalte(t, "verwaltungskosten"))
    setzen("verbindlichkeiten", _spalte(t, "bilanzsumme") - _spalte(t, "eigenkapital_inkl_minderheiten"))
    evs_neu = pd.Series(False, index=t.index)
    if korrektur:
        evs_neu = setzen("ergebnis_vor_steuern", _spalte(t, "jahresueberschuss") + _spalte(t, "ertragsteuern"))
    ebit_neu = setzen("operatives_ergebnis", _spalte(t, "ergebnis_vor_steuern") + _spalte(t, "zinsaufwand"))
    if korrektur:
        saldo_neu = setzen("operatives_ergebnis", _spalte(t, "ergebnis_vor_steuern") - _spalte(t, "zinssaldo"))
        # gekennzeichnet nur, wo die Näherung ins EBIT eingeht (sonst kommt das EBIT aus OperatingIncomeLoss)
        naeherung.extend(f"ergebnis_vor_steuern_aus_jahresueberschuss@{e.date()}" for e in t.index[evs_neu & (ebit_neu | saldo_neu)])
        naeherung.extend(f"ebit_zinssaldo@{e.date()}" for e in t.index[saldo_neu])
    teil, kredite = _spalte(t, "langfristige_schulden_kurzfristiger_teil"), _spalte(t, "kurzfristige_kredite")
    summe = teil.fillna(0) + kredite.fillna(0)
    setzen("kurzfristige_finanzschulden", summe.where(teil.notna() | kredite.notna()))
    null = _spalte(t, "bilanzsumme").notna()
    if korrektur:
        null &= _spalte(t, MELDET_SCHULDEN).fillna(0.0) == 0
    setzen("langfristige_finanzschulden", pd.Series(0.0, index=t.index).where(null))
    return t, markiert
