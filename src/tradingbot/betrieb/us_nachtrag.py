"""Fehlender US-Schlusskurs aus Tiingo, nur nach Jakobs Freigabe je Tag (Jakob 23.12.2026; docs/BETRIEB.md, Abschnitt
„Zweite Quelle für US-Titel“). Keine Automatik: Aufruf nur über tools/us_nachtragen.py. Prüf- und Eintragsregeln wie bei Xetra
(betrieb/schluss_nachtrag.py), dazu:

- Titel: Bestand der Bücher und Top 40 von Fundamental A und B laut letztem Tageslauf (`abspaltung/ziele.json`), dazu von Hand
  genannte. Abgefragt wird nur, wem der Tag fehlt.
- Erst nach 20:00 Uhr New York (02:00 Uhr deutscher Zeit am Folgetag): So lange korrigiert Tiingo den Schluss.
- Der Tageslauf muss Yahoo schon nach dem Tag gefragt haben, sonst steht nicht fest, dass Yahoo ihn nicht liefert.
- Der letzte gemeinsame Schluss davor muss bei beiden Quellen gleich sein (gleiche Aktie, gleiche Splitbasis).
- Yahoo beschriftet beim Abruf „bis zum Vortag“ Eröffnung, Hoch und Tief des laufenden Tages mit dem Vortag (Befund 23.12.2026).
  Ein Vermerk, der nach der nächsten US-Eröffnung geholt wurde, gehört deshalb nicht sicher zum Tag und zählt nicht als Gegenprobe.
- Nennt Tiingo ab dem Tag einen Split, wird nicht eingetragen. Eine Dividende wird angezeigt und mit eingetragen.
- Antworten liegen in der Ablage; ein Abbruch an der Stundengrenze lässt sich mit demselben Aufruf fortsetzen.
"""
from __future__ import annotations

import json
import os
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pandas as pd

from tradingbot.betrieb import schluss_nachtrag as kern
from tradingbot.daten.abruf import DatenFehler
from tradingbot.daten.tiingo import TIINGO_API, TiingoLimitErreicht, normalisieren
from tradingbot.daten.tiingo_zaehler import GrenzeErreicht

UNTERORDNER = "tiingo_nachtrag"
KORREKTUR_BIS = time(20, 0)                                  # New York; laut Tiingo-Dokumentation (23.12.2026)
EROEFFNUNG = time(9, 30)                                     # New York
BERLIN, NEW_YORK = ZoneInfo("Europe/Berlin"), ZoneInfo("America/New_York")


def ablage():
    from tradingbot.betrieb.speicher import betriebspfad

    return betriebspfad(f"{UNTERORDNER}/x").parent


QUELLE = kern.Quelle("Tiingo", "NYSE", lambda: ablage(), "Yahoo gilt, sobald es den Schluss liefert. Nichts davon betrifft einen Tag, den Yahoo hat.")


def endgueltig_ab(tag: date) -> datetime:
    """Ab wann der Schluss eines Tags bei Tiingo als endgültig gilt (deutsche Zeit, ohne Zeitzone)."""
    return datetime.combine(tag, KORREKTUR_BIS, tzinfo=NEW_YORK).astimezone(BERLIN).replace(tzinfo=None)


def naechste_eroeffnung(tag: date) -> datetime:
    """Eröffnung der ersten NYSE-Sitzung nach dem Tag (mit Zeitzone)."""
    from tradingbot.betrieb.kalender import ist_handelstag

    d = tag + timedelta(days=1)
    while not ist_handelstag("nyse", d):
        d += timedelta(days=1)
    return datetime.combine(d, EROEFFNUNG, tzinfo=NEW_YORK)


def _meta_mit_sicherem_vermerk(tag: date, meta: dict) -> tuple[dict, bool]:
    """(Metadaten, Vermerk verworfen?): Vermerk des Tags nur, wenn der Abruf vor der nächsten US-Eröffnung lag."""
    ohne = meta.get("ohne_schluss") or {}
    if str(tag) not in ohne:
        return meta, False
    um = meta.get("abgerufen_um")
    if um and datetime.fromisoformat(um) < naechste_eroeffnung(tag):
        return meta, False
    return {**meta, "ohne_schluss": {k: w for k, w in ohne.items() if k != str(tag)}}, True


def titel(zusaetzlich=()) -> tuple[list[str], str]:
    """(US-Titel: Bestand zuerst, dann Top 40, dann von Hand genannte; Stand der Liste)."""
    from tradingbot.betrieb import abspaltung_vorwarnung as av

    z = av.lies(av.ZIELE) or {}
    us = {t: x.get("gruende", []) for t, x in (z.get("titel") or {}).items() if not t.endswith(".DE")}
    bestand = sorted(t for t, g in us.items() if any(x.startswith("Bestand") for x in g))
    return list(dict.fromkeys([*bestand, *sorted(us), *(t.strip().upper() for t in zusaetzlich if t.strip())])), str(z.get("stand", "fehlt"))


def pruefen(ticker: str, tag: date, reihe: pd.DataFrame | None, abgerufen: datetime | None, kurse: pd.DataFrame | None, meta: dict, *,
            jetzt: datetime, luecken_ab: date, toleranz: float, toleranz_vortag: float) -> dict:
    """Vorschlag für einen Titel wie `schluss_nachtrag.pruefen`, dazu die Regeln für US-Titel."""
    meta, verworfen = _meta_mit_sicherem_vermerk(tag, meta)
    v = kern.pruefen(QUELLE, ticker, tag, reihe, abgerufen, kurse, meta, heute=jetzt.date(), luecken_ab=luecken_ab, toleranz=toleranz)
    if verworfen:
        v["hinweise"] = ["Gegenprobe von Eröffnung, Hoch und Tief entfällt: Yahoo-Werte erst nach der nächsten US-Eröffnung geholt"
                         if h.startswith("Yahoo liefert für den Tag weder") else h for h in v["hinweise"]]
    t, ab = pd.Timestamp(tag), endgueltig_ab(tag)
    if jetzt < ab or (abgerufen is not None and abgerufen < ab):
        v["gruende"].append(f"Tiingo korrigiert bis {ab:%d.%m.%Y %H:%M} Uhr, Abruf erst danach")
    if kurse is not None and (not meta.get("bis") or date.fromisoformat(meta["bis"]) < tag):
        v["gruende"].append("Yahoo wurde für den Tag noch nicht gefragt, zuerst den Tageslauf ausführen")
    if v["zeile"] is None:
        return v
    if (reihe.loc[reihe.index >= t, "split"] > 0).any():
        v["gruende"].append("Tiingo nennt ab diesem Tag einen Split, bitte von Hand klären")
    if (dividende := float(reihe.loc[t, "dividende"])) > 0:
        v["zeile"]["dividende"] = dividende
        v["hinweise"].append(f"Dividende laut Tiingo an diesem Tag: {dividende:g} USD je Aktie, wird mit eingetragen")
    gemeinsam = reihe.index[reihe.index < t].intersection(kurse.index) if kurse is not None else []
    if not len(gemeinsam):
        v["gruende"].append("kein gemeinsamer Tag davor, Vergleich mit Yahoo nicht möglich")
    else:
        ab_vortag = float(reihe.loc[gemeinsam[-1], "close"]) / float(kurse.loc[gemeinsam[-1], "close"]) - 1
        if abs(ab_vortag) > toleranz_vortag:
            v["gruende"].append(f"Schluss vom {gemeinsam[-1]:%d.%m.%Y} weicht um {ab_vortag:+.2%} von Yahoo ab")
    return v


def _datei(ticker: str, tag: date):
    return ablage() / "antworten" / str(tag) / f"{ticker}.json"


def _abgelegt(ticker: str, tag: date) -> tuple[pd.DataFrame, datetime] | None:
    """Schon geholte, endgültige Kerzen aus der Ablage."""
    from tradingbot.daten.schicht import lesepfad

    datei = lesepfad(_datei(ticker, tag))
    if not datei.exists():
        return None
    a = json.loads(datei.read_text(encoding="utf-8"))
    um = datetime.fromisoformat(a["abgerufen_um"])
    return (normalisieren(a["kerzen"]), um) if um >= endgueltig_ab(tag) else None


def _abrufen(ticker: str, tag: date, client, zaehler, jetzt: datetime, tage_davor: int) -> tuple[pd.DataFrame, datetime]:
    """Ein Abruf der Kerzen rund um den Tag; die Antwort wird abgelegt."""
    from tradingbot.daten.schicht import schreibpfad

    zaehler.pruefen(ticker)
    try:
        roh = client._holen(f"{TIINGO_API}/{ticker.lower()}/prices", {"startDate": str(tag - timedelta(days=tage_davor)),
                                                                       "endDate": str(jetzt.date()), "resampleFreq": "daily"})
    except TiingoLimitErreicht:                              # gar nicht gesendet, zählt nicht
        raise
    except DatenFehler:                                      # auch ein gescheiterter Abruf zählt bei Tiingo
        zaehler.eintragen(ticker)
        raise
    zaehler.eintragen(ticker)
    ziel = schreibpfad(_datei(ticker, tag))
    ziel.parent.mkdir(parents=True, exist_ok=True)
    teil = ziel.with_suffix(".teil")
    teil.write_text(json.dumps({"abgerufen_um": jetzt.isoformat(timespec="seconds"), "kerzen": roh}), encoding="utf-8")
    os.replace(teil, ziel)
    return normalisieren(roh), jetzt


def vorschlaege(tag: date, titel_: list[str], client, zaehler, konfig: dict, jetzt: datetime) -> list[dict]:
    """Prüft die Titel, denen der Tag fehlt. An der Stundengrenze bleiben die übrigen offen (`offen`: True)."""
    from tradingbot.daten.kurse import BEREICH, kurscache

    cache, aus, halt = kurscache(), [], None
    if jetzt < endgueltig_ab(tag):                           # vorher kein Abruf: das Ergebnis wäre ohnehin nicht eintragbar
        halt = f"Tiingo korrigiert bis {endgueltig_ab(tag):%d.%m.%Y %H:%M} Uhr, noch nichts abgefragt"
    for t in titel_:
        kurse, meta = cache.lesen(BEREICH, t)
        if kurse is not None and pd.Timestamp(tag) in kurse.index:
            continue
        leer = {"ticker": t, "zeile": None, "vermerk": {}, "hinweise": []}
        if kurse is None:
            aus.append({**leer, "gruende": ["keine Kursreihe im Betrieb"]})
            continue
        antwort = _abgelegt(t, tag)                          # gilt auch nach der Stundengrenze
        if halt and antwort is None:
            aus.append({**leer, "gruende": [halt], "offen": True})
            continue
        try:
            reihe, um = antwort or _abrufen(t, tag, client, zaehler, jetzt, int(konfig["tage_davor"]))
        except (TiingoLimitErreicht, GrenzeErreicht) as f:
            halt = f"noch nicht abgefragt ({f})"
            aus.append({**leer, "gruende": [halt], "offen": True})
            continue
        except DatenFehler as f:                             # auch vorübergehende Fehler: ein Titel hält die anderen nicht auf
            aus.append({**leer, "gruende": [f"Abruf fehlgeschlagen ({f})"], "offen": True})
            continue
        aus.append(pruefen(t, tag, reihe, um, kurse, meta, jetzt=jetzt, luecken_ab=kern.luecken_ab(), toleranz=float(konfig["toleranz_spanne"]),
                           toleranz_vortag=float(konfig["toleranz_vortag"])))
    return aus


def eintragen(tag: date, vorschlaege_: list[dict], freigabe: str, jetzt: datetime) -> list[str]:
    return kern.eintragen(QUELLE, tag, vorschlaege_, freigabe, jetzt)


def anzeige(tag: date, vorschlaege_: list[dict], geprueft: int, stand: str) -> list[str]:
    ja = sum(not v["gruende"] for v in vorschlaege_)
    offen = sum(bool(v.get("offen")) for v in vorschlaege_)
    kopf = (f"{geprueft} US-Titel (Bestand und Top 40, Stand {stand}): bei {geprueft - len(vorschlaege_)} ist der Schluss vom {tag:%d.%m.%Y} da, "
            f"bei {len(vorschlaege_)} fehlt er. Eintragbar {ja}, noch offen {offen}, abgelehnt {len(vorschlaege_) - ja - offen}.")
    return [kopf, *(kern.anzeige(QUELLE, tag, vorschlaege_) if vorschlaege_ else [])]
