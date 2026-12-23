"""Gemeinsamer Kern: fehlender Schlusskurs aus einer zweiten Quelle, nur nach Jakobs Freigabe je Tag (Xetra: Alpha Vantage,
betrieb/xetra_nachtrag.py; US-Titel: Tiingo, betrieb/us_nachtrag.py; docs/BETRIEB.md).

Regeln für beide Quellen:
- Nie über vorhandene Werte: nur Handelstage ab `kurse.luecken_ab`, die in der Kursreihe des Betriebs fehlen.
- Nie bei Verdacht auf fortgeschriebenen Kurs (`alphavantage.fortgeschrieben`: Eröffnung = Hoch = Tief = Schluss oder
  Schluss = Vortagesschluss) und nie, wenn die Kerze nicht zu Eröffnung, Hoch und Tief passt, die Yahoo für den Tag liefert.
- Der Tag muss abgeschlossen sein, und die Reihe muss nach diesem Tag abgerufen worden sein.
- Eine nicht mögliche Gegenprobe ist keine bestandene (Jakob 23.12.2026): Je Titel steht „bestätigt“, „abgelehnt“ oder „ungeprüft“
  (`stand`). Was daraus folgt, legt die Hülle der Quelle fest.
- Quelle: Metadaten der Kursdatei (`nachgetragen`), angehängtes Protokoll `nachtraege.jsonl` in der Ablage der Quelle und
  eine Zeile im Tagesbericht. Liefert Yahoo den Schluss später, gilt Yahoo, und der Vermerk entfällt (daten/kurse.py).
"""
from __future__ import annotations

import shutil
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Callable

import pandas as pd

from tradingbot.daten import alphavantage as av


@dataclass(frozen=True)
class Quelle:
    name: str                                                # z. B. „Alpha Vantage“; steht im Vermerk und im Tagesbericht
    boerse: str                                              # für die Meldung „kein …-Handelstag“
    ablage: Callable[[], Path]                               # Ordner für Protokoll und Sicherungen
    fusszeile: str


def pruefen(quelle: Quelle, ticker: str, tag: date, reihe: pd.DataFrame | None, abgerufen: datetime | None, kurse: pd.DataFrame | None,
            meta: dict, *, heute: date, luecken_ab: date, toleranz: float) -> dict:
    """Vorschlag für einen Titel: {ticker, zeile, vermerk, gruende, arten, hinweise}; `gruende` nicht leer: nicht eintragbar.
    `arten`: „spanne“ (Eröffnung, Hoch oder Tief passt nicht), „schluss“ (der Schluss selbst ist zweifelhaft), „ablauf“ (Zeitpunkt, Daten)."""
    from tradingbot.betrieb.kalender import boerse_von, ist_handelstag

    from tradingbot.daten.kurse import vermerke_pruefen

    t, gruende, arten, hinweise, zeile = pd.Timestamp(tag), [], set(), [], None
    vermerke, falsch = vermerke_pruefen(ticker, dict(meta.get("ohne_schluss") or {}), meta.get("abgerufen_um"))
    vermerk = vermerke.get(str(tag)) or {}
    if tag >= heute:
        gruende.append("Tag ist noch nicht abgeschlossen")
    if tag < luecken_ab:
        gruende.append(f"vor {luecken_ab:%d.%m.%Y}, diese Tage bleiben unberührt")
    if not ist_handelstag(boerse_von(ticker), tag):
        gruende.append(f"kein {quelle.boerse}-Handelstag")
    if kurse is None or kurse.empty:
        gruende.append("keine Kursreihe im Betrieb")
    elif t in kurse.index:
        gruende.append("Schlusskurs ist schon vorhanden")
    elif t < kurse.index[0]:
        gruende.append("vor Beginn der Kursreihe")
    if reihe is None or t not in reihe.index:
        gruende.append(f"{quelle.name} hat keinen Wert für den Tag")
    else:
        zeile = {s: float(reihe.loc[t, s]) for s in ("open", "high", "low", "close", "volume")}
        if abgerufen is None or abgerufen.date() <= tag:
            gruende.append("Abruf vom selben Tag, Schluss kann vorläufig sein")
        vor = reihe[reihe.index < t]["close"]
        if (g := av.fortgeschrieben(zeile, vor.iloc[-1] if len(vor) else None)):
            gruende.append(f"Verdacht auf fortgeschriebenen Kurs ({g})")
            arten.add("schluss")
        if not 0 < zeile["low"] <= min(zeile["open"], zeile["close"]) <= max(zeile["open"], zeile["close"]) <= zeile["high"]:
            gruende.append("Kerze ist in sich nicht stimmig")
            arten.add("schluss")
        else:
            for s, name in (("open", "Eröffnung"), ("high", "Hoch"), ("low", "Tief")):
                if vermerk.get(s) and abs(zeile[s] / vermerk[s] - 1) > toleranz:
                    gruende.append(f"{name} passt nicht zu Yahoo ({zeile[s]} gegen {vermerk[s]:.4f}, {zeile[s] / vermerk[s] - 1:+.2%})")
                    arten.add("spanne")
        if not vermerk:
            hinweise.append("Gegenprobe von Eröffnung, Hoch und Tief entfällt: Yahoo-Werte erst nach der nächsten Eröffnung geholt" if str(tag) in falsch
                            else "Yahoo liefert für den Tag weder Eröffnung noch Hoch oder Tief, keine Gegenprobe möglich")
        if kurse is not None and not kurse.empty and (davor := kurse.index[kurse.index < t]).size:
            sprung = zeile["close"] / float(kurse.loc[davor[-1], "close"]) - 1
            hinweise.append(f"Änderung gegen den letzten Yahoo-Schluss vom {davor[-1]:%d.%m.%Y}: {sprung:+.2%}")
    return {"ticker": ticker, "zeile": zeile, "vermerk": vermerk, "gruende": gruende, "arten": arten or ({"ablauf"} if gruende else set()),
            "hinweise": hinweise}


BESTAETIGT, ABGELEHNT, UNGEPRUEFT, OFFEN = "bestätigt", "abgelehnt", "ungeprüft", "offen"


def stand(v: dict) -> str:
    """Bestätigt nur, wenn Eröffnung, Hoch und Tief von Yahoo für diesen Tag vorlagen und passen."""
    if v.get("offen"):
        return OFFEN
    if v["gruende"]:
        return ABGELEHNT
    return BESTAETIGT if all(v["vermerk"].get(s) for s in ("open", "high", "low")) else UNGEPRUEFT


def luecken_ab() -> date:
    from tradingbot.konfiguration import lade_konfiguration

    return pd.Timestamp(str(lade_konfiguration("daten")["kurse"]["luecken_ab"])).date()


def eintragen(quelle: Quelle, tag: date, vorschlaege: list[dict], freigabe: str, jetzt: datetime) -> list[str]:
    """Trägt die eintragbaren Titel ein. Der Aufrufer hält die Laufsperre und hat die Freigabe für genau diesen Tag."""
    from tradingbot.betrieb.xetra_gegenprobe import _anhaengen
    from tradingbot.daten.kurse import BEREICH, SPALTEN, kurscache
    from tradingbot.daten.schicht import lesepfad, schreibpfad

    if not freigabe.strip():
        raise ValueError("ohne Freigabe wird nichts eingetragen")
    cache, meldungen = kurscache(), []
    for v in vorschlaege:
        if v["gruende"] or v["zeile"] is None:
            continue
        t, ts = v["ticker"], pd.Timestamp(tag)
        kurse, meta = cache.lesen(BEREICH, t)                # frisch gelesen: nie über einen inzwischen gelieferten Wert
        if kurse is None or ts in kurse.index:
            meldungen.append(f"{t}: inzwischen vorhanden, nichts eingetragen")
            continue
        sicherung = schreibpfad(quelle.ablage() / "sicherung" / f"{t}_{jetzt:%Y%m%dT%H%M%S}.parquet")
        sicherung.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(lesepfad(cache.pfad(BEREICH, t)), sicherung)
        neu = pd.DataFrame([{**{s: 0.0 for s in SPALTEN}, **v["zeile"]}], index=pd.DatetimeIndex([ts], name=kurse.index.name))
        neu.index = neu.index.astype(kurse.index.dtype)
        reihe = pd.concat([kurse, neu[list(kurse.columns)]]).sort_index()
        ohne = {k: w for k, w in (meta.get("ohne_schluss") or {}).items() if k != str(tag)}
        eintrag = {"quelle": quelle.name, "eingetragen_um": jetzt.isoformat(timespec="seconds"), "freigabe": freigabe}
        meta = {k: w for k, w in meta.items() if k not in ("schluessel", "ohne_schluss")}
        meta["nachgetragen"] = {**(meta.get("nachgetragen") or {}), str(tag): eintrag}
        if ohne:
            meta["ohne_schluss"] = ohne
        _anhaengen(quelle.ablage() / "nachtraege.jsonl", {"tag": str(tag), "ticker": t, **v["zeile"], **eintrag, "yahoo_vermerk": v["vermerk"],
                                                          "sicherung": sicherung.name})
        cache.schreiben(BEREICH, t, reihe, meta)
        meldungen.append(f"{t}: Schluss {v['zeile']['close']} vom {tag:%d.%m.%Y} eingetragen (Quelle {quelle.name})")
    return meldungen


def anzeige(quelle: Quelle, tag: date, vorschlaege: list[dict], ungeprueft_eintragbar: bool = True) -> list[str]:
    aus = [f"Fehlender Schlusskurs {tag:%d.%m.%Y}, Werte von {quelle.name} (nichts eingetragen):"]
    for v in vorschlaege:
        z = v["zeile"]
        werte = "–" if z is None else f"O {z['open']} H {z['high']} T {z['low']} S {z['close']} Vol {z['volume']:.0f}"
        y = v["vermerk"]
        yahoo = f" | Yahoo O {y.get('open', 0):.3f} H {y.get('high', 0):.3f} T {y.get('low', 0):.3f}" if y else ""
        aus.append(f"  {v['ticker']:<8} {werte}{yahoo} → {_urteil(v, ungeprueft_eintragbar)}")
        aus += [f"           {h}" for h in v["hinweise"]]
    aus.append(f"  {quelle.fusszeile}")
    return aus


def _urteil(v: dict, ungeprueft_eintragbar: bool) -> str:
    s = stand(v)
    if s == BESTAETIGT:
        return "bestätigt, eintragbar"
    if s == UNGEPRUEFT:
        return "ungeprüft, " + ("eintragbar" if ungeprueft_eintragbar else "NICHT eintragbar: zweite Bestätigung des Schlusses fehlt")
    return f"{s}, NICHT eintragbar: " + "; ".join(v["gruende"])


def freigabe_einholen(tag: date) -> str | None:
    """Freigabe nur durch Eintippen in der Konsole und nur für genau diesen Tag."""
    import sys

    if not sys.stdin.isatty():
        print("Keine Konsole: Eine Freigabe ist nur durch Eintippen möglich. Nichts eingetragen.")
        return None
    text = input(f"Zum Eintragen der eintragbaren Titel tippen: FREIGABE {tag}\n> ").strip()
    if text != f"FREIGABE {tag}":
        print("Keine Freigabe. Nichts eingetragen.")
        return None
    return f"Konsole, {datetime.now():%Y-%m-%d %H:%M:%S}, Tag {tag}"
