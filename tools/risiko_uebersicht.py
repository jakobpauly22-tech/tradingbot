r"""Risiko-Übersicht: Stresstests mit VaR-Vergleich für einen Stichtag (docs/RISIKO_UEBERSICHT.md, Abschnitte 7 und 9;
Schritt 3, Jakob 30.11.2026). Reine Auswertung, keine Wirkung auf Vorschläge, Urteile, Freigaben, Orders oder Journal.

- Liest nur: eine Kopie des Journals, den Kurs-Cache und den SEC-Cache des Betriebs. Netz gesperrt (jeder Versuch bricht ab).
- Läuft in einer eigenen Schicht `daten/betrieb/probe/risiko/` (jeder Lauf leert sie zuerst): Alles Schreiben, auch die
  Journal-Kopie, das Protokoll der Betriebsfreigabe und die CSV, landet dort. Betriebsdaten bleiben byteweise unverändert.
- `--csv`: je Buch/Block und Szenario zwei Dateien für die Handrechnung (Posten und Tagespfad), Trennzeichen „;“,
  Dezimalkomma, unter `daten/betrieb/probe/risiko/handrechnung/<Stichtag>/` (eigene Ausgabe, kein gespiegelter Pfad).

  .venv\Scripts\python tools\risiko_uebersicht.py [--stichtag JJJJ-MM-TT] [--csv]
"""
import argparse
import shutil
import socket
import sys
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import pandas as pd

from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration

SCHICHT = PROJEKT_WURZEL / "daten" / "betrieb" / "probe" / "risiko"


class NetzGesperrt(BaseException):
    """Netzzugriff im Werkzeug (BaseException, damit kein `except Exception` ihn als Ladefehler schluckt)."""


@contextmanager
def netzsperre():
    alt = socket.getaddrinfo, socket.socket.connect, socket.socket.connect_ex

    def gesperrt(*args, **kwargs):
        raise NetzGesperrt("Netzzugriff gesperrt – eine Datei fehlt im Cache und würde nachgeladen")
    socket.getaddrinfo, socket.socket.connect, socket.socket.connect_ex = gesperrt, gesperrt, gesperrt
    try:
        yield
    finally:
        socket.getaddrinfo, socket.socket.connect, socket.socket.connect_ex = alt


def kurs_am(kurse, ticker: str, stichtag: pd.Timestamp, max_alter: int) -> float | None:
    """Schlusskurs (Handelswährung) am Stichtag oder bis `max_alter` Kalendertage davor."""
    df = kurse(ticker)
    if df is None or df.empty:
        return None
    c = df["close"].dropna()
    c.index = pd.to_datetime(c.index).tz_localize(None) if getattr(c.index, "tz", None) else pd.to_datetime(c.index)
    c = c[c.index <= stichtag]
    if c.empty or (stichtag - c.index[-1]).days > max_alter:
        return None
    return float(c.iloc[-1])


def _p(x, nachkomma=1):
    return "–" if pd.isna(x) else f"{x * 100:+.{nachkomma}f} %".replace(".", ",")


def _e(x):
    return "–" if pd.isna(x) else f"{x:+,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")


def _f(x):
    return "–" if pd.isna(x) else f"{x:.1f}×".replace(".", ",")


def zeile(e) -> str:
    from tradingbot.risiko import stress as rs

    if e.status == rs.NICHT_BERECHENBAR:
        return f"  {e.name:28s} {e.szenario}  nicht berechenbar"
    if e.status != rs.NICHT_AUSSAGEKRAEFTIG:
        guv = f"{_e(e.guv_eur)} ({_p(e.guv_prozent)})"
    elif e.luecke_anteil > rs.LUECKE_SCHWELLE:
        guv = "nicht aussagekräftig"
    else:
        guv = f"nicht aussagekräftig (Positionen {e.luecke_anteil_positionen * 100:.0f} % Lücke)"
    mdd = "–" if e.status == rs.NICHT_AUSSAGEKRAEFTIG else f"{_e(e.mdd_eur)} ({_p(e.mdd_prozent)}, Tief {e.tief_tag:%d.%m.%Y})"
    s10 = "–" if e.status == rs.NICHT_AUSSAGEKRAEFTIG else f"{_e(e.schlechteste_10t_eur)}"
    v = {} if e.status == rs.NICHT_AUSSAGEKRAEFTIG else e.vergleich
    vgl = (f"VaR10/99 {_e(-v['var_10_99_eur']) if v else '–'}, ES10/99 {_e(-v['es_10_99_eur']) if v else '–'}; "
           f"MDD = {_f(v.get('mdd_zu_es'))} ES, schl. 10 T = {_f(v.get('schlechteste_10t_zu_var'))} VaR") if v else "VaR-Vergleich –"
    return (f"  {e.name:28s} {e.szenario}  Wert {_e(e.buchwert_eur).lstrip("+"):>12s}  GuV {guv:<50s} MDD {mdd:<42s} "
            f"schl. 10 T {s10:<12s} Ersatz {_p(e.ersatz_anteil, 0):>6s}  Lücke {_p(e.luecke_anteil, 0):>6s}  "
            f"[{e.status}{', ' + e.sicht + '-Sicht' if e.sicht != 'EUR' else ''}]  {vgl}")


def csv_schreiben(e, ordner: Path) -> list[Path]:
    name = e.name.replace(" ", "_")
    pfade = []
    for teil, df, index in (("posten", e.posten, False), ("pfad", e.pfad, True)):
        if df is None:
            continue
        ziel = ordner / f"{e.szenario}_{name}_{teil}.csv"
        ziel.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(ziel, sep=";", decimal=",", index=index, encoding="utf-8-sig", float_format="%.10g")
        pfade.append(ziel)
    return pfade


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--stichtag", help="Stichtag JJJJ-MM-TT (Standard: letzte abgeschlossene Xetra-Sitzung)")
    a.add_argument("--csv", action="store_true", help="Handrechnungs-CSV in die Schicht schreiben")
    arg = a.parse_args()

    from tradingbot.backtest.tresor import betriebsmodus
    from tradingbot.betrieb.journal import Journal
    from tradingbot.betrieb.kalender import letzte_abgeschlossene_sitzung
    from tradingbot.betrieb.speicher import betriebspfad
    from tradingbot.daten.schicht import lesepfad, probe_schicht
    from tradingbot.risiko import klumpen, stress as rs, var as rv
    from tradingbot.risiko.zuordnung import SecStammdaten, zuordnen

    stichtag = pd.Timestamp(arg.stichtag) if arg.stichtag else pd.Timestamp(letzte_abgeschlossene_sitzung("xetra", datetime.now()))
    with netzsperre(), probe_schicht(SCHICHT, leeren=True) as schicht, \
            betriebsmodus("Risiko-Übersicht Werkzeug (nur lesend)", protokoll=schicht / "betriebsfreigaben.log"):
        kopie = schicht / "journal_kopie.sqlite"
        shutil.copy2(lesepfad(betriebspfad("journal.sqlite")), kopie)
        journal = Journal(kopie)
        betrieb = lade_konfiguration("betrieb")
        konfig = lade_konfiguration("risiko_uebersicht")
        kontrakte = lade_konfiguration("kontrakte")["kontrakte"]
        etfs = konfig["etfs"]
        sec = SecStammdaten(betriebspfad("cache/sec"))
        kurse = rv.cache_kurse()
        szenarien = rs.szenarien_aus_konfig(konfig)
        sk = konfig["stress"]

        eurusd = kurs_am(kurse, "EURUSD=X", stichtag, rv.MAX_ALTER_TAGE)
        fx = {"USD": eurusd} if eurusd else {}
        rollen = klumpen.rollen(betrieb)
        zuordnungen: dict = {}

        def zuo(t):
            if t not in zuordnungen:
                zuordnungen[t] = zuordnen(t, etfs=etfs, kontrakte=kontrakte, sec=sec)
            return zuordnungen[t]

        buecher = [b for b in betrieb["buecher"] if journal.db.execute("SELECT 1 FROM buecher WHERE buch=?", (b,)).fetchone()]
        basen = {}
        for buch in buecher:
            kurse_eur = {}
            for t in journal.bestand(buch):
                k = kurs_am(kurse, t, stichtag, rv.MAX_ALTER_TAGE)
                w = zuo(t).waehrung_notierung
                if k is not None and w == "USD":
                    k = k / eurusd if eurusd else None
                kurse_eur[t] = k
            basen[buch] = klumpen.buchbasis(journal, buch, kurse_eur, fx, rollen.get(buch), zuo)
        bloecke = klumpen.bloecke(basen, betrieb)
        vorg = rv.vorgaenger_aus_journal(journal)

        print(f"Risiko-Übersicht – Stresstests, Stichtag {stichtag:%d.%m.%Y} (EURUSD {eurusd})")
        print(rs.NICHT_ABGEBILDET)
        print(rs.ZEILE_2008)
        for buch, b in basen.items():
            z = journal.db.execute("SELECT wert FROM buchwerte WHERE buch=? AND tag=?", (buch, f"{stichtag:%Y-%m-%d}")).fetchone()
            meldung = klumpen.buchwert_abgleich(b, z["wert"] if z else None, konfig["buchwert_toleranz_eur"])
            print(f"  Buchwert {buch}: Übersicht {_e(b.wert_eur)}, gespeichert {_e(z['wert']) if z else '–'}"
                  + (f"  ← {meldung}" if meldung else ""))

        ordner = schicht / "handrechnung" / f"{stichtag:%Y-%m-%d}"     # Ausgabe des Werkzeugs, kein gespiegelter Betriebspfad
        alle, pfade, hinweise = [], [], []
        for sz in szenarien:
            print(f"\nSzenario {sz.name}: {sz.von:%d.%m.%Y} bis {sz.bis:%d.%m.%Y} ({sz.begruendung}; Sicht {sz.sicht})")
            if sz.sicht == "USD":
                print(f"  {rs.ZEILE_2008}")
            for teil, gruppe in (("Bücher", basen), ("Gesamtblöcke (nie zusammengezählt)", bloecke)):
                print(f" {teil}:")
                for b in gruppe.values():
                    v = rv.var_es(b, kurse, stichtag, etfs=etfs, vorgaenger=vorg)
                    e = rs.stress(b, sz, kurse, etfs=etfs, vorgaenger=vorg, var_erg=v, luecke_schwelle=sk["luecke_schwelle"],
                                  luecke_schwelle_positionen=sk["luecke_schwelle_positionen"],
                                  sprung_schwelle=sk["sprung_schwelle"], titel_hinweise=sk.get("titel_hinweise"))
                    alle.append(e)
                    print(zeile(e))
                    hinweise += [h for h in e.hinweise if h not in hinweise]
                    if arg.csv:
                        pfade += csv_schreiben(e, ordner)
        print("\nHinweise:")
        for h in hinweise:
            print(f"  - {h}")
        if arg.csv:
            print(f"\nCSV ({len(pfade)} Dateien) in {pfade[0].parent if pfade else '–'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
