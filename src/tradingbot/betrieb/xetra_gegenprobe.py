"""Wochenvergleich und tägliche Messung der Xetra-Schlusskurse bei Alpha Vantage (Jakob 22.12.2026; docs/BETRIEB.md,
Abschnitt „Zweite Quelle für Xetra“). Eigene Windows-Aufgaben, nicht Teil von Tageslauf oder SEC-Lauf: Ein Fehler hier kann
beide nicht aufhalten. Liest den Kurs-Cache des Betriebs nur (kein Yahoo-Abruf), schreibt nur `daten/betrieb/alphavantage`."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

from tradingbot.daten import alphavantage as av

UNTERORDNER = "alphavantage"


def ablage() -> Path:
    from tradingbot.betrieb.speicher import betriebspfad

    return betriebspfad(f"{UNTERORDNER}/x").parent


def titel() -> list[str]:
    """Die 12 Xetra-Titel: SPYI.DE (Core, Regime) und das Satellite-Universum."""
    from tradingbot.konfiguration import lade_konfiguration

    return ["SPYI.DE", *(e["ticker"] for e in lade_konfiguration("technik")["universum"]["etfs"])]


def _messungen() -> Path:
    return ablage() / "messung.jsonl"


def _zeilen(pfad: Path) -> list[dict]:
    from tradingbot.daten.schicht import lesepfad

    p = lesepfad(pfad)
    return [json.loads(z) for z in p.read_text(encoding="utf-8").splitlines() if z.strip()] if p.exists() else []


def _anhaengen(pfad: Path, zeile: dict) -> None:
    """Nur anhängen; in der Probe wird zuerst der bisherige Stand in die Schicht übernommen."""
    from tradingbot.daten.schicht import lesepfad, schreibpfad

    quelle, ziel = lesepfad(pfad), schreibpfad(pfad)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    if quelle != ziel and quelle.exists() and not ziel.exists():
        ziel.write_bytes(quelle.read_bytes())
    with ziel.open("a", encoding="utf-8") as f:
        f.write(json.dumps(zeile, ensure_ascii=False) + "\n")


def titel_der_messung(paar: list[str], heute: date, schon: set[str]) -> str | None:
    """Nächster heute noch nicht gemessener Titel; an ungeraden Tagen (fortlaufend gezählt) in umgekehrter Reihenfolge."""
    reihe = list(paar) if heute.toordinal() % 2 == 0 else list(reversed(paar))
    return next((t for t in reihe if t not in schon), None)


def messen(client, konfig: dict, jetzt: datetime) -> str:
    """Ein Abruf: Liegt der Schluss von heute vor? Hält Uhrzeit, Schluss und den Verdacht auf Fortschreibung fest."""
    from tradingbot.betrieb.kalender import boerse_von, ist_handelstag

    heute = jetzt.date()
    if not ist_handelstag(boerse_von("SPYI.DE"), heute):
        return f"{heute:%d.%m.%Y} ist kein Xetra-Handelstag – keine Messung"
    t = titel_der_messung(konfig["taeglich"], heute, {z["ticker"] for z in _zeilen(_messungen()) if z["tag"] == str(heute)})
    if t is None:
        return "heute schon beide Titel gemessen – kein Abruf"
    zeile = {"tag": str(heute), "zeit": jetzt.isoformat(timespec="seconds"), "ticker": t}
    try:
        k = client.holen(t)
        da = pd.Timestamp(heute) in k.index
        vor = k[k.index < pd.Timestamp(heute)]["close"]
        zeile |= {"schluss_da": da, "letzter_tag": str(k.index[-1].date()), "schluss": float(k.loc[pd.Timestamp(heute), "close"]) if da else None,
                  "fortgeschrieben": av.fortgeschrieben(k.loc[pd.Timestamp(heute)], vor.iloc[-1] if len(vor) else None) if da else None}
    except av.SchluesselFehlt:
        raise
    except av.AlphaVantageFehler as f:
        zeile["fehler"] = str(f)
    _anhaengen(_messungen(), zeile)
    if "fehler" in zeile:
        return f"{t}: {zeile['fehler']}"
    if not zeile["schluss_da"]:
        return f"{t}: Schluss von heute um {jetzt:%H:%M} noch nicht da (letzter Tag {zeile['letzter_tag']})"
    return f"{t}: Schluss von heute um {jetzt:%H:%M} da: {zeile['schluss']}" + (
        f" – Verdacht auf Fortschreibung ({zeile['fortgeschrieben']})" if zeile["fortgeschrieben"] else "")


def wochenvergleich(client, konfig: dict, jetzt: datetime, *, yahoo=None, erneut: bool = False) -> list[str]:
    """Alle 12 Titel gegen den Kurs-Cache des Betriebs. Scheitert ein Titel, laufen die übrigen weiter; am Limit ist Schluss."""
    if yahoo is None:
        from tradingbot.risiko.var import cache_kurse

        yahoo = cache_kurse()
    pfad = ablage() / "wochenvergleich.jsonl"
    letzter = max((date.fromisoformat(z["tag"]) for z in _zeilen(pfad) if z["titel"]), default=None)
    if letzter and not erneut and jetzt.date() - letzter < timedelta(days=int(konfig["woche_mindestabstand_tage"])):
        return [f"letzter Wochenvergleich am {letzter:%d.%m.%Y} – kein Abruf"]
    ergebnisse, fehler = [], {}
    for t in titel():
        try:
            ergebnisse.append(av.vergleichen(t, client.holen(t), yahoo(t), bis=jetzt.date() - timedelta(days=1), toleranz=float(konfig["toleranz"])))
        except av.SchluesselFehlt:
            raise
        except av.LimitErreicht as f:
            fehler[t] = str(f)
            break
        except av.AlphaVantageFehler as f:
            fehler[t] = str(f)
    zeile = {"tag": str(jetzt.date()), "zeit": jetzt.isoformat(timespec="seconds"), "titel": ergebnisse, "fehler": fehler,
             "fehlend": [t for t in titel() if t not in {e["ticker"] for e in ergebnisse}]}
    _anhaengen(pfad, zeile)
    return bericht(zeile)


def bericht(zeile: dict) -> list[str]:
    e = zeile["titel"]
    aus = [f"Wochenvergleich Alpha Vantage gegen Yahoo: {len(e)} Titel, {sum(x['tage'] for x in e)} gemeinsame Schlusskurse, "
           f"{sum(len(x['abweichungen']) for x in e)} abweichend, {sum(len(x['flach']) for x in e)} Kerzen mit Verdacht auf Fortschreibung"]
    for x in e:
        for a in x["abweichungen"]:
            aus.append(f"  {x['ticker']} {a['tag']}: Alpha Vantage {a['alpha_vantage']}, Yahoo {a['yahoo']:.4f}, {a['rel']:+.3%}"
                       + (f" – von der Regel erkannt ({a['flach']})" if a["flach"] else " – von der Regel NICHT erkannt"))
        if x["nur_av"]:
            aus.append(f"  {x['ticker']}: bei Yahoo fehlt {', '.join(x['nur_av'])}")
        if x["nur_yahoo"]:
            aus.append(f"  {x['ticker']}: bei Alpha Vantage fehlt {', '.join(x['nur_yahoo'])}")
    aus += [f"  {t}: {f}" for t, f in zeile["fehler"].items()]
    if zeile["fehlend"]:
        aus.append(f"  nicht verglichen: {', '.join(zeile['fehlend'])}")
    return aus
