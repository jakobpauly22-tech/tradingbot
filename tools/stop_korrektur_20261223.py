r"""Journal-Korrektur: Stops und gebuchte Eröffnungen von IUSA.DE und EUNN.DE (Freigabe des Vorgehens Jakob 23.12.2026).

Befund: Yahoo lieferte am 22.12.2026 unter dem Datum 21.12. Eröffnung, Hoch und Tief des 22.12. (docs/BETRIEB.md, „Falsch
beschriftete Yahoo-Werte“). Daraus entstanden im Buch crossover die Stops der Käufe vom 21.12. und die gebuchten Eröffnungen.

Korrektur: Stop = Eröffnung am Kauftag − 2 · ATR am Signaltag, Eröffnung nach der neuen Reihenfolge (`kursluecken.eroeffnung`: Yahoo,
sonst Ablage der Zweitquelle, sonst vorläufig der Ausführungskurs). Die gebuchte Eröffnung wird ersetzt oder geleert. Der Stop bleibt
als vorläufig vermerkt, damit ein besserer Wert ihn einmal ersetzt. Je Titel ein Ereignis „korrektur“ mit altem und neuem Wert.
Abbruch, wenn etwas anders ist als im Befund oder ein Schluss seit dem Kauf auf oder unter dem neuen Stop lag. Kein Abruf.

  .venv\Scripts\python tools\stop_korrektur_20261223.py            auf einer Kopie des Journals zeigen (ändert nichts)
  .venv\Scripts\python tools\stop_korrektur_20261223.py --buchen   Sicherung, dann Korrektur im echten Journal
"""
import argparse
import copy
import sqlite3
import sys
import tempfile
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from tradingbot.backtest.tresor import betriebsmodus
from tradingbot.betrieb import kursluecken
from tradingbot.betrieb.journal import Journal
from tradingbot.betrieb.kalender import fehlende_handelstage, letzte_abgeschlossene_sitzung
from tradingbot.betrieb.speicher import betriebspfad
from tradingbot.betrieb.sperre import laufsperre
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration

BUCH, KAUFTAG = "crossover", "2026-12-21"
FALSCHE_EROEFFNUNG = {"IUSA.DE": 68.2040023803711, "EUNN.DE": 72.68000030517578}      # Yahoo-Werte des 22.12.
GRUND = "Yahoo-Werte des 22.12.2026 standen unter dem 21.12.2026; Korrektur 23.12.2026"


def kursreihe(ticker: str) -> pd.DataFrame:
    """Kursreihe des Betriebs mit geprüften Vermerken, ohne Abruf."""
    from tradingbot.daten.kurse import BEREICH, kurscache, vermerke_pruefen

    k, meta = kurscache().lesen(BEREICH, ticker)
    k.attrs["ohne_schluss"] = vermerke_pruefen(ticker, dict(meta.get("ohne_schluss") or {}), meta.get("abgerufen_um"))[0]
    k.attrs["nachgetragen"] = dict(meta.get("nachgetragen") or {})
    return k


def plan(journal, reihe, faktor: float, bis) -> tuple[list[dict], list[str]]:
    """(Korrektur je Titel, Fehler). Ändert nichts."""
    aus, fehler, zustand = [], [], journal.zustand(BUCH)
    for t, falsch in FALSCHE_EROEFFNUNG.items():
        a = [dict(z) for z in journal.db.execute("SELECT exec_id, preis, eroeffnung FROM ausfuehrungen WHERE buch=? AND ticker=? AND richtung>0 "
                                                 "AND zeit>=? AND zeit<?", (BUCH, t, KAUFTAG, KAUFTAG + "T99"))]
        p = ((zustand.get("nach") or {}).get("positionen") or {}).get(t)
        if len(a) != 1 or p is None or p.get("kauf_tag") != KAUFTAG or journal.bestand(BUCH).get(t, 0) <= 0:
            fehler.append(f"{t}: Kauf oder Position vom {KAUFTAG} nicht wie im Befund")
            continue
        abstand = faktor * float(p["atr_signal"])
        if abs(p["stop"] - (falsch - abstand)) > 1e-6 or a[0]["eroeffnung"] is None or abs(a[0]["eroeffnung"] - falsch) > 1e-6:
            fehler.append(f"{t}: Stop {p['stop']:.4f} oder gebuchte Eröffnung {a[0]['eroeffnung']} beruht nicht auf dem falschen Wert (schon korrigiert?)")
            continue
        k = reihe(t)
        o = kursluecken.eroeffnung(k, KAUFTAG, t)
        basis, quelle = (float(o), o.quelle) if o is not None else (float(a[0]["preis"]), kursluecken.AUSFUEHRUNG)
        neu = basis - abstand
        schluesse = k.loc[k.index > pd.Timestamp(KAUFTAG), "close"]
        if (gerissen := schluesse[schluesse <= neu]).size:
            fehler.append(f"{t}: Schluss vom {gerissen.index[0]:%d.%m.%Y} ({gerissen.iloc[0]:.2f} €) liegt nicht über dem neuen Stop {neu:.2f} €, "
                          "ein Ausstieg entstünde rückwirkend")
        aus.append({"ticker": t, "exec_id": a[0]["exec_id"], "preis": a[0]["preis"], "falsch": falsch, "o": None if o is None else float(o),
                    "basis": basis, "quelle": quelle, "alt": p["stop"], "neu": neu, "schluesse": schluesse,
                    "ohne_schluss": fehlende_handelstage(k.index, t, KAUFTAG, bis)})
    return aus, fehler


def anwenden(journal, korrekturen: list[dict]) -> None:
    zustand = copy.deepcopy(journal.zustand(BUCH))
    for x in korrekturen:
        for teil in ("vor", "nach"):                         # „vor“ gilt bei einem zweiten Lauf am selben Signaltag
            p = ((zustand.get(teil) or {}).get("positionen") or {}).get(x["ticker"])
            if p is not None and p.get("kauf_tag") == KAUFTAG:
                p["stop"] = x["neu"]
                if x["quelle"] != kursluecken.YAHOO:
                    zustand[teil].setdefault("stops_vorlaeufig", {})[x["ticker"]] = {"kauf_tag": KAUFTAG, "preis": x["basis"], "quelle": x["quelle"]}
    journal.zustand_speichern(BUCH, zustand)
    for x in korrekturen:
        journal.eroeffnung_setzen(x["exec_id"], x["o"], None if x["quelle"] in (kursluecken.YAHOO, kursluecken.AUSFUEHRUNG) else x["quelle"])
        journal.ereignis("korrektur", "; ".join(zeilen(x)) + f". Grund: {GRUND}", BUCH)


def zeilen(x: dict) -> list[str]:
    abw = lambda o: f"{x['preis'] / o - 1:+.2%}"  # noqa: E731
    return [f"{x['ticker']}: Stop {x['alt']:.4f} € → {x['neu']:.4f} € ({x['quelle']}, Basis {x['basis']:.4f} €, vorläufig)",
            f"gebuchte Eröffnung {x['falsch']:.4f} → {'leer' if x['o'] is None else format(x['o'], '.4f')}, Abweichung der Ausführung {abw(x['falsch'])} → "
            + ("unbekannt" if x["o"] is None else abw(x["o"]))]


def main(argv=None) -> int:
    load_dotenv(PROJEKT_WURZEL / ".env")
    a = argparse.ArgumentParser()
    a.add_argument("--buchen", action="store_true")
    arg = a.parse_args(argv)
    faktor = float(lade_konfiguration("technik")["satellite"]["stop_atr_faktor"])
    with betriebsmodus("Korrektur der Stops IUSA/EUNN 23.12.2026" + ("" if arg.buchen else ", Kopie")):
        with laufsperre(betriebspfad("tageslauf.sperre"), zweck="Journal-Korrektur"), tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as ordner:
            datei = betriebspfad("journal.sqlite")
            if not arg.buchen:
                quelle, kopie = sqlite3.connect(f"file:{datei}?mode=ro", uri=True), sqlite3.connect(Path(ordner) / "journal.sqlite")
                quelle.backup(kopie)
                quelle.close(), kopie.close()
                datei = Path(ordner) / "journal.sqlite"
            j = Journal(datei)
            try:
                korrekturen, fehler = plan(j, kursreihe, faktor, letzte_abgeschlossene_sitzung("xetra", pd.Timestamp.now(tz="Europe/Berlin").to_pydatetime()))
                for x in korrekturen:
                    print("\n  ".join(zeilen(x)))
                    print("  Schlüsse seit dem Kauf: " + (", ".join(f"{t:%d.%m.} {s:.2f} €" for t, s in x["schluesse"].items()) or "keine")
                          + "; ohne Schluss: " + (", ".join(f"{d:%d.%m.}" for d in x["ohne_schluss"]) or "keiner"))
                if fehler:
                    print("ABBRUCH, nichts geändert:\n  " + "\n  ".join(fehler))
                    return 1
                if arg.buchen:
                    print(f"gesichert vorher: {j.sichern(None).name}")
                anwenden(j, korrekturen)
                nach = j.zustand(BUCH)["nach"]
                print(("Gebucht" if arg.buchen else "Auf der Kopie gebucht, das echte Journal ist unverändert") + ": "
                      + ", ".join(f"{x['ticker']} {nach['positionen'][x['ticker']]['stop']:.4f} €" for x in korrekturen))
            finally:
                j.schliessen()
    return 0


if __name__ == "__main__":
    sys.exit(main())
