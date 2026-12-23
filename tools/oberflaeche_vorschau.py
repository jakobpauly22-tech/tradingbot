r"""Vorschau der neuen Oberfläche (Jakob 23.12.2026, docs/OBERFLAECHE.md). Sendet nie.

Zeigt die Daten der letzten Probe und dazu erfundene Vorschläge. Das Journal ist eine Kopie der Probe-Kopie in einem eigenen,
vorübergehenden Ordner. Es gibt keinen Zugriff auf Gateway und Sendeweg: Beides ist hier durch Attrappen ersetzt.

  Oberflaeche_Vorschau.bat                                         Fenster, Zustand oben im Band wählbar
  .venv\Scripts\python tools\oberflaeche_vorschau.py --bilder      Bilder aller Seiten und Zustände ohne Fenster nach
                                                                   daten/betrieb/probe/oberflaeche/
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from tradingbot import meldung as mld
from tradingbot.betrieb.buecher import BuchVorschlag, details_text, kennzahlen_fundamental
from tradingbot.betrieb.journal import Journal
from tradingbot.betrieb.tageslauf import Laufergebnis
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration
from tradingbot.oberflaeche import cashflow as cf, nachrichten as na, offizielle_meldungen as om, steuerung as st
from tradingbot.risiko.manager import OrderVorschlag, Urteil

PROBE = PROJEKT_WURZEL / "daten" / "betrieb" / "probe"
ZIEL = PROBE / "oberflaeche"
ZUSTAENDE = {"freigabebereit": "Freigabebereit", "gesperrt": "Gesperrt", "keine": "Keine Vorschläge", "gesendet": "Gesendet",
             "gestoppt": "Gestoppter Lauf", "umschichtung": "Umschichtung steht aus"}
FREI = {"verbunden": True, "konto": "DU…", "schreiben": True, "grund": "Vorschau"}
READ_ONLY = {**FREI, "schreiben": False}


class KeineProbe(RuntimeError):
    """Es fehlt eine Probe, deren Daten die Vorschau zeigen kann."""


def meldung(text: str) -> None:
    """Meldungsfenster: Die .bat startet ohne Konsole, eine Ausgabe sähe niemand."""
    import tkinter as tk
    from tkinter import messagebox
    w = tk.Tk()
    w.withdraw()
    messagebox.showerror("Vorschau", text)
    w.destroy()


# --- Daten der letzten Probe ----------------------------------------------------------------------------------------------------
def letzte_probe() -> tuple[Path, dict]:
    """(Journalkopie, Vergleichsstand) der letzten Probe, zu der beide noch da sind. Nur lesend."""
    for p in sorted((PROBE / "protokolle" / "stand").glob("*.json"), reverse=True):
        stand = json.loads(p.read_text(encoding="utf-8"))
        kopien = sorted(PROBE.glob(f"kopie_{p.stem[:15]}*.sqlite"))       # gleiche Minute, die Kopie entsteht kurz nach dem Beginn
        if kopien:
            return kopien[-1], stand
    raise KeineProbe("Es gibt noch keine Probe, die die Vorschau zeigen kann. Bitte zuerst Tageslauf_Probe_neu.bat starten.")


def _kursreihe(ticker: str) -> pd.Series | None:
    for wurzel in (PROBE / "cache" / "betrieb" / "cache" / "kurse", PROJEKT_WURZEL / "daten" / "betrieb" / "cache" / "kurse"):
        for p in wurzel.glob(f"{ticker}*.parquet"):
            df = pd.read_parquet(p)
            df = df.set_index("datum") if "datum" in df.columns else df
            return df["close"].dropna().sort_index()
    return None


def ergebnis(stand: dict, jetzt: datetime) -> Laufergebnis:
    erg = Laufergebnis(jetzt)
    erg.xetra, erg.nyse, erg.fx, erg.abgleich = date.fromisoformat(stand["xetra"]), date.fromisoformat(stand["nyse"]), dict(stand["fx"]), "ok"
    for buch, b in stand["buecher"].items():
        erg.kurse_eur |= {t: p["kurs_eur"] for t, p in b["positionen"].items() if p["kurs_eur"] is not None}
        if b["buchwert"] is not None:
            erg.buchwerte[buch] = b["buchwert"]
    erg.spyi = _kursreihe("SPYI.DE")
    arten = {mld.OK: mld.ok, mld.HINWEIS: mld.hinweis, mld.FEHLER: mld.fehler, mld.INFO: mld.info}
    erg.meldungen = [arten.get(m[0], mld.info)(m[1]) for m in stand["meldungen"]]
    erg.kurse = [m[1].split(" – ")[0] for m in stand["meldungen"] if m[1].startswith("Kurslücke")][:2]
    return erg


# --- Erfundene Vorschläge ----------------------------------------------------------------------------------------------------------
def _technik(nr, buch, ticker, stueck, kurs, s50, s200, mom, stop, wert, tag):
    v = OrderVorschlag(f"vorschau-{nr}", pd.Timestamp(tag), buch, ticker, 1, stueck, kurs, "etf", limit=round(kurs * 1.02, 2), stop=stop,
                       these="Erfundener Vorschlag für die Vorschau.")
    bv = BuchVorschlag(v, "EUR", round(kurs * 1.02, 2), "SMA50 über SMA200, Kurs über beiden.")
    bv.daten = {"typ": "technik", "kurs": kurs, "sma50": s50, "sma200": s200, "abstand": s50 / s200 - 1, "mom": mom, "stop": stop,
                "max_verlust": stueck * (kurs - stop), "max_verlust_anteil": stueck * (kurs - stop) / wert}
    bv.details = details_text([], [f"Nach dem Kauf stecken {100 * stueck * v.limit / wert:.1f} % des Buchs in diesem Markt".replace(".", ",")],
                              "der Schluss unter dem Stop liegt oder das Signal erlischt (SMA50 unter SMA200).")
    return bv, Urteil(True, [])


# Erfundene Firmenwerte, Aufbau wie in betrieb/buecher.py (kennzahlen_fundamental): (Buch, Ticker, Stück, Kurs USD, Rang,
# Werte der Firma, Branchenmedian, „Was dagegen spricht“). Die Filter zeigen Grün, Gelb, Rot und „nicht berechenbar“. Rot ist hier
# Altman Z'' ohne zweites Warnsignal: Das ist nur eine Warnung, die Firma bleibt kaufbar.
def _werte(gesamt, qualitaet, bewertung, accruals, kgv, ebit_ev, mrd, sic, piotroski, altman, variante, zone, beneish) -> dict:
    return {"gesamt": gesamt, "qualitaet": qualitaet, "bewertung": bewertung, "accruals": accruals, "ep": 1 / kgv, "ebit_ev": ebit_ev,
            "marktwert_usd": mrd * 1e9, "sic": sic, "piotroski_filter": piotroski, "altman": altman, "altman_variante": variante,
            "altman_zone": zone, "beneish": beneish}


FUNDAMENTAL = (
    ("fundamental_b", "MSFT", 1, 430.0, 8, _werte(0.81, 0.90, 0.72, -0.031, 31.4, 0.039, 3200.0, 7372, 8, 5.14, "Z''", "sicher", -2.41),
     {"accruals": -0.018, "ep": 1 / 24.9, "ebit_ev": 0.046}, ["Die Aktie ist teurer als die meisten der Branche"]),
    ("fundamental_a", "KO", 6, 64.0, 14, _werte(0.77, 0.68, 0.86, 0.012, 21.8, 0.058, 275.0, 2086, 5, 2.41, "Z", "grau", None),
     {"accruals": -0.009, "ep": 1 / 23.5, "ebit_ev": 0.051}, ["Der Gewinn liegt über dem Geld aus dem Tagesgeschäft"]),
    ("fundamental_b", "MCD", 1, 290.0, 17, _werte(0.74, 0.79, 0.69, -0.022, 25.1, 0.049, 208.0, 5812, 7, 0.84, "Z''", "gefahr", -2.66),
     {"accruals": -0.028, "ep": 1 / 22.0, "ebit_ev": 0.055}, ["Warnhinweis: Altman Z'' 0,84 in der Gefahrenzone"]),
)


def vorschlaege(erg: Laufergebnis, *, viele: bool = False) -> list:
    tag, wert = erg.xetra, erg.buchwerte.get("crossover") or 10_000.0
    k = erg.kurse_eur.get("IUSA.DE", 68.0)
    aus = [_technik(1, "crossover", "SXR1.DE", 9, 186.40, 183.20, 176.90, 0.112, 180.10, wert, tag),
           _technik(2, "crossover", "EUNM.DE", 12, 52.30, 51.10, 48.70, 0.164, 49.90, wert, tag)]
    v = OrderVorschlag("vorschau-3", pd.Timestamp(tag), "momentum", "IUSA.DE", -1, 27, k, "etf", these="Erfundener Vorschlag für die Vorschau.")
    bv = BuchVorschlag(v, "EUR", None, "Stop gerissen.")
    bv.daten = {"typ": "technik", "aktion": "verkauf", "ausstieg": "stop", "grund": "Stop", "regel": "momentum", "ausloese_tag": str(tag), "nachgeholt": False,
                "kurs": k, "sma50": k * 1.03, "sma200": k * 0.995, "abstand": 0.035, "mom": 0.153, "stop_kurs": k * 1.016, "schluss_ausloese": k}
    bv.details = details_text([], ["Auf Jahressicht ist der Trend noch klar positiv"], "der Kurs bald wieder steigt.")
    aus.append((bv, Urteil(True, [])))
    v = OrderVorschlag("vorschau-4", pd.Timestamp(tag), "real", "SPYI.DE", 1, 1, erg.kurse_eur.get("SPYI.DE", 61.0), "etf", limit=round(erg.kurse_eur.get("SPYI.DE", 61.0) * 1.02, 2),
                       these="Erfundener Vorschlag für die Vorschau.")
    bv = BuchVorschlag(v, "EUR", v.limit, "Die Kasse reicht für ein weiteres Stück.")
    bv.details = details_text([], [], "sich das Ziel des Depots ändert.")
    aus.append((bv, Urteil(False, ["Gebühr über 1 % des Orderwerts"])))
    if viele:
        fx = erg.fx.get("USD", 1.07)
        for i, (buch, ticker, stueck, usd, rang, z, med, dagegen) in enumerate(FUNDAMENTAL):
            limit = round(usd * 1.02, 2)
            v = OrderVorschlag(f"vorschau-{5 + i}", pd.Timestamp(erg.nyse), buch, ticker, 1, stueck, usd / fx, "aktie", limit=limit / fx,
                               gebuehrenplan="USD", eur_kurs=fx, waehrung="USD", these="Erfundener Vorschlag für die Vorschau.")
            bv = BuchVorschlag(v, "USD", limit, f"Rang {rang} von 380.")
            bv.daten = kennzahlen_fundamental(z, pd.Series(med), "B" if buch == "fundamental_b" else "A", rang)
            bv.details = details_text([], dagegen, "der Rang unter 30 fällt.")
            aus.append((bv, Urteil(True, [])))
    return aus


class Protokollattrappe:
    """Wie Laufprotokoll, aber nur im Speicher: Die Vorschau schreibt kein Protokoll."""
    datei = Path("Vorschau.txt")

    def __init__(self, text: str):
        self._text, self._mehr = text, []

    def aktion(self, meldungen, schritt=None):
        self._mehr += [str(m) for m in meldungen]

    gesendet = aktion

    def senden_beginnt(self, ids):
        self._mehr.append(f"Vorschau: Freigabe von {len(ids)} Orders geübt")

    def probleme_abholen(self):
        return []

    def text(self):
        return "VORSCHAU, SENDET NIE\n\n" + self._text + ("\n\nIN DER VORSCHAU\n" + "\n".join(self._mehr) if self._mehr else "")


class Vorschau(st.Steuerung):
    """Steuerung mit Attrappen; der Zustand lässt sich im Band umschalten."""

    def __init__(self, ordner: Path, zustand: str, oeffner, **kw):
        self.ordner, self.quelle, self.nr = ordner, letzte_probe(), 0
        from tradingbot.betrieb.einspruch import Protokoll
        self.einspruchdatei = Protokoll(ordner / "einsprueche.jsonl")
        self.zustand = zustand
        erg, journal, gateway = self._szene(zustand)
        stamm = self.quelle[1]["protokoll"]
        text = (PROBE / "protokolle" / stamm).read_text(encoding="utf-8") if (PROBE / "protokolle" / stamm).exists() else ""
        betrieb = lade_konfiguration("betrieb")
        betrieb["buecher"] = {n: {**b, "senden_freigeschaltet": True} for n, b in betrieb["buecher"].items()}
        alt = self._frueherer_stand()
        super().__init__(erg, journal, betrieb, probe=False, vorschau=True, oeffner=oeffner, gateway=gateway, jetzt_fn=lambda: self.zeit, einspruch=self.einspruchdatei,
                         laufprotokoll=Protokollattrappe(text), cashflow=cf.laden(PROBE.parent / cf.DATEI),
                         nachrichten=na.laden(PROJEKT_WURZEL / lade_konfiguration("briefing")["ablage"]), offizielle=om.laden(PROBE.parent / om.DATEI), letzter_stand=alt, senden_fn=self._geuebt, status_fn=lambda: FREI,
                         bilanz_fn=lambda: {"text": "Noch zu wenige Fälle. Einen Vergleich gibt es ab 10 je Gruppe, getrennt nach Buch und Richtung.", "zeilen": []}, **kw)
        self.auftraege["vorschau"] = self._umschalten
        if zustand == "gesendet":
            self._gesendet_zeigen()

    def _frueherer_stand(self) -> dict | None:
        """Der letzte Stand vom Vortag oder früher, damit „Seit dem letzten Lauf“ etwas zeigt; sonst ein gekürzter Stand der Probe."""
        stand = json.loads(json.dumps(self.quelle[1]))
        for b in ("crossover", "momentum", "fundamental_b"):
            stand["buecher"][b]["ausfuehrungen"] = stand["buecher"][b]["ausfuehrungen"][:-2]
            stand["buecher"][b]["kassenbuchungen"] = stand["buecher"][b]["kassenbuchungen"][:-1]
        return stand

    def _szene(self, zustand: str):
        self.nr += 1
        ziel = self.ordner / f"journal_{self.nr}.sqlite"
        shutil.copy2(self.quelle[0], ziel)
        journal, erg = Journal(ziel), None
        stand = self.quelle[1]
        tag = date.fromisoformat(stand["xetra"])
        self.zeit = datetime(tag.year, tag.month, tag.day, 22, 10)
        if zustand == "umschichtung":
            self.zeit = datetime(2027, 1, 6, 21, 0)
        erg = ergebnis(stand, self.zeit)
        if zustand == "umschichtung":
            from tradingbot.betrieb import umschichtung as um
            erg.xetra, erg.nyse = date(2027, 1, 6), date(2027, 1, 5)
            erg.umschichtung = um.meldungen(journal, lade_konfiguration("betrieb"), self.zeit)
        if zustand == "gestoppt":
            erg.gestoppt, erg.abgleich = "Abgleich mit IBKR weicht ab: IUSA.DE, Bücher 61 Stück, IBKR 60 Stück (erfunden)", "gestoppt"
        elif zustand != "keine":
            erg.vorschlaege = vorschlaege(erg, viele=zustand in ("freigabebereit", "gesendet"))
            frist = self.zeit.replace(hour=23, minute=59, second=59)
            for bv, u in erg.vorschlaege:
                journal.vorschlag_speichern(bv.vorschlag, u, waehrung=bv.waehrung, freigabe_bis=frist.isoformat(), limit_order=bv.limit_order, jetzt=self.zeit)
        return erg, journal, READ_ONLY if zustand == "gesperrt" else FREI

    def _geuebt(self, ids, fortschritt) -> list[str]:
        """Attrappe des Sendewegs: ändert nur den Status in der Kopie. Die letzte Order bleibt mit Absicht unklar."""
        for i, vid in enumerate(ids):
            time.sleep(0.6 if self.fenster is not None and hasattr(self.fenster, "prozess") else 0.0)
            unklar = len(ids) > 1 and i == len(ids) - 1
            self.journal.status_setzen(vid, "unbestaetigt" if unklar else "gesendet", order_id=str(100 + i), jetzt=self.zeit)
            fortschritt()
        return ["Vorschau: nichts gesendet, nur geübt"]

    def _gesendet_zeigen(self) -> None:
        ids = [bv.vorschlag.id for bv, u in self.erg.vorschlaege if u.frei]
        r = self._pruefen({"ids": ids})
        self._nr += 1
        self._senden({"kennung": r["kennung"]})
        self.vorgang = self._ungesehen = None

    def _umschalten(self, inhalt: dict) -> dict:
        z = inhalt.get("zustand")
        if z not in ZUSTAENDE:
            raise ValueError("Diesen Zustand gibt es nicht.")
        self.journal.schliessen()
        self.zustand, self.ergebnis = z, None
        self.erg, self.journal, self.gateway = self._szene(z)
        self._tag = self.zeit.date()
        self.meldungen = [*self.erg.meldungen]
        if z == "gesendet":
            self._gesendet_zeigen()
        return {"ok": True, "text": f"Vorschau: {ZUSTAENDE[z]}"}

    def inhalt(self) -> dict:
        return {**super().inhalt(), "vorschau": {"zustand": self.zustand, "zustaende": list(ZUSTAENDE.items())}}


# --- Bilder ohne Fenster ------------------------------------------------------------------------------------------------------------------
GROESSEN = {"normal": (1360, 1500, 1.0), "1280x720": (1280, 720, 1.0), "150_prozent": (1280, 720, 1.5)}
LANG = {"lang": (1360, 3400, 1.0)}             # alles aufgeklappt


def bild(adresse: str, datei: Path, breite: int, hoehe: int, faktor: float) -> None:
    """Ein Bild mit unsichtbarem Edge in eigenem, leerem Profil. Bei 150 % bleibt die Fläche in Bildpunkten gleich groß."""
    from tradingbot.oberflaeche import edge

    profil = tempfile.mkdtemp(prefix="tradingbot_bild_")
    try:
        subprocess.run([str(edge.programm()), "--headless=new", "--disable-gpu", "--hide-scrollbars", *edge.SCHALTER, f"--user-data-dir={profil}",
                        f"--force-device-scale-factor={faktor:g}", f"--window-size={int(breite / faktor)},{int(hoehe / faktor)}", "--virtual-time-budget=4000",
                        f"--screenshot={datei}", adresse], timeout=60, capture_output=True, check=False)
    finally:
        shutil.rmtree(profil, ignore_errors=True)


class _Unsichtbar:
    def __init__(self, adresse):
        self.adresse = adresse

    def lebt(self):
        return True

    def schliessen(self):
        pass


def bilder(ordner: Path, nur: str = "", nur_seite: str = "") -> list[Path]:
    ZIEL.mkdir(parents=True, exist_ok=True)
    seiten = {"freigabebereit": ["buecher", "buch/crossover", "buch/fundamental_a", "vorschlaege", "vorschlaege/vorschau-3", "vorschlaege/vorschau-5", "vorschlaege/vorschau-6", "vorschlaege/vorschau-7", "freigeben", "protokoll", "buch/fundamental_a/offen", "vorschlaege/vorschau-5/offen", "vorschlaege/vorschau-6/offen", "vorschlaege/vorschau-7/offen"],
              "gesperrt": ["freigeben"], "keine": ["vorschlaege", "buecher"], "gesendet": ["freigeben"], "gestoppt": ["buecher", "freigeben"],
              "umschichtung": ["buecher", "buch/fundamental_a"]}
    aus = []
    for z, liste in seiten.items():
        if nur and nur not in z:
            continue
        s = Vorschau(ordner, z, _Unsichtbar)
        s.veroeffentlichen()

        def aufnehmen(auftrag, server=s.server, z=z):
            seite, (name, (b, h, f)) = auftrag
            datei = ZIEL / f"{z}_{seite.replace('/', '_')}_{name}.png"
            bild(server.neue_adresse() + "#" + seite, datei, b, h, f)
            return datei
        for seite in (x for x in liste if nur_seite in x):  # nacheinander: jede neue Adresse beendet die Sitzung davor
            for g in LANG.items() if seite.endswith("/offen") else GROESSEN.items():
                aus.append(aufnehmen((seite, g)))
        s.server.schliessen()
        s.journal.schliessen()
    return aus


def main() -> int:
    try:
        return _main()
    except Exception as f:  # noqa: BLE001 – nie stilles Ende
        text = str(f) if isinstance(f, KeineProbe) else f"Die Vorschau konnte nicht starten ({type(f).__name__}). Bitte Claude Code Bescheid geben."
        if "--bilder" in sys.argv:
            print(text)
            if not isinstance(f, KeineProbe):
                raise
        else:
            meldung(text)
        return 1


def _main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--bilder", action="store_true", help="Bilder ohne sichtbares Fenster schreiben")
    a.add_argument("--nur", default="", help="mit --bilder: nur diesen Zustand")
    a.add_argument("--seite", default="", help="mit --bilder: nur Seiten, deren Adresse diesen Text enthält")
    a.add_argument("--zustand", choices=ZUSTAENDE, default="freigabebereit")
    arg = a.parse_args()
    klingel = ZIEL / "vorschau.oeffnen"
    with tempfile.TemporaryDirectory(prefix="tradingbot_vorschau_", ignore_cleanup_errors=True) as t:
        if arg.bilder:
            for p in bilder(Path(t), arg.nur, arg.seite):
                print(p.name, p.stat().st_size if p.exists() else "FEHLT")
            return 0
        from tradingbot.betrieb.sperre import LaufGesperrt, laufsperre
        from tradingbot.oberflaeche.edge import Fenster

        ZIEL.mkdir(parents=True, exist_ok=True)
        try:
            with laufsperre(ZIEL / "vorschau.sperre", zweck="Vorschau"):
                s = Vorschau(Path(t), arg.zustand, Fenster, klingel=klingel)
                ergebnis_ = s.laufen()
                s.journal.schliessen()
        except LaufGesperrt:                               # zweiter Doppelklick: dasselbe Fenster wieder öffnen
            st.anklingeln(klingel)
            return 0
        if ergebnis_ == st.RUECKFALL:
            meldung("Das Fenster hat sich nicht geöffnet. Im echten Lauf übernimmt jetzt die bisherige Oberfläche.")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
