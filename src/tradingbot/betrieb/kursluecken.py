"""Umgang mit fehlenden Schlusskursen im Tageslauf (Plan freigegeben von Jakob 22.12.2026, mit Ergänzungen 1–7).

Anlass: Yahoo lieferte für die Xetra-ETFs am 21.12.2026 Eröffnung, Hoch und Tief, aber keinen Schluss.

Regeln:
- Kein Kurs wird geschätzt oder ersetzt. Tage ohne gültigen Schluss (NaN oder ≤ 0) stehen nicht in der Kursreihe
  (`nur_gueltige`, `daten.kurse.ohne_schluss_trennen`); ihre Eröffnung bleibt als Vermerk in `attrs["ohne_schluss"]`.
- Fehlt der letzte Schluss, macht nur das betroffene Buch keine Vorschläge. SMA und ATR rechnen mit den vorhandenen
  Schlüssen, solange höchstens `max_luecken_20_tage` der letzten 20 Handelstage fehlen; sonst pausiert das Buch.
- Pausiertes Technik-Buch: Stops gehaltener Titel mit gültigem Schluss werden geprüft, ein gerissener Stop wird sofort
  gemeldet (kein Vorschlag); Titel ohne Schluss werden als „Stop nicht geprüft“ genannt.
- Stop nach einem Kauf (`stops_nach_kauf`): Fehlt der Ausführungstag in der Reihe, gilt seine echte Eröffnung aus dem
  Vermerk, sonst vorläufig der Ausführungskurs aus dem Journal; kommt die Eröffnung nach, wird einmal umgestellt.
- Fehlt ein Monatsschluss, den Momentum 12−1 braucht, wird die Monatsprüfung des Titels ausgesetzt und nachgeholt
  (`ohne_monatsschluss`, betrieb/buecher.technikbuch); beim Regime ebenso (betrieb/regimebuch.bewerten).
- Eine Lücke wird einmal laut gemeldet, danach steht sie nur als eine Zeile im Tagesbericht (`lueckenmeldungen`).
"""
from __future__ import annotations

from datetime import date

import pandas as pd

from tradingbot import meldung as mld
from tradingbot.betrieb.kalender import boerse_von, fehlende_handelstage, ist_handelstag, letzte_handelstage

ZUSTAND = "_kursluecken"                                     # Journal-Zustand: schon gemeldete Lücken
FENSTER = 20


def nur_gueltige(k: pd.DataFrame) -> pd.DataFrame:
    """Kursreihe ohne Tage ohne Schluss; der Vermerk mit Eröffnung/Hoch/Tief wandert in `attrs["ohne_schluss"]`."""
    from tradingbot.daten.kurse import ohne_schluss_trennen

    if k is None or k.empty:
        return k
    gueltig, vermerk = ohne_schluss_trennen(k)
    if not vermerk:
        return k
    gueltig = gueltig.copy()
    gueltig.attrs = {**k.attrs, "ohne_schluss": {**(k.attrs.get("ohne_schluss") or {}), **vermerk}}
    return gueltig


class Lader:
    """Kurslader des Laufs: liefert nur gültige Schlüsse und merkt sich je Titel die geladene Reihe (für die Meldung)."""

    def __init__(self, laden):
        self._laden, self.reihen, self.nachgetragen, self.letzte = laden, {}, {}, {}      # letzte: letzter gültiger Schluss

    def __call__(self, ticker, bis, art):
        k = nur_gueltige(self._laden(ticker, bis, art))
        alt = self.reihen.get(ticker)
        if k is not None and len(k) and (alt is None or pd.Timestamp(bis) >= alt[1]):
            self.reihen[ticker] = (k.index, pd.Timestamp(bis))
            self.letzte[ticker] = float(k["close"].iloc[-1])
            self.nachgetragen[ticker] = dict(k.attrs.get("nachgetragen") or {})
        return k


def hat_schluss(k: pd.DataFrame, tag) -> bool:
    return k is not None and len(k) > 0 and pd.Timestamp(k.index[-1]).date() == pd.Timestamp(tag).date()


def fehlend_im_fenster(k: pd.DataFrame, ticker: str, tag, anzahl: int = FENSTER) -> list[date]:
    """Handelstage ohne Schluss unter den letzten `anzahl` Handelstagen bis `tag`."""
    tage = letzte_handelstage(ticker, tag, anzahl)
    return fehlende_handelstage(k.index, ticker, tage[0], tag)


def zu_viele_luecken(kurse: dict[str, pd.DataFrame], tag, maximal: int) -> list[str]:
    """Befunde für Reihen, in denen mehr als `maximal` der letzten 20 Handelstage fehlen (Ergänzung 3)."""
    aus = []
    for t, k in kurse.items():
        n = len(fehlend_im_fenster(k, t, tag)) if k is not None and len(k) else 0
        if n > maximal:
            aus.append(f"{t}: {n} der letzten {FENSTER} Handelstage ohne Schlusskurs (höchstens {maximal})")
    return aus


def eroeffnung(k: pd.DataFrame, tag) -> float | None:
    """Echte Eröffnung am Tag: aus der Reihe oder aus dem Vermerk eines Tags ohne Schluss; sonst None."""
    t = pd.Timestamp(tag).normalize()
    if t in k.index:
        wert = k.loc[t, "open"]
    else:
        wert = ((k.attrs.get("ohne_schluss") or {}).get(str(t.date())) or {}).get("open")
    return float(wert) if wert is not None and pd.notna(wert) and wert > 0 else None


# --- Stop nach einem Kauf (Ergänzung 1) ---------------------------------------------------------------------------------
def _ausfuehrung(journal, buch: str, ticker: str, nach) -> tuple[pd.Timestamp, float] | None:
    """(Handelstag, Ø Ausführungskurs in EUR) des ersten Kaufs nach dem Signaltag `nach`, aus dem Journal."""
    from tradingbot.betrieb.tageslauf import _ausfuehrungstag

    zeilen = [(pd.Timestamp(_ausfuehrungstag(z["zeit"], ticker)), float(z["stueck"]), float(z["preis_eur"]))
              for z in journal.db.execute("SELECT zeit, stueck, preis_eur FROM ausfuehrungen WHERE buch=? AND ticker=? AND richtung>0",
                                          (buch, ticker))]
    zeilen = [z for z in zeilen if z[0] > pd.Timestamp(nach)]
    if not zeilen:
        return None
    tag = min(z[0] for z in zeilen)
    teile = [(s, p) for t, s, p in zeilen if t == tag]
    return tag, sum(s * p for s, p in teile) / sum(s for s, _ in teile)


def stops_nach_kauf(zustand: dict, bestand: dict[str, float], kurse: dict[str, pd.DataFrame], journal, buch: str, tag,
                    stop_faktor: float, *, immer: bool = False) -> tuple[dict, list[str], list[str]]:
    """Kauftag und Stop frisch gekaufter Titel, wenn der erste Handelstag nach dem Signal in der Kursreihe fehlt.

    Stop = Eröffnung am Ausführungstag − Faktor · ATR am Signaltag, wie `SatelliteStrategie.zielgewichte`. Ohne Lücke bleibt
    alles der Strategie überlassen (dieselbe Rechnung). Rückgabe: (Zustand, Meldungen, Titel ohne bestimmbaren Stop).
    `immer`: auch ohne Lücke rechnen (pausiertes Buch, in dem die Strategie nicht läuft; der Zustand wird dort nie gespeichert)."""
    positionen = {t: dict(p) for t, p in (zustand.get("positionen") or {}).items()}
    vorlaeufig = {t: dict(v) for t, v in (zustand.get("stops_vorlaeufig") or {}).items() if bestand.get(t, 0) > 0 and t in positionen}
    meldungen, ohne = [], []
    for t, p in sorted(positionen.items()):
        if bestand.get(t, 0) <= 0 or t not in kurse or p.get("atr_signal") is None:
            continue
        k, abstand = kurse[t], stop_faktor * float(p["atr_signal"])
        if t in vorlaeufig:
            kauf_tag = pd.Timestamp(vorlaeufig[t]["kauf_tag"])
            o = eroeffnung(k, kauf_tag)
            if o is not None:
                alt, p["stop"] = p["stop"], o - abstand
                del vorlaeufig[t]
                meldungen.append(mld.info(f"{buch} {t}: Eröffnung vom {kauf_tag:%d.%m.%Y} nachgeliefert ({o:.2f} €) – Stop endgültig "
                                          f"{p['stop']:.2f} € (vorläufig war {alt:.2f} €)"))
            continue
        if p.get("kauf_tag"):
            continue
        fehlt = fehlende_handelstage(k.index, t, pd.Timestamp(p["signal_tag"]) + pd.Timedelta(days=1), tag)
        danach = k.index[k.index > pd.Timestamp(p["signal_tag"])]
        if not immer and (not fehlt or (len(danach) and danach[0].date() < fehlt[0])):
            continue                                         # erster Handelstag nach dem Signal ist da: Strategie rechnet selbst
        a = _ausfuehrung(journal, buch, t, p["signal_tag"])
        if a is None:
            ohne.append(t)
            continue
        kauf_tag, preis = a
        o = eroeffnung(k, kauf_tag)
        p["kauf_tag"], p["stop"] = str(kauf_tag.date()), (o if o is not None else preis) - abstand
        if o is not None and kauf_tag in k.index:
            continue                                         # nur mit `immer`: gewöhnliche Rechnung, nichts zu melden
        if o is not None:
            meldungen.append(mld.hinweis(f"{buch} {t}: Kauf am {kauf_tag:%d.%m.%Y}, dieser Tag hat keinen Schlusskurs – Stop {p['stop']:.2f} € aus der "
                                         f"echten Eröffnung {o:.2f} €"))
        else:
            vorlaeufig[t] = {"kauf_tag": str(kauf_tag.date()), "preis": preis}
            meldungen.append(mld.hinweis(f"{buch} {t}: Eröffnung vom {kauf_tag:%d.%m.%Y} fehlt – Stop VORLÄUFIG {p['stop']:.2f} € aus dem "
                                         f"Ausführungskurs {preis:.2f} €; wird umgestellt, sobald die Eröffnung da ist"))
    if not immer and not meldungen and vorlaeufig == (zustand.get("stops_vorlaeufig") or {}):
        return zustand, meldungen, ohne
    neu = {**zustand, "positionen": positionen}
    neu.pop("stops_vorlaeufig", None)
    if vorlaeufig:
        neu["stops_vorlaeufig"] = vorlaeufig
    return neu, meldungen, ohne


def vorlaeufige_uebernehmen(vor: dict, nach: dict) -> dict:
    """Vermerk vorläufiger Stops in den Zustand nach dem Lauf übernehmen (nur für Titel, die noch in den Positionen stehen)."""
    v = {t: e for t, e in (vor.get("stops_vorlaeufig") or {}).items() if t in (nach.get("positionen") or {})}
    return {**nach, "stops_vorlaeufig": v} if v else nach


def stops_pausiert(buch: str, bestand: dict[str, float], zustand: dict, kurse: dict[str, pd.DataFrame], tag) -> tuple[list[str], list[str]]:
    """Stop-Prüfung eines pausierten Technik-Buchs (Ergänzung 2): (gerissene Stops, nicht geprüfte Titel mit Grund).
    Grenze wie in der Strategie: Schluss ≤ Stop. Nur Meldung, kein Vorschlag."""
    gerissen, ungeprueft = [], []
    for t in sorted(x for x, s in bestand.items() if s > 0):
        stop = ((zustand.get("positionen") or {}).get(t) or {}).get("stop")
        if not hat_schluss(kurse.get(t), tag):
            ungeprueft.append(f"{t} (kein Schluss vom {pd.Timestamp(tag):%d.%m.%Y})")
        elif stop is None:
            ungeprueft.append(f"{t} (kein Stop bestimmbar)")
        elif float(kurse[t]["close"].iloc[-1]) <= float(stop):
            gerissen.append(f"Stop gerissen in pausiertem Buch: {t} ({buch}) – Buch macht heute keine Vorschläge (Datenbefund)")
    return gerissen, ungeprueft


# --- Monatsschlüsse (Ergänzung 4) ---------------------------------------------------------------------------------------
def letzter_handelstag_des_monats(ticker: str, monat: pd.Period) -> date:
    d = monat.end_time.date()
    while not ist_handelstag(boerse_von(ticker), d):
        d = (pd.Timestamp(d) - pd.Timedelta(days=1)).date()
    return d


def ohne_monatsschluss(kurse: dict[str, pd.DataFrame], tag, luecken_ab, monate: int = 12, ohne_letzte: int = 1) -> dict[str, date]:
    """Titel, denen für Momentum 12−1 am Tag im Monat M ein Monatsschluss fehlt (Ende M−2 oder Ende M−13, siehe
    `indikatoren.momentum_12_1`): Titel → fehlender Tag. Lücken vor `luecken_ab` zählen nicht."""
    m, aus = pd.Timestamp(tag).to_period("M"), {}
    for t, k in kurse.items():
        for monat in (m - 1 - monate, m - 1 - ohne_letzte):
            d = letzter_handelstag_des_monats(t, monat)
            if d >= pd.Timestamp(str(luecken_ab)).date() and pd.Timestamp(d) not in k.index and k.index[0] < pd.Timestamp(d):
                aus[t] = d
    return aus


# --- Meldungen (Ergänzung 5) --------------------------------------------------------------------------------------------
def _gruppiert(luecken: set[tuple[str, str]]) -> str:
    je_tag: dict[str, list[str]] = {}
    for t, d in luecken:
        je_tag.setdefault(d, []).append(t)
    return "; ".join(f"{pd.Timestamp(d):%d.%m.%Y}: {len(x)} Titel ({', '.join(sorted(x)[:15])}{', …' if len(x) > 15 else ''})"
                     for d, x in sorted(je_tag.items()))


def _hinweis(text: str, luecken: set[tuple[str, str]], thema: str = "Kurslücke") -> str:
    """Hinweis mit allen Paaren Titel/Tag, auch wenn der Text die Liste kürzt (Vergleich mit dem letzten Lauf)."""
    return mld.hinweis(text, thema=thema, betrifft=sorted(f"{t} {d}" for t, d in luecken))


def lueckenmeldungen(journal, reihen: dict[str, tuple], luecken_ab, nachgetragen: dict[str, dict] | None = None) -> tuple[list[str], list[str]]:
    """(Zeilen im Bericht, Sofortmeldungen). Neue Lücken einmal sofort, bekannte nur als eine Zeile, nachgelieferte einmal
    im Bericht. Der Stand liegt im Journal; Titel, die heute nicht geladen wurden, behalten ihren Stand.
    `nachgetragen` (Titel → Tag → Vermerk): mit Freigabe eingetragene Fremdwerte stehen jeden Abend als eine Zeile im Bericht."""
    offen = {(t, str(d)) for t, (index, bis) in reihen.items() for d in fehlende_handelstage(index, t, luecken_ab, bis)}
    bekannt = {tuple(x) for x in journal.zustand(ZUSTAND).get("offen") or []}
    neu, geschlossen = offen - bekannt, {x for x in bekannt - offen if x[0] in reihen}
    zeilen, sofort = [], []
    if neu:
        text = f"Kurslücke: kein Schlusskurs von Yahoo am {_gruppiert(neu)} – nichts geschätzt, wird bei jedem Lauf neu abgerufen"
        zeilen.append(_hinweis(text, neu))
        sofort.append(text)
        journal.ereignis("kursluecke", text)
    fremd = {(t, d) for t, tage in (nachgetragen or {}).items() for d in tage}
    if fremd:
        quellen = sorted({v["quelle"] for tage in nachgetragen.values() for v in tage.values()})
        zeilen.append(_hinweis(f"Schlusskurse aus fremder Quelle ({', '.join(quellen)}, mit Freigabe eingetragen, Yahoo fehlt weiter): {_gruppiert(fremd)}",
                               fremd, "Schlusskurse aus fremder Quelle"))
    if von_yahoo := geschlossen - fremd:
        text = f"Kurslücke geschlossen, Schlusskurs nachgeliefert am {_gruppiert(von_yahoo)}"
        zeilen.append(mld.info(text))
        journal.ereignis("kursluecke", text)
    if offen & bekannt:
        zeilen.append(_hinweis(f"Kurslücken weiter offen (schon gemeldet): {_gruppiert(offen & bekannt)}", offen & bekannt))
    if neu or geschlossen:
        journal.zustand_speichern(ZUSTAND, {"offen": sorted((bekannt | neu) - geschlossen)})
    return zeilen, sofort
