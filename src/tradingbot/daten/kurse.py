"""Tageskurse über yfinance mit lokalem Cache und Umrechnung in Euro.

Bereinigung (wichtig für Backtests):
- `close` ist der Schlusskurs, wie Yahoo ihn liefert: um Splits bereinigt, NICHT um Dividenden.
  Komplett unbereinigte Kurse bietet Yahoo nicht an.
- Den dividendenbereinigten Kurs (Yahoo „Adj Close“) speichern wir bewusst nicht: Yahoo rechnet ihn
  nach jeder Dividende rückwirkend um, ein Backtest wäre dann nicht reproduzierbar. Die Gesamtrendite
  rechnet `tradingbot.kennzahlen.rendite.total_return_index` aus `close` und `dividende` selbst.
- Ändert Yahoo die Bereinigung rückwirkend (neuer Split, Datenkorrektur), erkennt der Abgleich der
  überlappenden Tage das und lädt die ganze Historie neu.

Es werden nur abgeschlossene Handelstage gespeichert (Datum vor `heute`), damit nie eine halbe
Tageskerze in Signale oder Backtests gerät.

Fehlende Schlusskurse (Jakob 22.12.2026): Tage ohne gültigen Schluss (NaN oder ≤ 0) kommen nie in die Kursreihe und
überschreiben nie einen gültigen Wert. Hoch, Tief und Eröffnung eines solchen Tags stehen nur als Vermerk in den Metadaten
(`attrs["ohne_schluss"]`). Im Betriebsmodus werden Handelstage ohne Schluss ab `kurse.luecken_ab` (config/daten.yaml) bei
jedem Lauf neu abgerufen, bis der Wert da ist. Nichts wird geschätzt oder ersetzt.

Nachgetragene Schlusskurse (Jakob 22.12.2026, betrieb/xetra_nachtrag.py, nur Betrieb und nur mit Freigabe je Tag) stehen mit
Quelle in den Metadaten (`attrs["nachgetragen"]`). Der Tag wird weiter bei Yahoo abgefragt; liefert Yahoo den Schluss, gilt
Yahoo, und der Vermerk entfällt.

Bekannte Lücke: yfinance kennt keine Kurse von Aktien, die nicht mehr gelistet sind
(Survivorship Bias). Für den ETF-Core unkritisch; für das Einzelaktien-Schattenportfolio später lösen.
"""
from __future__ import annotations

import logging
import warnings
from datetime import date, datetime, timedelta, timezone
from typing import Callable

import pandas as pd

from tradingbot.daten.abruf import DatenFehler, Drossel, mit_wiederholung
from tradingbot.daten.cache import ParquetCache, standard_cache
from tradingbot.daten.pruefung import pruefe_kurse

log = logging.getLogger(__name__)

SPALTEN = ["open", "high", "low", "close", "volume", "dividende", "split"]
PREIS_SPALTEN = ["open", "high", "low", "close", "dividende"]
_YAHOO_SPALTEN = {
    "Open": "open",
    "High": "high",
    "Low": "low",
    "Close": "close",
    "Volume": "volume",
    "Dividends": "dividende",
    "Stock Splits": "split",
}
UEBERLAPPUNG_TAGE = 7          # so viele Kalendertage werden beim Nachladen erneut geholt und abgeglichen
TOLERANZ_ABGLEICH = 0.005      # 0,5 % Abweichung im Schlusskurs gilt als geänderte Bereinigung
LUECKE_NEU_NACH_MINUTEN = 5    # offene Lücke: neuer Abruf frühestens so lange nach dem letzten (einmal je Lauf, nicht je Buch)
BEREICH = "kurse"

# Abrufer: (ticker, start, ende inklusive) -> (Rohdaten im Yahoo-Format, Währung)
Abrufer = Callable[[str, date, date], tuple[pd.DataFrame, str | None]]

_yahoo_drossel = Drossel(min_abstand_s=0.5)


def yfinance_abruf(ticker: str, start: date, ende: date, *, drossel: Drossel | None = None) -> tuple[pd.DataFrame, str | None]:
    """Holt Tageskerzen von Yahoo. `ende` ist inklusive (yfinance selbst behandelt `end` exklusiv).
    `drossel`: eigene (thread-sichere) Drossel, sonst die gemeinsame mit 0,5 s Abstand."""
    import yfinance as yf

    drossel = drossel or _yahoo_drossel

    def abruf():
        drossel.warten()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            objekt = yf.Ticker(ticker)
            roh = objekt.history(
                start=start.isoformat(),
                end=(ende + timedelta(days=1)).isoformat(),
                interval="1d",
                auto_adjust=False,
                actions=True,
            )
            waehrung = (objekt.history_metadata or {}).get("currency")
        return roh, waehrung

    return mit_wiederholung(abruf, beschreibung=f"yfinance {ticker}", wiederholen_bei=(Exception,))


def normalisieren(roh: pd.DataFrame | None) -> pd.DataFrame:
    """Bringt Yahoo-Rohdaten in das Bot-Format: feste Spalten, Index = Handelstag ohne Zeitzone."""
    if roh is None or roh.empty:
        return pd.DataFrame(columns=SPALTEN, index=pd.DatetimeIndex([], name="datum"), dtype=float)
    daten = roh.rename(columns=_YAHOO_SPALTEN)
    for spalte in SPALTEN:
        if spalte not in daten:
            daten[spalte] = 0.0
    daten = daten[SPALTEN].astype(float)
    index = pd.DatetimeIndex(roh.index)
    if index.tz is not None:
        index = index.tz_localize(None)  # Ortszeit der Börse behalten, dann Uhrzeit abschneiden
    daten.index = pd.DatetimeIndex(index.normalize(), name="datum")
    daten = daten[~daten.index.duplicated(keep="last")].sort_index()
    return daten


def ohne_schluss_trennen(daten: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, dict[str, float]]]:
    """Trennt Tage ohne gültigen Schlusskurs ab: (Zeilen mit Schluss > 0, Vermerk Tag → vorhandene Eröffnung/Hoch/Tief)."""
    gueltig = daten["close"].notna() & (daten["close"] > 0)
    if gueltig.all():
        return daten, {}
    vermerk = {str(tag.date()): {s: float(z[s]) for s in ("open", "high", "low") if s in z and pd.notna(z[s]) and z[s] > 0}
               for tag, z in daten[~gueltig].iterrows()}
    return daten[gueltig], vermerk


def _jetzt() -> datetime:
    return datetime.now(timezone.utc)


def vermerk_gehoert_zum_tag(ticker: str, tag: str, geholt_um: str | None) -> bool:
    """Gehören Eröffnung, Hoch und Tief eines Tags ohne Schluss wirklich zu diesem Tag?

    Befund 23.12.2026: Fehlt der Schluss des Vortags, liefert Yahoo ab der nächsten Eröffnung unter dem Datum des Vortags die
    Werte des laufenden Tages. Deshalb zählt nur ein Abruf vor der nächsten Eröffnung der Heimatbörse. Devisen: nie (kein
    fester Handelsbeginn)."""
    from tradingbot.betrieb.kalender import boerse_von, naechste_eroeffnung

    if not geholt_um or ticker.endswith("=X"):
        return False
    return datetime.fromisoformat(geholt_um) < naechste_eroeffnung(boerse_von(ticker), date.fromisoformat(tag))


def vermerke_pruefen(ticker: str, vermerke: dict, abgerufen_um: str | None) -> tuple[dict, list[str]]:
    """(Vermerke ohne falsch beschriftete Werte, bereinigte Tage). Der Tag selbst bleibt als „ohne Schluss“ stehen. `abgerufen_um`
    gilt für ältere Einträge ohne eigene Abrufzeit (`geholt_um`)."""
    aus, entfernt = {}, []
    for tag, werte in vermerke.items():
        um = werte.get("geholt_um") or abgerufen_um
        if werte and not vermerk_gehoert_zum_tag(ticker, tag, um):
            entfernt.append(tag)
            werte = {}
        aus[tag] = {**werte, "geholt_um": um} if werte else {}
    return aus, entfernt


def _vermerk_ergaenzen(alt: dict, neu: dict, index: pd.DatetimeIndex) -> dict:
    """Vermerke zusammenführen: neue Werte gelten, eine früher gelieferte Eröffnung bleibt; Tage mit Schluss fallen weg."""
    vorhanden = {str(t.date()) for t in index[-400:]}
    return {t: {**alt.get(t, {}), **neu.get(t, {})} for t in sorted({*alt, *neu}) if t not in vorhanden}


def _offene_luecken(daten: pd.DataFrame, ticker: str, ende: date) -> list[date]:
    """Handelstage ohne Schluss ab `kurse.luecken_ab` bis `ende` (nur im Betriebsmodus, sonst keine)."""
    from tradingbot.backtest.tresor import im_betriebsmodus

    if daten.empty or not im_betriebsmodus():
        return []
    from tradingbot.betrieb.kalender import fehlende_handelstage
    from tradingbot.konfiguration import lade_konfiguration

    return fehlende_handelstage(daten.index, ticker, lade_konfiguration("daten")["kurse"]["luecken_ab"], ende)


def _abruf_her(meta: dict) -> timedelta:
    try:
        return _jetzt() - datetime.fromisoformat(meta["abgerufen_um"])
    except (KeyError, TypeError, ValueError):
        return timedelta.max


def _zusammenfuehren(alt: pd.DataFrame, neu: pd.DataFrame) -> tuple[pd.DataFrame, bool]:
    """Fügt neue Kurse an. Gibt False zurück, wenn die überlappenden Schlusskurse nicht passen."""
    gemeinsam = alt.index.intersection(neu.index)
    if len(gemeinsam):
        abweichung = (neu.loc[gemeinsam, "close"] / alt.loc[gemeinsam, "close"] - 1).abs().max()
        if abweichung > TOLERANZ_ABGLEICH:
            return alt, False
    kombiniert = pd.concat([alt, neu])
    kombiniert = kombiniert[~kombiniert.index.duplicated(keep="last")].sort_index()
    return kombiniert, True


def _im_betrieb() -> bool:
    from tradingbot.backtest.tresor import im_betriebsmodus

    return im_betriebsmodus()


def _als_datum(wert) -> date:
    return pd.Timestamp(wert).date()


def kurscache() -> ParquetCache:
    """Standard-Cache für Kurse: im Betriebsmodus der eigene Cache des Betriebs (daten/betrieb/cache/kurse, Befund 5,
    betrieb/kurscache.py), sonst daten/cache/kurse. So kann ein Betriebslauf die Entwicklungsdaten nie verändern."""
    from tradingbot.backtest.tresor import im_betriebsmodus

    if im_betriebsmodus():
        from tradingbot.betrieb.kurscache import betriebs_kurscache

        return betriebs_kurscache()
    return standard_cache()


def lade_kurse(
    ticker: str,
    start,
    ende=None,
    *,
    cache: ParquetCache | None = None,
    abrufer: Abrufer | None = None,
    heute: date | None = None,
) -> pd.DataFrame:
    """Tageskerzen eines Tickers von `start` bis `ende` (inklusive), in Handelswährung.

    Spalten: open, high, low, close (splitbereinigt), volume, dividende (je Aktie am Ex-Tag),
    split (Faktor am Split-Tag, sonst 0). Index `datum`. Währung steht in `df.attrs["waehrung"]`.
    Fehlende Zeiträume werden nachgeladen, bereits geladene kommen aus dem Cache (ohne `cache`: `kurscache()`).
    """
    heute = heute or date.today()
    cache = cache or kurscache()
    abrufer = abrufer or yfinance_abruf
    start = _als_datum(start)
    ende = min(_als_datum(ende) if ende is not None else heute, heute - timedelta(days=1))
    if ende < start:
        return _mit_attrs(normalisieren(None), ticker, None)

    daten, meta = cache.lesen(BEREICH, ticker)
    geaendert = False
    vermerk, falsch = vermerke_pruefen(ticker, dict(meta.get("ohne_schluss") or {}), meta.get("abgerufen_um"))
    if falsch:
        log.warning("%s: Eröffnung, Hoch und Tief vom %s entfernt, erst nach der nächsten Eröffnung abgerufen", ticker, ", ".join(falsch))
    nachgetragen = dict(meta.get("nachgetragen") or {})
    if daten is None:
        daten, waehrung, vermerk = _vollabruf(ticker, start, ende, abrufer)
        von, bis, geaendert = start, ende, True
    else:
        von, bis = date.fromisoformat(meta["von"]), date.fromisoformat(meta["bis"])
        waehrung = meta.get("waehrung")
        teilabrufe = []
        if start < von:
            teilabrufe.append((start, von + timedelta(days=UEBERLAPPUNG_TAGE)))
        luecken = sorted({*_offene_luecken(daten, ticker, ende),
                          *(d for t in nachgetragen if (d := date.fromisoformat(t)) <= ende)})
        if ende > bis:
            teilabrufe.append((min([bis, *luecken]) - timedelta(days=UEBERLAPPUNG_TAGE), ende))
        elif luecken and _abruf_her(meta) >= timedelta(minutes=LUECKE_NEU_NACH_MINUTEN):
            teilabrufe.append((luecken[0] - timedelta(days=UEBERLAPPUNG_TAGE), ende))
        for teil_start, teil_ende in teilabrufe:
            roh, waehrung_neu = abrufer(ticker, teil_start, teil_ende)
            waehrung = waehrung or waehrung_neu
            neu, vermerk_neu = ohne_schluss_trennen(normalisieren(roh))
            vermerk_neu = vermerke_pruefen(ticker, vermerk_neu, _jetzt().isoformat(timespec="seconds"))[0]
            ersetzt = [t for t in nachgetragen if pd.Timestamp(t) in neu.index]      # Yahoo hat geliefert: Yahoo gilt
            daten = daten.drop(index=[pd.Timestamp(t) for t in ersetzt], errors="ignore")
            for t in ersetzt:
                log.warning("%s: Yahoo liefert den Schluss vom %s, nachgetragener Wert (%s) entfällt", ticker, t, nachgetragen.pop(t)["quelle"])
            daten, passt = _zusammenfuehren(daten, neu)
            if not passt:
                log.warning("%s: Bereinigung hat sich geändert (Split oder Korrektur), lade komplette Historie neu", ticker)
                von, bis = min(start, von), max(ende, bis)
                daten, waehrung, vermerk = _vollabruf(ticker, von, bis, abrufer)
                nachgetragen = {}                            # neue Historie: offene Tage erscheinen wieder als Lücke
                geaendert = True
                break
            vermerk = _vermerk_ergaenzen(vermerk, vermerk_neu, daten.index)
            geaendert = True
        von, bis = min(start, von), max(ende, bis)

    daten = daten[daten.index < pd.Timestamp(heute)]
    abgerufen_um = meta.get("abgerufen_um")
    if geaendert:
        abgerufen_um = _jetzt().isoformat(timespec="seconds")
        for befund in pruefe_kurse(daten, heute=heute):
            log.warning("%s: %s", ticker, befund)
    if geaendert or (falsch and _im_betrieb()):                # bereinigter Vermerk: gespeichert mit der alten Abrufzeit
        cache.schreiben(
            BEREICH,
            ticker,
            daten,
            {
                "quelle": "yfinance",
                "von": von.isoformat(),
                "bis": bis.isoformat(),
                "waehrung": waehrung,
                "abgerufen_um": abgerufen_um,
                **({"ohne_schluss": vermerk} if vermerk else {}),
                **({"nachgetragen": nachgetragen} if nachgetragen else {}),
            },
        )
    from tradingbot.backtest.tresor import begrenze

    auswahl = begrenze(daten.loc[pd.Timestamp(start) : pd.Timestamp(ende)]).copy()   # Tresor: nur bis zur Datumsgrenze
    auswahl = _mit_attrs(auswahl, ticker, waehrung)
    auswahl.attrs["abgerufen_um"] = abgerufen_um  # Datenstand, für die Ablage je Backtest-Lauf
    vermerk = {t: v for t, v in vermerk.items() if start <= date.fromisoformat(t) <= ende}
    if vermerk:
        auswahl.attrs["ohne_schluss"] = vermerk
    if nachgetragen := {t: v for t, v in nachgetragen.items() if start <= date.fromisoformat(t) <= ende}:
        auswahl.attrs["nachgetragen"] = nachgetragen
    return auswahl


def _vollabruf(ticker: str, start: date, ende: date, abrufer: Abrufer) -> tuple[pd.DataFrame, str | None, dict]:
    roh, waehrung = abrufer(ticker, start, ende)
    daten, vermerk = ohne_schluss_trennen(normalisieren(roh))
    vermerk = vermerke_pruefen(ticker, vermerk, _jetzt().isoformat(timespec="seconds"))[0]
    if daten.empty and (ende - start).days > 10:
        raise DatenFehler(f"Keine Kurse für {ticker} zwischen {start} und {ende} (Ticker falsch oder nicht gelistet?)")
    return daten, waehrung, vermerk


def _mit_attrs(daten: pd.DataFrame, ticker: str, waehrung: str | None) -> pd.DataFrame:
    daten.attrs["ticker"] = ticker
    daten.attrs["waehrung"] = waehrung
    return daten


def in_euro(kurse: pd.DataFrame, waehrung: str | None, eur_kurs: pd.Series | None = None) -> pd.DataFrame:
    """Rechnet Preise und Dividenden in Euro um.

    Formel: Preis_EUR,t = Preis_FW,t / S_t, mit S_t = Einheiten Fremdwährung je 1 EUR (z.B. EURUSD=X).
    Annahmen: Wechselkurs desselben Tages (Yahoo-Tagesschluss, London); fehlt er (unterschiedliche
    Feiertage), gilt der letzte bekannte Kurs, höchstens 5 Tage alt. Kein Blick in die Zukunft.
    Währungskosten beim Umtausch kommen im Backtest dazu, nicht hier.
    Pence-Notierungen (GBp/GBX) werden durch 100 geteilt.
    """
    if waehrung is None:
        raise DatenFehler(f"Währung für {kurse.attrs.get('ticker', '?')} unbekannt")
    faktor = 1.0
    if waehrung in ("GBp", "GBX"):
        waehrung, faktor = "GBP", 0.01
    ergebnis = kurse.copy()
    if waehrung == "EUR":
        ergebnis[PREIS_SPALTEN] = ergebnis[PREIS_SPALTEN] * faktor
    else:
        if eur_kurs is None or eur_kurs.empty:
            raise DatenFehler(f"Wechselkurs EUR/{waehrung} fehlt")
        gesamt_index = kurse.index.union(eur_kurs.index)
        fx = eur_kurs.reindex(gesamt_index).ffill(limit=5).reindex(kurse.index)
        if fx.isna().any():
            erster = fx[fx.isna()].index[0].date()
            raise DatenFehler(f"Wechselkurs EUR/{waehrung} fehlt für {int(fx.isna().sum())} Tage, erstmals {erster}")
        for spalte in PREIS_SPALTEN:
            ergebnis[spalte] = ergebnis[spalte] * faktor / fx
    ergebnis.attrs = {**kurse.attrs, "waehrung": "EUR", "originalwaehrung": waehrung}
    if waehrung != "EUR" or faktor != 1.0:
        ergebnis.attrs.pop("ohne_schluss", None)             # Vermerk steht in Handelswährung, nicht umgerechnet
    return ergebnis


def lade_kurse_eur(ticker: str, start, ende=None, *, konfig: dict | None = None, **kwargs) -> pd.DataFrame:
    """Wie `lade_kurse`, aber in Euro umgerechnet (Wechselkurs-Ticker aus config/daten.yaml)."""
    from tradingbot.konfiguration import lade_konfiguration

    kurse = lade_kurse(ticker, start, ende, **kwargs)
    waehrung = kurse.attrs.get("waehrung")
    if kurse.empty:
        return kurse
    basis = "GBP" if waehrung in ("GBp", "GBX") else waehrung
    if basis in (None, "EUR"):
        return in_euro(kurse, waehrung)  # bei unbekannter Währung: DatenFehler
    konfig = konfig or lade_konfiguration("daten")
    fx_ticker = konfig["kurse"]["wechselkurse"].get(basis, f"EUR{basis}=X")
    fx_start = pd.Timestamp(start) - pd.Timedelta(days=10)  # Puffer für das Auffüllen an Feiertagen
    fx = lade_kurse(fx_ticker, fx_start, ende, **kwargs)["close"]
    return in_euro(kurse, waehrung, fx)


def echte_anteilspreise(kurse: pd.DataFrame, ticker: str, massnahmen: list[dict]) -> pd.DataFrame:
    """Macht Splits rückgängig, die Yahoo rückwirkend bereinigt, aber nicht als Ereignis führt (config/daten.yaml
    `kapitalmassnahmen`): Preise und Ausschüttungen vor dem Split-Tag × Verhältnis, Volumen ÷ Verhältnis. Für ganze Stücke
    und Mindestorder zählen die echten Anteilspreise; Renditen bleiben unverändert."""
    k = kurse.copy()
    for m in massnahmen:
        if m["ticker"] != ticker or m.get("art") != "split":
            continue
        vor = k.index < pd.Timestamp(str(m["datum"]))
        v = float(m["verhaeltnis"])
        for spalte in ("open", "high", "low", "close", "dividende"):
            if spalte in k.columns:
                k.loc[vor, spalte] = k.loc[vor, spalte] * v
        if "volume" in k.columns:
            k.loc[vor, "volume"] = k.loc[vor, "volume"] / v
    return k
