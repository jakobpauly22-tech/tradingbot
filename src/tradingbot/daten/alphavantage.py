"""Alpha Vantage als Gegenprobe der Xetra-Schlusskurse (Plan freigegeben von Jakob 22.12.2026, docs/BETRIEB.md, Abschnitt
„Zweite Quelle für Xetra“).

- Nur Gegenprobe und Anzeige: Nichts hier schreibt in den Kurs-Cache. Eintragen kann nur `betrieb/xetra_nachtrag.py`, nach
  Jakobs Freigabe je Tag.
- Sparsam: `TIME_SERIES_DAILY` mit `outputsize=compact` (rund 100 Handelstage je Abruf), ohne Wiederholung. Das eigene
  Tageskontingent (config/alphavantage.yaml) liegt unter dem Gratis-Limit, weil die Analysten-Schätzungen es mitnutzen.
- Schlüssel (`ALPHAVANTAGE_API_KEY`, nur .env): steht in der Abruf-Adresse. Deshalb enthält kein Fehlertext die Adresse, die
  Meldung der Bibliothek oder den Antworttext (Alpha Vantage wiederholt den Schlüssel in Limit-Meldungen); das
  Verbindungsprotokoll von urllib3 (Stufe DEBUG, schreibt die Adresse) ist während des Abrufs stumm.
"""
from __future__ import annotations

import json
import logging
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from tradingbot.daten.abruf import DatenFehler, Drossel

ADRESSE = "https://www.alphavantage.co/query"
SCHLUESSEL = "ALPHAVANTAGE_API_KEY"
FELDER = {"1. open": "open", "2. high": "high", "3. low": "low", "4. close": "close", "5. volume": "volume"}


class AlphaVantageFehler(DatenFehler):
    """Abruf gescheitert; der Text enthält nie Adresse, Schlüssel oder Antworttext."""


class LimitErreicht(AlphaVantageFehler):
    """Eigenes Tageskontingent oder Limit von Alpha Vantage."""


class SchluesselFehlt(AlphaVantageFehler):
    """Kein Schlüssel in .env: Die Gegenprobe ruht, alles andere läuft weiter."""


def symbol(ticker: str) -> str:
    """Yahoo-Ticker → Alpha-Vantage-Symbol, z. B. SPYI.DE → SPYI.DEX."""
    if not ticker.endswith(".DE"):
        raise ValueError(f"kein Xetra-Ticker: {ticker}")
    return ticker[:-3] + ".DEX"


def fortgeschrieben(zeile, vortag_schluss: float | None = None) -> str | None:
    """Grund, warum eine Tageskerze wie ein fortgeschriebener Kurs aussieht, sonst None.

    Regel (vorsichtig, kann auch echte Tage ohne Bewegung treffen): Eröffnung = Hoch = Tief = Schluss, oder Schluss gleich
    dem Vortagesschluss. Beleg: IUSA und 4GLD am 18.12.2026 (66,53 und 110,40, jeweils der Vortagesschluss)."""
    o, h, t, c = (round(float(zeile[s]), 6) for s in ("open", "high", "low", "close"))
    if o == h == t == c:
        return "Eröffnung = Hoch = Tief = Schluss"
    if vortag_schluss is not None and c == round(float(vortag_schluss), 6):
        return "Schluss = Vortagesschluss"
    return None


@contextmanager
def _verbindungsprotokoll_stumm():
    logger = [logging.getLogger(n) for n in ("urllib3", "urllib3.connectionpool", "requests")]
    vorher = [x.disabled for x in logger]
    for x in logger:
        x.disabled = True
    try:
        yield
    finally:
        for x, v in zip(logger, vorher):
            x.disabled = v


def auswerten(antwort) -> pd.DataFrame:
    """JSON-Antwort → Tageskerzen (Index `datum`). Fehlermeldungen werden nur eingeordnet, nie zitiert."""
    if not isinstance(antwort, dict):
        raise AlphaVantageFehler("Antwort hat ein unerwartetes Format")
    reihe = antwort.get("Time Series (Daily)")
    if not isinstance(reihe, dict) or not reihe:
        if "Note" in antwort or "Information" in antwort:
            raise LimitErreicht("Alpha Vantage lehnt ab (Abruflimit oder Tarif)")
        if "Error Message" in antwort:
            raise AlphaVantageFehler("Alpha Vantage kennt das Symbol oder den Aufruf nicht")
        raise AlphaVantageFehler("Antwort ohne Kursreihe")
    try:
        df = pd.DataFrame({pd.Timestamp(t): {neu: float(z[alt]) for alt, neu in FELDER.items()} for t, z in reihe.items()}).T
    except (KeyError, TypeError, ValueError):
        raise AlphaVantageFehler("Kursreihe hat ein unerwartetes Format") from None
    df.index.name = "datum"
    return df.sort_index()


class AlphaVantageClient:
    """`ablage`: Ordner für Kursreihen und Abrufprotokoll (Probe: über `lesepfad`/`schreibpfad` nur in die Schicht)."""

    def __init__(self, ablage: Path, konfig: dict, *, sitzung=None, schluessel: str | None = None, jetzt=datetime.now, drossel=None):
        self.ablage, self.konfig, self._jetzt = Path(ablage), konfig, jetzt
        self._sitzung, self._schluessel = sitzung, schluessel
        self._drossel = drossel or Drossel(float(konfig["min_abstand_s"]))

    def _geheim(self) -> str:
        if self._schluessel is None:
            from tradingbot.konfiguration import KonfigurationsFehler, geheimnis

            try:
                self._schluessel = geheimnis(SCHLUESSEL)
            except KonfigurationsFehler:
                raise SchluesselFehlt(f"{SCHLUESSEL} fehlt in .env") from None
        return self._schluessel

    # --- Kontingent -----------------------------------------------------------------------------------------------------
    def _protokoll(self) -> Path:
        return self.ablage / "abrufe.json"

    def abrufe_heute(self) -> int:
        from tradingbot.daten.schicht import lesepfad

        p = lesepfad(self._protokoll())
        return int(json.loads(p.read_text(encoding="utf-8")).get(str(self._jetzt().date()), 0)) if p.exists() else 0

    def _zaehlen(self) -> None:
        from tradingbot.daten.schicht import lesepfad, schreibpfad

        p = lesepfad(self._protokoll())
        stand = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        heute = str(self._jetzt().date())
        stand[heute] = int(stand.get(heute, 0)) + 1
        _atomar(schreibpfad(self._protokoll()), dict(sorted(stand.items())[-400:]))

    # --- Abruf ----------------------------------------------------------------------------------------------------------
    def holen(self, ticker: str) -> pd.DataFrame:
        """Ein Abruf (ohne Wiederholung), Ergebnis wird abgelegt. Heutige, noch laufende Kerzen bleiben enthalten."""
        schluessel = self._geheim()
        if self.abrufe_heute() >= int(self.konfig["max_abrufe_je_tag"]):
            raise LimitErreicht(f"eigenes Tageskontingent von {self.konfig['max_abrufe_je_tag']} Abrufen erreicht")
        if self._sitzung is None:
            import requests

            self._sitzung = requests.Session()
        self._drossel.warten()
        self._zaehlen()                                      # auch ein gescheiterter Abruf kann beim Anbieter zählen
        grund, antwort = None, None
        with _verbindungsprotokoll_stumm():
            try:
                r = self._sitzung.get(ADRESSE, params={"function": "TIME_SERIES_DAILY", "symbol": symbol(ticker), "outputsize": "compact",
                                                       "apikey": schluessel}, timeout=float(self.konfig["zeitlimit_s"]))
                if r.status_code != 200:
                    grund = f"HTTP {r.status_code}"
                else:
                    antwort = r.json()
            except Exception as fehler:                      # Text der Bibliothek enthält die Adresse: nur die Art nennen
                grund = type(fehler).__name__
        if grund:                                            # außerhalb des except: keine verkettete Ausnahme mit der Adresse
            raise AlphaVantageFehler(f"Abruf {ticker} gescheitert ({grund})")
        df = auswerten(antwort)
        self._ablegen(ticker, df)
        return df

    def _datei(self, ticker: str) -> Path:
        return self.ablage / "kurse" / f"{ticker}.json"

    def _ablegen(self, ticker: str, df: pd.DataFrame) -> None:
        from tradingbot.daten.schicht import schreibpfad

        _atomar(schreibpfad(self._datei(ticker)), {
            "quelle": "Alpha Vantage TIME_SERIES_DAILY", "symbol": symbol(ticker), "abgerufen_um": self._jetzt().isoformat(timespec="seconds"),
            "kurse": {str(t.date()): {s: float(z[s]) for s in FELDER.values()} for t, z in df.iterrows()}})

    def abgelegt(self, ticker: str) -> tuple[pd.DataFrame | None, datetime | None]:
        """Zuletzt abgelegte Reihe und ihre Abrufzeit, ohne Netz."""
        return abgelegte_reihe(self.ablage, ticker)


def abgelegte_reihe(ablage: Path, ticker: str) -> tuple[pd.DataFrame | None, datetime | None]:
    """Abgelegte Reihe eines Titels ohne Client und ohne Netz; (None, None), wenn es keine gibt."""
    from tradingbot.daten.schicht import lesepfad

    p = lesepfad(ablage / "kurse" / f"{ticker}.json")
    if not p.exists():
        return None, None
    d = json.loads(p.read_text(encoding="utf-8"))
    df = pd.DataFrame(d["kurse"]).T
    df.index = pd.DatetimeIndex(df.index, name="datum")
    return df.sort_index(), datetime.fromisoformat(d["abgerufen_um"])


def _atomar(pfad: Path, inhalt) -> None:
    import os

    pfad.parent.mkdir(parents=True, exist_ok=True)
    tmp = pfad.with_suffix(".tmp")
    tmp.write_text(json.dumps(inhalt, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, pfad)


# --- Vergleich (reine Rechnung) -----------------------------------------------------------------------------------------
def vergleichen(ticker: str, av: pd.DataFrame, yahoo: pd.DataFrame | None, *, bis: date, toleranz: float) -> dict:
    """Schlusskurse beider Quellen bis `bis` (nur abgeschlossene Tage) an gemeinsamen Tagen; relative Abweichung AV/Yahoo − 1.
    `nur_av`: Tage im gemeinsamen Zeitraum, die bei Yahoo fehlen. `flach`: fortgeschriebene Kerzen bei Alpha Vantage."""
    av = av[av.index <= pd.Timestamp(bis)]
    vor = av["close"].shift()
    flach = {str(t.date()): g for t, z in av.iterrows() if (g := fortgeschrieben(z, None if pd.isna(vor[t]) else vor[t]))}
    if yahoo is None or yahoo.empty or av.empty:
        return {"ticker": ticker, "tage": 0, "abweichungen": [], "nur_av": [], "nur_yahoo": [], "flach": flach}
    y = yahoo["close"].dropna()
    y = y[(y.index >= av.index[0]) & (y.index <= pd.Timestamp(bis))]
    gemeinsam = av.index.intersection(y.index)
    rel = av.loc[gemeinsam, "close"] / y[gemeinsam] - 1
    return {"ticker": ticker, "tage": len(gemeinsam),
            "abweichungen": [{"tag": str(t.date()), "alpha_vantage": float(av.loc[t, "close"]), "yahoo": float(y[t]), "rel": float(r),
                              "flach": flach.get(str(t.date()))} for t, r in rel.items() if abs(r) > toleranz],
            "nur_av": [str(t.date()) for t in av.index.difference(y.index)],
            "nur_yahoo": [str(t.date()) for t in y.index.difference(av.index)], "flach": flach}
