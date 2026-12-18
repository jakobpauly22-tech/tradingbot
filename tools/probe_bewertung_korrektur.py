"""Probe: Wirkung der Datenkorrektur Bewertung (Jakob 18.12.2026) auf die Auswahl der Fundamental-Bücher zum 04.01.2027.

Aufruf:  .venv\\Scripts\\python tools\\probe_bewertung_korrektur.py [--stichtag 2026-12-07]

Läuft nur in der Probe-Schicht `daten/betrieb/probe/bewertung_korrektur` mit protokollierter Betriebsfreigabe (wie
tools/bewertung_vergleich.py), ohne Kursabruf (aktualisieren=False), ohne Gateway; das Journal wird nur lesend geöffnet
(sqlite mode=ro). Die Bewertung wird zweimal gerechnet, beide Male mit den Datenkorrekturen EQ_OFFER und Marktwert, wie sie
am 04.01.2027 gelten: einmal ohne, einmal mit der Datenkorrektur Bewertung. Dafür werden nur in diesem Prozess die
Stichtage `ab` der drei Korrekturen auf den Probestichtag gesetzt (config/fundamental.yaml bleibt unverändert).
Verglichen wird die Auswahlregel (engines/fundamental/schatten.auswahl) mit dem heutigen Bestand von fundamental_a/_b:
welche Titel verkauft, gehalten oder gekauft würden. Stückzahlen und Kasse sind nicht Teil der Probe.

Universum: Der Betriebsstand vom 17.12.2026 (Wikipedia 17.12.2026 21:22 UTC) lässt sich dem Kursstatus nicht zuordnen
(UniversumVerschoben: MOS doppelt wegen des angekündigten Abgangs am 21.12.2026, JCP statt „JCP |“; im Tageslauf seit
16.12.2026 als „S&P-500-Liste nicht aktualisiert“ gemeldet). Die Probe nutzt deshalb den Universumsstand des Vergleichslaufs
vom 17.12.2026 (`bewertung_referenz/lauf`, Wikipedia 23.11.2026), mit dem die Bewertung zuletzt lief. Mitglieder, die nach dem
23.11.2026 aufgenommen wurden (SN, RKT), fehlen damit. Beide Rechnungen nutzen denselben Stand.

Ergebnis: Rückgabe als dict und `daten/betrieb/probe/bewertung_korrektur/ergebnis.pkl`.
"""
from __future__ import annotations

import argparse
import copy
import pickle
import sqlite3
import sys
from contextlib import ExitStack
from pathlib import Path
from unittest import mock

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration  # noqa: E402

SCHICHT = PROJEKT_WURZEL / "daten" / "betrieb" / "probe" / "bewertung_korrektur"
JOURNAL = PROJEKT_WURZEL / "daten" / "betrieb" / "journal.sqlite"
BUECHER = {"fundamental_a": "A", "fundamental_b": "B"}


def bestand_lesend(buch: str) -> dict[str, float]:
    """Bestand wie Journal.bestand, aber über eine schreibgeschützte Verbindung (das echte Journal wird nie verändert)."""
    db = sqlite3.connect(f"file:{JOURNAL.as_posix()}?mode=ro", uri=True)
    try:
        posten = ("FROM kapitalmassnahmen_posten p JOIN kapitalmassnahmen k ON k.beleg_id=p.beleg_id AND k.buch=p.buch "
                  "WHERE p.buch=? AND k.status='gebucht'")
        zeilen = db.execute("SELECT ticker, SUM(s) FROM (SELECT ticker, richtung * stueck AS s FROM ausfuehrungen WHERE buch=? "
                            f"UNION ALL SELECT p.ticker, p.stueck {posten} AND p.ticker IS NOT NULL) GROUP BY ticker", (buch, buch))
        return {t: s for t, s in zeilen if abs(s) > 1e-9}
    finally:
        db.close()


def konfig_fuer(stichtag: str, bewertung: bool) -> dict:
    k = copy.deepcopy(lade_konfiguration("fundamental"))
    k["piotroski_eq_offer"]["splitbereinigt_ab"] = stichtag
    k["marktwert_korrektur"]["ab"] = stichtag
    k["bewertung_korrektur"]["ab"] = stichtag if bewertung else "2100-01-01"
    return k


UNIVERSUM_STAND = PROJEKT_WURZEL / "daten/betrieb/probe/bewertung_referenz/lauf/betrieb/cache/universum/sp500.parquet"


def universum_stand(*args, **kwargs):
    import json

    import pyarrow.parquet as pq

    tabelle = pq.read_table(UNIVERSUM_STAND)
    meta = json.loads(tabelle.schema.metadata[b"tradingbot"])
    return tabelle.to_pandas(), meta


def rechnen(stichtag: str, bewertung: bool) -> pd.DataFrame:
    from tradingbot.engines.fundamental import aktuell

    with mock.patch.object(aktuell, "lade_konfiguration", lambda name: konfig_fuer(stichtag, bewertung) if name == "fundamental"
                           else lade_konfiguration(name)), \
         mock.patch.object(aktuell, "lade_universum", universum_stand):
        b, _, _ = aktuell.bewertung_am(pd.Timestamp(stichtag), aktualisieren=False)
    return b


def auswahl_je_buch(bewertung: pd.DataFrame, buch: str, bestand: dict[str, float]) -> pd.DataFrame:
    from tradingbot.engines.fundamental.aktuell import rangliste
    from tradingbot.engines.fundamental.schatten import auswahl

    sp = lade_konfiguration("fundamental")["schattenportfolio"]
    rl = rangliste(bewertung, BUECHER[buch])
    kurs = dict(zip(bewertung["symbol"], bewertung["schluss_usd"]))
    werte = pd.Series({t: s * kurs[t] for t, s in bestand.items() if t in kurs}, dtype=float)
    gewichte = werte / werte.sum() * len(werte) / int(sp["titel"]) if len(werte) else werte   # Näherung: Kasse ≈ freie Plätze
    ziel, protokoll = auswahl(rl, gewichte, titel=int(sp["titel"]), puffer=int(sp["puffer_rang"]),
                              max_je_branche=int(float(sp["max_branchenanteil"]) * int(sp["titel"])),
                              band=tuple(float(x) for x in sp["drift_band"]))
    zeilen = []
    for p in protokoll:
        zeilen.append({"ticker": p["ticker"], "aktion": p["aktion"], "grund": p.get("grund"), "rang": p.get("rang")})
    t = pd.DataFrame(zeilen)
    t["ziel"] = t["ticker"].map(lambda x: ziel.get(x))
    return t.assign(im_ziel=lambda d: d["ticker"].map(lambda x: x in ziel and (pd.isna(ziel[x]) or ziel[x] > 0)))


def main(argv=None) -> dict:
    from tradingbot.backtest.tresor import betriebsmodus
    from tradingbot.daten import schicht as sch

    a = argparse.ArgumentParser()
    a.add_argument("--stichtag", default="2026-12-07", help="letzter Tag mit vollständigen Kursen im Betriebs-Cache")
    arg = a.parse_args(argv)
    ergebnis = {"stichtag": arg.stichtag}
    with ExitStack() as stapel:
        stapel.enter_context(sch.probe_schicht(SCHICHT, leeren=True))
        stapel.enter_context(betriebsmodus("Probe: Datenkorrektur Bewertung, Auswahlvergleich 04.01.2027 (nur Schicht)"))
        ergebnis["ohne"] = rechnen(arg.stichtag, bewertung=False)
        ergebnis["mit"] = rechnen(arg.stichtag, bewertung=True)
        for buch in BUECHER:
            bestand = bestand_lesend(buch)
            ergebnis[f"bestand_{buch}"] = bestand
            ergebnis[f"auswahl_{buch}_ohne"] = auswahl_je_buch(ergebnis["ohne"], buch, bestand)
            ergebnis[f"auswahl_{buch}_mit"] = auswahl_je_buch(ergebnis["mit"], buch, bestand)
    ergebnis["universum"] = str(UNIVERSUM_STAND.relative_to(PROJEKT_WURZEL))
    with open(SCHICHT / "ergebnis.pkl", "wb") as f:
        pickle.dump(ergebnis, f)
    for buch in BUECHER:
        o, m = ergebnis[f"auswahl_{buch}_ohne"], ergebnis[f"auswahl_{buch}_mit"]
        zo, zm = set(o.loc[o["im_ziel"], "ticker"]), set(m.loc[m["im_ziel"], "ticker"])
        print(f"{buch}: Ziel ohne {len(zo)}, mit {len(zm)}; nur ohne {sorted(zo - zm)}; nur mit {sorted(zm - zo)}")
    return ergebnis


if __name__ == "__main__":
    main()
