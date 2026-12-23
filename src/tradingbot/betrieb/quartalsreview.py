"""Quartals-Review je Buch und über alle Bücher (docs/BETRIEB.md, Abschnitt „Quartals-Review“, Q1 bis Q7, eingefroren am
15.12.2026 in Commit f7789e0; Sitzung 1: Kern mit Tests, noch ohne Tageslauf, Werkzeug und Telegram).

Das Review **urteilt nicht**: keine Ampeln, keine Schwellen, keine Wirkung auf Vorschläge, Freigaben, Risk-Manager oder
Journal. Es liest nur:
- das Journal (`journal.sqlite`, nur lesend über SQLite `mode=ro`, nie über `Journal`, das beim Öffnen Spalten ergänzt),
- `risiko/uebersicht.parquet` und `stress.parquet`,
- den Kurs-Cache des Betriebs (`daten/betrieb/cache/kurse`, ohne Übernahme, ohne Nachladen),
- die fest benannten Referenzläufe unter `daten/backtests/` (Q4) und für den Referenzlauf des Buchs real SPYI.DE aus dem
  Entwicklungs-Kurscache, hart begrenzt auf den Tag vor der Tresorgrenze (Q4, Tabelle der Referenzläufe).

Abschneideregel (Q1 mit Nachtrag Jakob 16.12.2026): ein Schnitt für alles am Stichtag S. Kosten, Umschlag, Orders,
Ereignisse, VaR-Kontrolle und TWR zählen bis einschließlich S; alles danach gehört ins nächste Quartal, dessen Flüsse am
Tag nach dem S des Vorquartals beginnen. Maßgeblicher Tag je Quelle wie in Q1 (Kosten nach Ausführungstag, Orders und
Verfallquote nach Signaltag mit dem Status zum Zeitpunkt des Reviews). Fehlt ein Wert, steht „fehlt (Grund)“; nichts
wird geschätzt, aufgefüllt oder nachgeladen.

Benchmark-Kurse (Nachtrag 16.12.2026): letzter Schlusskurs an der eigenen Börse bis einschließlich des benötigten Tags
(wie die Bewertung der Xetra-Positionen im Buchwert; S kann der 31.12. sein, NYSE offen, Xetra zu); der verwendete Tag
steht im Manifest. „fehlt“ nur, wenn es bis dahin gar keinen Kurs gibt.

Zwilling (Nachtrag 16.12.2026, wie umgesetzt): Gebühr aus dem Anteil des jeweiligen ETF, auf den gehandelten Betrag
(Fixpunkt über fünf Durchgänge), Startwert = Startkapital vor Gebühren.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import sqlite3
import stat
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from tradingbot import meldung as mld
from tradingbot.betrieb.kalender import ist_handelstag
from tradingbot.kennzahlen.performance import HANDELSTAGE, max_drawdown, zeitgewichtete_rendite

ERSTE_FASSUNG = "erste Fassung"
DATEIEN = ("review.md", "kennzahlen.csv", "manifest.json")
XETRA_PLAETZE = ("IBIS", "IBIS2")            # broker/ibkr.py: XETRA_AKTIE, XETRA_ETF
MIN_RENDITEN_VOLA = 60
STATUS = ("ausgefuehrt", "verfallen", "abgelaufen", "abgelehnt", "veto", "ersetzt")

# Q3: Benchmarks je Buch
BENCHMARKS = {
    "real": ["SPYI.DE"], "regime": ["SPYI.DE"],
    "fundamental_a": ["SPYI.DE", "IUSA.DE"], "fundamental_b": ["SPYI.DE", "IUSA.DE"],
    "crossover": ["zwilling"], "momentum": ["zwilling"],
}
AUSSCHUETTEND = {"IUSA.DE"}                  # Ausschüttung am Ex-Tag zum Schluss wieder angelegt (Q3)

# Q4: Referenzläufe (fest, nur abgelegte Dateien)
REFERENZLAEUFE = {
    "real": {"lauf": "20261116T100519_phase2_gesamtdepot", "werte": "werte_realbuch.csv", "trades": "trades_realbuch.csv",
             "benchmarks": {"SPYI.DE": {"entwicklung": "SPYI.DE"}}},
    "fundamental_a": {"lauf": "20261202T105807_fundamental_schatten_c3", "wertreihen": "wertreihen.csv",
                      "spalte": "Schattenportfolio nach Kosten, vor Steuern", "trades": "trades_vor_steuern.csv",   # Nachtrag 16.12.
                      "benchmarks": {"SPYI.DE": {"spalte": "MSCI ACWI IMI (SPYI.DE)"},
                                     "IUSA.DE": {"spalte": "S&P 500 (SXR8.DE)",
                                                 "hinweis": "Lauf hat SXR8 (thesaurierend) statt IUSA"}}},
    "crossover": {"lauf": "20261116T111112_technik_crossover", "werte": "technik_crossover/werte.csv",
                  "trades": "technik_crossover/trades.csv",
                  "benchmarks": {"zwilling": {"lauf": "20261116T111254_technik_buy_and_hold", "werte": "buy_and_hold/werte.csv"}},
                  "hinweis": "Lauf mit 1.250 €, Betrieb 10.000 €: Kostenquote nur bedingt vergleichbar (Mindestgebühr)"},
    "momentum": {"lauf": "20261116T111139_technik_momentum", "werte": "technik_momentum/werte.csv",
                 "trades": "technik_momentum/trades.csv",
                 "benchmarks": {"zwilling": {"lauf": "20261116T111254_technik_buy_and_hold", "werte": "buy_and_hold/werte.csv"}},
                 "hinweis": "Lauf mit 1.250 €, Betrieb 10.000 €: Kostenquote nur bedingt vergleichbar (Mindestgebühr)"},
    "regime": {"lauf": "20261116T100449_regime_V1", "werte": "regime_V1/werte.csv", "trades": "regime_V1/trades.csv",
               "benchmarks": {"SPYI.DE": {"werte": "benchmark_regime_V1/werte.csv"}}},
}
OHNE_REFERENZ = {"fundamental_b": "kein Referenzlauf (keine Variante „nur Qualität“ auf 2016–2024, docs/FUNDAMENTAL.md, "
                                  "Entscheidung 3); nur Zählung"}


class Fehlt(Exception):
    """Ein Wert lässt sich nicht aus den Quellen bestimmen; `grund` steht im Bericht als „fehlt (Grund)“."""


class ReviewVorhanden(FileExistsError):
    """Für das Quartal liegt im Zielordner schon ein Review; es wird nie überschrieben."""


# --- Quartal ------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Quartal:
    jahr: int
    nr: int
    bis: date | None = None                  # nur Probe (--quartalsende-simulieren): Quartal endet an diesem Tag

    @classmethod
    def aus_text(cls, text: str) -> "Quartal":
        m = re.fullmatch(r"(\d{4})q([1-4])", str(text).strip().lower())
        if not m:
            raise ValueError(f"Quartal „{text}“ nicht lesbar (Form JJJJqN, z. B. 2026q4)")
        return cls(int(m.group(1)), int(m.group(2)))

    @property
    def beginn(self) -> date:
        return date(self.jahr, 3 * self.nr - 2, 1)

    @property
    def ende(self) -> date:
        return self.bis or (pd.Timestamp(self.beginn) + pd.offsets.QuarterEnd(0)).date()

    @property
    def kalenderende(self) -> date:
        return (pd.Timestamp(self.beginn) + pd.offsets.QuarterEnd(0)).date()

    @classmethod
    def von_tag(cls, tag: date) -> "Quartal":
        return cls(tag.year, (tag.month - 1) // 3 + 1)

    def folgequartal(self) -> "Quartal":
        return Quartal(self.jahr + (self.nr == 4), self.nr % 4 + 1)

    def vorquartal(self) -> "Quartal":
        return Quartal(self.jahr - (self.nr == 1), (self.nr - 2) % 4 + 1)

    def schluessel(self) -> tuple[int, int]:
        return (self.jahr, self.nr)

    @property
    def vorquartalsende(self) -> date:
        return self.beginn - timedelta(days=1)

    @property
    def kurz(self) -> str:
        return f"{self.jahr}q{self.nr}"

    @property
    def name(self) -> str:
        return f"Q{self.nr}/{self.jahr}" + (f" (simuliert bis {self.bis:%d.%m.%Y})" if self.bis else "")


def xetra_tage(von: date, bis: date) -> list[date]:
    """Xetra-Handelstage von `von` bis `bis` einschließlich (betrieb/kalender.py)."""
    tage, d = [], von
    while d <= bis:
        if ist_handelstag("xetra", d):
            tage.append(d)
        d += timedelta(days=1)
    return tage


def erster_xetra_tag(jahr: int, quartal: int) -> date:
    d = date(jahr, 3 * quartal - 2, 1)
    while not ist_handelstag("xetra", d):
        d += timedelta(days=1)
    return d


# --- Quellen und Lesen ----------------------------------------------------------------------------------------------
@dataclass
class Quellen:
    """Pfade der gelesenen Quellen (Q6). Sitzung 2 setzt sie im Tageslauf auf den Betriebsbereich."""
    journal: Path
    kurscache: Path                          # Wurzel des Betriebs-Kurscaches (darunter Bereich „kurse“)
    risiko_ordner: Path | None = None        # enthält uebersicht.parquet und stress.parquet
    referenzlaeufe: Path | None = None       # daten/backtests
    entwicklung_kurscache: Path | None = None   # Wurzel des Entwicklungs-Caches (nur SPYI.DE, Referenzlauf real)
    einsprueche: Path | None = None          # Einspruch-Protokoll (Nachtrag 22.12.2026)
    prognose_eingaenge: Path | None = None   # Prognose-Schnappschüsse (Universum für info_gleichgewichtung, Nachtrag 21.12.2026)


def sha256(pfad: Path) -> str:
    from tradingbot.betrieb.prognose_schnappschuss import sha256 as _sha

    return _sha(pfad)


class _Leser:
    """Liest Quellen nur und merkt sich die SHA-256 jeder gelesenen Datei (Manifest, Q7)."""

    def __init__(self, quellen: Quellen, bis: date, tresor_ab: date | None):
        self.q, self.bis, self.tresor_ab = quellen, pd.Timestamp(bis), tresor_ab
        self.gelesen: dict[str, str] = {}
        self._kurse: dict[tuple[str, str], pd.DataFrame | None] = {}

    def merke(self, pfad: Path):
        pfad = Path(pfad)
        if pfad.exists() and str(pfad) not in self.gelesen:
            self.gelesen[str(pfad)] = sha256(pfad)

    def journal(self) -> dict[str, pd.DataFrame]:
        datei = Path(self.q.journal)
        if not datei.exists():
            raise Fehlt(f"Journal {datei.name} nicht vorhanden")
        self.merke(datei)
        con = sqlite3.connect(datei.resolve().as_uri() + "?mode=ro", uri=True)
        try:
            tabellen = {}
            for t in ("buecher", "buchwerte", "ausfuehrungen", "tausche", "kassenbuchungen", "vorschlaege", "kapitalmassnahmen",
                      "ereignisse", "zustand"):
                try:
                    tabellen[t] = pd.read_sql_query(f"SELECT * FROM {t}", con)
                except Exception:  # noqa: BLE001 – ältere Journale ohne die Tabelle
                    tabellen[t] = pd.DataFrame()
            return tabellen
        finally:
            con.close()

    def _parquet(self, wurzel: Path, ticker: str) -> pd.DataFrame | None:
        from tradingbot.daten.cache import ParquetCache
        from tradingbot.daten.schicht import lesepfad

        cache = ParquetCache(wurzel)
        pfad = lesepfad(cache.pfad("kurse", ticker))
        if not pfad.exists():
            return None
        df, _ = cache.lesen("kurse", ticker)
        if df is None:
            return None
        self.merke(pfad)
        if "datum" in df.columns:
            df = df.set_index("datum")
        idx = pd.to_datetime(df.index)
        df.index = (idx.tz_convert(None) if idx.tz is not None else idx).normalize()
        return df.sort_index()

    def kurse(self, ticker: str) -> pd.DataFrame | None:
        """Kursreihe aus dem Betriebs-Kurscache, hart auf das Quartalsende abgeschnitten (Q1, Q3)."""
        schluessel = ("betrieb", ticker)
        if schluessel not in self._kurse:
            df = self._parquet(Path(self.q.kurscache), ticker)
            self._kurse[schluessel] = None if df is None else df[df.index <= self.bis]
        return self._kurse[schluessel]

    def kurse_entwicklung(self, ticker: str) -> pd.DataFrame | None:
        """Entwicklungs-Kurscache, hart bis zum Tag vor der Tresorgrenze (Referenzlauf real, Q4)."""
        if self.q.entwicklung_kurscache is None or self.tresor_ab is None:
            return None
        schluessel = ("entwicklung", ticker)
        if schluessel not in self._kurse:
            df = self._parquet(Path(self.q.entwicklung_kurscache), ticker)
            self._kurse[schluessel] = None if df is None else df[df.index < pd.Timestamp(self.tresor_ab)]
        return self._kurse[schluessel]

    def quartals_schnappschuss(self, q: "Quartal") -> tuple[str, pd.DataFrame] | None:
        """(Name, Bewertungstabelle) des Prognose-Schnappschusses am ersten Quartals-Stichtag im Quartal, Prüfsummen geprüft;
        None ohne Ordner oder Schnappschuss (Nachtrag 21.12.2026)."""
        from tradingbot.betrieb import prognose_schnappschuss as ps
        from tradingbot.daten.schicht import aktive_schicht, lesepfad, schreibpfad

        if self.q.prognose_eingaenge is None:
            return None
        basis = Path(self.q.prognose_eingaenge)
        orte = [basis] + ([schreibpfad(basis)] if aktive_schicht() is not None else [])
        namen = sorted({o.name for b in orte if b.exists() for o in b.iterdir() if o.is_dir() and len(o.name) == 10
                        and q.beginn.isoformat() <= o.name <= q.ende.isoformat()})
        for name in namen:
            ordner = lesepfad(basis / name)
            manifest, teile = ps.lesen(ordner)
            if not manifest.get("quartalsstichtag"):
                continue
            for d in [ps.MANIFEST, *manifest["dateien"]]:
                self.merke(ordner / d)
            return name, teile["bewertung.parquet"]
        return None

    def einsprueche(self) -> list[dict]:
        """Sätze des Einspruch-Protokolls (Prüfsummenkette geprüft); leer ohne Datei."""
        from tradingbot.betrieb.einspruch import Protokoll
        from tradingbot.daten.schicht import lesepfad

        if self.q.einsprueche is None:
            return []
        self.merke(lesepfad(Path(self.q.einsprueche)))
        return Protokoll(self.q.einsprueche).saetze()

    def risiko(self, name: str) -> pd.DataFrame | None:
        from tradingbot.daten.schicht import lesepfad

        if self.q.risiko_ordner is None:
            return None
        pfad = lesepfad(Path(self.q.risiko_ordner) / name)
        if not pfad.exists():
            return None
        self.merke(pfad)
        df = pd.read_parquet(pfad)
        return df[pd.to_datetime(df["tag"]) <= self.bis]

    def csv(self, pfad: Path) -> pd.DataFrame:
        if not pfad.exists():
            raise Fehlt(f"Datei {pfad.parent.name}/{pfad.name} des Referenzlaufs fehlt")
        self.merke(pfad)
        return pd.read_csv(pfad)

    def json(self, pfad: Path) -> dict:
        if not pfad.exists():
            raise Fehlt(f"Datei {pfad.parent.name}/{pfad.name} des Referenzlaufs fehlt")
        self.merke(pfad)
        return json.loads(pfad.read_text(encoding="utf-8"))


# --- Ergebnisse ---------------------------------------------------------------------------------------------------
@dataclass
class Zeile:
    buch: str
    kennzahl: str
    wert: float | None
    einheit: str
    quelle: str
    hinweis: str = ""


@dataclass
class BuchErgebnis:
    buch: str
    rolle: str
    art: str
    messbeginn: date | None = None
    startkapital: float | None = None
    beginn: date | None = None               # Beginn des Zeitraums: späterer von Quartalsbeginn und Messbeginn
    stichtag: date | None = None             # S: letzter Tag ≤ Quartalsende mit Buchwert
    rumpf: bool = False
    fehlt: str | None = None                 # Buch ohne Zeitraum (kein Messbeginn, Messbeginn nach Quartalsende)
    zeilen: list[Zeile] = field(default_factory=list)
    teilperioden: pd.DataFrame | None = None
    hinweise: list[str] = field(default_factory=list)
    fluss_von: date | None = None            # Flüsse (Kosten, Umschlag, Orders, Ereignisse) von … bis einschließlich S
    fluss_bis: date | None = None
    kurstage: dict[str, dict[str, str]] = field(default_factory=dict)   # Benchmark → angefragter Tag → verwendeter Schluss
    faelle: pd.DataFrame | None = None       # Whipsaw und Fehlausbruch seit Messbeginn (Nachtrag 22.12.2026)
    limitorders: pd.DataFrame | None = None  # Käufe mit Limit im Zeitraum (Nachtrag 22.12.2026, L1)
    einsprueche: pd.DataFrame | None = None  # Einspruch-Protokoll: Fälle seit Beginn; None ohne Einspruch (Nachtrag 22.12.2026)
    einspruch_fehler: str | None = None

    def add(self, kennzahl: str, wert, einheit: str, quelle: str, hinweis: str = ""):
        w = None if wert is None or (isinstance(wert, float) and not math.isfinite(wert)) else float(wert)
        self.zeilen.append(Zeile(self.buch, kennzahl, w, einheit, quelle, hinweis))

    def fehlt_zeile(self, kennzahl: str, einheit: str, quelle: str, grund: str):
        self.zeilen.append(Zeile(self.buch, kennzahl, None, einheit, quelle, f"fehlt ({grund})"))

    def wert(self, kennzahl: str) -> float | None:
        for z in self.zeilen:
            if z.kennzahl == kennzahl:
                return z.wert
        return None

    def zeile(self, kennzahl: str) -> Zeile | None:
        return next((z for z in self.zeilen if z.kennzahl == kennzahl), None)


@dataclass
class Review:
    quartal: Quartal
    erstellt: datetime
    buecher: dict[str, BuchErgebnis]
    gesamt: list[Zeile]
    gelesen: dict[str, str]
    git: dict
    fassung: int = 1
    grund: str = ERSTE_FASSUNG
    hinweise: list[str] = field(default_factory=list)
    pruefliste: list[dict] = field(default_factory=list)   # PROGNOSE.md Nachtrag 21.12.2026 (5): ungeprüfte Abspaltungen
    nicht_eingetragen: list[dict] = field(default_factory=list)   # Abspaltungen nicht gehaltener Titel ohne Eintrag (22.12.2026)


# --- Tage aus den Quellen (Q1) ----------------------------------------------------------------------------------------
def _ausfuehrungstag(zeit, ticker: str) -> date:
    from tradingbot.betrieb.tageslauf import _ausfuehrungstag as tag

    return tag(zeit, ticker)


def _tag_iso(text) -> date | None:
    if text is None or (isinstance(text, float) and math.isnan(text)) or str(text).strip() == "":
        return None
    return pd.Timestamp(str(text)[:10]).date()


def _im(tag: date | None, von: date, bis: date) -> bool:
    return tag is not None and von <= tag <= bis


# --- Zeitgewichtete Rendite (Q2) ----------------------------------------------------------------------------------
def einzahlungen(buecher: pd.DataFrame, buch: str) -> pd.Series:
    """E_t: Startkapital am Messbeginn; weitere, sobald das Journal sie führt (wie `betrieb/ansicht.einzahlungen`)."""
    z = buecher[buecher["buch"] == buch]
    if z.empty or not z.iloc[0]["messbeginn"]:
        return pd.Series(dtype=float)
    return pd.Series({pd.Timestamp(z.iloc[0]["messbeginn"]): float(z.iloc[0]["startkapital"])}, dtype=float)


def twr_reihe(werte: pd.Series, anker_tag, anker_wert: float, bis, einz: pd.Series,
              aus: pd.Series | None = None) -> tuple[pd.Series, pd.Series]:
    """Wertreihe ab dem Anker und TWR-Index (kennzahlen.performance.zeitgewichtete_rendite, Rechenweg wie
    `betrieb/ansicht.rendite_seit_messbeginn`).

    Formel: r_t = (V_t + A_t − E_t) / V_{t−1} − 1 über aufeinanderfolgende Tage mit Buchwert (eine Lücke ergibt ein r),
    Index_t = Π (1 + r_s). Anker: Startkapital am Messbeginn oder V am Stichtag des Vorquartals; Buchwerte danach bis
    einschließlich `bis`. Die Einzahlung am Ankertag ist der Startwert und zählt nicht als Zufluss.
    Quelle: docs/BETRIEB.md, Quartals-Review Q2; wissen/02 (Rendite und Risiko)."""
    a, b = pd.Timestamp(anker_tag), pd.Timestamp(bis)
    w = werte[(werte.index > a) & (werte.index <= b)]
    reihe = pd.concat([pd.Series({a: float(anker_wert)}), w.astype(float)]).sort_index()
    e = einz[(einz.index > a) & (einz.index <= b)] if len(einz) else pd.Series(dtype=float)
    au = aus[(aus.index > a) & (aus.index <= b)] if aus is not None and len(aus) else None
    return reihe, zeitgewichtete_rendite(reihe, e, au)


def teilperioden(reihe: pd.Series, index: pd.Series, einz: pd.Series) -> pd.DataFrame:
    """Zwischenwerte für die Handrechnung (Jakob): je Teilperiode von, V_von, bis, V_bis, E, A, r, Index und die Zahl der
    überbrückten Xetra-Handelstage ohne Buchwert."""
    zeilen = []
    for i in range(1, len(reihe)):
        von, bis = reihe.index[i - 1], reihe.index[i]
        e = float(einz.get(bis, 0.0)) if len(einz) else 0.0
        r = (float(reihe.iloc[i]) - e) / float(reihe.iloc[i - 1]) - 1
        luecke = len(xetra_tage(von.date() + timedelta(days=1), bis.date() - timedelta(days=1))) if bis > von else 0
        zeilen.append({"von": von.date(), "v_von": float(reihe.iloc[i - 1]), "bis": bis.date(), "v_bis": float(reihe.iloc[i]),
                       "e": e, "a": 0.0, "r": r, "index": float(index.iloc[i]), "luecke_handelstage": luecke})
    return pd.DataFrame(zeilen, columns=["von", "v_von", "bis", "v_bis", "e", "a", "r", "index", "luecke_handelstage"])


# --- Benchmarks (Q3) ----------------------------------------------------------------------------------------------
def _schluss(kurse: pd.DataFrame | None, ticker: str, tag, verwendet: dict | None = None) -> float:
    """Letzter gültiger Schlusskurs an der eigenen Börse bis einschließlich `tag` (Nachtrag Jakob 16.12.2026). Der
    verwendete Tag wird in `verwendet[tag]` vermerkt (Manifest). Fehlt, wenn es bis `tag` keinen Kurs gibt."""
    t = pd.Timestamp(tag)
    if kurse is None or not len(kurse):
        raise Fehlt(f"keine Kurse für {ticker} im Kurs-Cache")
    c = kurse.loc[:t, "close"]
    c = c[np.isfinite(c.to_numpy(dtype=float)) & (c.to_numpy(dtype=float) > 0)]
    if not len(c):
        raise Fehlt(f"kein Schlusskurs {ticker} bis {t:%d.%m.%Y} im Kurs-Cache")
    if verwendet is not None:
        verwendet[t] = c.index[-1]
    return float(c.iloc[-1])


def kauf_und_halten(kurse: pd.DataFrame | None, ticker: str, tage, einz: pd.Series, *, wiederanlage: bool,
                    verwendet: dict | None = None) -> pd.Series:
    """Benchmark Kauf und Halten wie `ansicht.rendite_spyi` (Q3): Kauf zum Schluss am Messbeginn, jede Einzahlung kauft zum
    Schluss ihres Tages, Bruchstücke, ohne Kosten. `wiederanlage` (ausschüttend, IUSA): Ausschüttung je Anteil am Ex-Tag
    (`dividende`) zum Schluss des Ex-Tags wieder angelegt, ohne Quellensteuer: n ← n · (1 + D / Schluss).
    Gibt den Wert an den Tagen `tage` und den Einzahlungstagen zurück; Kurs je Tag nach `_schluss` (letzter Schluss bis
    zum Tag, verwendeter Tag in `verwendet`)."""
    if not len(einz):
        raise Fehlt("kein Messbeginn")
    start = einz.index.min()
    tage = sorted({pd.Timestamp(t) for t in tage} | set(einz.index))
    ende = max(tage)
    ex: set[pd.Timestamp] = set()
    if wiederanlage and kurse is not None and "dividende" in kurse.columns:
        d = kurse[(kurse.index > start) & (kurse.index <= ende)]
        ex = set(d.index[d["dividende"].fillna(0.0) > 0])
    stueck, werte = 0.0, {}
    for t in sorted(set(tage) | ex):
        c = _schluss(kurse, ticker, t, verwendet if t in tage else None)
        if t in ex:
            stueck += stueck * float(kurse.loc[t, "dividende"]) / c
        stueck += float(einz.get(t, 0.0)) / c
        if t in tage:
            werte[t] = stueck * c
    return pd.Series(werte).sort_index()


def zwilling(kurse: dict[str, pd.DataFrame | None], tage, einz: pd.Series, kosten,
             verwendet: dict | None = None) -> tuple[pd.Series, dict]:
    """Buy-and-Hold-Zwilling der ETFs aus config/technik.yaml (Q3, Lehre aus Phase 2: Technik am Zwilling).

    Start zum Schluss am Messbeginn mit gleichen Gewichten, Rebalancing auf gleiche Gewichte zum Schluss des ersten
    Xetra-Handelstags jedes Quartals, Bruchstücke. Gebühr je Kauf und Verkauf nach dem Kostenmodell des Betriebs
    (`tageslauf.modellgebuehr_eur`); sie wird aus dem jeweiligen Anteil bezahlt: Ziel_i = (V − Σ Gebühr_j) / n, Gebühren
    aus |Ziel_i − Bestand_i| (Fixpunkt, fünf Durchgänge). Ausschüttungen (`dividende` am Ex-Tag) in die Kasse und beim
    nächsten Rebalancing angelegt. Weitere Einzahlungen sind noch nicht abgebildet (das Journal führt keine)."""
    from tradingbot.betrieb.tageslauf import modellgebuehr_eur

    if not len(einz):
        raise Fehlt("kein Messbeginn")
    if len(einz) > 1:
        raise Fehlt("weitere Einzahlungen im Zwilling noch nicht abgebildet")
    if not kurse:
        raise Fehlt("ETF-Liste des Zwillings leer")
    start, kapital = einz.index.min(), float(einz.iloc[0])
    tage = sorted({pd.Timestamp(t) for t in tage})
    ende = max(tage)
    rebal, q = [], pd.Period(start, "Q") + 1
    while True:
        d = pd.Timestamp(erster_xetra_tag(q.year, q.quarter))
        if d > ende:
            break
        rebal.append(d)
        q += 1
    ex: dict[pd.Timestamp, list[str]] = {}
    for t, k in kurse.items():
        if k is not None and "dividende" in k.columns:
            d = k[(k.index > start) & (k.index <= ende)]
            for x in d.index[d["dividende"].fillna(0.0) > 0]:
                ex.setdefault(x, []).append(t)
    n = len(kurse)
    stueck = {t: 0.0 for t in kurse}
    kasse, gebuehren, werte = kapital, 0.0, {}

    def umschichten(schluss: dict[str, float]):
        nonlocal kasse, gebuehren
        brutto = kasse + sum(stueck[t] * schluss[t] for t in kurse)
        ziel = {t: brutto / n for t in kurse}
        geb = {t: 0.0 for t in kurse}
        for _ in range(5):
            geb = {}
            for t in kurse:
                handel = abs(ziel[t] - stueck[t] * schluss[t])
                geb[t] = modellgebuehr_eur(kosten, t, "EUR", handel / schluss[t], handel, {}) if handel > 0.005 else 0.0
            ziel = {t: (brutto - sum(geb.values())) / n for t in kurse}
        for t in kurse:
            stueck[t] = ziel[t] / schluss[t]
        gebuehren += sum(geb.values())
        kasse = 0.0

    for t in sorted({start, *rebal, *tage, *ex}):
        for etf in ex.get(t, []):
            kasse += stueck[etf] * float(kurse[etf].loc[t, "dividende"])
        if t == start or t in rebal or t in tage:
            vt: dict = {}
            schluss = {e: _schluss(kurse[e], e, t, vt) for e in kurse}
            if verwendet is not None and t in tage:
                verwendet[t] = min(vt.values()) if vt else t     # frühester verwendeter Schlusstag der ETFs
            if t == start and t in tage:
                werte[t] = kapital               # Startwert vor Gebühren wie beim Buch: Startkapital am Messbeginn
                umschichten(schluss)
                continue
            if t == start or t in rebal:
                umschichten(schluss)
            if t in tage:
                werte[t] = kasse + sum(stueck[e] * schluss[e] for e in kurse)
    return pd.Series(werte).sort_index(), {"rebalancings": len(rebal), "gebuehren_eur": gebuehren}


# --- Referenzläufe (Q4) -------------------------------------------------------------------------------------------
@dataclass
class Referenz:
    werte: pd.Series
    einz: pd.Series
    aus: pd.Series
    trades: pd.DataFrame
    benchmarks: dict[str, tuple[pd.Series, pd.Series, pd.Series]]   # Name → (Werte, Einzahlungen, Auszahlungen)
    von: pd.Timestamp
    bis: pd.Timestamp
    hinweise: list[str] = field(default_factory=list)


def _werte_csv(df: pd.DataFrame) -> tuple[pd.Series, pd.Series, pd.Series]:
    idx = pd.to_datetime(df["datum"])
    werte = pd.Series(df["wert"].to_numpy(dtype=float), index=idx)
    einz = pd.Series(df["einzahlung"].to_numpy(dtype=float), index=idx) if "einzahlung" in df else pd.Series(0.0, index=idx)
    aus = pd.Series(df["steuer"].to_numpy(dtype=float), index=idx) if "steuer" in df else pd.Series(0.0, index=idx)
    return werte, einz, aus          # A_t = Steuerabfluss: TWR vor Steuern (kennzahlen.performance.zeitgewichtete_rendite)


def referenz_laden(leser: _Leser, buch: str) -> Referenz:
    if buch in OHNE_REFERENZ:
        raise Fehlt(OHNE_REFERENZ[buch])
    if buch not in REFERENZLAEUFE:
        raise Fehlt("kein Referenzlauf festgelegt")
    if leser.q.referenzlaeufe is None:
        raise Fehlt("Ordner der Referenzläufe nicht angegeben")
    r = REFERENZLAEUFE[buch]
    lauf = Path(leser.q.referenzlaeufe) / r["lauf"]
    if not lauf.exists():
        raise Fehlt(f"Referenzlauf {r['lauf']} nicht vorhanden")
    hinweise = [r["hinweis"]] if r.get("hinweis") else []
    if "wertreihen" in r:
        df = leser.csv(lauf / r["wertreihen"])
        idx = pd.to_datetime(df["datum"])
        werte = pd.Series(df[r["spalte"]].to_numpy(dtype=float), index=idx)
        einz, aus = pd.Series(0.0, index=idx), pd.Series(0.0, index=idx)
    else:
        werte, einz, aus = _werte_csv(leser.csv(lauf / r["werte"]))
    trades = leser.csv(lauf / r["trades"])
    trades["datum"] = pd.to_datetime(trades["datum"])
    if (lauf / "meta.json").exists():
        von, bis = (pd.Timestamp(x) for x in leser.json(lauf / "meta.json")["zeitraum"])
    else:
        k = leser.json(lauf / "konfig.json")
        von, bis = pd.Timestamp(k["von"]), pd.Timestamp(k["bis"])
    benchmarks = {}
    for name, b in r["benchmarks"].items():
        try:
            if "spalte" in b:
                df = leser.csv(lauf / r["wertreihen"])
                s = pd.Series(df[b["spalte"]].to_numpy(dtype=float), index=pd.to_datetime(df["datum"]))
                benchmarks[name] = (s, pd.Series(0.0, index=s.index), pd.Series(0.0, index=s.index))
            elif "entwicklung" in b:
                kurse = leser.kurse_entwicklung(b["entwicklung"])
                tage = [t for t in werte.index]
                ez = einz[einz > 0]
                ez = pd.concat([pd.Series({werte.index[0]: float(werte.iloc[0])}), ez[ez.index > werte.index[0]]])
                s = kauf_und_halten(kurse, b["entwicklung"], tage, ez, wiederanlage=False)
                benchmarks[name] = (s, ez.reindex(s.index).fillna(0.0), pd.Series(0.0, index=s.index))
            else:
                b_lauf = Path(leser.q.referenzlaeufe) / b.get("lauf", r["lauf"])
                benchmarks[name] = _werte_csv(leser.csv(b_lauf / b["werte"]))
        except Fehlt as f:
            hinweise.append(f"Benchmark {name} im Referenzlauf: fehlt ({f})")
        if b.get("hinweis"):
            hinweise.append(b["hinweis"])
    return Referenz(werte, einz, aus, trades, benchmarks, von, bis, hinweise)


def _fenster(ref: Referenz, *, rumpf_tage: int | None) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Fenster der Einordnung (Q4): alle Kalenderquartale im gewerteten Zeitraum des Laufs (Anker = letzter Tag des
    Vorquartals, im ersten Quartal der Starttag des Laufs); im Rumpfquartal Fenster mit `rumpf_tage` Xetra-Handelstagen
    (Tagen des Laufs), je ab dem ersten Handelstag jedes Quartals."""
    tage = ref.werte.index[(ref.werte.index >= ref.von) & (ref.werte.index <= ref.bis)]
    if not len(tage):
        return []
    fenster = []
    for q in pd.period_range(tage[0], tage[-1], freq="Q"):
        qb, qe = q.start_time.normalize(), q.end_time.normalize()
        im_q = tage[(tage >= qb) & (tage <= qe)]
        if not len(im_q) or pd.Timestamp(erster_xetra_tag(q.year, q.quarter)) < ref.von:
            continue                                         # Lauf beginnt erst im Quartal: kein volles Fenster
        if rumpf_tage is None:
            if pd.Timestamp(xetra_tage(qb.date(), qe.date())[-1]) > ref.bis:   # Quartal im Lauf nicht vollständig
                continue
            vor = tage[tage < qb]
            fenster.append((vor[-1] if len(vor) else im_q[0], im_q[-1]))
        else:
            i0 = tage.get_loc(im_q[0])
            if i0 + rumpf_tage - 1 < len(tage):
                fenster.append((tage[i0], tage[i0 + rumpf_tage - 1]))
    return fenster


def _twr_zwischen(werte: pd.Series, einz: pd.Series, aus: pd.Series, d0, d1) -> float:
    s = werte[(werte.index >= d0) & (werte.index <= d1)]
    if len(s) < 2 or s.index[0] != d0 or s.index[-1] != d1:
        return float("nan")
    return float(zeitgewichtete_rendite(s, einz.reindex(s.index).fillna(0.0), aus.reindex(s.index).fillna(0.0)).iloc[-1] - 1)


def fensterwerte(ref: Referenz, fenster, *, rumpf: bool) -> pd.DataFrame:
    """Je Fenster dieselben Formeln wie Q2: TWR-Differenz zum Benchmark (pp), Umschlag = min(Σ Käufe, Σ Verkäufe) / V̄
    (Kurswert ohne Gebühren), Kostenquote = Σ Gebühren / V̄. Trades im Fenster (d0, d1]; V̄ über die Tage im Zeitraum
    (Rumpf: [d0, d1] wie Messbeginn bis S; volles Quartal: (d0, d1])."""
    zeilen = []
    for d0, d1 in fenster:
        twr = _twr_zwischen(ref.werte, ref.einz, ref.aus, d0, d1)
        w = ref.werte[((ref.werte.index >= d0) if rumpf else (ref.werte.index > d0)) & (ref.werte.index <= d1)]
        vq = float(w.mean()) if len(w) else float("nan")
        t = ref.trades[(ref.trades["datum"] > d0) & (ref.trades["datum"] <= d1)]
        kauf = float(t.loc[t["richtung"] > 0, "kurswert"].sum())
        verkauf = float(t.loc[t["richtung"] < 0, "kurswert"].sum())
        z = {"von": d0, "bis": d1, "twr": twr, "umschlag": min(kauf, verkauf) / vq if vq > 0 else float("nan"),
             "kostenquote": float(t["gebuehr"].sum()) / vq if vq > 0 else float("nan")}
        for name, (bw, be, ba) in ref.benchmarks.items():
            z[f"diff:{name}"] = (twr - _twr_zwischen(bw, be, ba, d0, d1)) * 100
        zeilen.append(z)
    return pd.DataFrame(zeilen)


def perzentil(werte: pd.Series, ist: float) -> tuple[float, int]:
    """Anteil der Fenster mit Wert ≤ Ist (Q4); Fenster ohne Wert zählen nicht."""
    w = pd.Series(werte, dtype=float).dropna()
    return (float((w <= ist).mean()) if len(w) else float("nan")), int(len(w))


# --- Je Buch ------------------------------------------------------------------------------------------------------
QUELLE_BW, QUELLE_A, QUELLE_T, QUELLE_K = "buchwerte", "ausfuehrungen", "tausche", "kassenbuchungen"


def _buch_review(buch: str, bk: dict, q: Quartal, j: dict[str, pd.DataFrame], leser: _Leser, *, kosten, etfs: list[str],
                 risiko: pd.DataFrame | None, stress: pd.DataFrame | None, mit_teilperioden: bool) -> BuchErgebnis:
    erg = BuchErgebnis(buch, str(bk.get("rolle") or "Rolle unbekannt"), str(bk.get("art") or ""))
    zb = j["buecher"][j["buecher"]["buch"] == buch] if len(j["buecher"]) else pd.DataFrame()
    if zb.empty:
        erg.fehlt = "Buch nicht im Journal"
        return erg
    erg.startkapital = float(zb.iloc[0]["startkapital"])
    mb = _tag_iso(zb.iloc[0]["messbeginn"])
    if mb is None:
        erg.fehlt = "kein Messbeginn"
        return erg
    erg.messbeginn = mb
    if mb > q.ende:
        erg.fehlt = f"Messbeginn {mb:%d.%m.%Y} nach dem Quartalsende"
        return erg
    erg.rumpf = mb >= q.beginn
    erg.beginn = max(mb, q.beginn)
    qe = q.ende

    bw = j["buchwerte"]
    bw = bw[bw["buch"] == buch] if len(bw) else bw
    werte_alle = pd.Series(bw["wert"].to_numpy(dtype=float), index=pd.to_datetime(bw["tag"])).sort_index() if len(bw) \
        else pd.Series(dtype=float)
    nach = werte_alle[werte_alle.index > pd.Timestamp(qe)]
    if len(nach):
        erg.hinweise.append(f"{len(nach)} Buchwerte nach dem Quartalsende nicht berücksichtigt")
    werte = werte_alle[werte_alle.index <= pd.Timestamp(qe)]
    im_zeitraum = werte[werte.index >= pd.Timestamp(erg.beginn)]
    erg.stichtag = im_zeitraum.index.max().date() if len(im_zeitraum) else None
    einz = einzahlungen(j["buecher"], buch)
    # Ein Schnitt für alles (Nachtrag 16.12.2026): Flüsse bis einschließlich S, ab dem Tag nach dem S des Vorquartals
    vor_s = werte[werte.index <= pd.Timestamp(q.vorquartalsende)]
    erg.fluss_von = erg.beginn if erg.rumpf or not len(vor_s) else (vor_s.index.max() + pd.Timedelta(days=1)).date()
    erg.fluss_bis = erg.stichtag or qe
    if erg.stichtag is None:
        erg.hinweise.append("kein Buchwert im Zeitraum: Flüsse bis zum Quartalsende gezählt")
    fv, fb = erg.fluss_von, erg.fluss_bis

    # TWR Zeitraum und seit Messbeginn, Drawdown, Volatilität, V̄
    index = None
    try:
        if erg.stichtag is None:
            raise Fehlt("kein Buchwert im Zeitraum")
        if erg.rumpf:
            anker_tag, anker_wert = pd.Timestamp(mb), erg.startkapital
        else:
            vor = werte[werte.index <= pd.Timestamp(q.vorquartalsende)]
            if not len(vor):
                raise Fehlt(f"kein Buchwert am Stichtag des Vorquartals (bis {q.vorquartalsende:%d.%m.%Y})")
            anker_tag, anker_wert = vor.index.max(), float(vor.iloc[-1])
        reihe, index = twr_reihe(werte, anker_tag, anker_wert, erg.stichtag, einz)
        erg.add("twr_zeitraum", float(index.iloc[-1] - 1), "Anteil", QUELLE_BW,
                f"{anker_tag:%d.%m.%Y} bis {erg.stichtag:%d.%m.%Y}, {len(reihe) - 1} Teilperioden, nicht annualisiert")
        if mit_teilperioden:
            erg.teilperioden = teilperioden(reihe, index, einz[(einz.index > anker_tag)] if len(einz) else einz)
        _, idx_mb = twr_reihe(werte, pd.Timestamp(mb), erg.startkapital, erg.stichtag, einz)
        erg.add("twr_seit_messbeginn", float(idx_mb.iloc[-1] - 1), "Anteil", QUELLE_BW,
                f"{mb:%d.%m.%Y} bis {erg.stichtag:%d.%m.%Y}, nicht annualisiert")
        erg.add("max_drawdown", max_drawdown(index)["max_drawdown"], "Anteil", QUELLE_BW, "TWR-Index im Zeitraum")
        r = index.pct_change().dropna()
        if len(r) >= MIN_RENDITEN_VOLA:
            erg.add("volatilitaet", float(r.std(ddof=1) * math.sqrt(HANDELSTAGE)), "Anteil", QUELLE_BW, f"{len(r)} Tagesrenditen, × √252")
        else:
            erg.add("volatilitaet", None, "Anteil", QUELLE_BW, f"zu kurz ({len(r)} Tagesrenditen, ab {MIN_RENDITEN_VOLA})")
    except Fehlt as f:
        for k in ("twr_zeitraum", "twr_seit_messbeginn", "max_drawdown", "volatilitaet"):
            erg.fehlt_zeile(k, "Anteil", QUELLE_BW, str(f))
    vq = float(im_zeitraum[im_zeitraum.index <= pd.Timestamp(erg.stichtag)].mean()) if erg.stichtag else None
    if vq:
        erg.add("mittlerer_buchwert", vq, "EUR", QUELLE_BW, f"Mittel über {len(im_zeitraum)} Tage mit Buchwert")
    else:
        erg.fehlt_zeile("mittlerer_buchwert", "EUR", QUELLE_BW, "kein Buchwert im Zeitraum")

    # Benchmarks (Q3)
    for bm in BENCHMARKS.get(buch, []):
        name = "Zwilling (11 ETFs)" if bm == "zwilling" else bm
        try:
            if index is None:
                raise Fehlt("TWR des Buchs fehlt")
            tage = [anker_tag, pd.Timestamp(erg.stichtag)]
            verwendet: dict = {}
            if bm == "zwilling":
                s, info = zwilling({e: leser.kurse(e) for e in etfs}, tage, einz, kosten, verwendet)
                quelle = "Betriebs-Kurscache, config/technik.yaml, Kostenmodell"
                zusatz = f", {info['rebalancings']} Rebalancings, Gebühren {info['gebuehren_eur']:.2f} €"
            else:
                s = kauf_und_halten(leser.kurse(bm), bm, tage, einz, wiederanlage=bm in AUSSCHUETTEND, verwendet=verwendet)
                quelle = "Betriebs-Kurscache"
                zusatz = ", Ausschüttungen wieder angelegt" if bm in AUSSCHUETTEND else ""
            erg.kurstage[bm] = {str(t.date()): str(v.date()) for t, v in sorted(verwendet.items())}
            frueher = [f"{t:%d.%m.} mit Schluss vom {v:%d.%m.}" for t, v in sorted(verwendet.items()) if v != t]
            if frueher:
                zusatz += "; " + ", ".join(frueher)
            s = s[(s.index >= anker_tag) & (s.index <= pd.Timestamp(erg.stichtag))]
            e = einz[(einz.index > anker_tag) & (einz.index <= pd.Timestamp(erg.stichtag))]
            twr_b = float(zeitgewichtete_rendite(s, e).iloc[-1] - 1)
            erg.add(f"benchmark_twr:{bm}", twr_b, "Anteil", quelle, f"{name}{zusatz}")
            erg.add(f"differenz:{bm}", (erg.wert("twr_zeitraum") - twr_b) * 100, "pp", quelle, f"TWR Buch − TWR {name}")
        except Fehlt as f:
            erg.fehlt_zeile(f"benchmark_twr:{bm}", "Anteil", "Betriebs-Kurscache", str(f))
            erg.fehlt_zeile(f"differenz:{bm}", "pp", "Betriebs-Kurscache", str(f))
    if buch not in BENCHMARKS:
        erg.fehlt_zeile("benchmark_twr", "Anteil", "Q3", "kein Benchmark festgelegt")
    if buch in GLEICHGEWICHT_BUECHER:                     # nur Information (Nachtrag 21.12.2026), in keiner Differenz
        _gleichgewicht_zeile(erg, leser, q, anker_tag if index is not None else None)

    # Kosten, Umschlag (Q2), Abweichungen (Q4)
    a = j["ausfuehrungen"]
    a = a[a["buch"] == buch].copy() if len(a) else a
    if len(a):
        a["tag"] = [_ausfuehrungstag(z, t) for z, t in zip(a["zeit"], a["ticker"])]
        a = a[[_im(t, fv, fb) for t in a["tag"]]]
    ta = j["tausche"]
    ta = ta[ta["buch"] == buch].copy() if len(ta) else ta
    if len(ta):
        ta = ta[[_im(_ausfuehrungstag(z, "EUR.DE"), fv, fb) for z in ta["zeit"]]]
    kb = j["kassenbuchungen"]
    kb = kb[kb["buch"] == buch].copy() if len(kb) else kb
    if len(kb):
        kb["tag"] = [_tag_iso(z) or _tag_iso(g) for z, g in zip(kb["zahltag"], kb["gebucht"])]
        kb = kb[[_im(t, fv, fb) for t in kb["tag"]]]
        spaet = kb[[(_tag_iso(g) or date.min) > qe for g in kb["gebucht"]]]
        if len(spaet):
            erg.hinweise.append(f"{len(spaet)} Flex-Belege mit Tag im Quartal nach Quartalsende gebucht (zählen mit): "
                                + ", ".join(f"{z['art']} {z['ticker'] or ''} {z['tag']:%d.%m.}".replace("  ", " ") for _, z in spaet.iterrows()))
    geb_a = float(a["gebuehr_eur"].sum()) if len(a) else 0.0
    geb_t = float(ta["gebuehr_eur"].fillna(0.0).sum()) if len(ta) else 0.0
    qst = -float(kb.loc[kb["art"] == "quellensteuer", "betrag_eur"].sum()) if len(kb) else 0.0
    angen = a[a["gebuehr_angenommen"].fillna(0).astype(int) == 1] if len(a) and "gebuehr_angenommen" in a else a.iloc[0:0]
    hinweis_angen = (f"davon {len(angen)} angenommen, nicht mit Flex abgeglichen ({float(angen['gebuehr_eur'].sum()):.2f} €)"
                     if len(angen) else "")
    erg.add("kosten_ausfuehrungen", geb_a, "EUR", QUELLE_A, hinweis_angen)
    erg.add("kosten_tausch", geb_t, "EUR", QUELLE_T)
    erg.add("kosten_quellensteuer", qst, "EUR", QUELLE_K)
    gesamt = geb_a + geb_t + qst
    erg.add("kosten_gesamt", gesamt, "EUR", f"{QUELLE_A}, {QUELLE_T}, {QUELLE_K}", hinweis_angen)
    for k, w in (("kostenquote_ausfuehrungen", geb_a), ("kostenquote_tausch", geb_t), ("kostenquote_quellensteuer", qst),
                 ("kostenquote", gesamt)):
        if vq:
            erg.add(k, w / vq, "Anteil", f"Kosten / {QUELLE_BW}", "in % von V̄")
        else:
            erg.fehlt_zeile(k, "Anteil", QUELLE_BW, "V̄ fehlt")
    kauf = float((a.loc[a["richtung"] > 0, "stueck"] * a.loc[a["richtung"] > 0, "preis_eur"]).sum()) if len(a) else 0.0
    verkauf = float((a.loc[a["richtung"] < 0, "stueck"] * a.loc[a["richtung"] < 0, "preis_eur"]).sum()) if len(a) else 0.0
    erg.add("summe_kaeufe", kauf, "EUR", QUELLE_A, "Stück × preis_eur, ohne Gebühren")
    erg.add("summe_verkaeufe", verkauf, "EUR", QUELLE_A, "Stück × preis_eur, ohne Gebühren")
    erg.add("ausfuehrungen", len(a), "Anzahl", QUELLE_A)
    if vq:
        erg.add("umschlag", min(kauf, verkauf) / vq, "Anteil", QUELLE_A,
                "min(Σ Käufe, Σ Verkäufe) / V̄ (SEC Form N-1A, Item 13; hier Tagesmittel)")
    else:
        erg.fehlt_zeile("umschlag", "Anteil", QUELLE_A, "V̄ fehlt")

    # Orders (Q2)
    v = j["vorschlaege"]
    v = v[(v["buch"] == buch)] if len(v) else v
    if len(v):
        v = v[[_im(_tag_iso(s), fv, fb) for s in v["signaltag"]]]
    zaehl = v["status"].value_counts().to_dict() if len(v) else {}
    for s in STATUS:
        erg.add(f"orders:{s}", int(zaehl.get(s, 0)), "Anzahl", "vorschlaege", "Signaltag im Zeitraum, Status beim Lauf")
    sonst = sum(n for s, n in zaehl.items() if s not in STATUS)
    erg.add("orders:sonstige", sonst, "Anzahl", "vorschlaege",
            ", ".join(f"{s} {n}" for s, n in sorted(zaehl.items()) if s not in STATUS))
    basis = zaehl.get("ausgefuehrt", 0) + zaehl.get("verfallen", 0)
    if basis:
        erg.add("verfallquote", zaehl.get("verfallen", 0) / basis, "Anteil", "vorschlaege", "verfallen / (ausgeführt + verfallen)")
    else:
        erg.fehlt_zeile("verfallquote", "Anteil", "vorschlaege", "keine ausgeführten oder verfallenen Orders")

    # VaR-Kontrolle, Klumpen, Stress (Q2)
    quelle_r = "risiko/uebersicht.parquet"
    if risiko is None:
        for k in ("var_ueberschreitungen", "var_tage_geprueft", "var_tage_ausgeschlossen", "groesste_position_anteil"):
            erg.fehlt_zeile(k, "Anzahl" if k.startswith("var") else "Anteil", quelle_r, "uebersicht.parquet nicht vorhanden")
    else:
        r = risiko[(risiko["buch"] == buch) & (risiko["art"] == "buch")]
        rt = pd.to_datetime(r["tag"]).dt.date
        kt = r[(r["kennzahl"] == "kontrolle_ueberschreitung") & rt.between(fv, fb)]
        erg.add("var_ueberschreitungen", int((kt["wert"] == 1).sum()), "Anzahl", quelle_r, "Verlust über VaR(1 Tag, 99 %) des Vortags")
        erg.add("var_tage_geprueft", int(kt["wert"].notna().sum()), "Anzahl", quelle_r)
        erg.add("var_tage_ausgeschlossen", int(kt["wert"].isna().sum()), "Anzahl", quelle_r)
        s_r = r[rt == erg.stichtag] if erg.stichtag else r.iloc[0:0]
        if not len(s_r):
            erg.fehlt_zeile("groesste_position_anteil", "Anteil", quelle_r,
                            f"keine Zeilen am Stichtag {erg.stichtag:%d.%m.%Y}" if erg.stichtag else "kein Stichtag")
        for _, z in s_r.iterrows():
            k = str(z["kennzahl"])
            if k in ("groesste_position_anteil", "kasse_anteil", "top5_anteil", "hhi", "effektive_titel") or k.startswith("anteil:"):
                erg.add(f"klumpen:{k}" if k.startswith("anteil:") else k, z["wert"], "Anzahl" if k in ("hhi", "effektive_titel") else "Anteil",
                        quelle_r, str(z["text"]) if isinstance(z["text"], str) else "")
    if stress is not None and erg.stichtag:
        s = stress[(stress["buch"] == buch) & (pd.to_datetime(stress["tag"]).dt.date == erg.stichtag)]
        for _, z in s.iterrows():
            erg.add(f"stress:{z['szenario']}:{z['sicht']}:{z['kennzahl']}", z["wert"], "EUR" if str(z["kennzahl"]).endswith("_eur") else "Anteil",
                    "risiko/stress.parquet", f"Status {z['status']}")
    elif stress is None:
        erg.fehlt_zeile("stress", "", "risiko/stress.parquet", "stress.parquet nicht vorhanden")

    # Limits und Abweichungen aus den Ereignissen
    ev = j["ereignisse"]
    ev = ev[(ev["buch"] == buch)] if len(ev) else ev
    if len(ev):
        ev = ev[[_im(_tag_iso(z), fv, fb) for z in ev["zeit"]]]
    def n_ev(art):
        return int((ev["art"] == art).sum()) if len(ev) else 0
    erg.add("limits:haette_gesperrt", n_ev("haette_gesperrt"), "Anzahl", "ereignisse")
    erg.add("limits:buchstopp", n_ev("buchstopp"), "Anzahl", "ereignisse")
    erg.add("abweichung:ausstieg_verpasst", n_ev("ausstieg_verpasst"), "Anzahl", "ereignisse")
    erg.add("abweichung:tagesorder_ueber_limit", n_ev("tagesorder_ueber_limit"), "Anzahl", "ereignisse")
    km = j["kapitalmassnahmen"]
    if len(km):
        km = km[(km["buch"] == buch) & (km["art"] == "abspaltung") & (km["status"] == "gebucht")]
        km = km[[_im(_tag_iso(t), fv, fb) for t in km["tag"]]]
    erg.add("abweichung:abspaltung", len(km), "Anzahl", "kapitalmassnahmen", "Art abspaltung, gebucht")
    erg.add("abweichung:verfallen", int(zaehl.get("verfallen", 0)), "Anzahl", "vorschlaege")
    de = a[a["ticker"].astype(str).str.endswith(".DE")] if len(a) else a
    if len(de) and "boerse" in de:
        ohne = int(de["boerse"].isna().sum())
        ausser = int((de["boerse"].notna() & ~de["boerse"].isin(XETRA_PLAETZE)).sum())
        plaetze = de.loc[de["boerse"].notna() & ~de["boerse"].isin(XETRA_PLAETZE), "boerse"].value_counts().to_dict()
        erg.add("abweichung:ausserhalb_xetra", ausser, "Anzahl", QUELLE_A,
                "Xetra-Titel nicht an IBIS/IBIS2" + (": " + ", ".join(f"{p} {n}" for p, n in plaetze.items()) if plaetze else "")
                + (f"; {ohne} ohne Platzangabe" if ohne else ""))
    else:
        erg.add("abweichung:ausserhalb_xetra", 0, "Anzahl", QUELLE_A, "keine Ausführungen in Xetra-Titeln")
    for richtung, name in ((1, "kauf"), (-1, "verkauf")):
        bp, ohne = [], 0
        for _, z in (a[a["richtung"] == richtung].iterrows() if len(a) else []):
            k = leser.kurse(str(z["ticker"]))
            t = pd.Timestamp(z["tag"])
            preis = z["preis"] if "preis" in z and z["preis"] is not None and np.isfinite(z["preis"]) else z["preis_eur"]
            if k is None or t not in k.index or "open" not in k or not np.isfinite(float(k.loc[t, "open"])) or float(k.loc[t, "open"]) <= 0:
                ohne += 1
                continue
            bp.append((float(preis) / float(k.loc[t, "open"]) - 1) * 1e4)
        hinweis = "(Preis / Eröffnung des Ausführungstags − 1) · 10.000, Handelswährung" + (f"; {ohne} ohne Vergleich" if ohne else "")
        if bp:
            erg.add(f"abweichung:eroeffnung_{name}_mittel", float(np.mean(bp)), "bp", f"{QUELLE_A}, Betriebs-Kurscache", hinweis)
            erg.add(f"abweichung:eroeffnung_{name}_median", float(np.median(bp)), "bp", f"{QUELLE_A}, Betriebs-Kurscache", hinweis)
        else:
            for m in ("mittel", "median"):
                erg.fehlt_zeile(f"abweichung:eroeffnung_{name}_{m}", "bp", f"{QUELLE_A}, Betriebs-Kurscache",
                                f"keine {'Käufe' if richtung > 0 else 'Verkäufe'} mit Eröffnung im Cache")
        erg.add(f"abweichung:eroeffnung_{name}_ohne_vergleich", ohne, "Anzahl", f"{QUELLE_A}, Betriebs-Kurscache")

    # Ausführung und Whipsaw, nur Information (Nachtrag 22.12.2026)
    _ausfuehrung_messung(erg, buch, j, leser)
    # Einspruch-Protokoll, nur Information (Nachtrag 22.12.2026)
    _einspruch_messung(erg, buch, j, leser)

    # Einordnung gegen den Referenzlauf (Q4)
    _einordnen(erg, leser, buch)
    return erg


# --- Ausführung und Whipsaw (Nachtrag 22.12.2026, W1–W3, L1, L2; nur Information) -------------------------------------
WHIPSAW_BUECHER = ("crossover", "momentum")
QUELLE_W = "ausfuehrungen, Betriebs-Kurscache"
MIN_FAELLE_VERGLEICH = 10
PRAEFIXE_AUSFUEHRUNG = ("whipsaw:", "fehlausbruch:", "limitorder:", "eroeffnung_tif:")


def _mittel(werte) -> float:
    w = pd.Series(werte, dtype=float).dropna()
    return float(w.mean()) if len(w) else float("nan")


def _median(werte) -> float:
    w = pd.Series(werte, dtype=float).dropna()
    return float(w.median()) if len(w) else float("nan")


def _orders_bis_s(erg: BuchErgebnis, buch: str, j: dict[str, pd.DataFrame], leser: _Leser) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(Ausführungen, Orders) des Buchs seit Messbeginn bis einschließlich S."""
    from tradingbot.betrieb import ausfuehrung_messung as am

    a = j["ausfuehrungen"]
    a = a[a["buch"] == buch].copy() if len(a) else a
    if len(a):
        a["tag"] = [_ausfuehrungstag(z, t) for z, t in zip(a["zeit"], a["ticker"])]
        a = a[[t <= erg.fluss_bis for t in a["tag"]]]
    return a, am.orders_aus_journal(a, leser.kurse)


PRAEFIX_EINSPRUCH = "einspruch:"
QUELLE_E = "einsprueche.jsonl, ausfuehrungen, Betriebs-Kurscache"
RICHTUNGEN = ((1, "kauf"), (-1, "verkauf"))


def _einspruch_messung(erg: BuchErgebnis, buch: str, j: dict[str, pd.DataFrame], leser: _Leser) -> None:
    """E4 bis E6: Gruppen je Richtung und Unterschied, je Zeitraum und seit Beginn. Ohne einen einzigen Einspruch keine Zeile;
    ein Fehler (z. B. gebrochene Prüfsummenkette) steht im Abschnitt und hält das Review nicht auf."""
    from tradingbot.betrieb import ausfuehrung_messung as am, einspruch as es

    try:
        saetze = leser.einsprueche()
        if not saetze:
            return
        a, orders = _orders_bis_s(erg, buch, j, leser)
        v = j["vorschlaege"]
        v = v[v["buch"] == buch] if len(v) else v
        d = es.auswerten(buch, saetze, v, a, orders, leser.kurse, erg.fluss_bis,
                         faelle=am.faelle(orders) if buch in WHIPSAW_BUECHER else None)
    except (OSError, ValueError, KeyError, RuntimeError) as f:
        erg.einspruch_fehler = f"{type(f).__name__}: {f}"
        return
    erg.einsprueche = d
    for suffix, von in (("", erg.fluss_von), (":gesamt", date(1900, 1, 1))):
        z = d[(pd.to_datetime(d["bis"]) >= pd.Timestamp(von)) & (pd.to_datetime(d["bis"]) <= pd.Timestamp(erg.fluss_bis))
              & (d["stand"] == es.BEWERTET)]
        for r, name in RICHTUNGEN:
            if not len(d[d["richtung"] == r]):
                continue
            mittel = {}
            for g in (es.G_EINSPRUCH, es.G_OHNE, es.G_NACHTRAEGLICH):
                x = z[(z["richtung"] == r) & (z["gruppe"] == g)]
                mittel[g] = (_mittel(x["wert_bp"]), len(x))
                kopf = f"{PRAEFIX_EINSPRUCH}{name}:{g}"
                erg.add(f"{kopf}:faelle{suffix}", len(x), "Anzahl", QUELLE_E, "bewertete Fälle")
                if len(x):
                    erg.add(f"{kopf}:summe{suffix}", float(x["wert"].sum()), "EUR", QUELLE_E, "positiv = Einspruch hätte Geld gespart")
                    erg.add(f"{kopf}:mittel{suffix}", mittel[g][0], "bp", QUELLE_E, "je Fall gleich gewichtet")
            (me, ne), (mo, no) = mittel[es.G_EINSPRUCH], mittel[es.G_OHNE]
            kopf, wenige = f"{PRAEFIX_EINSPRUCH}{name}:unterschied{suffix}", "; zu wenige Fälle" if min(ne, no) < MIN_FAELLE_VERGLEICH else ""
            if ne and no:
                erg.add(kopf, me - mo, "bp", QUELLE_E, f"Einspruch ({ne}) minus ohne Einspruch ({no}){wenige}")
            else:
                erg.fehlt_zeile(kopf, "bp", QUELLE_E, f"Einspruch {ne} Fälle, ohne Einspruch {no} Fälle{wenige}")
    for stand in (es.OFFEN, es.NICHT_BEWERTBAR, es.NICHT_AUSGEFUEHRT):
        x = d[(d["stand"] == stand) & (d["gruppe"] != es.G_OHNE)]
        erg.add(f"{PRAEFIX_EINSPRUCH}{stand.replace(' ', '_').replace('ü', 'ue')}:gesamt", len(x), "Anzahl", QUELLE_E, f"Einsprüche {stand}")


def _ausfuehrung_messung(erg: BuchErgebnis, buch: str, j: dict[str, pd.DataFrame], leser: _Leser) -> None:
    from tradingbot.betrieb import ausfuehrung_messung as am

    fv, fb = erg.fluss_von, erg.fluss_bis
    a, orders = _orders_bis_s(erg, buch, j, leser)
    v = j["vorschlaege"]
    v = v[v["buch"] == buch] if len(v) else v

    # L1 Limits: Käufe mit Limit, Signaltag im Zeitraum
    vz = v[[_im(_tag_iso(x), fv, fb) for x in v["signaltag"]]] if len(v) else v
    lk = am.limit_kaeufe(vz, orders, leser.kurse)
    erg.limitorders = lk
    if not len(lk):
        erg.add("limitorder:kaeufe", 0, "Anzahl", "vorschlaege", "keine Käufe mit Limit im Zeitraum (Signaltag)")
    else:
        gesendet = lk[lk["gesendet"]]
        n_aus = int((gesendet["status"] == "ausgefuehrt").sum())
        erg.add("limitorder:kaeufe", len(lk), "Anzahl", "vorschlaege", "Käufe mit Limit, Signaltag im Zeitraum")
        erg.add("limitorder:gesendet", len(gesendet), "Anzahl", "vorschlaege", "ausgeführt, verfallen oder abgelehnt")
        for st in am.GESENDET:
            erg.add(f"limitorder:{st}", int((gesendet["status"] == st).sum()), "Anzahl", "vorschlaege")
        erg.add("limitorder:nicht_gesendet", int((lk["status"] == "abgelaufen").sum()), "Anzahl", "vorschlaege", "abgelaufen")
        erg.add("limitorder:unterwegs", int((lk["status"] == "gesendet").sum()), "Anzahl", "vorschlaege", "beim Review noch offen")
        if len(gesendet):
            erg.add("limitorder:ausfuehrungsquote", n_aus / len(gesendet), "Anteil", "vorschlaege", "ausgeführt / gesendet")
        else:
            erg.fehlt_zeile("limitorder:ausfuehrungsquote", "Anteil", "vorschlaege", "keine gesendeten Käufe")
        aus = lk[lk["status"] == "ausgefuehrt"]
        for k, spalte, text in (("abstand", "abstand_bp", "(Limit / Ausführungspreis − 1) · 10.000"),
                                ("puffer_genutzt", "puffer_bp", "(Ausführungspreis / Schluss Signaltag − 1) · 10.000; Aufschlag +2 % = 200 bp")):
            if aus[spalte].notna().any():
                erg.add(f"limitorder:{k}_bp_mittel", _mittel(aus[spalte]), "bp", QUELLE_W, text)
                erg.add(f"limitorder:{k}_bp_median", _median(aus[spalte]), "bp", QUELLE_W, text)
            else:
                erg.fehlt_zeile(f"limitorder:{k}_bp_mittel", "bp", QUELLE_W, "keine ausgeführten Käufe mit Kurs")
        ueber = gesendet["eroeffnung_ueber_limit"]
        erg.add("limitorder:eroeffnung_ueber_limit", int((ueber == True).sum()), "Anzahl", QUELLE_W,  # noqa: E712
                "Eröffnung am Ausführungs- bzw. Gültigkeitstag über dem Limit" +
                (f"; {int(ueber.isna().sum())} ohne Eröffnung im Cache" if ueber.isna().any() else ""))
        verf = lk[lk["status"] == "verfallen"]
        if len(verf):
            erg.add("limitorder:verfallen_tief_bp_mittel", _mittel(verf["tief_bp"]), "bp", QUELLE_W,
                    "(Tagestief / Limit − 1) · 10.000 am Gültigkeitstag; > 0: Limit nie erreicht")
            erg.add("limitorder:verfallen_schluss_bp_mittel", _mittel(verf["schluss_bp"]), "bp", QUELLE_W,
                    "(Schluss / Limit − 1) · 10.000 am Gültigkeitstag")

    # L2 Slippage gegen Eröffnung nach Gültigkeit, Ausführungstag im Zeitraum
    oz = orders[[fv <= pd.Timestamp(t).date() <= fb for t in orders["tag"]]] if len(orders) else orders
    g = am.eroeffnung_nach_gueltigkeit(oz, v)
    for richtung, name in ((1, "kauf"), (-1, "verkauf")):
        for tif in ("DAY", "OPG"):
            w = g.loc[(g["richtung"] == richtung) & (g["tif"] == tif), "bp"] if len(g) else pd.Series(dtype=float)
            erg.add(f"eroeffnung_tif:{name}_{tif.lower()}_anzahl", len(w), "Anzahl", QUELLE_W)
            if len(w):
                erg.add(f"eroeffnung_tif:{name}_{tif.lower()}_bp_mittel", float(w.mean()), "bp", QUELLE_W,
                        "(Preis / Eröffnung − 1) · 10.000 je Order, Handelswährung")

    if buch not in WHIPSAW_BUECHER:
        return
    # W1–W3 Whipsaw und Fehlausbruch
    f = am.faelle(orders, stichtag=fb)
    erg.faelle = pd.concat([f["whipsaw"], f["fehlausbruch"]], ignore_index=True)
    try:
        ref = referenz_laden(leser, buch)
        bf = am.faelle(am.orders_aus_backtest(ref.trades))
        rumpf_tage = len(xetra_tage(erg.beginn, erg.stichtag)) if erg.rumpf and erg.stichtag else None
        fenster = _fenster(ref, rumpf_tage=rumpf_tage)
        ref_text = f"Referenzlauf {REFERENZLAEUFE[buch]['lauf']} (1.250 €; Gebühren in bp nur bedingt vergleichbar)"
    except Fehlt as x:
        ref, bf, fenster, ref_text = None, None, [], f"Referenzlauf fehlt ({x})"
    for art, basis, rendite in (("whipsaw", "ausstiege", "verpasst"), ("fehlausbruch", "einstiege", "realisiert")):
        alle, basis_df = f[art], f[basis]
        for suffix, von in (("", fv), ("_seit_messbeginn", erg.messbeginn)):
            fz, bz = am.im_zeitraum(alle, "bis", von, fb), am.im_zeitraum(basis_df, "tag", von, fb)
            erg.add(f"{art}:faelle{suffix}", len(fz), "Anzahl", QUELLE_W, f"N = {am.N_HANDELSTAGE} Handelstage")
            erg.add(f"{art}:{basis}{suffix}", len(bz), "Anzahl", QUELLE_W)
            if len(bz):
                erg.add(f"{art}:quote{suffix}", len(fz) / len(bz), "Anteil", QUELLE_W, f"Fälle je {basis[:-1].capitalize()} (× 100 = je 100)")
            else:
                erg.fehlt_zeile(f"{art}:quote{suffix}", "Anteil", QUELLE_W, f"keine {basis.capitalize()}")
            erg.add(f"{art}:gebuehren_eur{suffix}", float(fz["gebuehren"].sum()) if len(fz) else 0.0, "EUR", QUELLE_W)
            erg.add(f"{art}:implizit_eur{suffix}", float(fz["implizit"].sum()) if len(fz) else 0.0, "EUR", QUELLE_W,
                    "Ausführung gegen Eröffnung" + (f"; {int(fz['ohne_eroeffnung'].sum())} Fälle ohne Eröffnung" if len(fz) and fz["ohne_eroeffnung"].any() else ""))
            erg.add(f"{art}:{rendite}_eur{suffix}", float(fz["rendite"].sum()) if len(fz) else 0.0, "EUR", QUELLE_W,
                    "Stück · (Eröffnung Wiedereinstieg − Eröffnung Ausstieg)" if art == "whipsaw" else "Σ Verkäufe − Σ Käufe zur Eröffnung")
            erg.add(f"{art}:kosten_eur{suffix}", float(fz["kosten"].sum()) if len(fz) else 0.0, "EUR", QUELLE_W, "positiv = Nachteil")
            if len(fz):
                erg.add(f"{art}:kosten_bp_mittel{suffix}", _mittel(fz["kosten_bp"]), "bp", QUELLE_W, "vom Kurswert des (Wieder-)Einstiegs")
        offen = f["offen_whipsaw" if art == "whipsaw" else "offen_fehlausbruch"]
        erg.add(f"{art}:offen", len(offen), "Anzahl", QUELLE_W, f"{'Ausstieg' if art == 'whipsaw' else 'Einstieg'} vor weniger als "
                f"{am.N_HANDELSTAGE} Handelstagen bis S, noch ohne Gegenstück")
        seit = int(erg.wert(f"{art}:faelle_seit_messbeginn") or 0)
        vermerk = "; zu wenige Fälle" if seit < MIN_FAELLE_VERGLEICH else ""
        if bf is None:
            erg.fehlt_zeile(f"{art}:backtest_quote", "Anteil", "Referenzlauf", ref_text)
            continue
        bfa = am.im_zeitraum(bf[art], "bis", ref.von, ref.bis)
        bba = am.im_zeitraum(bf[basis], "tag", ref.von, ref.bis)
        erg.add(f"{art}:backtest_faelle", len(bfa), "Anzahl", ref_text, f"{ref.von:%d.%m.%Y}–{ref.bis:%d.%m.%Y}")
        if len(bba):
            erg.add(f"{art}:backtest_quote", len(bfa) / len(bba), "Anteil", ref_text, f"Fälle je {basis[:-1].capitalize()}{vermerk}")
        if len(bfa):
            erg.add(f"{art}:backtest_kosten_bp_mittel", _mittel(bfa["kosten_bp"]), "bp", ref_text, vermerk.lstrip("; "))
        if fenster:
            p, n = perzentil(am.fenster_anzahl(bfa, fenster), float(erg.wert(f"{art}:faelle") or 0))
            erg.add(f"{art}:perzentil_faelle", p, "Anteil", ref_text,
                    f"{n} Fenster{' (Rumpf)' if rumpf_tage else ''}; Anteil mit Fallzahl ≤ Ist{vermerk}")
    a_tage = am.im_zeitraum(f["abstaende"], "tag", fv, fb)
    for name, lo, hi in (("bis_5", 0, 5), ("6_10", 6, 10), ("11_20", 11, 20), ("21_63_info", 21, am.INFO_BIS)):
        n = int(((a_tage["abstand"] >= lo) & (a_tage["abstand"] <= hi)).sum()) if len(a_tage) else 0
        erg.add(f"whipsaw:abstand_{name}", n, "Anzahl", QUELLE_W, "Handelstage zwischen Ausstieg und Wiedereinstieg im Zeitraum"
                + ("; nicht als Whipsaw gezählt" if lo > am.N_HANDELSTAGE else ""))


GLEICHGEWICHT_BUECHER = ("fundamental_a", "fundamental_b")


def _gleichgewicht_zeile(erg: BuchErgebnis, leser: _Leser, q: Quartal, anker_tag) -> None:
    """Zeile `info_gleichgewichtung` (docs/BETRIEB.md, Quartals-Review, Nachtrag 21.12.2026): Gleichgewichtung des
    ungefilterten Betriebsuniversums vom Anfang des Zeitraums bis S, ohne Kosten, in EUR, nur Information."""
    from tradingbot.engines.fundamental.gleichgewicht import gleichgewicht_zeitraum
    from tradingbot.konfiguration import lade_konfiguration
    from tradingbot.prognose.vorwaerts import vorheriger_nyse_tag

    kennzahl, quelle = "info_gleichgewichtung", "Prognose-Schnappschuss, Betriebs-Kurscache"
    try:
        if anker_tag is None or erg.stichtag is None:
            raise Fehlt("TWR des Buchs fehlt")
        gefunden = leser.quartals_schnappschuss(q)
        if gefunden is None:
            raise Fehlt("kein Prognose-Schnappschuss zum Quartals-Stichtag")
        name, bewertung = gefunden
        symbole = sorted({str(s) for s in bewertung["symbol"] if isinstance(s, str) and s})
        fx_ticker = lade_konfiguration("daten")["kurse"]["wechselkurse"].get("USD", "EURUSD=X")
        s_tag = pd.Timestamp(erg.stichtag)
        r, info = gleichgewicht_zeitraum({s: leser.kurse(s) for s in symbole}, leser.kurse(fx_ticker), anker_tag, s_tag,
                                         vorheriger_nyse_tag(s_tag + pd.Timedelta(days=1)))
        erg.add(kennzahl, r, "Anteil", quelle,
                f"Gleichgewichtung ungefiltertes Universum, nur Information: {info['verwendet']} von {info['titel']} Titeln "
                f"(Schnappschuss {name}; ausgelassen ohne Kurs am Anfang {len(info['ohne_kurs_am_anfang'])}, Kurs endet vor S "
                f"{len(info['kurs_endet_vor_s'])}), {pd.Timestamp(anker_tag):%d.%m.%Y} bis {s_tag:%d.%m.%Y}, ohne Kosten, EUR, "
                f"nicht annualisiert")
    except (Fehlt, ValueError) as f:
        erg.fehlt_zeile(kennzahl, "Anteil", quelle, str(f))


def _einordnen(erg: BuchErgebnis, leser: _Leser, buch: str):
    ist = {"umschlag": erg.wert("umschlag"), "kostenquote": erg.wert("kostenquote")}
    for bm in BENCHMARKS.get(buch, []):
        ist[f"diff:{bm}"] = erg.wert(f"differenz:{bm}")
    try:
        if erg.stichtag is None:
            raise Fehlt("kein Stichtag")
        ref = referenz_laden(leser, buch)
        rumpf_tage = len(xetra_tage(erg.beginn, erg.stichtag)) if erg.rumpf else None
        fw = fensterwerte(ref, _fenster(ref, rumpf_tage=rumpf_tage), rumpf=erg.rumpf)
        art = f"Rumpf: Fenster mit {rumpf_tage} Xetra-Handelstagen ab Quartalsbeginn" if erg.rumpf else "Kalenderquartale"
        quelle = f"Referenzlauf {REFERENZLAEUFE[buch]['lauf']}"
        for h in ref.hinweise:
            erg.hinweise.append(f"Einordnung: {h}")
        for k, w in ist.items():
            name = f"perzentil:{k}"
            spalte = k
            if k.startswith("diff:") and k not in fw:
                erg.fehlt_zeile(name, "Anteil", quelle, "Benchmark im Referenzlauf fehlt")
                continue
            if w is None:
                erg.fehlt_zeile(name, "Anteil", quelle, "Ist-Wert fehlt")
                continue
            if not len(fw):
                erg.fehlt_zeile(name, "Anteil", quelle, "keine Fenster im gewerteten Zeitraum")
                continue
            p, n = perzentil(fw[spalte], w)
            erg.add(name, p, "Anteil", quelle, f"{art}, {n} Fenster, {ref.von:%d.%m.%Y}–{ref.bis:%d.%m.%Y}; Anteil mit Wert ≤ Ist")
    except Fehlt as f:
        for k in ist:
            erg.fehlt_zeile(f"perzentil:{k}", "Anteil", "Referenzlauf", str(f))


# --- Über alle Bücher (Q5) ----------------------------------------------------------------------------------------
def _gesamt(q: Quartal, buecher: dict[str, BuchErgebnis], j: dict[str, pd.DataFrame]) -> list[Zeile]:
    out: list[Zeile] = []

    def add(kennzahl, wert, einheit, quelle, hinweis=""):
        w = None if wert is None or (isinstance(wert, float) and not math.isfinite(wert)) else float(wert)
        out.append(Zeile("gesamt", kennzahl, w, einheit, quelle, hinweis))

    real = buecher.get("real")
    # Go-Live 1: Monate seit Messbeginn real
    if real and real.messbeginn and real.stichtag:
        m, s = real.messbeginn, real.stichtag
        monate = (s.year - m.year) * 12 + s.month - m.month - (1 if s.day < m.day else 0)
        add("golive1:monate_seit_messbeginn_real", monate, "Monate", "buecher, buchwerte",
            f"{m:%d.%m.%Y} bis {s:%d.%m.%Y}, volle Monate ({(s - m).days} Tage)")
    else:
        out.append(Zeile("gesamt", "golive1:monate_seit_messbeginn_real", None, "Monate", "buecher", "fehlt (Buch real ohne Zeitraum)"))
    # Go-Live 3: Limits
    for k in ("haette_gesperrt", "buchstopp"):
        add(f"golive3:{k}", sum((b.wert(f"limits:{k}") or 0) for b in buecher.values()), "Anzahl", "ereignisse", "alle Bücher")
    # Go-Live 4: TWR crossover und momentum gegen real seit Messbeginn
    twr_real = real.wert("twr_seit_messbeginn") if real else None
    for b in ("crossover", "momentum"):
        e = buecher.get(b)
        tw = e.wert("twr_seit_messbeginn") if e else None
        if tw is None or twr_real is None:
            out.append(Zeile("gesamt", f"golive4:{b}_minus_real", None, "pp", "buchwerte", "fehlt (TWR seit Messbeginn fehlt)"))
        else:
            add(f"golive4:{b}_minus_real", (tw - twr_real) * 100, "pp", "buchwerte",
                f"nach Kosten, vor Steuern (Steuer fehlt im Paper Trading); Messbeginn {e.messbeginn:%d.%m.%Y} gegen {real.messbeginn:%d.%m.%Y}")
    # Go-Live 5: Perzentile stehen je Buch (Q4); hier nur Verweis in review.md

    # Betriebsqualität
    if real and real.beginn:
        tage = xetra_tage(real.fluss_von, real.fluss_bis)
        bw = j["buchwerte"]
        mit = set(pd.to_datetime(bw.loc[bw["buch"] == "real", "tag"]).dt.date) if len(bw) else set()
        add("betrieb:xetra_handelstage", len(tage), "Anzahl", "betrieb/kalender.py", f"{real.fluss_von:%d.%m.%Y} bis {real.fluss_bis:%d.%m.%Y}")
        add("betrieb:handelstage_mit_buchwert_real", len([t for t in tage if t in mit]), "Anzahl", "buchwerte")
    else:
        for k in ("xetra_handelstage", "handelstage_mit_buchwert_real"):
            out.append(Zeile("gesamt", f"betrieb:{k}", None, "Anzahl", "buchwerte", "fehlt (Buch real ohne Zeitraum)"))
    # Flusszeitraum des Buchs real (ein Schnitt für alles, Nachtrag 16.12.2026), ohne Buch real das Kalenderquartal
    ev_fenster = (real.fluss_von, real.fluss_bis) if real and real.fluss_von else (q.beginn, q.ende)
    ev = j["ereignisse"]
    if len(ev):
        ev = ev[[_im(_tag_iso(z), *ev_fenster) for z in ev["zeit"]]]
    def zaehl(maske):
        return int(maske.sum()) if len(ev) else 0
    if len(ev):
        texte = ev["text"].astype(str)
        add("betrieb:gestoppte_laeufe", zaehl((ev["art"] == "abgleich") & texte.str.contains("gestoppt")
                                              & ~texte.str.contains("außer in gestoppten Büchern")), "Anzahl", "ereignisse",
            "Art abgleich mit Stopp des Tageslaufs, Flusszeitraum real")
        add("betrieb:buchstopps", zaehl(ev["art"] == "buchstopp"), "Anzahl", "ereignisse", "alle Bücher, Flusszeitraum real")
        add("betrieb:sofortmeldungen", zaehl(ev["art"] == "benachrichtigung"), "Anzahl", "ereignisse", "Flusszeitraum real")
    else:
        for k in ("gestoppte_laeufe", "buchstopps", "sofortmeldungen"):
            add(f"betrieb:{k}", 0, "Anzahl", "ereignisse", "im Quartal")
    z = j["zustand"]
    konto = {}
    if len(z) and (z["buch"] == "_konto").any():
        try:
            konto = json.loads(z.loc[z["buch"] == "_konto", "json"].iloc[0])
        except Exception:  # noqa: BLE001
            konto = {}
    offen = [(art, v) for art in ("dividende_vormerkungen", "dividende_erwartet", "zins_vormerkungen") for v in (konto.get(art) or [])
             if (_tag_iso(v.get("bis")) or date.max) <= ev_fenster[1]]
    add("betrieb:offene_vormerkungen", len(offen), "Anzahl", "zustand _konto",
        "Stand des Journals beim Lauf, nicht in den Summen: " + "; ".join(
            f"{'Dividende' if a.startswith('dividende') else 'Zinsen'} {v.get('waehrung')} {float(v.get('betrag', 0)):.2f} bis {v.get('bis')}"
            for a, v in offen) if offen else "Stand des Journals beim Lauf")
    return out


# --- Berechnen ----------------------------------------------------------------------------------------------------
def berechnen(quartal: str | Quartal, quellen: Quellen, *, betrieb: dict, etfs: list[str], kosten, jetzt: datetime,
              git: dict | None = None, tresor_ab: date | None = None) -> Review:
    """Rechnet das Review (Q2 bis Q5) nur aus den Quellen; schreibt nichts. `etfs`: Ticker aus config/technik.yaml
    (Zwilling), `kosten`: Kostenmodell des Betriebs (backtest.kosten.Kostenmodell), `tresor_ab`: Tresorgrenze
    (Entwicklungsdaten nur davor)."""
    q = quartal if isinstance(quartal, Quartal) else Quartal.aus_text(quartal)
    leser = _Leser(quellen, q.ende, tresor_ab)
    j = leser.journal()
    risiko, stress = leser.risiko("uebersicht.parquet"), leser.risiko("stress.parquet")
    buecher = {}
    for buch, bk in betrieb["buecher"].items():
        buecher[buch] = _buch_review(buch, bk, q, j, leser, kosten=kosten, etfs=etfs, risiko=risiko, stress=stress,
                                     mit_teilperioden=(buch == "real"))
    gesamt = _gesamt(q, buecher, j)
    hinweise = ["Paper Trading führt keine Steuer: alle Werte vor Steuern.",
                "Das Review urteilt nicht: keine Ampeln, keine Schwellen, keine Wirkung auf den Betrieb."]
    if any(b.rumpf for b in buecher.values()):
        hinweise.append("Rumpfquartal (Messbeginn im Quartal): " + ", ".join(
            f"{b.buch} ab {b.messbeginn:%d.%m.}" for b in buecher.values() if b.rumpf))
    return Review(q, jetzt, buecher, gesamt, leser.gelesen, git or {}, hinweise=hinweise)


# --- Ausgabe (Q7) -------------------------------------------------------------------------------------------------
def _zahl(x: float, n: int = 2) -> str:
    return f"{x:,.{n}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def format_wert(z: Zeile) -> str:
    if z.wert is None:
        return z.hinweis if z.hinweis.startswith(("fehlt", "zu kurz")) else "–"
    if z.einheit == "Anteil":
        return f"{_zahl(z.wert * 100, 2)} %"
    if z.einheit == "pp":
        return f"{'+' if z.wert >= 0 else ''}{_zahl(z.wert, 2)} pp"
    if z.einheit == "EUR":
        return f"{_zahl(z.wert, 2)} €"
    if z.einheit == "bp":
        return f"{_zahl(z.wert, 1)} bp"
    if z.einheit in ("Anzahl", "Monate"):
        return f"{int(round(z.wert))}"
    return _zahl(z.wert, 4)


def _tabelle(zeilen: list[Zeile]) -> list[str]:
    out = ["| Kennzahl | Wert | Quelle | Hinweis |", "| --- | --- | --- | --- |"]
    for z in zeilen:
        hinweis = "" if z.wert is None and z.hinweis.startswith(("fehlt", "zu kurz")) else z.hinweis
        out.append(f"| {z.kennzahl} | {format_wert(z)} | {z.quelle} | {hinweis.replace('|', '/')} |")
    return out


ABSCHNITT_Q2 = ("twr_", "benchmark_twr", "info_gleichgewichtung", "differenz:", "mittlerer_buchwert", "kosten", "summe_", "ausfuehrungen", "umschlag",
                "orders:", "verfallquote", "max_drawdown", "volatilitaet", "var_", "groesste_position", "kasse_anteil",
                "top5_anteil", "hhi", "effektive_titel", "klumpen:", "stress", "limits:")
UEBERSICHT = ("twr_zeitraum", "twr_seit_messbeginn", "differenz:SPYI.DE", "differenz:IUSA.DE", "differenz:zwilling",
              "kostenquote", "umschlag", "max_drawdown", "verfallquote", "var_ueberschreitungen")


def review_md(r: Review) -> str:
    q = r.quartal
    z = [f"# Quartals-Review {q.name}", "",
         f"Erstellt {r.erstellt:%d.%m.%Y %H:%M}, Git {(r.git or {}).get('commit') or '?'}, Fassung {r.fassung} ({r.grund}). "
         "Festlegungen: docs/BETRIEB.md, Abschnitt „Quartals-Review“ (Q1–Q7, eingefroren 15.12.2026).", ""]
    z += [f"- {h}" for h in r.hinweise] + [""]
    z += ["## Zeitraum je Buch (Q1)", "", "| Buch | Rolle | Messbeginn | Beginn | Stichtag S | Flüsse | Rumpf |",
          "| --- | --- | --- | --- | --- | --- | --- |"]
    for b in r.buecher.values():
        if b.fehlt:
            z.append(f"| {b.buch} | {b.rolle} | {b.messbeginn or '–'} | fehlt ({b.fehlt}) | – | – | – |")
        else:
            z.append(f"| {b.buch} | {b.rolle} | {b.messbeginn:%d.%m.%Y} | {b.beginn:%d.%m.%Y} | "
                     f"{f'{b.stichtag:%d.%m.%Y}' if b.stichtag else 'fehlt (kein Buchwert)'} | "
                     f"{b.fluss_von:%d.%m.%Y} bis {b.fluss_bis:%d.%m.%Y} | {'ja' if b.rumpf else 'nein'} |")
    z += ["", "Abschneideregel (Nachtrag Jakob 16.12.2026): ein Schnitt für alles am Stichtag S. TWR, Kosten (nach "
          "Ausführungstag), Umschlag, Orders und Verfallquote (nach Signaltag, Status zum Zeitpunkt des Reviews), Ereignisse "
          "und VaR-Kontrolle zählen bis einschließlich S; alles danach gehört ins nächste Quartal. Benchmark: letzter "
          "Schlusskurs an der eigenen Börse bis einschließlich des benötigten Tags, verwendeter Tag im Manifest.", ""]
    z += ["## Kennzahlen je Buch (Q2, Q3)", ""]
    for b in r.buecher.values():
        z += [f"### {b.buch}", ""]
        if b.fehlt:
            z += [f"fehlt ({b.fehlt})", ""]
            continue
        z += _tabelle([x for x in b.zeilen if x.kennzahl.startswith(ABSCHNITT_Q2)]) + [""]
        if b.teilperioden is not None and len(b.teilperioden):
            z += ["Zwischenwerte der TWR für die Handrechnung (r = (V_bis + A − E) / V_von − 1, Index = Π(1 + r)):", "",
                  "| von | V_von | bis | V_bis | E | A | r | Index | überbrückte Handelstage |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
            for _, t in b.teilperioden.iterrows():
                z.append(f"| {t['von']:%d.%m.%Y} | {_zahl(t['v_von'], 4)} | {t['bis']:%d.%m.%Y} | {_zahl(t['v_bis'], 4)} | "
                         f"{_zahl(t['e'], 2)} | {_zahl(t['a'], 2)} | {_zahl(t['r'] * 100, 6)} % | {_zahl(t['index'], 8)} | "
                         f"{int(t['luecke_handelstage'])} |")
            z.append("")
        if b.hinweise:
            z += [f"- {h}" for h in b.hinweise] + [""]
    z += ["## Abweichungen zum Backtest (Q4, nur ausgewiesen)", ""]
    for b in r.buecher.values():
        if b.fehlt:
            continue
        z += [f"### {b.buch}", ""] + _tabelle([x for x in b.zeilen if x.kennzahl.startswith(("abweichung:", "perzentil:"))]) + [""]
    z += _ausfuehrung_md(r)
    z += _einspruch_md(r)
    z += ["## Über alle Bücher (Q5)", "", "### Übersicht Buch × Kennzahl", ""]
    kopf = ["Buch", "Rolle"] + list(UEBERSICHT)
    z += ["| " + " | ".join(kopf) + " |", "| " + " | ".join("---" for _ in kopf) + " |"]
    for rolle in ("core", "satellite"):
        for b in [b for b in r.buecher.values() if b.rolle == rolle] + ([] if rolle == "core" else
                                                                           [b for b in r.buecher.values() if b.rolle not in ("core", "satellite")]):
            werte = []
            for k in UEBERSICHT:
                x = b.zeile(k)
                werte.append("–" if x is None else format_wert(x))
            z.append(f"| {b.buch} | {b.rolle} | " + " | ".join(werte) + " |")
    z += ["", "### Go-Live-Kriterien (nur Zahlen, kein Urteil) und Betriebsqualität", ""]
    z += _tabelle(r.gesamt)
    z += ["", "Go-Live-Kriterium 5: Perzentile je Buch im Abschnitt Q4. Die Schwelle für „starke Abweichung“ wird getrennt "
          "vor dem Review Q2/2027 festgelegt.", ""]
    if r.pruefliste:
        z += ["## Zur Bestätigung durch Jakob (nicht gewertet)", "",
              "Abspaltungen, die der Tageslauf aus dem Flex-Beleg oder der SEC-Lauf aus 8-K-Meldungen (nicht gehaltene Titel, "
              "docs/ABSPALTUNGEN.md, Abschnitt 9) als ungeprüft erfasst hat (daten/betrieb/prognose/"
              "abspaltungen_ungeprueft.jsonl; docs/PROGNOSE.md, Nachtrag 21.12.2026 (5) mit Zusatz). Die Labels nutzen sie "
              "schon; bestätigen = Eintrag in config/prognose_vorwaerts.yaml übernehmen und committen.", "",
              "| Mutter | CIK | Ex-Tag | Kursfaktor | Quelle |", "| --- | --- | --- | --- | --- |"]
        z += [f"| {x.get('ticker')} | {x.get('firma')} | {x.get('datum')} | {float(x.get('kursfaktor')):.6f} | {x.get('quelle', '')} |"
              for x in r.pruefliste] + [""]
    if r.nicht_eingetragen:
        z += ["## Abspaltungen nicht gehaltener Titel ohne Eintrag (nur Information)", "",
              "Der SEC-Lauf fand eine Ankündigung, aber keinen belegten Kursfaktor. Die Labels kennen diese Ereignisse nicht.", "",
              "| Mutter | Verteilungstag | Grund |", "| --- | --- | --- |"]
        z += [f"| {x.get('symbol')} | {x.get('termin')} | {x.get('grund', '')} |" for x in r.nicht_eingetragen] + [""]
    return "\n".join(z) + "\n"


def _ausfuehrung_md(r: Review) -> list[str]:
    """Abschnitt „Ausführung und Whipsaw (nur Information)“ (Nachtrag 22.12.2026)."""
    z = ["## Ausführung und Whipsaw (nur Information)", "",
         "Festlegungen: docs/BETRIEB.md, Quartals-Review, Nachtrag 22.12.2026 (W1–W3, L1, L2). Keine Ampel, keine Schwelle, "
         "kein Kriterium. Whipsaw: Ausstieg → Wiedereinstieg, Fehlausbruch: Einstieg → Ausstieg, je höchstens 20 Handelstage. "
         "Kosten positiv = Nachteil.", ""]
    for b in r.buecher.values():
        if b.fehlt:
            continue
        z += [f"### {b.buch}", ""] + _tabelle([x for x in b.zeilen if x.kennzahl.startswith(PRAEFIXE_AUSFUEHRUNG)]) + [""]
        if b.faelle is not None and len(b.faelle):
            z += ["Fälle seit Messbeginn:", "", "| Art | Titel | von | bis | Handelstage | Stück aus/ein | Preis aus/ein | Gebühren | "
                  "implizit | Rendite | Kosten | Kosten bp | Hinweis |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
            for _, f in b.faelle.sort_values("bis").iterrows():
                hinweis = ", ".join(x for x, ja in (("ohne Eröffnung", f["ohne_eroeffnung"]), ("Gebühr angenommen", f["angenommen"])) if ja)
                z.append(f"| {f['art']} | {f['ticker']} | {pd.Timestamp(f['von']):%d.%m.%Y} | {pd.Timestamp(f['bis']):%d.%m.%Y} | "
                         f"{int(f['abstand'])} | {f['stueck_aus']:g}/{f['stueck_ein']:g} | {_zahl(f['preis_aus'], 3)}/{_zahl(f['preis_ein'], 3)} | "
                         f"{_zahl(f['gebuehren'])} | {_zahl(f['implizit'])} | {_zahl(f['rendite'])} | {_zahl(f['kosten'])} | "
                         f"{_zahl(f['kosten_bp'], 1)} | {hinweis} |")
            z.append("")
        lk = b.limitorders
        if lk is not None and len(lk) and (lk["status"] == "verfallen").any():
            z += ["Verfallene Käufe (Tief und Schluss am Gültigkeitstag gegen das Limit):", "",
                  "| Titel | Signaltag | Gültigkeitstag | Limit | Tief bp | Schluss bp |", "| --- | --- | --- | --- | --- | --- |"]
            for _, x in lk[lk["status"] == "verfallen"].iterrows():
                gueltig = "–" if x["tag"] is None or pd.isna(x["tag"]) else f"{pd.Timestamp(x['tag']):%d.%m.%Y}"
                z.append(f"| {x['ticker']} | {x['signaltag']} | {gueltig} | "
                         f"{_zahl(x['limit'], 2)} | {_zahl(x['tief_bp'], 1)} | {_zahl(x['schluss_bp'], 1)} |")
            z.append("")
    return z


def _einspruch_md(r: Review) -> list[str]:
    """Abschnitt „Einspruch (nur Protokoll)“ (Nachtrag 22.12.2026, E6)."""
    from tradingbot.betrieb.einspruch import G_OHNE

    z = ["## Einspruch (nur Protokoll)", "",
         "Festlegungen: docs/BETRIEB.md, Quartals-Review, Nachtrag Einspruch-Protokoll (E1–E6). Keine Ampel, keine Schwelle, kein "
         "Kriterium. Positiv = Der Einspruch hätte Geld gespart. Unterschied = Mittel „Einspruch“ minus Mittel „ohne Einspruch“. "
         "Mit W1/W2 gekennzeichnete Fälle stehen auch in der Whipsaw-Messung und werden nicht addiert.", ""]
    fehler = sorted({b.einspruch_fehler for b in r.buecher.values() if b.einspruch_fehler})
    if fehler:
        return z + [f"fehlt ({f})" for f in fehler] + [""]
    if all(b.einsprueche is None for b in r.buecher.values()):
        return z + ["keine Einsprüche", ""]
    for b in r.buecher.values():
        if b.einsprueche is None:
            continue
        z += [f"### {b.buch}", ""] + _tabelle([x for x in b.zeilen if x.kennzahl.startswith(PRAEFIX_EINSPRUCH)]) + [""]
        e = b.einsprueche[b.einsprueche["gruppe"] != G_OHNE]
        if len(e):
            z += ["| Vorschlag | Richtung | Gruppe | Grund | Stand | bis | Wert € | Wert bp | Hinweis |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
            for _, x in e.sort_values(["von", "vorschlag"]).iterrows():
                grund = (x["grund"] + (f": {x['text']}" if x["text"] else "")).replace("|", "/")
                hinweis = ", ".join(t for t in (x["vermerk"], x["abgleich"] and f"aus {x['abgleich']}",
                                                x["zurueckgenommen"] and f"zurückgenommen {str(x['zurueckgenommen'])[:16]}",
                                                x["status"] if x["stand"] == "nicht ausgeführt" else "") if t)
                z.append(f"| {x['vorschlag']} | {'Kauf' if x['richtung'] > 0 else 'Verkauf'} | "
                         f"{'nachträglich' if x['gruppe'] == 'nachtraeglich' else 'rechtzeitig'} | {grund} | {x['stand']} | "
                         f"{'–' if pd.isna(x['bis']) else f'{pd.Timestamp(x['bis']):%d.%m.%Y}'} | {_zahl_oder(x['wert'], 2)} | "
                         f"{_zahl_oder(x['wert_bp'], 1)} | {hinweis} |")
            z.append("")
    return z


def _zahl_oder(x, n: int) -> str:
    return "–" if pd.isna(x) else _zahl(float(x), n)


def kennzahlen_csv(r: Review) -> str:
    zeilen = [z for b in r.buecher.values() for z in b.zeilen] + r.gesamt
    for b in r.buecher.values():
        if b.fehlt:
            zeilen.append(Zeile(b.buch, "zeitraum", None, "", "buecher", f"fehlt ({b.fehlt})"))
        if b.teilperioden is not None:
            for i, t in b.teilperioden.iterrows():
                zeilen.append(Zeile(b.buch, f"teilperiode:{i + 1}:r", float(t["r"]), "Anteil", QUELLE_BW,
                                    f"{t['von']:%Y-%m-%d} {t['v_von']!r} → {t['bis']:%Y-%m-%d} {t['v_bis']!r}; E {t['e']!r}; "
                                    f"Index {t['index']!r}; überbrückt {int(t['luecke_handelstage'])}"))
    df = pd.DataFrame([{"buch": z.buch, "kennzahl": z.kennzahl, "wert": z.wert, "einheit": z.einheit, "quelle": z.quelle,
                        "hinweis": z.hinweis} for z in zeilen], columns=["buch", "kennzahl", "wert", "einheit", "quelle", "hinweis"])
    return df.to_csv(index=False, float_format="%.12g", lineterminator="\n")


def manifest(r: Review) -> dict:
    return {
        "quartal": r.quartal.kurz,
        "zeitraum": {b.buch: {"messbeginn": str(b.messbeginn) if b.messbeginn else None, "beginn": str(b.beginn) if b.beginn else None,
                              "stichtag": str(b.stichtag) if b.stichtag else None, "rumpf": b.rumpf, "fehlt": b.fehlt}
                     for b in r.buecher.values()},
        "flusszeitraum": {b.buch: {"von": str(b.fluss_von) if b.fluss_von else None, "bis": str(b.fluss_bis) if b.fluss_bis else None}
                          for b in r.buecher.values()},
        "benchmark_kurstage": {b.buch: b.kurstage for b in r.buecher.values() if b.kurstage},
        "erstellt": r.erstellt.isoformat(timespec="seconds"),
        "git": r.git,
        "gelesen": dict(sorted(r.gelesen.items())),
        "referenzlaeufe": {b: v["lauf"] for b, v in REFERENZLAEUFE.items()} | {b: None for b in OHNE_REFERENZ},
        "fassung": r.fassung,
        "grund": r.grund,
    }


def dateinamen(fassung: int = 1) -> tuple[str, str, str]:
    """Fassung 1: review.md, kennzahlen.csv, manifest.json; ab Fassung 2: review.v2.md, kennzahlen.v2.csv, manifest.v2.json."""
    if fassung == 1:
        return DATEIEN
    return tuple(f"{Path(d).stem}.v{fassung}{Path(d).suffix}" for d in DATEIEN)


def schreiben(r: Review, ordner: Path, *, schreibschutz: bool = True) -> Path:
    """Schreibt review.md, kennzahlen.csv und manifest.json in `ordner` (Q7; ab Fassung 2 mit „.vN“). Unveränderlich:
    Liegt dort schon eine der Dateien dieser Fassung, wird nichts geschrieben (ReviewVorhanden). Ohne Ordner wird in einen
    Hilfsordner geschrieben und umbenannt; existiert `ordner` schon, werden die Dateien einzeln exklusiv angelegt."""
    from tradingbot.daten.schicht import schreibpfad

    ordner = schreibpfad(Path(ordner))                      # Probe: nur in die Schicht
    namen = dateinamen(r.fassung)
    vorhanden = [d for d in namen if (ordner / d).exists()]
    if vorhanden:
        raise ReviewVorhanden(f"Review {r.quartal.name} liegt bereits vor ({', '.join(vorhanden)} in {ordner})")
    inhalt = dict(zip(namen, (review_md(r), kennzahlen_csv(r),
                              json.dumps(manifest(r), ensure_ascii=False, indent=1, default=str) + "\n")))
    if ordner.exists():
        ziele = []
        try:
            for name, text in inhalt.items():
                with open(ordner / name, "x", encoding="utf-8", newline="\n") as f:
                    f.write(text)
                ziele.append(ordner / name)
        except BaseException:
            for p in ziele:
                p.unlink(missing_ok=True)
            raise
    else:
        hilf = ordner.with_name(f"{ordner.name}.unfertig-{os.getpid()}")
        if hilf.exists():
            shutil.rmtree(hilf)
        hilf.mkdir(parents=True)
        try:
            for name, text in inhalt.items():
                (hilf / name).write_text(text, encoding="utf-8", newline="\n")
            os.rename(hilf, ordner)
        except BaseException:
            shutil.rmtree(hilf, ignore_errors=True)
            raise
    if schreibschutz:
        for name in namen:
            os.chmod(ordner / name, stat.S_IREAD)
    return ordner


# --- Betrieb: Pfade, Auslöser, Tageslauf, Nachholen (Sitzung 2, Jakob 18.12.2026) ----------------------------------------
ERSTES_QUARTAL = Quartal(2026, 4)            # Messbeginn aller Bücher im November 2026; davor gibt es nichts zu prüfen
ABLAGE = "review"


def ablageordner(q: Quartal) -> Path:
    """daten/betrieb/review/<JJJJqN>/ (Q7). Ordner werden erst beim Schreiben angelegt (Probe: nur in der Schicht)."""
    from tradingbot.betrieb.speicher import betriebspfad

    return betriebspfad() / ABLAGE / q.kurz


def betriebsquellen(journal_datei: Path) -> Quellen:
    """Quellen im Betrieb (Q6): Journal des Laufs, Kurs-Cache und Risiko-Übersicht des Betriebs, Referenzläufe und
    Entwicklungs-Cache (nur SPYI.DE für den Referenzlauf real, vor der Tresorgrenze)."""
    from tradingbot.betrieb.speicher import betriebspfad
    from tradingbot.daten.cache import standard_cache
    from tradingbot.konfiguration import PROJEKT_WURZEL

    basis = betriebspfad()
    return Quellen(journal=Path(journal_datei), kurscache=basis / "cache", risiko_ordner=basis / "risiko",
                   referenzlaeufe=PROJEKT_WURZEL / "daten" / "backtests", entwicklung_kurscache=standard_cache().wurzel,
                   prognose_eingaenge=basis / "prognose" / "eingaenge", einsprueche=basis / "einsprueche.jsonl")


def konfiguration() -> dict:
    """Betrieb, ETF-Liste des Zwillings (config/technik.yaml), Kostenmodell und Tresorgrenze (config/backtest.yaml)."""
    from tradingbot.backtest.kosten import Kostenmodell
    from tradingbot.konfiguration import lade_konfiguration

    backtest = lade_konfiguration("backtest")
    return {"betrieb": lade_konfiguration("betrieb"), "etfs": [e["ticker"] for e in lade_konfiguration("technik")["universum"]["etfs"]],
            "kosten": Kostenmodell.aus_konfig(backtest), "tresor_ab": pd.Timestamp(str(backtest["tresor"]["gesperrt_ab"])).date(),
            "abspaltungen_ungeprueft": _ungepruefte(), "abspaltungen_nicht_eingetragen": _nicht_eingetragene()}


def _ungepruefte() -> list[dict]:
    from tradingbot.betrieb.prognose_vorwaerts import ungepruefte_abspaltungen

    return ungepruefte_abspaltungen()


def _nicht_eingetragene() -> list[dict]:
    from tradingbot.betrieb.abspaltung_universum import nicht_eingetragen

    try:
        return nicht_eingetragen()
    except (OSError, ValueError, KeyError):                  # nur Information: darf den Review nicht verhindern
        return []


def erster_nyse_tag(q: Quartal) -> date:
    d = q.beginn
    while not ist_handelstag("nyse", d):
        d += timedelta(days=1)
    return d


def rebalancing_lauf_tag(db, stichtag: date) -> date | None:
    """Kalendertag des Rebalancing-Laufs (Q1): erster echter, nicht gestoppter Tageslauf (Ereignis „tageslauf“, das nur ein
    vollständig durchgelaufener Lauf schreibt), dessen NYSE-Signaltag auf oder nach dem Quartalsstichtag liegt."""
    for zeit, text in db.execute("SELECT zeit, text FROM ereignisse WHERE art='tageslauf' AND zeit >= ? ORDER BY zeit",
                                 (stichtag.isoformat(),)):
        m = re.search(r"NYSE (\d{2})\.(\d{2})\.(\d{4})", str(text))
        if m and date(int(m.group(3)), int(m.group(2)), int(m.group(1))) >= stichtag:
            return _tag_iso(zeit)
    return None


def faellig(db, heute: date, ordner_vorhanden) -> Quartal | None:
    """Auslöser (Q1): das zuletzt beendete Quartal, wenn heute ein späterer Kalendertag als der Rebalancing-Lauf ist und
    für das Quartal noch kein Review abgelegt ist; sonst None. Kostet an allen anderen Tagen nur eine Ordnerprüfung und
    höchstens eine kleine Abfrage."""
    q = Quartal.von_tag(heute).vorquartal()
    if q.schluessel() < ERSTES_QUARTAL.schluessel() or ordner_vorhanden(q):
        return None
    lauf = rebalancing_lauf_tag(db, erster_nyse_tag(q.folgequartal()))
    return q if lauf is not None and lauf < heute else None


def _prozent(x: float | None) -> str:
    return "fehlt" if x is None else f"{x * 100:+.1f} %".replace(".", ",")


ABWEICHUNGEN = ("abweichung:ausstieg_verpasst", "abweichung:tagesorder_ueber_limit", "abweichung:abspaltung",
                "abweichung:verfallen", "abweichung:ausserhalb_xetra")


def kurzzeile(r: Review, pfad: str) -> str:
    """Kurzfassung und Telegram (Q7): „Quartals-Review Q4/2026 (Rumpf ab 03.11.): real +x,x % (SPYI +y,y %);
    n Abweichungen; daten/betrieb/review/2026q4/review.md“."""
    real = r.buecher.get("real")
    rumpf = f" (Rumpf ab {real.messbeginn:%d.%m.})" if real and real.rumpf and real.messbeginn else ""
    twr = real.wert("twr_zeitraum") if real else None
    spyi = real.wert("benchmark_twr:SPYI.DE") if real else None
    n = int(sum((b.wert(k) or 0) for b in r.buecher.values() for k in ABWEICHUNGEN))
    return f"Quartals-Review {r.quartal.name}{rumpf}: real {_prozent(twr)} (SPYI {_prozent(spyi)}); {n} Abweichungen; {pfad}"


def _anzeigepfad(pfad: Path) -> str:
    from tradingbot.konfiguration import PROJEKT_WURZEL

    try:
        return Path(pfad).resolve().relative_to(PROJEKT_WURZEL.resolve()).as_posix()
    except ValueError:
        return Path(pfad).as_posix()


def erstellen(q: Quartal, journal_datei: Path, jetzt: datetime, *, fassung: int = 1, grund: str = ERSTE_FASSUNG,
              ordner: Path | None = None, quellen: Quellen | None = None, konfig: dict | None = None,
              git: dict | None = None) -> tuple[Review, Path]:
    """Rechnen und ablegen; gibt Review und den Pfad der review.md (dieser Fassung) zurück."""
    from tradingbot.betrieb.prognose_schnappschuss import git_stand
    from tradingbot.daten.schicht import aktive_schicht
    from tradingbot.konfiguration import PROJEKT_WURZEL

    k = konfig or konfiguration()
    r = berechnen(q, quellen or betriebsquellen(journal_datei), betrieb=k["betrieb"], etfs=k["etfs"], kosten=k["kosten"],
                  jetzt=jetzt, git=git if git is not None else git_stand(PROJEKT_WURZEL), tresor_ab=k["tresor_ab"])
    r.fassung, r.grund = fassung, grund
    try:                                                     # Nachtrag 21.12.2026 (5): nur Liste, keine Kennzahl
        r.pruefliste = list(k.get("abspaltungen_ungeprueft") or [])
        r.nicht_eingetragen = list(k.get("abspaltungen_nicht_eingetragen") or [])
    except Exception as f:  # noqa: BLE001
        r.hinweise.append(f"Prüfliste Abspaltungen nicht lesbar ({type(f).__name__}: {f})")
    ziel = schreiben(r, ordner or ablageordner(q), schreibschutz=aktive_schicht() is None)
    return r, ziel / dateinamen(fassung)[0]


def im_tageslauf(journal, erg, jetzt: datetime, *, simulieren_bis: date | None = None, ordner: Path | None = None,
                 quellen: Quellen | None = None, konfig: dict | None = None, git: dict | None = None) -> None:
    """Letzter Schritt des Tageslaufs (Q1), nach der Journal-Sicherung; nur lesend außer der Ablage. Wirft nie: ein Fehler
    ergibt nur die Zeile „… nicht erstellt: <Grund>; nächster echter Lauf versucht erneut“ in Kurzfassung und Protokoll.
    `simulieren_bis` (nur Probe mit aktiver Schicht, --quartalsende-simulieren): das laufende Quartal endet an diesem Tag;
    der Auslöser entfällt, abgelegt wird nur in der Schicht."""
    from tradingbot.daten.schicht import aktive_schicht, lesepfad

    heute = (jetzt.replace(tzinfo=None) if jetzt.tzinfo else jetzt).date()
    q = None
    try:
        if simulieren_bis is not None:
            if aktive_schicht() is None:
                raise RuntimeError("simuliertes Quartalsende nur in der Probe (Schicht aktiv)")
            q = Quartal(*Quartal.von_tag(simulieren_bis).schluessel(), bis=simulieren_bis)
        else:
            if getattr(erg, "gestoppt", None):
                return
            ziel = (lambda x: Path(ordner) / x.kurz) if ordner is not None else ablageordner
            q = faellig(journal.db, heute, lambda x: lesepfad(ziel(x)).exists())
            if q is None:
                return
        r, pfad = erstellen(q, journal.datei, jetzt, ordner=(Path(ordner) / q.kurz) if ordner is not None else None,
                            quellen=quellen, konfig=konfig, git=git)
        zeile = mld.info(kurzzeile(r, _anzeigepfad(pfad)))
    except Exception as f:  # noqa: BLE001 – das Review darf den Lauf nie stoppen
        name = q.name if q is not None else "(Quartal unbestimmt)"
        zeile = mld.fehler(f"Quartals-Review {name} nicht erstellt: {type(f).__name__}: {f}; nächster echter Lauf versucht erneut")
    erg.meldungen.append(zeile)
    erg.quartalsreview.append(zeile)


def naechste_fassung(ordner: Path) -> int:
    from tradingbot.daten.schicht import lesepfad

    n = 1
    while any(lesepfad(Path(ordner) / d).exists() for d in dateinamen(n)):
        n += 1
    return n


def nachholen(quartal: str | Quartal, journal_datei: Path, jetzt: datetime, *, grund: str | None = None,
              ordner: Path | None = None, quellen: Quellen | None = None, konfig: dict | None = None,
              git: dict | None = None) -> tuple[Review, Path]:
    """Werkzeug tools/quartalsreview.py (Q1): Nachholen oder Neuerzeugen aus denselben Quellen. Überschreibt nie: liegt
    schon ein Review vor, entsteht die nächste Fassung (review.v2.md usw.), dann ist ein Grund Pflicht (Manifest)."""
    q = quartal if isinstance(quartal, Quartal) else Quartal.aus_text(quartal)
    heute = (jetzt.replace(tzinfo=None) if jetzt.tzinfo else jetzt).date()
    if q.schluessel() < ERSTES_QUARTAL.schluessel():
        raise ValueError(f"{q.name} liegt vor dem ersten Review-Quartal {ERSTES_QUARTAL.name}")
    if q.kalenderende >= heute:
        raise ValueError(f"{q.name} ist noch nicht abgeschlossen (Quartalsende {q.kalenderende:%d.%m.%Y})")
    ziel = Path(ordner) if ordner is not None else ablageordner(q)
    fassung = naechste_fassung(ziel)
    if fassung > 1 and not (grund or "").strip():
        raise ValueError(f"Review {q.name} liegt bereits vor; eine neue Fassung (v{fassung}) braucht einen Grund (--grund)")
    return erstellen(q, journal_datei, jetzt, fassung=fassung, grund=(grund or "").strip() or "nachgeholt (Werkzeug)",
                     ordner=ziel, quellen=quellen, konfig=konfig, git=git)
