"""Fundamental-Rangliste zu einem einzelnen Stichtag für den Betrieb (Paper Trading, Bücher Fundamental A und B).

Gleiche Rechnung wie im Backtest (tools/auswertung_scores.py und tools/backtest_fundamental.py): Mitglieder am
Stichtag, keine Finanzwerte (SIC point-in-time), gültige Kursreihe, aktueller Jahresabschluss; Scores, Filter
(filter.anwenden), Gesamtscore. Variante A: Originalgewichte (Qualität 50 %, Bewertung 50 %); Variante B: nur
Qualitätshälfte (Entscheidung Jakob 02.11.2026, docs/FUNDAMENTAL.md). Läuft im Betrieb nur im Betriebsmodus (Daten ab
2025); Kurse der Mitglieder werden vorher bis zur letzten abgeschlossenen NYSE-Sitzung aktualisiert.
"""
from __future__ import annotations

import copy
import time as _time
import warnings
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

from tradingbot import meldung as mld
from tradingbot.daten.fehlerschwelle import Fehlerschwelle
from tradingbot.daten.index_nachbau import aktien_splitbereinigt
from tradingbot.daten.kurse import lade_kurse
from tradingbot.daten.sec import cik10, kennzahl_jahreswerte, reihe_bekannt_ab, sec_cache
from tradingbot.daten.sp500_nachbau import ciks_der_zeile, firmen_schluessel, lade_firmendaten
from tradingbot.daten.universum import lade_sic_historien, lade_universum, mitglieder_am, sic_am
from tradingbot.daten.kapitalmassnahmen_historie import ereignisse_mit_flex, lade_ereignisse
from tradingbot.engines.fundamental.aktienzahl import (bewertung_korrektur_aktiv, korrektur_aktiv, lade_aktienfakten,
                                                       marktwert_korrektur_aktiv, signal_alt_neu, vergleich_fuer_abschluesse)
from tradingbot.engines.fundamental.filter import anwenden as filter_anwenden
from tradingbot.engines.fundamental.filter import piotroski_fuer_filter
from tradingbot.engines.fundamental.gesamtscore import gesamtscore
from tradingbot.engines.fundamental.kennzahlen import abschluesse_am, jahreswerte_firma, zusammenlegen
from tradingbot.engines.fundamental.multiples import marktwert_am, marktwert_korrigiert, multiples
from tradingbot.engines.fundamental.scores import _w, accruals_quote, altman, beneish, piotroski
from tradingbot.konfiguration import lade_konfiguration

VARIANTEN = {"A": {"qualitaet": 0.5, "bewertung": 0.5}, "B": {"qualitaet": 1.0, "bewertung": 0.0}}


def konfig_variante(konfig: dict, variante: str) -> dict:
    k = copy.deepcopy(konfig)
    k["score"]["gewichte"] = dict(VARIANTEN[variante])
    return k


KURS_THREADS = 4                 # Laufzeit Schritt 3 (Jakob 23.11.2026)
KURS_ABSTAND_S = 0.25            # Drossel global über alle Threads, nur für diese Kursaktualisierung (sonst 0,5 s)
KURS_NACHLAUF_PAUSE_S = 10.0     # Wartezeit vor dem seriellen zweiten Durchgang


def erwartete_sitzung(bis: date, jetzt: datetime | None = None) -> date:
    """Letzte abgeschlossene NYSE-Sitzung bis einschließlich `bis` (heute erst nach Börsenschluss)."""
    from tradingbot.betrieb.kalender import letzte_abgeschlossene_sitzung

    jetzt = jetzt or datetime.now(timezone.utc)
    grenze = datetime.combine(bis, time(23, 59), tzinfo=ZoneInfo("America/New_York"))
    return letzte_abgeschlossene_sitzung("nyse", min(jetzt, grenze))


def kurse_aktualisieren(symbole: list[str], bis: date, *, threads: int = KURS_THREADS, abstand_s: float = KURS_ABSTAND_S,
                        cache=None, abrufer=None, erwartet: date | None = None, nachlauf_pause_s: float = KURS_NACHLAUF_PAUSE_S,
                        schlafen=None) -> list[str]:
    """Lädt die Kurse der Symbole bis `bis` in den Cache (inkrementell). Gibt die Fehlliste zurück („Symbol: Grund“).

    Laufzeit Schritt 3 (Jakob 23.11.2026): `threads` parallele Abrufe mit einer gemeinsamen Drossel (`abstand_s` global,
    thread-sicher). Jeder Auftrag läuft in einer Kopie des aufrufenden Kontexts (`copy_context`), damit Betriebsmodus
    und Tresor-Freigabe gelten: im Betrieb der Betriebscache, in der Probe die prozessweite Schicht. Jeder Ticker
    schreibt nur seine eigene Cache-Datei (atomar). Je Abruf wiederholt `yfinance_abruf` bei Fehlern mit Pause; danach
    ein serieller zweiter Durchgang nach `nachlauf_pause_s` für alles mit Fehler oder ohne Kurs der erwarteten
    NYSE-Sitzung. Was dann noch fehlt, steht in der Fehlliste – kein Ticker bleibt still ohne Kurs. Die Bewertung
    verhält sich bei fehlendem Kurs wie bisher."""
    from concurrent.futures import ThreadPoolExecutor
    from contextvars import copy_context

    from tradingbot.daten.abruf import Drossel
    from tradingbot.daten.kurse import kurscache, yfinance_abruf

    cache = cache or kurscache()           # einmal vor den Threads: Betriebscache samt einmaliger Übernahme (kein Wettlauf)
    drossel = Drossel(abstand_s)
    abrufer = abrufer or (lambda t, s, e: yfinance_abruf(t, s, e, drossel=drossel))
    erwartet = erwartet or erwartete_sitzung(bis)

    def eins(s: str) -> str | None:
        try:
            k = lade_kurse(s, "2011-01-01", bis, heute=bis + timedelta(days=1), cache=cache, abrufer=abrufer)
        except Exception as f:  # noqa: BLE001 – Fehler werden gemeldet, nicht verschluckt
            return type(f).__name__
        letzter = k.index.max().date() if len(k) else None
        return None if letzter is not None and letzter >= erwartet else f"letzter Kurs {letzter or 'keiner'} statt {erwartet}"

    if threads > 1:
        with ThreadPoolExecutor(max_workers=threads) as pool:
            auftraege = [pool.submit(copy_context().run, eins, s) for s in symbole]
            ergebnis = {s: a.result() for s, a in zip(symbole, auftraege)}
    else:
        ergebnis = {s: eins(s) for s in symbole}
    offen = [s for s in symbole if ergebnis[s]]
    if offen:                                            # zweiter Durchgang, seriell, nach Wartezeit
        (schlafen or _time.sleep)(nachlauf_pause_s)
        for s in offen:
            ergebnis[s] = eins(s)
    return [f"{s}: {ergebnis[s]}" for s in symbole if ergebnis[s]]


def split_ereignisse_ergaenzen(kurse: pd.DataFrame, splits: list[tuple[str, float]]) -> pd.DataFrame:
    """Splits, die Yahoo nicht als Ereignis führt, deren Verhältnis aber aus dem IBKR-Flex-Beleg quittiert ist (Jakob
    12.11.2026, „Quelle: Flex“): in einer Kopie am ersten Handelstag ab dem Stichtag in die Spalte `split` eintragen, damit
    `aktien_splitbereinigt` die gemeldete Aktienzahl auf die Kursbasis bringt. Ein vorhandenes Yahoo-Ereignis bleibt."""
    k = kurse.copy()
    if "split" not in k.columns:
        k["split"] = 0.0
    for tag, r in splits:
        ab = k.index[k.index >= pd.Timestamp(tag)]
        if len(ab) and not (k.loc[ab[0], "split"] or 0) > 0:
            k.loc[ab[0], "split"] = float(r)
    return k


def bewertung_am(tag, *, aktualisieren: bool = True, splits_flex: dict[str, list[tuple[str, float]]] | None = None,
                 abspaltungen_flex: dict[str, list[str]] | None = None) -> tuple[pd.DataFrame, dict, list[str]]:
    """Bewertungstabelle aller investierbaren Firmen am Stichtag (eine Zeile je Firma) und Yahoo-Symbol je Firma.
    `splits_flex`: quittierte Splits „Quelle: Flex“ je Symbol (nur Betrieb, betrieb/kapitalmassnahmen.flex_splits_je_symbol).
    `abspaltungen_flex`: Abspaltungen laut Flex je Symbol der Mutter (nur Betrieb, flex_abspaltungen_je_symbol), s = 1."""
    warnings.simplefilter("ignore")
    tag = pd.Timestamp(tag)
    konfig = lade_konfiguration("fundamental")
    kennzahlen, filt = konfig["kennzahlen"], konfig["filter"]
    aktualitaet = konfig["kennzahlen_regeln"]["aktualitaet_monate"]
    industrie_von, industrie_bis = filt["altman"]["industrie_sic"]
    universum, _ = lade_universum(stand="betrieb")          # eigener Stand des Betriebs (Befund 19, Schritt 3)
    from tradingbot.betrieb.universum_betrieb import kursstatus_betrieb, pruefe_betriebsstand
    # Kursstatus des Betriebs: Schlüssel, sonst Ticker und CIK, neue Mitglieder geprüft (laut bei Abweichung), vor jedem
    # Kursabruf; Wächter: CIK am Tag doppelt Mitglied → UniversumVerschoben. Meldungen dazu schreibt der Tageslauf (S&P-500-Liste).
    status, _ = kursstatus_betrieb(universum, pruefen=aktualisieren)
    pruefe_betriebsstand(universum, status, tag)
    aktiv = mitglieder_am(universum, tag)
    meldungen = []
    if aktualisieren:
        symbole = sorted({status.loc[nr, "symbol"] for nr in aktiv.index if nr in status.index and bool(status.loc[nr, "gueltig"])
                          and status.loc[nr, "quelle"] == "yfinance"})
        meldungen += [mld.hinweis(f"Kurs nicht aktualisiert: {m}") for m in kurse_aktualisieren(symbole, tag.date())]
    daten = lade_firmendaten(universum, status, lade_sic_historien(universum), mitglied_ab=tag, bis=tag)
    cache = sec_cache()                          # SEC-Tabellen: im Betrieb der eigene SEC-Cache (23.11.2026)
    mitglieder = mitglieder_am(daten.relevant, tag)
    symbol_je_firma = {}
    for nr, z in mitglieder.iterrows():
        f = firmen_schluessel(z, nr)
        if nr in status.index and bool(status.loc[nr, "gueltig"]):
            symbol_je_firma.setdefault(f, status.loc[nr, "symbol"])
    zeilen = []
    eq_korrektur = korrektur_aktiv(tag, konfig)          # Datenkorrektur EQ_OFFER ab 04.01.2027 (Jakob 13.11.2026)
    mw_korrektur = marktwert_korrektur_aktiv(tag, konfig)  # Datenkorrektur Marktwert ab 04.01.2027 (Jakob 13.11.2026)
    max_alter = (konfig.get("marktwert_korrektur") or {}).get("aktien_max_alter_monate", 15)
    bw_korrektur = bewertung_korrektur_aktiv(tag, konfig)  # Datenkorrektur Bewertung ab 04.01.2027 (Jakob 18.12.2026)
    bw_konfig = konfig.get("bewertung_korrektur") if bw_korrektur else None
    ereignisse = lade_ereignisse()
    schwelle = Fehlerschwelle("Betrieb: Fundamental-Bewertung je Firma")
    sec_info = {"firmen": [], "veraltet": []}            # SEC-Meldungen im Tageslauf (Schritt 3, betrieb/secmeldungen.py)
    for firma in sorted({firmen_schluessel(z, nr) for nr, z in mitglieder.iterrows()}):
        if isinstance(firma, str) or daten.kurse.get(firma) is None:
            continue
        sic = sic_am(daten.sic.get(firma, []), tag)
        if sic is None or 6000 <= sic <= 6999:
            continue
        fehler = None
        try:
            zeile = daten.relevant[daten.relevant["cik"] == firma].iloc[0]
            erst = zusammenlegen([cache.lesen("sec_erstmeldungen", cik10(c))[0] for c in ciks_der_zeile(zeile)])
            from tradingbot.betrieb.secmeldungen import neueste_meldung
            sec_info["firmen"].append({"firma": firma, "symbol": symbol_je_firma.get(firma), "ciks": [int(c) for c in ciks_der_zeile(zeile)],
                                       "neueste": None if (nm := neueste_meldung(erst)) is None else str(nm.date())})
            werte = jahreswerte_firma(erst, kennzahlen, korrektur=bw_konfig)
            kurse = daten.kurse[firma]
            if splits_flex and symbol_je_firma.get(firma) in splits_flex:
                kurse = split_ereignisse_ergaenzen(kurse, splits_flex[symbol_je_firma[firma]])
            a = kennzahl_jahreswerte(erst, kennzahlen["aktien_ausstehend"], "2100-01-01") if len(erst) else pd.DataFrame()
            # sechste Datenkorrektur (24.11.2026): bei gleichem filed eindeutig, Zuordnung über den Stichtag
            aktien = reihe_bekannt_ab(a, aktien_splitbereinigt(a["wert"], kurse["split"])) if len(a) else pd.Series(dtype=float)
            t, info = abschluesse_am(werte, tag, aktualitaet_monate=aktualitaet, korrektur=bw_korrektur)
            if t.empty or info["veraltet"]:
                sec_info["veraltet"].append(symbol_je_firma.get(firma) or firma)
                schwelle.zaehle(None)
                continue
            mw_alt, _ = marktwert_am(tag, kurse["close"], aktien, daten.streubesitz_gueltig.get(firma))
            # Marktwert: beide Rechnungen immer (Anzeige, Prüfung), angewendet erst ab dem Stichtag der Korrektur
            ereignisse_firma = ereignisse_mit_flex(ereignisse.get(firma), kurse, (splits_flex or {}).get(symbol_je_firma.get(firma)),
                                                   (abspaltungen_flex or {}).get(symbol_je_firma.get(firma)))
            fakten_quartale = lade_aktienfakten(ciks_der_zeile(zeile), cache=cache, mit_quartalen=True)
            mk = marktwert_korrigiert(tag, kurse, a[["wert", "filed", "accn"]] if len(a) else None, daten.streubesitz_gueltig.get(firma),
                                      ereignisse=ereignisse_firma, ersatz_fakten=fakten_quartale,
                                      max_alter_monate=max_alter, automatisch_einordnen=True)
            mw = mk["marktwert"] if mw_korrektur else mw_alt
            for u in mk["ungeklaert"]:
                meldungen.append(mld.hinweis(f"Marktwert mit ungeklärter Kapitalmaßnahme: {symbol_je_firma.get(firma) or firma} {u['datum']} "
                                             f"Faktor {u['faktor_kursreihe']:g} ({u['art']}), Kursfaktor bleibt"))
            industrie = industrie_von <= sic <= industrie_bis
            # EQ_OFFER: beide Wege immer rechnen (Anzeige, Prüfung), angewendet erst ab dem Stichtag der Korrektur
            # Weg B mit Π s_e statt Π f_e (Befund 13, Jakob 16.11.2026): dieselben Ereignisse wie beim Marktwert
            eq = vergleich_fuer_abschluesse(t, lade_aktienfakten(ciks_der_zeile(zeile), cache=cache), tag, kurse["split"],
                                            ereignisse=ereignisse_firma,
                                            fakten_quartale=fakten_quartale)
            eq_alt, eq_neu = signal_alt_neu(t, eq)
            p = piotroski(t, eq_offer=eq if eq_korrektur else None)
            p_korrigiert = p if eq_korrektur else piotroski(t, eq_offer=eq)
            alt, ben, acc, m = altman(t, industrie=industrie, marktwert_ek=mw), beneish(t), accruals_quote(t), multiples(t, mw)
            cfo = _w(t, "operativer_cashflow", 0)
            e = filter_anwenden(sic=sic, piotroski=p, altman=alt, beneish=ben, cfo_t=cfo, konfig=konfig)
            ende_t = info["ende_t"]
            bekannt = werte.loc[werte["ende"] == ende_t, "bekannt_ab"]
            zeilen.append({"firma": firma, "symbol": symbol_je_firma.get(firma), "sic": sic, "schluss_usd": float(kurse["close"].iloc[-1]),
                           "kursdatum": kurse.index[-1], "piotroski_filter": piotroski_fuer_filter(p), "accruals": acc["wert"], "ep": m["ep"],
                           "ebit_ev": m["ebit_ev"], "ausgeschlossen": e.ausgeschlossen, "gruende": list(e.gruende), "hinweise": list(e.hinweise),
                           "piotroski_hoch": p["hochgerechnet"], "piotroski_n": p["anzahl_signale"], "piotroski_signale": dict(p["signale"]),
                           "marktwert_usd": mw, "altman": alt.get("wert"), "altman_zone": alt.get("zone"), "altman_variante": alt.get("variante"),
                           "beneish": ben.get("wert"), "geschaeftsjahr_ende": ende_t,
                           "eq_offer_alt": eq_alt, "eq_offer_neu": eq_neu, "eq_offer_quelle": (eq or {}).get("quelle"),
                           "eq_offer_split_faktor": (eq or {}).get("split_faktor"), "eq_offer_korrektur_aktiv": eq_korrektur,
                           "piotroski_filter_korrigiert": piotroski_fuer_filter(p_korrigiert),
                           "marktwert_alt_usd": mw_alt, "marktwert_neu_usd": mk["marktwert"], "marktwert_quelle": mk["quelle"],
                           "marktwert_grund_neu": mk["grund"], "marktwert_korrekturfaktor": mk["korrektur"],
                           "marktwert_ungeklaert": len(mk["ungeklaert"]) > 0, "marktwert_korrektur_aktiv": mw_korrektur,
                           "bekannt_ab": bekannt.min() if len(bekannt) else None})
            if bw_korrektur:                     # Spalten erst ab dem Stichtag (versiegelter Vergleich bleibt bis dahin gleich)
                zeilen[-1].update({"bewertung_korrektur_aktiv": True,
                                   "ebit_naeherung": ";".join(n.split("@")[0] for n in info["naeherung"]
                                                              if n.endswith(f"@{ende_t.date()}")) or None})
        except Exception as f:  # zählt gegen die Fehlerschwelle
            fehler = f"{firma}: {type(f).__name__} {str(f)[:60]}"
        schwelle.zaehle(fehler)
    schwelle.pruefe()
    ergebnis = pd.DataFrame(zeilen)
    ergebnis.attrs["sec"] = sec_info
    return ergebnis, symbol_je_firma, meldungen


def rangliste(bewertung: pd.DataFrame, variante: str) -> pd.DataFrame:
    """Gesamtscore-Rangliste des gefilterten Universums für Variante A oder B (bester zuerst), Spalte `ticker` = Yahoo-Symbol."""
    k = konfig_variante(lade_konfiguration("fundamental"), variante)
    g = bewertung[~bewertung["ausgeschlossen"] & bewertung["symbol"].notna()].copy()
    g["piotroski_filter"] = g["piotroski_filter"].astype(float)
    r = gesamtscore(g, k)
    r["ticker"] = r["symbol"]
    return r
