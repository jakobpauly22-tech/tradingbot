"""Fehlender Xetra-Schlusskurs aus Alpha Vantage, nur nach Jakobs Freigabe je Tag (Jakob 22.12.2026; docs/BETRIEB.md,
Abschnitt „Zweite Quelle für Xetra“). Keine Automatik: Aufruf nur über tools/xetra_nachtragen.py. Prüf- und Eintragsregeln:
betrieb/schluss_nachtrag.py. Eine Ausschüttung oder ein Split am nachgetragenen Tag ist aus dieser Quelle nicht zu sehen; das
steht in der Anzeige.
"""
from __future__ import annotations

from datetime import date, datetime

import pandas as pd

from tradingbot.betrieb import schluss_nachtrag as kern, xetra_gegenprobe as gp
from tradingbot.daten import alphavantage as av

QUELLE = kern.Quelle("Alpha Vantage", "Xetra", lambda: gp.ablage(), "Ausschüttungen und Splits an diesem Tag sind aus dieser Quelle nicht zu sehen.")


def pruefen(ticker: str, tag: date, av_reihe: pd.DataFrame | None, abgerufen: datetime | None, kurse: pd.DataFrame | None, meta: dict,
            *, heute: date, luecken_ab: date, toleranz: float) -> dict:
    return kern.pruefen(QUELLE, ticker, tag, av_reihe, abgerufen, kurse, meta, heute=heute, luecken_ab=luecken_ab, toleranz=toleranz)


def vorschlaege(tag: date, client, konfig: dict, jetzt: datetime) -> list[dict]:
    """Prüft alle 12 Titel. Alpha Vantage wird nur für Titel befragt, denen der Tag fehlt und deren abgelegte Reihe zu alt ist."""
    from tradingbot.daten.kurse import BEREICH, kurscache

    cache, aus = kurscache(), []
    ab = kern.luecken_ab()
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
    return kern.eintragen(QUELLE, tag, vorschlaege_, freigabe, jetzt)


def anzeige(tag: date, vorschlaege_: list[dict]) -> list[str]:
    return kern.anzeige(QUELLE, tag, vorschlaege_)
