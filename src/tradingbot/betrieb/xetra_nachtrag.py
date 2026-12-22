"""Fehlender Xetra-Schlusskurs aus Alpha Vantage, nur nach Jakobs Freigabe je Tag (Jakob 22.12.2026; docs/BETRIEB.md,
Abschnitt „Zweite Quelle für Xetra“). Keine Automatik: Aufruf nur über tools/xetra_nachtragen.py.

Regeln:
- Nie über vorhandene Werte: nur Handelstage ab `kurse.luecken_ab`, die in der Kursreihe des Betriebs fehlen.
- Nie bei Verdacht auf fortgeschriebenen Kurs (`alphavantage.fortgeschrieben`: Eröffnung = Hoch = Tief = Schluss oder
  Schluss = Vortagesschluss) und nie, wenn die Kerze nicht zu Eröffnung, Hoch und Tief passt, die Yahoo für den Tag liefert.
- Der Tag muss abgeschlossen sein, und die Reihe muss nach diesem Tag abgerufen worden sein.
- Quelle: Metadaten der Kursdatei (`nachgetragen`), angehängtes Protokoll `alphavantage/nachtraege.jsonl` und eine Zeile
  im Tagesbericht. Liefert Yahoo den Schluss später, gilt Yahoo, und der Vermerk entfällt (daten/kurse.py).
- Eine Ausschüttung oder ein Split am nachgetragenen Tag ist aus dieser Quelle nicht zu sehen; das steht in der Anzeige.
"""
from __future__ import annotations

import shutil
from datetime import date, datetime

import pandas as pd

from tradingbot.betrieb import xetra_gegenprobe as gp
from tradingbot.daten import alphavantage as av

QUELLE = "Alpha Vantage"


def pruefen(ticker: str, tag: date, av_reihe: pd.DataFrame | None, abgerufen: datetime | None, kurse: pd.DataFrame | None, meta: dict,
            *, heute: date, luecken_ab: date, toleranz: float) -> dict:
    """Vorschlag für einen Titel: {ticker, zeile, vermerk, gruende, hinweise}; `gruende` nicht leer: nicht eintragbar."""
    from tradingbot.betrieb.kalender import boerse_von, ist_handelstag

    t, gruende, hinweise, zeile = pd.Timestamp(tag), [], [], None
    vermerk = (meta.get("ohne_schluss") or {}).get(str(tag)) or {}
    if tag >= heute:
        gruende.append("Tag ist noch nicht abgeschlossen")
    if tag < luecken_ab:
        gruende.append(f"vor {luecken_ab:%d.%m.%Y}, diese Tage bleiben unberührt")
    if not ist_handelstag(boerse_von(ticker), tag):
        gruende.append("kein Xetra-Handelstag")
    if kurse is None or kurse.empty:
        gruende.append("keine Kursreihe im Betrieb")
    elif t in kurse.index:
        gruende.append("Schlusskurs ist schon vorhanden")
    elif t < kurse.index[0]:
        gruende.append("vor Beginn der Kursreihe")
    if av_reihe is None or t not in av_reihe.index:
        gruende.append("Alpha Vantage hat keinen Wert für den Tag")
    else:
        zeile = {s: float(av_reihe.loc[t, s]) for s in ("open", "high", "low", "close", "volume")}
        if abgerufen is None or abgerufen.date() <= tag:
            gruende.append("Abruf vom selben Tag, Schluss kann vorläufig sein")
        vor = av_reihe[av_reihe.index < t]["close"]
        if (g := av.fortgeschrieben(zeile, vor.iloc[-1] if len(vor) else None)):
            gruende.append(f"Verdacht auf fortgeschriebenen Kurs ({g})")
        if not 0 < zeile["low"] <= min(zeile["open"], zeile["close"]) <= max(zeile["open"], zeile["close"]) <= zeile["high"]:
            gruende.append("Kerze ist in sich nicht stimmig")
        else:
            for s, name in (("open", "Eröffnung"), ("high", "Hoch"), ("low", "Tief")):
                if vermerk.get(s) and abs(zeile[s] / vermerk[s] - 1) > toleranz:
                    gruende.append(f"{name} passt nicht zu Yahoo ({zeile[s]} gegen {vermerk[s]:.4f})")
        if not vermerk:
            hinweise.append("Yahoo liefert für den Tag weder Eröffnung noch Hoch oder Tief, keine Gegenprobe möglich")
        if kurse is not None and not kurse.empty and (davor := kurse.index[kurse.index < t]).size:
            sprung = zeile["close"] / float(kurse.loc[davor[-1], "close"]) - 1
            hinweise.append(f"Änderung gegen den letzten Yahoo-Schluss vom {davor[-1]:%d.%m.%Y}: {sprung:+.2%}")
    return {"ticker": ticker, "zeile": zeile, "vermerk": vermerk, "gruende": gruende, "hinweise": hinweise}


def vorschlaege(tag: date, client, konfig: dict, jetzt: datetime) -> list[dict]:
    """Prüft alle 12 Titel. Alpha Vantage wird nur für Titel befragt, denen der Tag fehlt und deren abgelegte Reihe zu alt ist."""
    from tradingbot.daten.kurse import BEREICH, kurscache
    from tradingbot.konfiguration import lade_konfiguration

    cache, aus = kurscache(), []
    ab = pd.Timestamp(str(lade_konfiguration("daten")["kurse"]["luecken_ab"])).date()
    for t in gp.titel():
        kurse, meta = cache.lesen(BEREICH, t)
        if kurse is not None and pd.Timestamp(tag) in kurse.index:
            aus.append({"ticker": t, "zeile": None, "vermerk": {}, "gruende": ["Schlusskurs ist schon vorhanden"], "hinweise": []})
            continue
        reihe, um = client.abgelegt(t)
        fehler = None
        if um is None or um.date() <= tag:
            try:
                reihe, um = client.holen(t), jetzt
            except av.AlphaVantageFehler as f:
                fehler = str(f)
        v = pruefen(t, tag, reihe, um, kurse, meta, heute=jetzt.date(), luecken_ab=ab, toleranz=float(konfig["nachtrag"]["toleranz_spanne"]))
        if fehler:
            v["hinweise"].append(fehler)
        aus.append(v)
    return aus


def eintragen(tag: date, vorschlaege_: list[dict], freigabe: str, jetzt: datetime) -> list[str]:
    """Trägt die eintragbaren Titel ein. Der Aufrufer hält die Laufsperre und hat die Freigabe für genau diesen Tag."""
    from tradingbot.daten.kurse import BEREICH, SPALTEN, kurscache
    from tradingbot.daten.schicht import lesepfad, schreibpfad

    if not freigabe.strip():
        raise ValueError("ohne Freigabe wird nichts eingetragen")
    cache, meldungen = kurscache(), []
    for v in vorschlaege_:
        if v["gruende"] or v["zeile"] is None:
            continue
        t, ts = v["ticker"], pd.Timestamp(tag)
        kurse, meta = cache.lesen(BEREICH, t)                # frisch gelesen: nie über einen inzwischen gelieferten Wert
        if kurse is None or ts in kurse.index:
            meldungen.append(f"{t}: inzwischen vorhanden, nichts eingetragen")
            continue
        sicherung = schreibpfad(gp.ablage() / "sicherung" / f"{t}_{jetzt:%Y%m%dT%H%M%S}.parquet")
        sicherung.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(lesepfad(cache.pfad(BEREICH, t)), sicherung)
        neu = pd.DataFrame([{**{s: 0.0 for s in SPALTEN}, **v["zeile"]}], index=pd.DatetimeIndex([ts], name=kurse.index.name))
        neu.index = neu.index.astype(kurse.index.dtype)
        reihe = pd.concat([kurse, neu[list(kurse.columns)]]).sort_index()
        ohne = {k: w for k, w in (meta.get("ohne_schluss") or {}).items() if k != str(tag)}
        eintrag = {"quelle": QUELLE, "eingetragen_um": jetzt.isoformat(timespec="seconds"), "freigabe": freigabe}
        meta = {k: w for k, w in meta.items() if k not in ("schluessel", "ohne_schluss")}
        meta["nachgetragen"] = {**(meta.get("nachgetragen") or {}), str(tag): eintrag}
        if ohne:
            meta["ohne_schluss"] = ohne
        gp._anhaengen(gp.ablage() / "nachtraege.jsonl", {"tag": str(tag), "ticker": t, **v["zeile"], **eintrag, "yahoo_vermerk": v["vermerk"],
                                                          "sicherung": sicherung.name})
        cache.schreiben(BEREICH, t, reihe, meta)
        meldungen.append(f"{t}: Schluss {v['zeile']['close']} vom {tag:%d.%m.%Y} eingetragen (Quelle {QUELLE})")
    return meldungen


def anzeige(tag: date, vorschlaege_: list[dict]) -> list[str]:
    aus = [f"Fehlender Schlusskurs {tag:%d.%m.%Y}, Werte von {QUELLE} (nichts eingetragen):"]
    for v in vorschlaege_:
        z = v["zeile"]
        werte = "–" if z is None else f"O {z['open']} H {z['high']} T {z['low']} S {z['close']} Vol {z['volume']:.0f}"
        y = v["vermerk"]
        yahoo = f" | Yahoo O {y.get('open', 0):.3f} H {y.get('high', 0):.3f} T {y.get('low', 0):.3f}" if y else ""
        aus.append(f"  {v['ticker']:<8} {werte}{yahoo} → " + ("eintragbar" if not v["gruende"] else "NICHT eintragbar: " + "; ".join(v["gruende"])))
        aus += [f"           {h}" for h in v["hinweise"]]
    aus.append("  Ausschüttungen und Splits an diesem Tag sind aus dieser Quelle nicht zu sehen.")
    return aus
