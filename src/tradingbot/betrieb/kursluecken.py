"""Umgang mit fehlenden Schlusskursen im Tageslauf (Plan freigegeben von Jakob 22.12.2026, mit Ergänzungen 1–7).

Anlass: Yahoo lieferte für die Xetra-ETFs am 21.12.2026 Eröffnung, Hoch und Tief, aber keinen Schluss.

Regeln:
- Kein Kurs wird geschätzt oder ersetzt. Tage ohne gültigen Schluss (NaN oder ≤ 0) stehen nicht in der Kursreihe
  (`nur_gueltige`, `daten.kurse.ohne_schluss_trennen`); ihre Eröffnung bleibt als Vermerk in `attrs["ohne_schluss"]`.
- Fehlt der letzte Schluss, macht nur das betroffene Buch keine Vorschläge. SMA und ATR rechnen mit den vorhandenen
  Schlüssen, solange höchstens `max_luecken_20_tage` der letzten 20 Handelstage fehlen; sonst pausiert das Buch.
- Pausiertes Technik-Buch: Stops gehaltener Titel mit gültigem Schluss werden geprüft, ein gerissener Stop wird sofort
  gemeldet (kein Vorschlag); Titel ohne Schluss werden als „Stop nicht geprüft“ genannt.
- Stop nach einem Kauf (`stops_nach_kauf`, Reihenfolge Jakob 23.12.2026): Fehlt der Ausführungstag in der Reihe, gilt seine
  Eröffnung von Yahoo, sonst die abgelegte Eröffnung der Zweitquelle (mit Quelle), sonst vorläufig der Ausführungskurs aus
  dem Journal. Kommt später ein besserer Wert, wird der Stop genau einmal neu gerechnet (Ereignis `stop_umgestellt`).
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


YAHOO, AUSFUEHRUNG = "Yahoo", "Ausführungskurs"
TOLERANZ_ZWEITQUELLE = 0.005                                 # Schluss davor gegen Yahoo: gleiche Reihe, gleiche Splitbasis


class Eroeffnung(float):
    """Eröffnungskurs mit Herkunft (`quelle`)."""

    def __new__(cls, wert, quelle: str):
        x = super().__new__(cls, wert)
        x.quelle = quelle
        return x


def rang(quelle: str | None) -> int:
    """Güte der Herkunft: Yahoo 2, Zweitquelle 1, Ausführungskurs 0. Ohne Angabe: Yahoo (Buchungen vor dem 23.12.2026)."""
    return {None: 2, YAHOO: 2, AUSFUEHRUNG: 0}.get(quelle, 1)


def eroeffnung(k: pd.DataFrame, tag, ticker: str | None = None) -> Eroeffnung | None:
    """Eröffnung am Tag: Yahoo (Kursreihe oder Vermerk eines Tags ohne Schluss), sonst ein nachgetragener Wert, sonst mit `ticker` die
    Ablage der Zweitquelle (ohne Abruf); sonst None."""
    t = pd.Timestamp(tag).normalize()
    fremd = (k.attrs.get("nachgetragen") or {}).get(str(t.date()))
    in_reihe = k.loc[t, "open"] if t in k.index else None
    vermerk = ((k.attrs.get("ohne_schluss") or {}).get(str(t.date())) or {}).get("open")
    for wert, quelle in ((None if fremd else in_reihe, YAHOO), (vermerk, YAHOO), (in_reihe if fremd else None, (fremd or {}).get("quelle"))):
        if wert is not None and pd.notna(wert) and wert > 0:
            return Eroeffnung(wert, quelle)
    return eroeffnung_aus_ablage(k, t, ticker) if ticker else None


def eroeffnung_aus_ablage(k: pd.DataFrame, tag, ticker: str) -> Eroeffnung | None:
    """Eröffnung aus der Ablage der Zweitquelle (Xetra: Alpha Vantage, US: Tiingo), nur im Betrieb und ohne neuen Abruf. Nur wenn der Tag
    beim Abruf abgeschlossen war, die Kerze stimmig und nicht fortgeschrieben ist und der letzte echte gemeinsame Schluss davor zu
    Yahoo passt."""
    from tradingbot.backtest.tresor import im_betriebsmodus

    if not im_betriebsmodus():
        return None
    from tradingbot.betrieb import us_nachtrag, xetra_gegenprobe
    from tradingbot.daten import alphavantage as av

    t = pd.Timestamp(tag).normalize()
    if boerse_von(ticker) == "xetra":
        name, (reihe, um) = "Alpha Vantage", av.abgelegte_reihe(xetra_gegenprobe.ablage(), ticker)
        if um is None or um.date() <= t.date():
            return None
    else:
        name, (reihe, um) = "Tiingo", us_nachtrag._abgelegt(ticker, t.date()) or (None, None)
        if reihe is not None and (reihe.loc[reihe.index >= t, "split"] > 0).any():
            return None
    if reihe is None or t not in reihe.index:
        return None
    vortag = reihe["close"].shift(1)
    echt = [d for d in reihe.index if d <= t and not av.fortgeschrieben(reihe.loc[d], vortag[d] if pd.notna(vortag[d]) else None)]
    z = reihe.loc[t]
    if t not in echt or not 0 < z["low"] <= min(z["open"], z["close"]) <= max(z["open"], z["close"]) <= z["high"]:
        return None
    davor = [d for d in echt if d < t and d in k.index][-1:]
    if not davor or abs(reihe.loc[davor[0], "close"] / k.loc[davor[0], "close"] - 1) > TOLERANZ_ZWEITQUELLE:
        return None
    return Eroeffnung(z["open"], f"{name}, abgerufen {um:%d.%m.%Y}")


# --- Stop nach einem Kauf (Ergänzung 1) ---------------------------------------------------------------------------------
STOP_ENDGUELTIG = "Stop endgültig"


def vorlaeufig_text(quelle: str) -> str:
    return "dem Ausführungskurs" if quelle == AUSFUEHRUNG else quelle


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
    alles der Strategie überlassen (dieselbe Rechnung). `stops_vorlaeufig` merkt Stops, die nicht aus einer Yahoo-Eröffnung stammen;
    der erste bessere Wert ersetzt sie, danach bleibt der Stop. Rückgabe: (Zustand, Meldungen, Titel ohne bestimmbaren Stop).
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
            o, quelle_alt = eroeffnung(k, kauf_tag, t), vorlaeufig[t].get("quelle") or AUSFUEHRUNG
            if o is not None and rang(o.quelle) > rang(quelle_alt):
                alt, p["stop"] = p["stop"], o - abstand
                del vorlaeufig[t]
                meldungen.append(mld.info(f"{buch} {t}: Eröffnung vom {kauf_tag:%d.%m.%Y} nachgeliefert ({o:.2f} €, {o.quelle}) – {STOP_ENDGUELTIG} "
                                          f"{p['stop']:.2f} € (vorläufig war {alt:.2f} € aus {vorlaeufig_text(quelle_alt)})"))
            continue
        if p.get("kauf_tag"):
            continue
        fehlt = fehlende_handelstage(k.index, t, pd.Timestamp(p["signal_tag"]) + pd.Timedelta(days=1), tag)
        danach = k.index[k.index > pd.Timestamp(p["signal_tag"])]
        fremd = bool(len(danach)) and str(danach[0].date()) in (k.attrs.get("nachgetragen") or {})
        if not immer and not fremd and (not fehlt or (len(danach) and danach[0].date() < fehlt[0])):
            continue                                         # erster Handelstag nach dem Signal ist da: Strategie rechnet selbst
        a = _ausfuehrung(journal, buch, t, p["signal_tag"])
        if a is None:
            ohne.append(t)
            continue
        kauf_tag, preis = a
        o = eroeffnung(k, kauf_tag, t)
        p["kauf_tag"], p["stop"] = str(kauf_tag.date()), (o if o is not None else preis) - abstand
        if o is not None and rang(o.quelle) < rang(YAHOO):
            vorlaeufig[t] = {"kauf_tag": str(kauf_tag.date()), "preis": float(o), "quelle": o.quelle}
            meldungen.append(mld.hinweis(f"{buch} {t}: Yahoo hat keine Eröffnung vom {kauf_tag:%d.%m.%Y} – Stop {p['stop']:.2f} € aus der Eröffnung "
                                         f"{o:.2f} € ({o.quelle}); liefert Yahoo sie noch, wird er einmal neu gerechnet"))
            continue
        if o is not None and kauf_tag in k.index:
            continue                                         # nur mit `immer`: gewöhnliche Rechnung, nichts zu melden
        if o is not None:
            meldungen.append(mld.hinweis(f"{buch} {t}: Kauf am {kauf_tag:%d.%m.%Y}, dieser Tag hat keinen Schlusskurs – Stop {p['stop']:.2f} € aus der "
                                         f"echten Eröffnung {o:.2f} €"))
        else:
            vorlaeufig[t] = {"kauf_tag": str(kauf_tag.date()), "preis": preis, "quelle": AUSFUEHRUNG}
            meldungen.append(mld.hinweis(f"{buch} {t}: Eröffnung vom {kauf_tag:%d.%m.%Y} fehlt – Stop VORLÄUFIG {p['stop']:.2f} € aus dem "
                                         f"Ausführungskurs {preis:.2f} €; wird umgestellt, sobald die Eröffnung da ist"))
    if not immer and not meldungen and vorlaeufig == (zustand.get("stops_vorlaeufig") or {}):
        return zustand, meldungen, ohne
    neu = {**zustand, "positionen": positionen}
    neu.pop("stops_vorlaeufig", None)
    if vorlaeufig:
        neu["stops_vorlaeufig"] = vorlaeufig
    return neu, meldungen, ohne


def umstellungen_festhalten(journal, buch: str, meldungen: list[str], jetzt=None) -> None:
    """Jede Umstellung eines vorläufigen Stops einmal als Ereignis mit altem und neuem Wert (erst, wenn der Zustand gespeichert wird)."""
    for m in meldungen:
        if STOP_ENDGUELTIG in m and not journal.db.execute("SELECT 1 FROM ereignisse WHERE art='stop_umgestellt' AND text=?", (str(m),)).fetchone():
            journal.ereignis("stop_umgestellt", str(m), buch, jetzt=jetzt)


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
