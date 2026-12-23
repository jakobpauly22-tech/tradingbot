r"""Vorabrechnung der Cashflow-Anzeige für die neue Oberfläche (Jakob 23.12.2026, docs/OBERFLAECHE.md, Teil 3).

  .venv\Scripts\python tools\cashflow_anzeige.py [--stichtag JJJJ-MM-TT]

Schreibt nur daten/betrieb/anzeige/cashflow.json. Alles andere wird gelesen; was die Rechnung nebenbei schreiben würde, landet in einer
vorübergehenden Schicht. Abgerufen werden höchstens einmal am Tag die 10-jährige US-Rendite (FRED) und der
S&P-500-ETF für das Beta (Yahoo); beide liegen in daten/betrieb/anzeige/cache. Firmenkurse werden nicht abgerufen. Reine Anzeige: keine Rangliste, kein Einfluss auf Auswahl oder Orders."""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

import pandas as pd


def letzte_kurse(tag) -> pd.Series:
    """Letztes Kursdatum je Mitglied, einzeln gelesen (sparsam mit Speicher)."""
    from tradingbot.betrieb.universum_betrieb import kursstatus_betrieb
    from tradingbot.daten.kurse import kurscache
    from tradingbot.daten.universum import lade_universum, mitglieder_am

    universum, _ = lade_universum(stand="betrieb")
    status, _ = kursstatus_betrieb(universum, pruefen=False)
    cache, aus = kurscache(), {}
    for nr in mitglieder_am(universum, tag).index:
        if nr in status.index and bool(status.loc[nr, "gueltig"]):
            df, _ = cache.lesen("kurse", status.loc[nr, "symbol"])
            if df is not None and len(df):
                aus[status.loc[nr, "symbol"]] = pd.Timestamp((pd.to_datetime(df["datum"]) if "datum" in df.columns else df.index).max())
    return pd.Series(aus)


def marktdaten(regeln: dict, serie: str, cache) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(Kurse des Marktes, Zinstabelle) aus dem eigenen Cache der Anzeige, sonst je ein Abruf."""
    from tradingbot.daten.kurse import lade_kurse
    from tradingbot.daten.makro import lade_makro_tabelle

    return lade_kurse(regeln["dcf"]["beta"]["markt"], "2015-01-01", cache=cache), lade_makro_tabelle(serie, cache=cache)


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--stichtag", help="Standard: letzter Tag mit Kursen für fast alle Firmen")
    arg = a.parse_args()
    from tradingbot.backtest.tresor import betriebsmodus
    from tradingbot.betrieb import kapitalmassnahmen as km
    from tradingbot.betrieb.journal import Journal
    from tradingbot.betrieb.speicher import betriebspfad
    from tradingbot.betrieb.tageslauf import nicht_handelbare_entfernen
    from tradingbot.daten.cache import ParquetCache
    from tradingbot.daten.kurse import kurscache
    from tradingbot.daten.makro import stand_mit_tresor
    from tradingbot.daten.schicht import probe_schicht
    from tradingbot.daten.sec import cik10, sec_cache
    from tradingbot.engines.fundamental import cashflow as cf, dcf
    from tradingbot.engines.fundamental.aktuell import bewertung_am, rangliste
    from tradingbot.engines.fundamental.kennzahlen import zusammenlegen
    from tradingbot.konfiguration import lade_konfiguration
    from tradingbot.oberflaeche import cashflow as anzeige, cashflow_rechnen as cr

    beginn, begriffe, regeln, konfig = time.time(), lade_konfiguration("cashflow"), lade_konfiguration("cashflow_anzeige"), lade_konfiguration("fundamental")
    grund, bk = konfig["dcf"], regeln["dcf"]["beta"]
    with betriebsmodus("Cashflow-Anzeige: Zins und Markt"):
        markt, zins = marktdaten(regeln, grund["risikofreier_zins"], ParquetCache(betriebspfad("anzeige/cache")))
    with tempfile.TemporaryDirectory(prefix="tradingbot_cashflow_", ignore_cleanup_errors=True) as ordner, ExitStack() as st:
        st.enter_context(probe_schicht(Path(ordner) / "schicht"))
        st.enter_context(betriebsmodus("Cashflow-Anzeige der neuen Oberfläche (nur lesend)"))
        ziel = betriebspfad(anzeige.DATEI)
        kopie = Path(ordner) / "journal.sqlite"
        shutil.copy2(betriebspfad("journal.sqlite"), kopie)
        journal = Journal(kopie)
        splits, abspaltungen = km.flex_splits_je_symbol(journal), km.flex_abspaltungen_je_symbol(journal)
        journal.schliessen()
        tag = pd.Timestamp(arg.stichtag) if arg.stichtag else cr.stichtag_mit_kursen(letzte_kurse(pd.Timestamp.now().normalize()), regeln["anzeige"]["kursstand_anteil"])
        bewertung, _, _ = bewertung_am(tag, aktualisieren=False, splits_flex=splits or None, abspaltungen_flex=abspaltungen or None)
        ciks = {f["firma"]: f["ciks"] for f in bewertung.attrs["sec"]["firmen"]}
        bewertung, _ = nicht_handelbare_entfernen(bewertung, tag)
        cache, kurse = sec_cache(), kurscache()
        r_markt, rf = dcf.monatsrenditen(markt, tag), float(stand_mit_tresor(zins, tag).dropna().iloc[-1]) / 100

        def dcf_fn(z, t, werte):
            k, _ = kurse.lesen("kurse", z["symbol"])
            b = None if k is None else dcf.beta_angepasst(dcf.monatsrenditen(k, tag), r_markt, monate=bk["monate"], mindestens=bk["mindestens"], gewicht=bk["gewicht"])[0]
            return cr.dcf_firma(z, t, werte, b, rf, grund, regeln["dcf"])

        def abschluss(firma):
            erst = zusammenlegen([cache.lesen("sec_erstmeldungen", cik10(c))[0] for c in ciks[firma]])
            return cf.abschluesse(erst, tag, konfig, begriffe, jahre=regeln["dcf"]["umsatz_jahre"] + 1)
        inhalt = cr.rechnen(bewertung, rangliste(bewertung, "A"), abschluss, begriffe, tag, min_werte=regeln["anzeige"]["median_min_werte"], dcf_fn=dcf_fn)
    cr.ablegen({**inhalt, "erstellt": pd.Timestamp.now().isoformat(timespec="minutes")}, ziel)
    f = pd.DataFrame(inhalt["firmen"].values())
    print(f"Stichtag {tag.date()}, {len(f)} Firmen, {time.time() - beginn:.0f} s")
    for s in ("fcf_yield", "fcf_margin", "gross_profitability", "roic"):
        print(f"  {s}: {int(f[s].notna().sum())} mit Wert, {sum(m[s]['median'] is not None for m in inhalt['mediane'].values())} von {len(inhalt['mediane'])} Gruppen mit Median")
    print("  ohne Free Cash Flow:", f["fcf_grund"].value_counts().to_dict())
    gruende = pd.Series([x["grund"] or "mit DCF" for x in f["dcf"]]).value_counts()
    print(f"  DCF (Zins {100 * rf:.2f} %):", gruende.to_dict())
    return 0


if __name__ == "__main__":
    sys.exit(main())
