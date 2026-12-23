"""Tageslauf und Freigabe des Paper Tradings (Phase 2, 6c; Entscheidungen Jakob 02.11.2026).

Tageslauf (abends nach Börsenschluss, im Betriebsmodus):
1. Gateway verbunden? Dann Ausführungen des Tages einlesen (orderRef → Buch), verfallene Orders markieren und den
   Bestand abgleichen: Summe der Bücher je Ticker = IBKR-Position. Abweichung → Stopp mit Meldung, keine Vorschläge.
   Ohne Gateway: Vorschläge aus dem Journalstand, Hinweis; eingelesen und abgeglichen wird dann vor dem Senden.
2. Datenprüfung je Buch (Schluss vom letzten Handelstag der jeweiligen Börse, Sprünge > 15 % ohne Kapitalmaßnahme);
   Befund → an diesem Tag keine Vorschläge für dieses Buch.
3. Vorschläge je Buch (betrieb/buecher.py), Prüfung durch den Risk-Manager, Speichern im Journal (freigebbar bis
   24 Uhr), Buchwerte und Strategiezustände speichern, Journal sichern (JOURNAL_BACKUP_DIR).

Freigabe und Senden (18–24 Uhr): Freigabe im Realbuch einzeln, in Skalierungsbüchern als Sammelfreigabe. Vor dem
Senden: Gateway verbunden? (sonst sauber abbrechen, Freigaben bleiben bis 24 Uhr), Ausführungen einlesen, Abgleich,
zweite Prüfung durch den Risk-Manager, dann Senden über die Riegel des Broker-Adapters.
"""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field, replace
from datetime import datetime, time, timedelta

import pandas as pd

from tradingbot import meldung as mld
from tradingbot.betrieb.buecher import NACHKAUF_TAGE, BuchVorschlag, _verkauf, fundamentalbuch, quartalsstichtag, realbuch, tausch_vorschlag, technikbuch
from tradingbot.betrieb import kursluecken
from tradingbot.betrieb.kalender import letzte_abgeschlossene_sitzung, pruefe_tageskurse
from tradingbot.daten.sp500_nachbau import UniversumVerschoben
from tradingbot.broker.basis import Auftrag, KontraktUnbekannt, SendeErgebnis, SendenGesperrt, verkaufslimit_abschlag
from tradingbot.risiko.manager import Kontext, OrderVorschlag, RiskManager, Urteil

FREIGABE_VON = time(18, 0)


def buch_freigeschaltet(betrieb: dict, buch: str) -> bool:
    """Senden je Buch freigeschaltet (config/betrieb.yaml `buecher.<buch>.senden_freigeschaltet`, Jakob 03.11.2026) und global an."""
    return bool(betrieb["ibkr"].get("senden_freigeschaltet", False)) and bool((betrieb["buecher"].get(buch) or {}).get("senden_freigeschaltet", False))


@dataclass
class Laufergebnis:
    jetzt: datetime
    vorschlaege: list[tuple[BuchVorschlag, Urteil]] = field(default_factory=list)
    befunde: dict[str, list[str]] = field(default_factory=dict)       # Buch → Datenbefunde (Buch ohne Vorschläge)
    meldungen: list[str] = field(default_factory=list)
    gestoppt: str | None = None
    # nur zur Anzeige (betrieb/ansicht.py, neue Oberfläche 10.11.2026); ändern nichts am Ablauf
    xetra: object = None                                              # Signaltag Xetra (letzte abgeschlossene Sitzung)
    nyse: object = None                                               # Signaltag NYSE
    kurse_eur: dict[str, float] = field(default_factory=dict)         # letzter Schluss je Titel in EUR
    spyi: object = None                                               # Schlusskurse SPYI in EUR (Vergleich je Buch)
    fx: dict[str, float] = field(default_factory=dict)                # Devisenkurse des Laufs (Fremdwährung je EUR)
    abgleich: str = "nicht_geprueft"                                  # ok | teilweise | gestoppt | nicht_geprueft (Benachrichtigung)
    buchstopps: dict[str, dict] = field(default_factory=dict)         # gestoppte Bücher (A1, betrieb/buchstopp.py)
    sofort: list[str] = field(default_factory=list)                   # Sofortmeldungen (Buchstopp, Stop gerissen, Aufhebung)
    regime: dict = field(default_factory=dict)                        # Schattenbuch regime: Zustand, Signale, Bewertungen (Anzeige, Meldung)
    dauer: dict[str, float] = field(default_factory=dict)             # Sekunden je Abschnitt (Zeitmessung, nur Anzeige, 17.11.2026)
    briefing: list[str] = field(default_factory=list)                 # Zeilen zum Briefing-Archiv (Kurzfassung, nie Sofortmeldung, 30.11.2026)
    risiko: list[str] = field(default_factory=list)                   # Risiko-Übersicht: nur Bericht, nie Kurzfassung/Telegram (Schritt 4)
    risiko_anzeige: dict = field(default_factory=dict)                # Risiko-Übersicht für die Oberfläche (Schritt 5): je Buch und gesamt
    risiko_telegram: list[str] = field(default_factory=list)          # Schwellen mit Telegram beim Wechsel unter → über (Schritt 5, Abschnitt 8)
    prognose: list[str] = field(default_factory=list)                 # Prognose-Schnappschuss (Schritt S): Zeile für die Kurzfassung
    quartalsreview: list[str] = field(default_factory=list)           # Quartals-Review (Q7): Zeile für Kurzfassung und Telegram
    kurse: list[str] = field(default_factory=list)                    # fehlende Schlusskurse: Zeilen für die Kurzfassung (22.12.2026)
    sec_ergaenzung: list[str] = field(default_factory=list)           # SEC-Ergänzung (Lücke A2, Schritt 8): Kurzfassung und Protokoll
    datensicherung: list[str] = field(default_factory=list)           # Datensicherung: nur Fehler und Hinweise (Kurzfassung, 22.12.2026)
    flex: list[str] = field(default_factory=list)                     # Flex-Token läuft bald ab (Kurzfassung, 23.12.2026)
    umschichtung: list[str] = field(default_factory=list)             # Umschichtung der Fundamental-Bücher steht aus (oben, 23.12.2026)
    # nur für das Protokoll je Lauf (betrieb/laufprotokoll.py, 23.12.2026)
    buchwerte: dict[str, float] = field(default_factory=dict)         # Buchwerte dieses Laufs (wie gebucht)
    kursstand: dict[str, object] = field(default_factory=dict)        # je Reihe der letzte Tag mit gültigem Schluss
    letzte_schluesse: dict[str, float] = field(default_factory=dict)  # und dieser Schluss in der Handelswährung


# --- Ausführungen, Verfall, Abgleich ------------------------------------------------------------------------------
def modellgebuehr_eur(kosten, ticker: str, waehrung: str, stueck: float, wert_eur: float, fx: dict[str, float]) -> float:
    """Gebühr laut Kostenmodell (config/backtest.yaml, IBKR Tiered: 1,25 € Minimum an EUR-Börsen; US-Aktien je Stück)."""
    plan = "USD" if waehrung == "USD" and not ticker.endswith(".DE") else "EUR"
    return float(kosten.gebuehren_eur(plan, stueck, wert_eur, fx.get("USD", 1.0)))


def _ausfuehrungstag(zeit, ticker: str):
    """Handelstag der Ausführung in der Zeitzone des Heimatplatzes (Xetra: Berlin, US: New York)."""
    ts = pd.Timestamp(str(zeit))
    if ts.tzinfo is None:
        ts = ts.tz_localize("UTC")
    return ts.tz_convert("Europe/Berlin" if ticker.endswith(".DE") else "America/New_York").date()


def einlesen(journal, broker, fx: dict[str, float], *, kosten=None, protokoll: list[str] | None = None, eroeffnung=None) -> list[str]:
    """Ausführungen der Bot-Orders ins Journal; gibt die Bücher mit neuen Ausführungen zurück.

    Gebühren (Jakob 04.11.2026): gebucht wird die tatsächliche IBKR-Gebühr (Kasse = IBKR); fehlt der CommissionReport,
    wird vorläufig die Modellgebühr gebucht und das gemeldet. Die Modellgebühr (Tiered) steht daneben. `eroeffnung(ticker,
    tag)` liefert den Eröffnungskurs des Ausführungstags (Abweichung im Protokoll)."""
    neu = []
    for a in broker.ausfuehrungen():
        ibkr, ibkr_w = a["gebuehr"], a["gebuehr_waehrung"]
        fg = fx.get(ibkr_w, 1.0) if ibkr_w != "EUR" else 1.0
        ibkr_eur = None if ibkr is None else ibkr / fg
        if a.get("art") == "fx":
            modell = kosten.tauschkosten_eur("USD", a["betrag_nach"], fx.get("USD", 1.0)) if kosten else (ibkr_eur or 0.0)
            gebucht = ibkr_eur if ibkr_eur is not None else modell
            if journal.tausch(a["exec_id"], a["order_ref"], a["von"], a["nach"], a["betrag_von"], a["betrag_nach"], gebucht, a["zeit"],
                              gebuehr_ibkr=ibkr, gebuehr_ibkr_waehrung=ibkr_w, gebuehr_modell_eur=modell):
                neu.append(a["order_ref"].split(":")[0])
                if protokoll is not None:
                    protokoll.append(mld.info(f"Tausch {a['betrag_von']:,.2f} EUR → {a['betrag_nach']:,.2f} USD: Gebühr IBKR "
                                              f"{'nicht gemeldet' if ibkr is None else f'{ibkr:.2f} {ibkr_w}'}, Modell {modell:.2f} €"))
            continue
        f = fx.get(a["waehrung"], 1.0) if a["waehrung"] != "EUR" else 1.0
        preis_eur = a["preis"] / f
        if kosten:
            s0, w0, g0 = journal.gebuchte_gebuehr(a["order_ref"])
            gesamt = modellgebuehr_eur(kosten, a["ticker"], a["waehrung"], s0 + a["stueck"], w0 + a["stueck"] * preis_eur, fx)
            modell_eur = max(gesamt - g0, 0.0)
        else:
            modell_eur = ibkr_eur or 0.0
        if ibkr is not None:
            gebucht_eur, gebucht_fw, gebucht_w = ibkr_eur, ibkr, ibkr_w
        else:                                                    # kein CommissionReport: vorläufig Modell, gemeldet
            plan_w = "USD" if a["waehrung"] == "USD" and not a["ticker"].endswith(".DE") else "EUR"
            gebucht_eur, gebucht_w = modell_eur, plan_w
            gebucht_fw = modell_eur * (fx.get("USD", 1.0) if plan_w == "USD" else 1.0)
        eroeffnung_kurs = None
        if eroeffnung is not None:
            try:
                eroeffnung_kurs = eroeffnung(a["ticker"], _ausfuehrungstag(a["zeit"], a["ticker"]))
            except Exception:  # noqa: BLE001 – Kurs fehlt: nur im Protokoll vermerkt
                eroeffnung_kurs = None
        if journal.ausfuehrung(a["exec_id"], a["order_ref"], a["ticker"], a["richtung"], a["stueck"], preis_eur, gebucht_eur, a["zeit"],
                               waehrung=a["waehrung"], preis=a["preis"], gebuehr=gebucht_fw, gebuehr_waehrung=gebucht_w,
                               boerse=a.get("boerse"), gebuehr_ibkr=ibkr, gebuehr_ibkr_waehrung=ibkr_w, gebuehr_modell_eur=modell_eur,
                               eroeffnung=eroeffnung_kurs):
            neu.append(a["order_ref"].split(":")[0])
            if protokoll is not None:
                abw = "" if ibkr_eur is None else f", Abweichung IBKR − Modell {ibkr_eur - modell_eur:+.2f} €"
                geb = (f"Gebühr IBKR {ibkr:.2f} {ibkr_w} (gebucht), Modell {modell_eur:.2f} €{abw}" if ibkr is not None
                       else f"Gebühr IBKR nicht gemeldet – vorläufig Modell {modell_eur:.2f} € gebucht")
                eroe = (f"; Eröffnung {eroeffnung_kurs:.4f}{_quelle_text(eroeffnung_kurs)}, Abweichung {a['preis'] / eroeffnung_kurs - 1:+.2%} {PAPER_SIMULATION}"
                        if eroeffnung_kurs else "; Eröffnungskurs nicht verfügbar")
                protokoll.append(mld.info(f"Ausführung {a['order_ref'].split(':')[0]} {'KAUF' if a['richtung'] > 0 else 'VERKAUF'} {a['stueck']:g} × "
                                          f"{a['ticker']} @ {a['preis']:.4f} {a['waehrung']} am {a.get('boerse') or '–'} um {a['zeit']}: {geb}{eroe}"))
            tagesorder_markieren(journal, a["exec_id"], a["order_ref"], a["preis"], eroeffnung_kurs, protokoll)
    eroeffnung_nachholen(journal, eroeffnung, protokoll)
    return sorted(set(neu))


TAGESORDER_UEBER_LIMIT = "KAUF OHNE BACKTEST-ENTSPRECHUNG"


def tagesorder_markieren(journal, exec_id: str, order_ref: str, preis: float, eroeffnung_kurs: float | None,
                         protokoll: list[str] | None) -> None:
    """Ausführung eines US-Kaufs als Tagesorder statt OPG (Jakob 03.12.2026) im Journal markieren, mit Abweichung zur
    Eröffnung. Lag die Eröffnung über dem Limit, hätte der Backtest die Order verfallen lassen: gesondert gekennzeichnet
    (Ereignis `tagesorder_ueber_limit`). Ohne Eröffnungskurs bleibt die Kennzeichnung offen und wird nachgeholt."""
    t = journal.tagesorder_kauf(order_ref) if hasattr(journal, "tagesorder_kauf") else None
    if t is None:
        return
    journal.tagesorder_markieren(exec_id, eroeffnung=eroeffnung_kurs, preis=preis, limit=t["limit"])
    _tagesorder_melden(journal, order_ref, t, preis, eroeffnung_kurs, protokoll)


def _tagesorder_melden(journal, order_ref, t, preis, eroeffnung_kurs, protokoll) -> None:
    buch, _, vid = order_ref.partition(":")
    if not eroeffnung_kurs:
        text = f"Tagesorder statt OPG {vid}: Eröffnungskurs fehlt – Abweichung und Kennzeichnung werden im nächsten Lauf nachgeholt"
    elif t["limit"] is not None and eroeffnung_kurs > t["limit"] + 1e-12:
        text = (f"Tagesorder statt OPG {vid}: {TAGESORDER_UEBER_LIMIT} – Eröffnung {eroeffnung_kurs:.4f} über dem Limit "
                f"{t['limit']:.4f}, der Backtest hätte die Order verfallen lassen; Ausführung {preis:.4f} "
                f"({preis / eroeffnung_kurs - 1:+.2%} zur Eröffnung)")
        journal.ereignis("tagesorder_ueber_limit", text, buch)
    else:
        text = (f"Tagesorder statt OPG {vid}: Ausführung {preis:.4f}, Eröffnung {eroeffnung_kurs:.4f} (nicht über dem Limit "
                f"{t['limit']:.4f}), Abweichung {preis / eroeffnung_kurs - 1:+.2%} {PAPER_SIMULATION}")
    if protokoll is not None:
        protokoll.append(text)


def _quelle_text(kurs) -> str:
    quelle = getattr(kurs, "quelle", None)
    return "" if quelle in (None, kursluecken.YAHOO) else f" ({quelle})"


def eroeffnung_nachholen(journal, eroeffnung, protokoll: list[str] | None) -> None:
    """Ausführungen ohne Eröffnungskurs oder mit einem aus der Zweitquelle: besseren Kurs setzen, alter und neuer Wert ins Journal
    (Jakob 23.12.2026); bei Tagesorders dazu Abweichung und Kennzeichnung."""
    if eroeffnung is None or not hasattr(journal, "eroeffnung_offen"):
        return
    for z in journal.eroeffnung_offen():
        try:
            kurs = eroeffnung(z["ticker"], _ausfuehrungstag(z["zeit"], z["ticker"]))
        except Exception:  # noqa: BLE001 – bleibt offen, nächster Lauf
            kurs = None
        quelle = getattr(kurs, "quelle", None)
        if not kurs or (z["eroeffnung"] is not None and kursluecken.rang(quelle) <= kursluecken.rang(z["eroeffnung_quelle"])):
            continue
        journal.eroeffnung_setzen(z["exec_id"], kurs, None if quelle == kursluecken.YAHOO else quelle)
        alt = "fehlte" if z["eroeffnung"] is None else f"{z['eroeffnung']:.4f} ({z['eroeffnung_quelle']})"
        text = (f"Eröffnung nachgetragen {z['order_ref']}: {alt} → {kurs:.4f}{_quelle_text(kurs)}, Abweichung der Ausführung "
                f"{z['preis'] / kurs - 1:+.2%} {PAPER_SIMULATION}")
        journal.ereignis("eroeffnung_nachgetragen", text, z["buch"])
        if not z["tagesorder"]:
            if protokoll is not None:
                protokoll.append(mld.info(text))
            continue
        t = journal.tagesorder_kauf(z["order_ref"])
        journal.tagesorder_markieren(z["exec_id"], eroeffnung=kurs, preis=z["preis"], limit=t["limit"] if t else None)
        if t is not None:
            _tagesorder_melden(journal, z["order_ref"], t, z["preis"], kurs, protokoll)


# Kennzeichnung der Abweichung zum Eröffnungskurs (Jakob 11.11.2026): IBKR simuliert Ausführungen im Paper-Konto, der Preis
# kommt nicht aus der echten Eröffnungsauktion – die Abweichung ist nur eingeschränkt aussagekräftig.
PAPER_SIMULATION = "(Paper-Simulation: IBKR simuliert Paper-Ausführungen, nur eingeschränkt aussagekräftig)"


def _eroeffnung_fn(kurse_laden):
    """Eröffnungskurs am Heimatplatz in der Handelswährung (Xetra-ETF: EUR-Reihe, US-Aktie: USD-Reihe)."""
    def eroeffnung(ticker, tag):
        art = "etf" if ticker.endswith(".DE") else "aktie_usd"
        return kursluecken.eroeffnung(kurse_laden(ticker, tag, art), tag, ticker)      # Yahoo, sonst Zweitquelle (23.12.2026)
    return eroeffnung


def nicht_handelbare_entfernen(bewertung: pd.DataFrame, nyse, max_alter_handelstage: int = 5) -> tuple[pd.DataFrame, list[str]]:
    """Titel, die nicht mehr notiert oder bei IBKR nicht handelbar sind, dürfen nicht vorgeschlagen werden (Jakob
    04.11.2026, Anlass KVUE: in der Wikipedia-Zusammensetzung noch Mitglied, letzter Kurs 30.10.2026, bei IBKR kein Kontrakt).
    Raus: (a) letzter Kurs älter als `max_alter_handelstage` NYSE-Handelstage, (b) in config/kontrakte.yaml unter
    `nicht_aufloesbar`. Gibt die bereinigte Bewertung und Meldungen zurück."""
    from tradingbot.broker.ibkr import nicht_aufloesbar

    if bewertung is None or not len(bewertung) or "symbol" not in bewertung.columns:
        return bewertung, []
    grenze = pd.Timestamp(nyse) - pd.offsets.BDay(max_alter_handelstage)
    kursdatum = pd.to_datetime(bewertung["kursdatum"]) if "kursdatum" in bewertung.columns else pd.Series(pd.Timestamp(nyse), index=bewertung.index)
    alt = kursdatum < grenze
    unbekannt = bewertung["symbol"].isin(set(nicht_aufloesbar()))
    raus = bewertung[alt | unbekannt]
    meldungen = []
    for r in raus.itertuples():
        grund = []
        if alt.loc[r.Index]:
            grund.append(f"letzter Kurs {pd.Timestamp(kursdatum.loc[r.Index]).date():%d.%m.%Y}")
        if unbekannt.loc[r.Index]:
            grund.append("bei IBKR nicht handelbar")
        meldungen.append(mld.hinweis(f"Fundamental: {r.symbol} nicht vorschlagbar ({', '.join(grund)}) – vermutlich nicht mehr notiert oder nicht "
                                     f"mehr im Index; Zusammensetzung prüfen"))
    return bewertung[~(alt | unbekannt)], meldungen


US_OFFEN_BIS = time(22, 0)           # US-Handel offen bis 22:00 Uhr deutscher Zeit (im Regelfall)
FX_PAUSE = (time(22, 55), time(23, 15))  # IDEALPRO-Tagesschluss


def zeitfenster_hinweis(jetzt: datetime, vorschlaege) -> list[str]:
    """Hinweis für US-Orders mit OPG und den EUR→USD-Tausch (Jakob 04.11.2026): Freigabe vor 22:00 Uhr (US-Handel offen)
    oder zwischen 22:55 und 23:15 Uhr (FX-Tagesschluss). `vorschlaege`: OrderVorschläge oder Journalzeilen."""
    def feld(v, n):
        return v[n] if not hasattr(v, n) else getattr(v, n)
    us = [v for v in vorschlaege if feld(v, "art") == "aktie" and not str(feld(v, "ticker")).endswith(".DE") and feld(v, "richtung") > 0]
    fx = [v for v in vorschlaege if feld(v, "art") == "fx"]
    t = jetzt.time()
    hinweise = []
    if us and t < US_OFFEN_BIS:
        hinweise.append(mld.hinweis(f"HINWEIS Zeitpunkt: {len(us)} US-Käufe mit Limit-On-Open – Freigabe vor 22:00 Uhr, der US-Handel ist noch offen "
                                    f"(jetzt {jetzt:%H:%M}); besser zwischen 22:05 und 22:50 Uhr freigeben"))
    if (us or fx) and FX_PAUSE[0] <= t <= FX_PAUSE[1]:
        hinweise.append(mld.hinweis(f"HINWEIS Zeitpunkt: {'EUR→USD-Tausch' if fx else ''}{' und ' if fx and us else ''}{'US-Käufe' if us else ''} "
                                    f"im FX-Tagesschluss 22:55–23:15 Uhr (jetzt {jetzt:%H:%M}); besser zwischen 22:05 und 22:50 Uhr freigeben"))
    return hinweise


ZINS_PUFFER_EUR = 1.0               # Zuschlag auf die geschätzten neuen Zinsen (Jakob 10.11.2026)


def zinsbilanz(d: float, vorher: float, jetzt: float) -> float:
    """Zinsbilanz seit dem letzten Lauf = Gutschrift + aktueller Zinsstand − letzter Zinsstand: die seit dem letzten Lauf
    neu entstandenen Zinsen, egal welcher Teil davon schon gutgeschrieben ist (Jakob 10.11.2026)."""
    return d + jetzt - vorher


ZINS_NACHHOLTAGE = 2                # IBKR bucht Zinsen nach Wochenende und Feiertag nach (Jakob 04.12.2026)
ZINS_MEDIAN_LAEUFE = 5              # Mindestzahl gespeicherter Zuwächse für den Median
ZINS_ZUWAECHSE_MAX = 10             # gespeicherte Zuwächse je Währung


def zinsrate(konto: dict, waehrung: str) -> float:
    """Erwarteter Zinszuwachs je Lauf-Tag (Jakob 04.12.2026): Median der letzten 5 gespeicherten Zuwächse je Lauf ohne
    Gutschrift (`zinszuwaechse`); solange weniger als 5 vorliegen, der bisherige Einzelwert `tageszins` als Rückfall."""
    zuwaechse = (konto.get("zinszuwaechse") or {}).get(waehrung) or []
    if len(zuwaechse) >= ZINS_MEDIAN_LAEUFE:
        return float(statistics.median(zuwaechse[-ZINS_MEDIAN_LAEUFE:]))
    return float((konto.get("tageszins") or {}).get(waehrung, 0.0))


def zinsbilanz_grenze(tageszins: float, tage: int) -> float:
    """Obergrenze der Zinsbilanz: Zinsrate × (Kalendertage seit dem letzten Lauf + 2 Nachholtage) + 1 €.
    Die Nachholtage decken ab, dass IBKR den Zuwachs nach Wochenende oder Feiertag nachbucht (Zuwächse je Lauf
    zwischen 17 und 164 € bei Zinsrate ≈ 52 €, Journal-Sicherungen Nov/Dez 2026); der Einzelwert des letzten Laufs
    war am 03.12.2026 mit 51,37 + 1 € zu eng (Zuwachs 54,82 €)."""
    return max(tageszins, 0.0) * (max(tage, 0) + ZINS_NACHHOLTAGE) + ZINS_PUFFER_EUR


def zinsbuchung_belegt(d: float, vorher: float, jetzt: float, tageszins: float, tage: int, toleranz: float) -> bool:
    """Belegte Zinsbuchung (Jakob 10.11.2026, Zinsbilanz): Die aufgelaufenen Zinsen sind gesunken, und
    Gutschrift + aktueller Zinsstand − letzter Zinsstand liegt zwischen −`toleranz` (0,05 €) und Tageszins × Tage + 1 €.

    Deckt beide Fälle: Gutschrift inklusive neuer Tage (Gutschrift > letzter Stand) und Gutschrift nur des Vormonats,
    während der letzte Lauf schon Tage des neuen Monats enthielt (Gutschrift < letzter Stand, Rest im neuen Stand)."""
    return d > 0 and jetzt < vorher - 1e-9 and -toleranz - 1e-9 <= zinsbilanz(d, vorher, jetzt) <= zinsbilanz_grenze(tageszins, tage) + 1e-9


def kassenabgleich(journal, buecher: list[str], broker, b: dict, heute=None, *, offen_massnahmen: list[dict] | None = None,
                   buch_stopps: dict | None = None, dividenden_quelle=None) -> tuple[list[str], str]:
    """Kasse je Währung (Jakob 04.11.2026): Summe der Buchkassen gegen die IBKR-Kontokasse, bezogen auf die Kassenbasis
    (Kontokasse ohne Bot-Bewegungen, einmalig festgehalten). Toleranz `abgleich_kasse_toleranz` (Standard 0,05).

    Abweichungen (Jakob 04. und 09.11.2026):
    - Zinsbuchung, belegt (`zinsbuchung_belegt`, Jakob 09. und 10.11.2026): Die aufgelaufenen Zinsen (AccruedCash) sind
      gesunken, und die Zinsbilanz (Gutschrift + aktueller Zinsstand − letzter Zinsstand) liegt zwischen −0,05 € und
      Tageszins × Tage seit dem letzten Lauf + 1 €. Tageszins geschätzt aus der Veränderung der aufgelaufenen Zinsen
      zwischen zwei Läufen (Kalendertage). → Kassenbasis, Protokoll, kein Stopp. Bücher erhalten keine Zinsen (wie im Backtest).
    - Dividende am Zahltag (A0, Jakob 12.11.2026): Die aufgelaufenen Dividenden (AccruedDividend) sind gesunken. Immer:
      Abnahme und Kassenzugang für die Prüfung brutto/netto festhalten (`dividende_abnahmen`). Nur wenn
      `dividenden.vormerkung` an und der Ausweis geprüft ist: Zugang passt zur Abnahme → Vormerkung „Beleg folgt“ (kein
      Stopp, keine Buchung; Bestätigung durch Flex in betrieb/dividenden.py). Dividende und Zinsgutschrift am selben Tag:
      Rest nach der Dividende muss die Zinsregel erfüllen.
    - Buchung ohne Buchbezug bis `abgleich_buchung_ohne_buchbezug_max` (10 €) → Kassenbasis, als „vermutet“ protokolliert
      (mit Zeitfenster, damit ein späterer Flex-Beleg die Übernahme wieder ausgleicht).
    - Barkomponente einer erkannten Kapitalmaßnahme (A1, Jakob 12.11.2026): Differenz passt in Währung und Betrag (± 0,05)
      zur Barkomponente laut Flex-Beleg (`offen_massnahmen`) → nur deren Bücher stoppen (Eintrag in `buch_stopps`), die
      Kassenbasis bleibt unverändert, bis die Maßnahme gebucht ist.
    - Erwartete Dividende auf den Gutschriftstag (Jakob 17.12.2026): Kassenerhöhung über 10 €, die zu einer Teilmenge der
      erwarteten, noch nicht gebuchten Dividenden passt (Ex-Tag in den letzten 45 Tagen, Stück vor dem Ex-Tag × Satz laut
      Yahoo, ein Quellensteuersatz 0/15/30 % für die ganze Teilmenge, Toleranz max(0,05; 0,01 × Titel)) → Vormerkung
      „Dividende, Flex-Beleg folgt“ (`_konto.dividende_erwartet`); ein Rest bis 10 € wie oben als „vermutet“. Bestätigung
      und Frist in betrieb/dividenden.py; gebucht wird nur aus Flex. `dividenden_quelle(ticker)` nur für Tests und Probe.
    - Alles andere über 10 € stoppt."""
    from tradingbot.betrieb import buchstopp, dividenden, kapitalmassnahmen

    if not hasattr(broker, "kasse_je_waehrung"):
        return [], ""
    ibkr = broker.kasse_je_waehrung()
    if not ibkr:
        return [], mld.hinweis("Kassen-Abgleich: IBKR meldet keine Kontokasse (accountValues leer) – nicht geprüft")
    zinsen = broker.aufgelaufene_zinsen() if hasattr(broker, "aufgelaufene_zinsen") else None
    div_jetzt = broker.aufgelaufene_dividenden() if hasattr(broker, "aufgelaufene_dividenden") else None
    heute = pd.Timestamp(heute if heute is not None else pd.Timestamp.now()).normalize()
    bot: dict[str, float] = {}
    for n in buecher:
        start = journal.startkapital(n)
        for w, betrag in journal.kasse_je_waehrung(n).items():
            bot[w] = bot.get(w, 0.0) + betrag - (start if w == "EUR" else 0.0)
    konto = journal.zustand("_konto")
    basis = konto.get("kassenbasis")
    if basis is None:
        basis = {w: ibkr.get(w, 0.0) - bot.get(w, 0.0) for w in sorted(set(ibkr) | set(bot))}
        konto.update({"kassenbasis": basis, "festgehalten": str(heute.date())})
        if zinsen is not None:
            konto["aufgelaufene_zinsen"], konto["zinsstand_tag"] = zinsen, str(heute.date())
        if div_jetzt is not None:
            konto["aufgelaufene_dividenden"] = div_jetzt
        konto["letzter_kassenabgleich"] = str(heute.date())
        journal.zustand_speichern("_konto", konto)
        journal.ereignis("kassenbasis", "Kassenbasis festgehalten: " + ", ".join(f"{w} {v:,.2f}" for w, v in basis.items()))
        return [], mld.hinweis("Kassen-Abgleich: Kassenbasis erstmals festgehalten (" + ", ".join(f"{w} {v:,.2f}" for w, v in basis.items()) + \
                        ") – bitte mit dem Startguthaben des Paper-Kontos vergleichen")
    tol = float(b.get("sicherheit", {}).get("abgleich_kasse_toleranz", 0.05))
    grenze = float(b.get("sicherheit", {}).get("abgleich_buchung_ohne_buchbezug_max", 10.0))
    vorher = konto.get("aufgelaufene_zinsen")
    tage = (heute - pd.Timestamp(konto["zinsstand_tag"])).days if konto.get("zinsstand_tag") else 0
    tageszins = konto.get("tageszins") or {}
    rate = {w: zinsrate(konto, w) for w in set(tageszins) | set((konto.get("zinszuwaechse") or {}))}
    zinsvormerkungen: list[dict] = []
    heute_text = str(heute.date())
    von = konto.get("letzter_kassenabgleich") or konto.get("zinsstand_tag") or str((heute - pd.Timedelta(days=10)).date())
    div_vorher = konto.get("aufgelaufene_dividenden")
    dcfg = dividenden.einstellungen(b)
    ecfg = dividenden.erwartet_einstellungen(b)
    erwartete: list[dict] | None = None              # erst bei Bedarf (Yahoo), einmal je Lauf
    erwartet_neu: list[dict] = []
    erwartet_hinweise: list[str] = []
    vorgemerkt = dividenden.vorgemerkt_je_waehrung(konto)
    abw, uebernommen, zinsbuchungen, vormerkungen, abnahmen, posten = [], [], [], [], [], []
    def _erwartet_zuordnen(ecfg: dict, d: float, w: str) -> dict | None:
        nonlocal erwartete
        if not ecfg["an"] or d <= grenze:
            return None
        if erwartete is None:
            kw = {"quelle": dividenden_quelle} if dividenden_quelle is not None else {}
            erwartete = dividenden.erwartete_dividenden(journal, buecher, heute.date(), fenster_tage=ecfg["fenster_tage"],
                                                        saetze=ecfg["saetze"], meldungen=erwartet_hinweise, **kw)
        return dividenden.erwartet_zuordnen([x for x in erwartete if x["waehrung"] == w], d, ecfg["saetze"], tol, grenze)

    for w in sorted(set(ibkr) | set(bot) | set(basis) | set(vorgemerkt)):
        soll = basis.get(w, 0.0) + bot.get(w, 0.0) + vorgemerkt.get(w, 0.0)
        d = ibkr.get(w, 0.0) - soll
        if abs(d) <= tol:
            continue
        treffer = kapitalmassnahmen.bar_passend(offen_massnahmen or [], w, d, tol) if buch_stopps is not None else []
        if treffer and all(m["buecher"] for m in treffer):
            for m in treffer:
                for buch in m["buecher"]:
                    buchstopp.eintragen(buch_stopps, buch, f"Kasse {w}", [m["beleg_id"]],
                                        f"Kasse {w}: Abweichung {d:+,.2f} passt zur Barkomponente von {m['beleg_id']} ({m['art']})")
            continue
        abnahme = (vorher.get(w, 0.0) - zinsen.get(w, 0.0)) if (vorher is not None and zinsen is not None) else None
        grenze_bilanz = zinsbilanz_grenze(rate.get(w, 0.0), tage)
        bilanz = None if abnahme is None else zinsbilanz(d, vorher.get(w, 0.0), zinsen.get(w, 0.0))
        div_ab = (div_vorher.get(w, 0.0) - div_jetzt.get(w, 0.0)) if (div_vorher is not None and div_jetzt is not None) else 0.0
        if div_ab > tol and d > 0:
            abnahmen.append({"waehrung": w, "abnahme": round(div_ab, 2), "kassenzugang": round(d, 2), "von": von, "bis": heute_text})
            if dcfg["scharf"]:
                betrag = dividenden.vormerkbar(d, div_ab, dcfg, tol)
                rest = d - div_ab
                if betrag is None and dcfg["ausweis"] == "netto" and abnahme is not None and \
                        zinsbuchung_belegt(rest, vorher.get(w, 0.0), zinsen.get(w, 0.0), rate.get(w, 0.0), tage, tol):
                    betrag = div_ab                                   # Dividende und Zinsgutschrift am selben Tag
                    basis[w] = basis.get(w, 0.0) + rest
                    zinsvormerkungen.append({"waehrung": w, "betrag": round(rest, 2), "von": von, "bis": heute_text})
                    zinsbuchungen.append(f"{w} {rest:+,.2f} (neben Dividende {div_ab:,.2f}; aufgelaufene Zinsen "
                                         f"{vorher.get(w, 0.0):,.2f} → {zinsen.get(w, 0.0):,.2f})")
                if betrag is not None:
                    vormerkungen.append({"waehrung": w, "betrag": round(betrag, 2), "von": von, "bis": heute_text,
                                         "abnahme": round(div_ab, 2)})
                    continue
        if abnahme is not None and zinsbuchung_belegt(d, vorher.get(w, 0.0), zinsen.get(w, 0.0), rate.get(w, 0.0), tage, tol):
            basis[w] = basis.get(w, 0.0) + d                # belegte Zinsbuchung (Jakob 09./10.11.2026)
            zinsvormerkungen.append({"waehrung": w, "betrag": round(d, 2), "von": von, "bis": heute_text})   # Flex-Beleg folgt
            zinsbuchungen.append(f"{w} {d:+,.2f} (aufgelaufene Zinsen {vorher.get(w, 0.0):,.2f} → {zinsen.get(w, 0.0):,.2f}; Zinsbilanz "
                                 f"{bilanz:+,.2f}, zulässig −0,05 bis {grenze_bilanz:,.2f} bei Zinsrate {rate.get(w, 0.0):,.2f} × ({tage} Tage + {ZINS_NACHHOLTAGE} Nachholtage) + 1 €)")
        elif abs(d) <= grenze:
            # Buchung ohne Buchbezug (Zinsen, Kontogebühren; Jakob 04.11.2026): in die Kassenbasis, protokolliert
            basis[w] = basis.get(w, 0.0) + d
            uebernommen.append(f"{w} {d:+,.2f}")
            posten.append({"waehrung": w, "betrag": round(d, 2)})
        elif (z := _erwartet_zuordnen(ecfg, d, w)) and z["ok"]:
            # erwartete Dividende auf den Gutschriftstag (Jakob 17.12.2026): vormerken, Rest bis 10 € als „vermutet“
            e = dividenden.erwartet_eintrag(z, w, von, heute_text, datetime.now().isoformat(timespec="seconds"))
            erwartet_neu.append(e)
            if abs(z["rest"]) > tol:
                basis[w] = basis.get(w, 0.0) + z["rest"]
                uebernommen.append(f"{w} {z['rest']:+,.2f} (Rest neben erwarteter Dividende {z['betrag']:,.2f})")
                posten.append({"waehrung": w, "betrag": round(z["rest"], 2)})
        else:
            zins = ("aufgelaufene Zinsen: kein Vergleichsstand" if abnahme is None else
                    f"aufgelaufene Zinsen {vorher.get(w, 0.0):,.2f} → {zinsen.get(w, 0.0):,.2f}, Erhöhung passt nicht als Zinsbuchung "
                    f"(Zinsbilanz {bilanz:+,.2f}, zulässig −0,05 bis {grenze_bilanz:,.2f} bei gesunkenen Zinsen; Zinsrate {rate.get(w, 0.0):,.2f})")
            div_grund = f"; erwartete Dividenden: {z['grund']}" if z else ""
            abw.append(f"Kasse {w}: Bücher + Basis {soll:,.2f}, IBKR {ibkr.get(w, 0.0):,.2f} (Abweichung {d:+,.2f}, über "
                       f"{grenze:.0f} € – unerklärte Buchung, bitte im Client Portal klären; {zins}{div_grund})")
    if abw:
        return abw + [f"Hinweis: {h}" for h in erwartet_hinweise], ""
    konto["kassenbasis"] = basis
    if erwartet_neu:
        konto.setdefault("dividende_erwartet", []).extend(erwartet_neu)
        for e in erwartet_neu:
            journal.ereignis("dividende", "Erwartete Dividende vorgemerkt, Flex-Beleg folgt: " + dividenden.erwartet_text(e))
    if uebernommen:
        konto.setdefault("buchungen_ohne_buchbezug", []).append({"tag": heute_text, "betraege": uebernommen, "posten": posten, "von": von,
                                                                "zeit": datetime.now().isoformat(timespec="seconds"), "belegt": [],
                                                                "belege_vorher": sorted({z["beleg_id"] for z in journal.kassenbuchungen()})})
        journal.ereignis("kassenbasis", "Buchung ohne Buchbezug (Zinsen/Kontogebühren vermutet) in die Kassenbasis: " + ", ".join(uebernommen))
    if zinsbuchungen:
        konto.setdefault("zinsbuchungen", []).append({"tag": heute_text, "betraege": zinsbuchungen})
        journal.ereignis("kassenbasis", "Zinsbuchung belegt (Abnahme der aufgelaufenen Zinsen), in die Kassenbasis, Bücher ohne Zinsen: "
                         + ", ".join(zinsbuchungen))
    if zinsvormerkungen:
        konto.setdefault("zins_vormerkungen", []).extend(zinsvormerkungen)
        journal.ereignis("zinsen", "Zinsgutschrift vorgemerkt, Flex-Beleg (Broker Interest Received) folgt: "
                         + ", ".join(f"{v['waehrung']} {v['betrag']:,.2f}" for v in zinsvormerkungen))
    if zinsen is not None:
        if vorher is not None and tage > 0:                # Zuwachs je Lauf ohne Gutschrift dazwischen
            for w, z in zinsen.items():
                if z > vorher.get(w, 0.0) + 1e-9:
                    tageszins[w] = (z - vorher.get(w, 0.0)) / tage
                    zw = konto.setdefault("zinszuwaechse", {}).setdefault(w, [])
                    zw.append(round(z - vorher.get(w, 0.0), 2))
                    del zw[:-ZINS_ZUWAECHSE_MAX]
            konto["tageszins"] = tageszins
        konto["aufgelaufene_zinsen"], konto["zinsstand_tag"] = zinsen, str(heute.date())
    if div_jetzt is not None:
        if div_vorher is None and any(abs(v) > 1e-9 for v in div_jetzt.values()):
            journal.ereignis("dividende", "AccruedDividend gemeldet in: " + ", ".join(sorted(w for w, v in div_jetzt.items() if abs(v) > 1e-9)))
        konto["aufgelaufene_dividenden"] = div_jetzt
    if abnahmen:
        konto.setdefault("dividende_abnahmen", []).extend(abnahmen)
    if vormerkungen:
        konto.setdefault("dividende_vormerkungen", []).extend(vormerkungen)
        journal.ereignis("dividende", "Dividende vorgemerkt, Flex-Beleg folgt: "
                         + ", ".join(f"{v['waehrung']} {v['betrag']:,.2f}" for v in vormerkungen))
    konto["letzter_kassenabgleich"] = heute_text
    journal.zustand_speichern("_konto", konto)
    text = "Kassen-Abgleich: Kasse je Währung stimmt mit IBKR überein (" + ", ".join(f"{w} {ibkr.get(w, 0.0):,.2f}" for w in sorted(ibkr)) + ")"
    if zinsbuchungen:
        text += "; Zinsbuchung belegt, in die Kassenbasis (Bücher ohne Zinsen), Flex-Beleg folgt: " + ", ".join(zinsbuchungen)
    if uebernommen:
        text += "; Buchung ohne Buchbezug in die Kassenbasis übernommen: " + ", ".join(uebernommen)
    if vormerkungen:
        text += "; Dividende vorgemerkt (AccruedDividend gesunken), Flex-Beleg folgt: " + \
            ", ".join(f"{v['waehrung']} {v['betrag']:,.2f}" for v in vormerkungen)
    if erwartet_neu:
        text += "; Dividende erwartet (Gutschrift vor dem Flex-Beleg), vorgemerkt, Flex-Beleg folgt: " + \
            "; ".join(dividenden.erwartet_text(e) for e in erwartet_neu)
    if erwartet_hinweise:
        text += "; " + "; ".join(erwartet_hinweise)
    if abnahmen and not dcfg["scharf"]:
        text += "; AccruedDividend gesunken (" + ", ".join(f"{a['waehrung']} {a['abnahme']:,.2f}, Kassenzugang {a['kassenzugang']:,.2f}"
                                                          for a in abnahmen) + ") – für die Prüfung brutto/netto festgehalten, Vormerkung nicht scharf"
    return [], mld.abweichung(mld.hinweis(text)) if uebernommen or erwartet_hinweise else mld.ok(text)


def verpasste_handelstage(boerse: str, seit, tag) -> list[pd.Timestamp]:
    """Handelstage strikt zwischen dem Signaltag des letzten Laufs (`seit`) und dem heutigen Signaltag `tag`."""
    from tradingbot.betrieb.kalender import ist_handelstag

    if seit is None:
        return []
    d, ende, tage = pd.Timestamp(seit).date() + timedelta(days=1), pd.Timestamp(tag).date(), []
    while d < ende:
        if ist_handelstag(boerse, d):
            tage.append(pd.Timestamp(d))
        d += timedelta(days=1)
    return tage


def ausfuehrungen_klaeren(journal, b: dict, offen_liste, positionen, broker, letzte_sitzung, fx, risk, kurse_laden, flex,
                          erg: Laufergebnis, jetzt=None) -> str | None:
    """Orders unterwegs, deren Handelstag vorbei ist und die bei IBKR nicht mehr offen sind (betrieb/nachtrag.py): ohne
    Abweichung zur IBKR-Position → verfallen; mit Abweichung → Ausführung außerhalb des API-Zeitfensters, Nachtrag mit
    Beleg (Flex, sonst Position mit Einstand) und Meldung. Gibt den Stoppgrund zurück, wenn ein Verdacht ohne Beleg bleibt."""
    from tradingbot.betrieb import nachtrag

    buecher = list(b["buecher"])
    quelle = nachtrag.flex_aus_env() if flex == "env" else flex
    # angenommene Gebühren früherer Nachträge mit Flex abgleichen (Jakob 09.11.2026)
    abgeglichen, stopp = nachtrag.angenommene_abgleichen(journal, quelle, fx, kosten=risk.kosten, eroeffnung=_eroeffnung_fn(kurse_laden))
    erg.meldungen += abgeglichen
    if stopp:
        return "Abgleich angenommener Gebühren mit Flex weicht ab – Tageslauf gestoppt: " + "; ".join(stopp)
    kasse_ibkr = broker.kasse_je_waehrung() if hasattr(broker, "kasse_je_waehrung") else None
    tol = float(b.get("sicherheit", {}).get("abgleich_kasse_toleranz", 0.05))
    k = nachtrag.klaeren(journal, buecher, {o.order_ref for o in offen_liste}, positionen, letzte_sitzung,
                         kasse_ibkr=kasse_ibkr or None, toleranz=tol, jetzt=jetzt)
    if k.verdacht:
        erg.meldungen.append(mld.hinweis("Ausführung außerhalb des API-Zeitfensters vermutet (IBKR-Position weicht ab, Order nicht mehr offen): "
                                         + ", ".join(f"{z['buch']}:{z['id']}" for z in k.verdacht)))
        nachtrag.nachtragen(journal, buecher, k, positionen, fx, kosten=risk.kosten, kurse_laden=kurse_laden, flex=quelle,
                            gebuehrenplan=(b.get("nachtrag") or {}).get("gebuehr"), eroeffnung=_eroeffnung_fn(kurse_laden))
        erg.meldungen += [mld.hinweis(f"Nachtrag: {h}") for h in k.hinweise]
        if k.ohne_beleg:
            return ("Ausführung außerhalb des API-Zeitfensters ohne Beleg – Tageslauf gestoppt, nichts gebucht: " + "; ".join(k.ohne_beleg)
                    + f". Weg: {k.flex_weg}; sonst im Client Portal prüfen und mit Jakob klären")
        erg.meldungen += k.gebucht
    for z in k.verfallen:
        journal.status_setzen(z["id"], "verfallen")
        journal.ereignis("verfallen", f"Order {z['id']} nicht ausgeführt, verfallen (IBKR-Position unverändert)", z["buch"])
    if k.verfallen:
        erg.meldungen.append(mld.hinweis(f"{len(k.verfallen)} nicht ausgeführte Order(s) verfallen"))
    return None


def abgleich(journal, buecher: list[str], positionen) -> list[str]:
    """Summe der Bücher je Ticker gegen die IBKR-Positionen; leere Liste = in Ordnung."""
    soll: dict[str, float] = {}
    for b in buecher:
        for t, s in journal.bestand(b).items():
            soll[t] = soll.get(t, 0.0) + s
    ist = {p.ticker: p.stueck for p in positionen if abs(p.stueck) > 1e-9}
    return [f"{t}: Bücher {soll.get(t, 0):g} Stück, IBKR {ist.get(t, 0):g} Stück" for t in sorted(set(soll) | set(ist))
            if abs(soll.get(t, 0) - ist.get(t, 0)) > 1e-6]


def _bestand_text(journal, b) -> str:
    n = sum(1 for buch in b["buecher"] for s in journal.bestand(buch).values() if abs(s) > 1e-9)
    return "alle Bücher ohne Bestand" if n == 0 else f"{n} Positionen in den Büchern"


# --- Risiko-Kontext je Buch -----------------------------------------------------------------------------------------
def kasse_frei(journal, buch: str, fx: dict[str, float] | None = None) -> tuple[float, dict[str, float]]:
    """Kasse des Buchs abzüglich Orders unterwegs (gesamt in EUR und je Währung); ein Tausch unterwegs zählt als
    abgehende EUR und zugehende Fremdwährung. Gesamt in EUR mit Fremdwährung zum Kurs `fx` wie der Buchwert
    (`Journal.kasse_bewertet`, Befund 1 Schritt C, Jakob 25.11.2026); ein Buch mit Fremdwährung braucht `fx`."""
    res = journal.reserviert(buch)
    kassen = journal.kasse_je_waehrung(buch)
    for w, betrag in res.items():
        if w != "EUR_gesamt":
            kassen[w] = kassen.get(w, 0.0) - betrag
    for z in journal.unterwegs(buch):
        if z["art"] == "fx":
            kassen[z["waehrung"]] = kassen.get(z["waehrung"], 0.0) + z["stueck"] * (fx or {}).get(z["waehrung"], 1.0)
    return journal.kasse_bewertet(buch, fx or {}) - res["EUR_gesamt"], kassen


def kontext(journal, buch: str, tag, wert: float, *, offene=(), fundamental=None, fx=None) -> Kontext:
    werte = journal.buchwerte(buch)
    werte = pd.concat([werte, pd.Series({pd.Timestamp(tag): wert})]).groupby(level=0).last().sort_index()
    hoch = float(werte.max()) if len(werte) else wert
    monatsende = werte[werte.index < pd.Timestamp(tag).to_period("M").start_time]
    monat = wert / float(monatsende.iloc[-1]) - 1 if len(monatsende) else 0.0
    kasse, kassen = kasse_frei(journal, buch, fx)
    unterwegs = [(z["buch"], z["ticker"], z["richtung"]) for z in journal.unterwegs(buch)]
    return Kontext(buch=buch, kasse=kasse, wert=wert, bestand={t: int(round(s)) for t, s in journal.bestand(buch).items()},
                   kasse_je_waehrung=kassen,
                   monatsrendite=monat, vom_hoch=wert / hoch - 1 if hoch > 0 else 0.0, orders_heute=journal.orders_heute(buch, tag),
                   gesendete_ids={r.split(":", 1)[1] for r in journal.gesendete_refs()},
                   offene_orders=list(offene) + [o for o in unterwegs if o not in offene], fundamental=fundamental or {})


# --- Tageslauf --------------------------------------------------------------------------------------------------------
def tageslauf(jetzt: datetime, journal, *, broker=None, kurse_laden=None, fundamental_bewertung=None, risk: RiskManager | None = None,
              konfig: dict | None = None, sichern: bool = True, flex="env", regime_daten=None, sec_stand="auto",
              briefing_stand="auto", risiko_uebersicht="auto", vorwarnung="auto", prognose_schnappschuss="auto",
              quartalsreview="auto", prognose_vorwaerts="auto", erg: Laufergebnis | None = None) -> Laufergebnis:
    """Ein Tageslauf. `kurse_laden(ticker, bis, art) -> DataFrame` (EUR-Kurse) und `fundamental_bewertung(tag)` sind
    austauschbar (Tests); Standard sind Yahoo-Kurse und engines/fundamental/aktuell.py. `flex`: Beleg-Quelle für
    Ausführungen außerhalb des API-Zeitfensters („env“ = Flex-Abfrage aus .env, None = keine, sonst Funktion).
    `regime_daten(tag, ticker) -> (Schlusskurse ab 2012, makro_laden)` für das Schattenbuch regime (betrieb/regimebuch.py).
    `sec_stand() -> dict` liest `STAND.json` der SEC-Aktualisierung (betrieb/secmeldungen.py); „auto“ = im Betriebsmodus aus
    dem SEC-Cache des Betriebs, sonst keine SEC-Zeile; None = keine SEC-Zeile.
    `briefing_stand() -> list[str]` liefert die Zeilen zum Briefing-Archiv (betrieb/briefingstand.py); „auto“ = im Betriebsmodus
    aus daten/briefings, sonst keine Zeile; None = keine Zeile. Nur Meldung, nie Stopp.
    `risiko_uebersicht(journal, erg, tag) -> list[str]` (Risiko-Übersicht, docs/RISIKO_UEBERSICHT.md, Schritt 4): letzter
    Schritt nach Vorschlägen und Buchwerten, vor der Sicherung; „auto“ = im Betriebsmodus `risiko_uebersicht_betrieb`,
    sonst keine; None = keine. Ein Fehler darin wird nur gemeldet (erg.risiko), Lauf und Sicherung gehen weiter.
    `vorwarnung` (Abspaltungen S5, betrieb/abspaltung_vorwarnung.py): Ziele ablegen, Vorwarnungen melden, Regel 5;
    „auto“ = nur im Betriebsmodus (Ablage im Betriebsbereich, Probe: Schicht), sonst False. S6 läuft immer.
    `prognose_schnappschuss` (Prognose-Engine Schritt S, docs/PROGNOSE.md 2.9, betrieb/prognose_schnappschuss.py):
    „auto“ = im Betriebsmodus am ersten NYSE-Handelstag jedes Monats (Nachtrag 15.12.2026), „simulieren“ = nur in der Probe, aktuelle NYSE-Sitzung gilt als Stichtag
    (nur für diesen Schritt), None = aus. Läuft auch bei gestopptem Abgleich; ein Fehler wird nur gemeldet.
    `prognose_vorwaerts` (docs/BETRIEB.md, „Prognose-Vorwärtsprotokoll im Tageslauf“, betrieb/prognose_vorwaerts.py): direkt
    nach Schritt S, nur Diagnose; „auto“ = im Betriebsmodus, eine Funktion `(journal, erg, nyse, jetzt)` (Tests), None = aus.
    Ein Fehler wird nur gemeldet (Sofortmeldung), Schnappschuss und Handel laufen weiter.
    `quartalsreview` (docs/BETRIEB.md, Quartals-Review Q1/Q7, betrieb/quartalsreview.py): letzter Schritt nach der
    Journal-Sicherung; „auto“ = im Betriebsmodus mit Auslöser (erster echter Lauf nach dem Rebalancing-Lauf, solange das
    Review fehlt), ein Datum = simuliertes Quartalsende (nur Probe), eine Funktion `(journal, erg, jetzt)` (Tests), None = aus.
    Läuft nicht bei gestopptem Lauf; ein Fehler ergibt nur eine Meldungszeile.
    `erg`: leeres Laufergebnis des Aufrufers; so bleiben bei einem Abbruch die Meldungen bis dahin erhalten (Protokoll je Lauf)."""
    from tradingbot.konfiguration import lade_konfiguration

    konfig = konfig or {n: lade_konfiguration(n) for n in ("betrieb", "technik", "fundamental", "backtest")}
    b, kt, kf = konfig["betrieb"], konfig["technik"], konfig["fundamental"]
    risk = risk or RiskManager.aus_konfig()
    kurse_laden = lader = kursluecken.Lader(kurse_laden or _yahoo_kurse)      # nur gültige Schlusskurse (Jakob 22.12.2026)
    luecken_ab = lade_konfiguration("daten")["kurse"]["luecken_ab"]
    max_luecken = int(b["datenpruefung"].get("max_luecken_20_tage", 2))
    erg = Laufergebnis(jetzt) if erg is None else erg
    from tradingbot.betrieb.zeitmessung import Zeitmessung
    uhr = Zeitmessung()                                               # Dauer je Abschnitt, nur Anzeige (Jakob 17.11.2026)
    uhr.abschnitt("Vorbereitung und Devisenkurs")

    def mit_dauer(e):
        try:                                                          # nur Meldung, ohne Wirkung auf Orders (Jakob 23.12.2026)
            from tradingbot.betrieb import umschichtung
            e.umschichtung = umschichtung.meldungen(journal, b, jetzt, befunde=e.befunde, gestoppt=bool(e.gestoppt), buchstopps=e.buchstopps)
        except Exception as f:  # noqa: BLE001
            e.umschichtung = [mld.fehler(f"Stand der Umschichtung nicht prüfbar ({type(f).__name__})")]
        e.meldungen[:0] = e.umschichtung
        e.meldungen.append(mld.info(uhr.zeile()))
        e.dauer = dict(uhr.dauer)
        return e
    xetra, nyse = letzte_abgeschlossene_sitzung("xetra", jetzt), letzte_abgeschlossene_sitzung("nyse", jetzt)
    erg.xetra, erg.nyse = xetra, nyse
    if prognose_schnappschuss == "auto":
        from tradingbot.backtest.tresor import im_betriebsmodus
        prognose_schnappschuss = "auto" if im_betriebsmodus() else None
    if prognose_vorwaerts == "auto":
        from tradingbot.backtest.tresor import im_betriebsmodus
        prognose_vorwaerts = "auto" if im_betriebsmodus() else None
    bewertung_roh = None                                  # Rohtabelle der Fundamental-Bewertung, falls heute gerechnet

    def _schnappschuss():
        """Prognose-Schnappschuss (Schritt S); nutzt die Bewertung des Laufs oder rechnet sie selbst. Wirft nie."""
        if prognose_schnappschuss is None:
            _vorwaerts()
            return
        uhr.abschnitt("Prognose-Schnappschuss")
        from tradingbot.betrieb import prognose_schnappschuss as _ps

        def _bewertung_fn(t):
            if fundamental_bewertung is not None:
                return fundamental_bewertung(t)
            from tradingbot.betrieb import kapitalmassnahmen as km_s
            return _fundamental_bewertung(t, km_s.flex_splits_je_symbol(journal), km_s.flex_abspaltungen_je_symbol(journal))
        _ps.im_tageslauf(journal, erg, nyse, jetzt, betrieb=b, bewertung_roh=bewertung_roh, bewertung_fn=_bewertung_fn,
                         simulieren=prognose_schnappschuss == "simulieren")
        _vorwaerts()

    def _vorwaerts():
        """Prognose-Vorwärtsprotokoll direkt nach Schritt S (Nachtrag 21.12.2026). Wirft nie; Fehler nur als Meldung."""
        if prognose_vorwaerts is None:
            return
        uhr.abschnitt("Prognose-Vorwärtsprotokoll")
        try:
            from tradingbot.betrieb import prognose_vorwaerts as _pv
            schritt = prognose_vorwaerts if callable(prognose_vorwaerts) else _pv.im_tageslauf
            schritt(journal, erg, nyse, jetzt)
        except Exception as f:  # noqa: BLE001 – darf weder Schnappschuss noch Handel blockieren
            text = f"Prognose-Vorwärtsprotokoll fehlgeschlagen ({type(f).__name__}: {str(f)[:200]}) – Lauf geht weiter"
            erg.sofort.append(text)
            erg.meldungen.append(mld.fehler(text))
            erg.prognose.append(text)
    if vorwarnung == "auto":
        from tradingbot.backtest.tresor import im_betriebsmodus
        vorwarnung = im_betriebsmodus()
    from tradingbot.betrieb import abspaltung_vorwarnung as _av
    # SEC-Stand (Schritt 3, Jakob 23.11.2026): immer eine Protokollzeile, Sofortmeldung bei altem/fehlendem Stand; nie Stopp
    from tradingbot.betrieb import secmeldungen
    if sec_stand == "auto":
        from tradingbot.backtest.tresor import im_betriebsmodus
        if im_betriebsmodus():
            from tradingbot.daten.sec import sec_rohwurzel
            sec_stand = lambda: secmeldungen.stand_lesen(sec_rohwurzel())  # noqa: E731
        else:
            sec_stand = None
    sec_konfig = b.get("sec_meldungen") or {}
    if sec_stand is not None:
        try:
            zeilen, sofort = secmeldungen.stand_meldungen(sec_stand, jetzt, sec_konfig)
        except Exception as f:  # noqa: BLE001 – Meldung, nie Stopp
            zeilen = sofort = [mld.fehler(f"SEC-Stand nicht prüfbar ({type(f).__name__}: {f}) – Bewertung läuft mit dem vorhandenen Betriebs-Cache weiter")]
        erg.meldungen += zeilen
        erg.sofort += sofort
        try:                                                           # SEC-Ergänzung (Schritt 8): nur Meldung, nie Stopp
            inhalt = sec_stand()
            erg.sec_ergaenzung = secmeldungen.ergaenzung_zeilen(inhalt)
            sec_konfig = secmeldungen.bekannt_aus_stand(inhalt, sec_konfig)
        except Exception:  # noqa: BLE001 – fehlender/unlesbarer Stand ist oben schon gemeldet
            pass
        erg.meldungen += erg.sec_ergaenzung
    if briefing_stand == "auto":
        from tradingbot.backtest.tresor import im_betriebsmodus
        if im_betriebsmodus():
            from tradingbot.betrieb.briefingstand import briefing_zeilen
            from tradingbot.konfiguration import PROJEKT_WURZEL

            briefing_konfig = lade_konfiguration("briefing")
            briefing_stand = lambda: briefing_zeilen(jetzt.date(), briefing_konfig, PROJEKT_WURZEL / briefing_konfig["ablage"])  # noqa: E731
        else:
            briefing_stand = None
    if briefing_stand is not None:
        try:
            erg.briefing = list(briefing_stand())
        except Exception as f:  # noqa: BLE001 – Meldung, nie Stopp
            erg.briefing = [mld.fehler(f"Briefing-Archiv: nicht prüfbar ({type(f).__name__})")]
        erg.meldungen += erg.briefing
    tag = pd.Timestamp(xetra)
    aufschlag = float(b["orders"]["kauf"]["aufschlag_vortagesschluss"])
    max_sprung = float(b["datenpruefung"]["max_tagessprung"])
    for name, bk in b["buecher"].items():
        journal.buch_anlegen(name, float(bk["budget_eur"]))
    journal.abgelaufene_markieren(jetzt)
    k_fx = kurse_laden("EURUSD=X", tag.date(), "fx")
    eurusd = float(k_fx["close"].iloc[-1])
    fx = {"USD": eurusd}
    fx_ok = kursluecken.hat_schluss(k_fx, tag)
    erg.fx = dict(fx) if fx_ok else {}                      # ohne Tageskurs keine Bewertung in USD (Anzeige, Risiko-Übersicht)
    if not fx_ok:
        erg.meldungen.append(mld.hinweis(f"EURUSD: kein Tageskurs vom {tag:%d.%m.%Y} – Bücher mit USD ohne Vorschläge und ohne neuen Buchwert; "
                                         f"Gebühren von Ausführungen mit dem Kurs vom {k_fx.index[-1]:%d.%m.%Y}"))

    from tradingbot.betrieb.nachtrag import token_ablauf
    ablauf_text = token_ablauf(b, jetzt.date())               # ohne Netz, auch ohne Gateway (Jakob 23.12.2026)
    if ablauf_text:
        erg.flex.append(ablauf_text)
        erg.meldungen.append(mld.hinweis(ablauf_text))

    offene = []
    uhr.abschnitt("Gateway und Abgleich (Ausführungen, Klärung, Dividenden, Kapitalmaßnahmen)")
    if broker is not None:
        try:
            if not broker.verbunden():
                broker.verbinden()
            zeilen: list[str] = []
            neu = einlesen(journal, broker, fx, kosten=risk.kosten, protokoll=zeilen, eroeffnung=_eroeffnung_fn(kurse_laden))
            if neu:
                erg.meldungen.append(mld.info(f"Neue Ausführungen eingelesen: {', '.join(neu)}"))
                erg.meldungen += zeilen
            offen_liste = broker.offene_orders()
            offene = [(o.order_ref.split(":")[0], o.ticker, o.richtung) for o in offen_liste]
            positionen = broker.positionen()
            from tradingbot.betrieb import buchstopp, dividenden, kapitalmassnahmen, nachtrag
            flex = nachtrag.flex_aus_env() if flex == "env" else flex          # ein Flex-Bericht je Lauf
            token_text = nachtrag.token_pruefen(flex)                          # abgelehnter Token fällt am ersten Tag auf (23.12.2026)
            if token_text:
                erg.meldungen.append(mld.fehler(token_text))
                erg.sofort.append(token_text)
                journal.ereignis("flex_token", token_text)
            # Ausführungen außerhalb des API-Zeitfensters (verpasste Abende, Jakob 09.11.2026): erst klären, dann verfallen
            stopp = ausfuehrungen_klaeren(journal, b, offen_liste, positionen, broker, xetra, fx, risk, kurse_laden, flex, erg, jetzt)
            if not stopp:                                  # Bardividenden mit Flex-Beleg vor dem Kassenabgleich (A0, 12.11.2026)
                stopp = dividenden.dividenden_klaeren(journal, b, flex, fx, jetzt.date(), erg.meldungen, erg.sofort)
            if not stopp:                                  # Zinsgutschriften mit Flex-Beleg bestätigen (Jakob 04.12.2026)
                from tradingbot.betrieb import zinsen
                stopp = zinsen.zinsen_klaeren(journal, b, flex, jetzt.date(), erg.meldungen)
            if not stopp:                                  # Kapitalmaßnahmen erkennen und melden (A1, 12.11.2026)
                kapitalmassnahmen.erkennen(journal, list(b["buecher"]), flex, erg.meldungen)
                # Split, Reverse-Split, Tickerwechsel mit Flex-Beleg buchen, nur bei exakt passender Probe (A2, 12.11.2026)
                def _schlusskurse(t, ab, _laden=kurse_laden):          # Einstandsaufteilung einer Abspaltung (A4, S7: close + split)
                    return _laden(t, nyse, "etf" if t.endswith(".DE") else "aktie_usd")
                for bu in kapitalmassnahmen.buchen(journal, list(b["buecher"]), positionen, erg.meldungen, fx=fx, jetzt=jetzt,
                                                   technik_universum={e["ticker"] for e in kt["universum"]["etfs"]},
                                                   schlusskurse=_schlusskurse, flex=flex,
                                                   vorwarnungen=_av.lies(_av.VORWARNUNGEN) if vorwarnung else None):
                    if bu.ok:
                        erg.sofort.append(bu.text)
            if stopp:
                erg.gestoppt = stopp
                erg.abgleich = "gestoppt"
                journal.ereignis("abgleich", erg.gestoppt)
                erg.meldungen.append(mld.abweichung(mld.fehler(erg.gestoppt)))
                _schnappschuss()                        # Prognose-Schnappschuss auch bei gestopptem Abgleich
                return mit_dauer(erg)
            # Titelabgleich je Buch (A1, Jakob 12.11.2026): nicht zuordenbar → Stopp für alles, sonst nur die betroffenen Bücher
            diff, je_buch = buchstopp.zuordnen(journal, list(b["buecher"]), positionen)
            if vorwarnung:                                   # Festlegung 5 (Abspaltungen S5): kein Flex-Beleg nach angekündigter Abspaltung
                try:
                    for buch_r5, titel_r5, text_r5 in _av.regel5(journal, list(b["buecher"]), _av.lies(_av.VORWARNUNGEN),
                                                                _av.lies(_av.ZIELE), jetzt.date(),
                                                                b.get("abspaltung_vorwarnung_quittiert") or [],
                                                                kapitalmassnahmen.flex_abspaltungen_je_symbol(journal),
                                                                b.get("abspaltung_abgesagt") or []):
                        buchstopp.eintragen(je_buch, buch_r5, titel_r5, [], text_r5)
                        erg.meldungen.append(mld.fehler(f"Buch {buch_r5}: {text_r5}"))
                except Exception as f:  # noqa: BLE001 – Prüfung darf den Abgleich nicht abbrechen
                    erg.meldungen.append(mld.fehler(f"Vorwarnung Abspaltung: Regel 5 nicht prüfbar ({type(f).__name__}: {f})"))
            # Fundamental: Kurs und Kennzahlen je Aktie nach einem Split auf demselben Stand? Sonst Buch gestoppt (A2)
            erg.meldungen += kapitalmassnahmen.kennzahlen_pruefen(journal, list(b["buecher"]), kurse_laden, je_buch, nyse, jetzt.date())
            if not diff and je_buch and journal.zustand("_konto").get("kassenbasis") is None:
                erg.meldungen.append(mld.hinweis("Kassen-Abgleich: ausgesetzt – die Kassenbasis wird erst bei sauberem Abgleich aller Bücher festgehalten"))
            elif not diff:                                   # Kassenbasis erst festhalten, wenn die Bestände stimmen
                kasse_diff, kasse_text = kassenabgleich(journal, list(b["buecher"]), broker, b, heute=jetzt.date(),
                                                        offen_massnahmen=kapitalmassnahmen.offene(journal), buch_stopps=je_buch)
                if kasse_text:
                    erg.meldungen.append(kasse_text)
                diff += kasse_diff
            if diff:
                erg.gestoppt = "Abgleich mit IBKR weicht ab – Tageslauf gestoppt: " + "; ".join(diff)
                erg.abgleich = "gestoppt"
                journal.ereignis("abgleich", erg.gestoppt)
                erg.meldungen.append(mld.abweichung(mld.fehler(erg.gestoppt)))
                _schnappschuss()                        # Prognose-Schnappschuss auch bei gestopptem Abgleich
                return mit_dauer(erg)
            stopp_zeilen, stopp_sofort = buchstopp.aktualisieren(journal, je_buch, jetzt)
            erg.meldungen += stopp_zeilen
            erg.sofort += stopp_sofort
            if je_buch:
                journal.ereignis("abgleich", "Bestände stimmen mit IBKR überein außer in gestoppten Büchern: " + ", ".join(sorted(je_buch)))
                erg.abgleich = "teilweise"
                erg.meldungen.append(mld.hinweis(f"Abgleich: Bestände stimmen mit IBKR überein außer in {', '.join(sorted(je_buch))} (gestoppt)"))
            else:
                journal.ereignis("abgleich", "Bestände aller Bücher stimmen mit IBKR überein")
                erg.abgleich = "ok"
                erg.meldungen.append(mld.ok(f"Abgleich: Bestände aller Bücher stimmen mit IBKR überein ({_bestand_text(journal, b)})"))
        except Exception as f:  # noqa: BLE001 – Gateway nicht erreichbar: Vorschläge trotzdem, Abgleich vor dem Senden
            erg.meldungen.append(mld.fehler(f"Gateway nicht verbunden ({type(f).__name__}): Ausführungen nicht eingelesen; Abgleich vor dem Senden"))
            erg.meldungen.append(mld.hinweis("Abgleich: nicht möglich (Gateway nicht verbunden), wird vor dem Senden nachgeholt"))
    else:
        erg.meldungen.append(mld.hinweis("ohne Gateway: Ausführungen nicht eingelesen; Abgleich vor dem Senden"))
        erg.meldungen.append(mld.hinweis("Abgleich: nicht möglich (ohne Gateway), wird vor dem Senden nachgeholt"))

    def gebuehr_fuer(plan, f=1.0):
        return lambda n, wert_eur: risk.kosten.gebuehren_eur(plan, n, wert_eur, f)

    # Kursreihen mit Split laut Flex-Beleg: im Speicher bereinigen, solange Yahoo nicht nachgezogen hat (A2, Entscheidung 4)
    from tradingbot.betrieb import kapitalmassnahmen as _km
    kurse_laden = _km.kurse_mit_massnahmen(kurse_laden, journal, erg.meldungen)
    try:                                                     # S6: Kursreihe der Mutter nach einer Abspaltung laut Flex
        s6 = _av.kursreihe_mutter_pruefen(journal, kurse_laden, jetzt.date(), float(b.get("abspaltung_kursreihe_toleranz", 0.03)), bis=nyse,
                                          vorwarnungen=_av.lies(_av.VORWARNUNGEN) if vorwarnung else None)
        erg.meldungen += s6
        erg.sofort += s6
    except Exception as f:  # noqa: BLE001 – nur Meldung
        erg.meldungen.append(mld.fehler(f"Kursreihe der Mutter nach Abspaltung nicht prüfbar ({type(f).__name__}: {f})"))
    if vorwarnung:
        try:
            erg.meldungen += _av.meldungen(_av.lies(_av.VORWARNUNGEN), _av.lies(_av.ZIELE), jetzt.date(),
                                           b.get("abspaltung_vorwarnung_quittiert") or [], b.get("abspaltung_abgesagt") or [])
        except Exception as f:  # noqa: BLE001
            erg.meldungen.append(mld.fehler(f"Vorwarnung Abspaltung nicht lesbar ({type(f).__name__}: {f})"))

    # gestoppte Bücher (A1, betrieb/buchstopp.py): keine Vorschläge, kein Buchwert; Technik meldet nur gerissene Stops
    from tradingbot.betrieb import buchstopp as _buchstopp
    gest = _buchstopp.gestoppt(journal)
    erg.buchstopps = gest
    for n in sorted(gest):
        erg.meldungen.append(mld.fehler(_buchstopp.kurz(n, gest[n]) + " – keine Vorschläge, nicht freigebbar"))

    roh: list[BuchVorschlag] = []
    fundamental_gruende: dict[str, list[str]] = {}
    top_fb: dict[str, list[str]] = {}                       # Top 40 je Rangliste (Vorwarnung Abspaltung, S5)

    def pruefen(buch, kurse: dict[str, pd.DataFrame], erwartet, sprung: float = max_sprung) -> bool:
        befunde = [f"{t}: {x}" for t, k in kurse.items() for x in pruefe_tageskurse(k, erwartet if not isinstance(erwartet, dict) else erwartet[t], sprung)]
        if not fx_ok and (buch.startswith("fundamental") or (buch in b["buecher"] and abs(journal.kasse_je_waehrung(buch).get("USD", 0.0)) > 1e-9)):
            befunde.append(f"EURUSD: kein Tageskurs vom {tag:%d.%m.%Y}")
        if befunde:
            erg.befunde[buch] = befunde
            journal.ereignis("datenpruefung", "; ".join(befunde[:10]), buch)
        return not befunde

    # Realbuch
    uhr.abschnitt("Realbuch")
    etf = b["core"]["etf"]
    k_real = {etf: kurse_laden(etf, tag.date(), "etf")}
    erg.spyi = k_real[etf]["close"]
    if kursluecken.hat_schluss(k_real[etf], xetra):         # nur der echte Schluss des Tages, nie ein älterer
        erg.kurse_eur[etf] = float(k_real[etf]["close"].iloc[-1])
    werte_buch = {}
    if "real" not in gest and pruefen("real", k_real, xetra):
        kurs = float(k_real[etf]["close"].iloc[-1])
        werte_buch["real"] = journal.kasse_bewertet("real", fx) + sum(s * kurs for t, s in journal.bestand("real").items())
        frei_real, _ = kasse_frei(journal, "real", fx)
        if not any(z["ticker"] == etf for z in journal.unterwegs("real")):
            roh += realbuch(tag, etf, kurs, frei_real, aufschlag, gebuehr_fuer("EUR"))

    # Schattenbuch regime (V1 aus der Festlegung b628678; betrieb/regimebuch.py, Jakob 15.11.2026)
    uhr.abschnitt("Regime")
    if "regime" in b["buecher"]:
        roh += _regimebuch(journal, b, tag, xetra, kurse_laden, k_real, regime_daten, gest, pruefen, werte_buch, fx, aufschlag,
                           gebuehr_fuer("EUR"), erg)

    # Technik-Bücher
    uhr.abschnitt("Technik-Bücher")
    etfs = kt["universum"]["etfs"]
    k_tech = {e["ticker"]: kurse_laden(e["ticker"], tag.date(), "etf") for e in etfs}
    waehrung = {e["ticker"]: e.get("handelswaehrung", "EUR") for e in etfs}
    orderkurs = {t: float(k.attrs.get("orderkurs", k["close"].iloc[-1])) for t, k in k_tech.items()}
    technik_ok = pruefen("technik", k_tech, xetra)
    zu_viele = kursluecken.zu_viele_luecken(k_tech, tag, max_luecken)
    if zu_viele:                                             # SMA/ATR nur mit höchstens 2 fehlenden der letzten 20 Handelstage
        technik_ok = False
        erg.befunde["technik"] = erg.befunde.get("technik", []) + zu_viele
        journal.ereignis("datenpruefung", "; ".join(zu_viele[:10]), "technik")
    in_20 = {t: len(kursluecken.fehlend_im_fenster(k, t, tag)) for t, k in k_tech.items()}
    if any(in_20.values()):
        erg.meldungen.append(mld.hinweis(f"Technik: fehlende Schlüsse in den letzten 20 Handelstagen (höchstens {max_luecken} je ETF, sonst Pause): "
                                         + ", ".join(f"{t} {n}" for t, n in sorted(in_20.items()) if n)
                                         + "; SMA und ATR rechnen mit den vorhandenen Schlüssen"))
    erg.kurse_eur.update({t: float(k["close"].iloc[-1]) for t, k in k_tech.items() if kursluecken.hat_schluss(k, xetra)})
    stop_faktor = float(kt["satellite"]["stop_atr_faktor"])
    for buch in ("crossover", "momentum"):
        if buch not in b["buecher"]:
            continue
        bestand = journal.bestand(buch)
        # Kauftag und Stop frisch gekaufter Titel, wenn der Ausführungstag keinen Schluss hat (Ergänzung 1, 22.12.2026)
        vor_stop, stop_zeilen, ohne_stop = kursluecken.stops_nach_kauf(
            journal.zustand_fuer_signaltag(buch, tag), bestand, k_tech, journal, buch, tag, stop_faktor, immer=not technik_ok)
        erg.meldungen += stop_zeilen
        erg.kurse += [z.split(" – ")[0] + ", Stop vorläufig aus dem Ausführungskurs" for z in stop_zeilen if "VORLÄUFIG" in z]   # ohne Beträge
        if not technik_ok or (ohne_stop and buch not in gest):
            erg.befunde[buch] = list(erg.befunde.get("technik", [])) + [f"{t}: Stop nach dem Kauf nicht bestimmbar (weder Eröffnung noch "
                                                                          "Ausführungskurs)" for t in ohne_stop]
            gerissen, ungeprueft = kursluecken.stops_pausiert(buch, bestand, vor_stop, k_tech, tag)
            erg.sofort += gerissen                           # wie bei gestoppten Büchern: nur Meldung, kein Vorschlag (Ergänzung 2)
            erg.meldungen += gerissen
            if ungeprueft:
                text = f"{buch}: Stop nicht geprüft: {', '.join(ungeprueft)}"
                erg.meldungen.append(mld.hinweis(text))
                erg.kurse.append(text)
            if not gerissen:
                erg.meldungen.append(mld.hinweis(f"{buch}: pausiert (Datenbefund) – kein Stop gerissen bei den prüfbaren Titeln"))
            continue
        if buch in gest:                             # gestoppt (A1): nur Stop-Prüfung, Titel evtl. außerhalb des Universums
            bestand_stop = {t: s for t, s in bestand.items() if t in k_tech}
            fremd = sorted(set(bestand) - set(bestand_stop))
            try:
                frei_buch, _ = kasse_frei(journal, buch, fx)
                v, _ = technikbuch(buch, buch, tag, k_tech, orderkurs, waehrung, fx, frei_buch, bestand_stop,
                                   vor_stop, kt, aufschlag, gebuehr_fuer("EUR"),
                                   gesperrt_titel={u["ticker"] for u in journal.unterwegs(buch)}, reserviert=0.0, nachkauf=set())
                warnungen = _buchstopp.stop_warnungen(buch, v, gest[buch])
            except Exception as f:  # noqa: BLE001 – Stop-Prüfung darf den Lauf der übrigen Bücher nie abbrechen
                warnungen = []
                erg.meldungen.append(mld.fehler(f"{buch}: gestoppt – Stop-Prüfung nicht möglich ({type(f).__name__}: {f})"))
            if fremd:
                erg.meldungen.append(mld.hinweis(f"{buch}: gestoppt – ohne Stop-Prüfung (Titel außerhalb des Universums): {', '.join(fremd)}"))
            erg.sofort += warnungen
            erg.meldungen += warnungen or [mld.hinweis(f"{buch}: gestoppt – kein Stop gerissen")]
            continue
        # Fremdtitel aus Kapitalmaßnahmen (nicht im Universum): Ausstiegsvorschlag im nächsten Lauf (A3, Jakob 12.11.2026)
        fremd = {t: s for t, s in bestand.items() if t not in k_tech}
        fremd_kurse, fremd_v = {}, []
        for t, s in sorted(fremd.items()):
            try:
                usd = not t.endswith(".DE")
                k_f = kurse_laden(t, tag.date(), "aktie_usd" if usd else "etf")
                fremd_kurse[t] = float(k_f["close"].iloc[-1]) / (eurusd if usd else 1.0)
            except Exception as f:  # noqa: BLE001
                erg.meldungen.append(mld.hinweis(f"{buch}: Fremdtitel {t} ohne Kurs ({type(f).__name__}) – kein Ausstiegsvorschlag, Buchwert ohne ihn"))
                continue
            if s > 0 and t not in {u["ticker"] for u in journal.unterwegs(buch)}:
                bv = _verkauf(buch, tag, t, s, fremd_kurse[t], "USD" if usd else "EUR", "aktie" if usd else "etf",
                              f"Fremdtitel {t} aus einer Kapitalmaßnahme, nicht im Technik-Universum – Ausstieg (Jakob 12.11.2026).",
                              fx=eurusd if usd else 1.0, plan="USD" if usd else "EUR")
                bv.kern = f"Ausstieg: {t} kam durch eine Kapitalmaßnahme ins Buch und gehört nicht zum Universum."
                fremd_v.append(bv)
        if fremd:
            erg.meldungen.append(mld.hinweis(f"{buch}: Fremdtitel aus Kapitalmaßnahme {', '.join(sorted(fremd))} – Ausstiegsvorschlag"))
        bestand = {t: s for t, s in bestand.items() if t in k_tech}
        werte_buch[buch] = (journal.kasse_bewertet(buch, fx) + sum(s * float(k_tech[t]["close"].iloc[-1]) for t, s in bestand.items())
                            + sum(s * fremd_kurse[t] for t, s in fremd.items() if t in fremd_kurse))
        roh += fremd_v
        vor = vor_stop
        if vor and not any(x > 0 for x in bestand.values()) and not journal.unterwegs(buch) and not journal.hatte_bestand(buch):
            # nie befüllt (Korrektur 04.11.2026): Zustände aus Läufen ohne Kauf (Buch gesperrt, nicht freigegeben, abgelehnt,
            # verfallen) gelten nicht – Aufbau wie beim ersten Lauf. Ein Buch, das durch Ausstiege leer ist, behält seinen
            # Zustand (Monatsprüfung, Sperren nach Stops) wie im Backtest (Befund 26.11.2026, behoben 30.11.2026).
            erg.meldungen.append(mld.hinweis(f"{buch}: noch nie Bestand und keine Order unterwegs – Aufbau wie beim ersten Lauf"))
            vor = {}
        nachkauf_kand = journal.nachkauf_kandidaten(buch, tag - pd.Timedelta(days=NACHKAUF_TAGE))
        ohne_ursprung = sorted(nachkauf_kand - set((vor or {}).get("einstiege_zulaessig") or {}))
        if ohne_ursprung:
            erg.meldungen.append(mld.hinweis(f"{buch}: kein Nachkauf für {', '.join(ohne_ursprung)} – ursprünglicher Einstieg nach den "
                                             "Regeln nicht belegt (einstiege_zulaessig)"))
        frei_buch, _ = kasse_frei(journal, buch, fx)
        # verpasste Tage (Jakob 09.11.2026): Schlusskurse seit dem letzten Lauf der Reihe nach; Ausstiege werden nachgeholt
        seit = journal.vorlauf_signaltag(buch, tag) if vor else None
        verpasst = verpasste_handelstage("xetra", seit, tag)
        unpruefbar = [d for d in verpasst if any(d not in k_tech[t].index for t, x in bestand.items() if x > 0)]
        if unpruefbar:
            erg.meldungen.append(mld.hinweis(f"{buch}: {', '.join(f'{d:%d.%m.%Y}' for d in unpruefbar)} ohne Schlusskurs gehaltener Titel – Stop und "
                                             "Signalende dieses Tags nicht prüfbar; geprüft wird der aktuelle Tag"))
        verpasst = [d for d in verpasst if d not in unpruefbar]
        if verpasst and any(x > 0 for x in bestand.values()):
            erg.meldungen.append(mld.hinweis(f"{buch}: {len(verpasst)} Handelstag(e) ohne Lauf seit {pd.Timestamp(seit):%d.%m.%Y} geprüft "
                                             f"({', '.join(f'{d:%d.%m.}' for d in verpasst)}): Ausstiege werden nachgeholt, wenn ihre "
                                             "Bedingung am aktuellen Tag noch gilt; Einstiege nur mit Signal am aktuellen Tag"))
        verworfen: list[dict] = []
        # Momentum: fehlender Monatsschluss → Monatsprüfung des Titels ausgesetzt, wird nachgeholt (Ergänzung 4, 22.12.2026)
        ausgesetzt = {}
        if buch == "momentum":
            p_mom = kt["strategien"]["momentum"]
            ausgesetzt = kursluecken.ohne_monatsschluss(k_tech, tag, luecken_ab, int(p_mom["monate"]), int(p_mom["ohne_letzte_monate"]))
        offen_vorher = (vor or {}).get("monatspruefung_offen") or {}
        for t, d in sorted(ausgesetzt.items()):
            erg.meldungen.append(mld.hinweis(f"momentum {t}: Monatsprüfung ausgesetzt, Monatsschluss vom {d:%d.%m.%Y} fehlt – wird nachgeholt"))
        for t in sorted(set(offen_vorher) - set(ausgesetzt)):
            erg.meldungen.append(mld.info(f"momentum {t}: Monatsschluss vom {pd.Timestamp(offen_vorher[t]):%d.%m.%Y} ist da – Monatsprüfung nachgeholt"))
        v, z = technikbuch(buch, buch, tag, k_tech, orderkurs, waehrung, fx, frei_buch, bestand, vor, kt,
                           aufschlag, gebuehr_fuer("EUR"), gesperrt_titel={u["ticker"] for u in journal.unterwegs(buch)},
                           reserviert=journal.kasse_bewertet(buch, fx) - frei_buch,
                           nachkauf=nachkauf_kand, verpasste_tage=verpasst,
                           verworfen=verworfen, ohne_pruefung=frozenset(ausgesetzt))
        z = kursluecken.vorlaeufige_uebernehmen(vor or {}, z)
        if ausgesetzt:
            z["monatspruefung_offen"] = {t: str(d) for t, d in sorted(ausgesetzt.items())}
        for f in verworfen:                          # Jakob 23.11.2026: verpasster Ausstieg, Bedingung nicht mehr erfüllt
            text = (f"{buch} {f['ticker']}: Ausstieg vom {pd.Timestamp(f['ausloese_tag']):%d.%m.%Y} verpasst, Bedingung am "
                    f"{tag:%d.%m.%Y} nicht mehr erfüllt, Position bleibt (Abweichung vom Backtest)")
            erg.meldungen.append(mld.hinweis(text))
            if not journal.db.execute("SELECT 1 FROM ereignisse WHERE art='ausstieg_verpasst' AND buch=? AND text LIKE ?",
                                      (buch, text + "%")).fetchone():
                journal.ereignis("ausstieg_verpasst", f"{text}; Auslöser: {f['grund']}", buch)
        journal.zustand_nach_lauf(buch, tag, vor, z)
        kursluecken.umstellungen_festhalten(journal, buch, stop_zeilen, jetzt)
        roh += v
    erg.befunde.pop("technik", None)

    # Fundamental-Bücher (Bewertung nur, wenn ein Buch sie heute braucht)
    uhr.abschnitt("Fundamental-Bücher (ohne Bewertung)")
    fb = {n: v for n, v in (("fundamental_a", "A"), ("fundamental_b", "B")) if n in b["buecher"] and n not in gest}
    def _nachkauf(n):
        seit = (journal.zustand(n) or {}).get("letzter_signaltag")
        return journal.nachkauf_kandidaten(n, seit) if seit else set()

    nachkauf_fb = {n: _nachkauf(n) for n in fb}
    # Bücher mit Orders unterwegs gelten als aufgebaut (Jakob 10.11.2026): weder Aufbau noch Nachkauf, solange etwas
    # unterwegs ist; nur der Quartalsstichtag rechnet trotzdem (Titel unterwegs bleiben dabei gesperrt).
    braucht = [n for n in fb if quartalsstichtag(nyse) or (not journal.unterwegs(n) and ((not journal.bestand(n) and not journal.hatte_bestand(n))
                                                                       or nachkauf_fb[n]))]   # leer nach Ausstiegen: kein Neuaufbau (30.11.2026)
    for n in fb:
        if n not in braucht and journal.unterwegs(n):
            erg.meldungen.append(mld.info(f"{n}: {len(journal.unterwegs(n))} Order(s) unterwegs – Buch gilt als aufgebaut, keine neuen Käufe"))
    kurse_usd: dict[str, float] = {}

    def bestand_bewerten(n) -> None:
        """Buchwert ohne Fundamental-Bewertung, nur mit dem Schluss des Tages (Jakob 22.12.2026). Fehlt er, gibt es heute keinen
        Buchwert. Die Sprungprüfung gilt weiter nur für Vorschläge: Ein echter Kurssprung sperrt den Buchwert nicht."""
        bestand = journal.bestand(n)
        k_b = {t: kurse_laden(t, nyse, "aktie_usd") for t in bestand}
        gut = {t: float(k["close"].iloc[-1]) for t, k in k_b.items() if kursluecken.hat_schluss(k, nyse)}
        kurse_usd.update(gut)
        if fx_ok:
            erg.kurse_eur.update({t: x / eurusd for t, x in gut.items()})
        for t in sorted(gut):                                # Sprung nur als Hinweis (Jakob 22.12.2026), sperrt nichts
            erg.meldungen += [mld.hinweis(f"{n}: Hinweis {t}: {x} – bitte ansehen, nichts gesperrt")
                              for x in pruefe_tageskurse(k_b[t], nyse, max_sprung)]
        if pruefen(n, k_b, nyse, float("inf")):
            werte_buch[n] = journal.kasse_bewertet(n, fx) + sum(s * kurse_usd[t] / eurusd for t, s in bestand.items())

    for n in fb:
        bestand = journal.bestand(n)
        if not bestand and n not in braucht and pruefen(n, {}, nyse):
            werte_buch[n] = journal.kasse_bewertet(n, fx)     # nur Kasse (Orders unterwegs), Buchwert trotzdem speichern
        if bestand and n not in braucht:
            bestand_bewerten(n)
    uhr.abschnitt("S&P-500-Liste")
    if fundamental_bewertung is None and fb:
        try:
            from tradingbot.daten.universum import universum_aktualisieren
            stand = universum_aktualisieren(erzwingen=quartalsstichtag(nyse))
            erg.meldungen.append(mld.info(f"S&P-500-Liste: Wikipedia, abgerufen {stand['wikipedia_aktuell'][:16].replace('T', ' ')} UTC"
                                          f"{' (Quartalsstichtag: neu abgerufen)' if quartalsstichtag(nyse) else ''}; letzte erfasste Änderung "
                                          f"{stand['letzte_aenderung']} (rein: {stand['zugang'] or '–'}, raus: {stand['abgang'] or '–'})"))
            for m in stand.get("meldungen", []):           # Befund 19, Schritt 3: Betriebsstand, neue Mitglieder, Wächter
                erg.meldungen.append(mld.wie(m, f"S&P-500-Liste: {m}"))
                if "greift nicht mehr" in m or "außen vor" in m:
                    erg.sofort.append(f"S&P-500-Liste: {m}")
        except Exception as f:  # noqa: BLE001
            erg.meldungen.append(mld.fehler(f"S&P-500-Liste nicht aktualisiert ({type(f).__name__}: {f}) – Stand unverändert"))
    if braucht:
        splits_flex = _km.flex_splits_je_symbol(journal)        # Split-Verhältnis „Quelle: Flex“, von Jakob quittiert
        abspaltungen_flex = _km.flex_abspaltungen_je_symbol(journal)   # Abspaltung laut Flex: s = 1 (Abspaltungen S4)
        uhr.abschnitt("Fundamental-Bewertung")
        try:
            bewertung, _, meldungen = (fundamental_bewertung or (lambda t: _fundamental_bewertung(t, splits_flex, abspaltungen_flex)))(pd.Timestamp(nyse))
            bewertung_roh = bewertung                     # Rohtabelle für den Prognose-Schnappschuss
        except UniversumVerschoben as f:
            # Sperre (Jakob 17.11.2026): ohne stimmige Zuordnung keine Bewertung; nur die Fundamental-Bücher setzen aus
            text = (f"Fundamental-Bewertung gesperrt – {f}. {', '.join(braucht)} heute ohne Bewertung und ohne Vorschläge; "
                    "übrige Bücher laufen normal")
            erg.meldungen.append(mld.fehler(text))
            erg.sofort.append(text)
            journal.ereignis("fundamental_gesperrt", text)
            for n in braucht:
                bestand_bewerten(n)
            braucht = []
    uhr.abschnitt("Fundamental-Bücher (ohne Bewertung)")
    if braucht:
        if splits_flex:
            meldungen = [mld.info(f"Aktienzahl mit Split-Verhältnis aus Flex (Quelle: Flex): {', '.join(sorted(splits_flex))}")] + list(meldungen)
        if abspaltungen_flex:
            meldungen = [mld.info(f"Marktwert mit Abspaltung laut Flex (s = 1, Kursfaktor aus der Aktienzahl herausgenommen): "
                                  f"{', '.join(sorted(abspaltungen_flex))}")] + list(meldungen)
        erg.meldungen += meldungen[:5]
        if len(meldungen) > 5:                               # nichts still weglassen (Jakob 23.12.2026)
            erg.meldungen.append(mld.hinweis(f"Fundamental: {len(meldungen) - 5} weitere Meldungen der Bewertung: " + "; ".join(meldungen[5:])))
        erg.meldungen += secmeldungen.firmen_meldungen(bewertung.attrs.get("sec"), nyse, sec_konfig)
        erg.meldungen += datenkorrektur_vermerken(journal, bewertung, nyse, jetzt)
        bewertung, raus = nicht_handelbare_entfernen(bewertung, nyse)
        erg.meldungen += raus
        from tradingbot.engines.fundamental.aktuell import rangliste

        fundamental_gruende = {r.symbol: list(r.gruende) for r in bewertung.itertuples() if r.symbol}
        for n in braucht:
            rl = rangliste(bewertung, fb[n])
            top_fb[fb[n]] = [str(x) for x in rl["ticker"].head(_av.TOP)]
            bestand = journal.bestand(n)
            preise = {r.symbol: float(r.schluss_usd) for r in bewertung.itertuples() if r.symbol}
            preise.update({t: float(kurse_laden(t, nyse, "aktie_usd")["close"].iloc[-1]) for t in set(bestand) | nachkauf_fb[n] if t not in preise})
            frei_n = kasse_frei(journal, n, fx)[0]
            ohne_conid = _km.tochter_ohne_conid(journal, n)           # A4: Verkauf einer Tochter ohne Conid gesperrt
            v, z, grund = fundamentalbuch(n, fb[n], pd.Timestamp(nyse), rl, preise, eurusd, frei_n, bestand,
                                          journal.zustand(n), kf, aufschlag, gebuehr_fuer("USD", eurusd),
                                          gesperrt_titel={u["ticker"] for u in journal.unterwegs(n)} | ohne_conid,
                                          reserviert=journal.kasse_bewertet(n, fx) - frei_n, nachkauf=nachkauf_fb[n],
                                          hatte_bestand=journal.hatte_bestand(n))
            z = verkauf_gesperrt_merken(z, ohne_conid, bestand, grund)
            tickers = sorted({x.vorschlag.ticker for x in v} | set(bestand))
            k_n = {t: kurse_laden(t, nyse, "aktie_usd") for t in tickers}
            if not pruefen(n, k_n, nyse):
                if fx_ok:
                    erg.kurse_eur.update({t: float(k_n[t]["close"].iloc[-1]) / eurusd for t in bestand if kursluecken.hat_schluss(k_n[t], nyse)})
                continue
            werte_buch[n] = journal.kasse_bewertet(n, fx) + sum(s * preise[t] / eurusd for t, s in bestand.items())
            erg.kurse_eur.update({t: preise[t] / eurusd for t in bestand})
            journal.zustand_speichern(n, z)
            erg.meldungen.append(mld.info(f"{n}: {grund}, {len(v)} Vorschläge"))
            roh += v

    if vorwarnung:                                           # Ziele für die Vorwarnung im SEC-Lauf (Abspaltungen S5)
        try:
            erg.meldungen += _vorwarnung_ziele_ablegen(journal, list(b["buecher"]), top_fb, bewertung if top_fb else None, nyse)
        except Exception as f:  # noqa: BLE001
            erg.meldungen.append(mld.fehler(f"Vorwarnung Abspaltung: Ziele nicht abgelegt ({type(f).__name__}: {f})"))

    erg.kursstand = {t: tage[-1].date() for t, (tage, _) in lader.reihen.items() if len(tage)}
    erg.letzte_schluesse = dict(lader.letzte)
    try:                                                     # fehlende Schlusskurse: einmal laut, danach nur eine Zeile (22.12.2026)
        zeilen_l, sofort_l = kursluecken.lueckenmeldungen(journal, lader.reihen, luecken_ab, lader.nachgetragen)
        erg.meldungen += zeilen_l
        erg.sofort += sofort_l
        if sofort_l:
            erg.meldungen.append(mld.hinweis("Kurslücken: Die Risiko-Übersicht (VaR) trägt an fehlenden Tagen den letzten Schluss vor (Rendite 0, danach "
                                             "die Mehrtagesrendite); fehlt der letzte Schluss, ist der VaR des Buchs nicht berechenbar"))
    except Exception as f:  # noqa: BLE001 – nur Meldung
        erg.meldungen.append(mld.fehler(f"Kurslücken nicht prüfbar ({type(f).__name__}: {f})"))

    _schnappschuss()                                       # Prognose-Engine Schritt S (docs/PROGNOSE.md 2.9)

    # A4 (Jakob 13.11.2026): Tochter aus einer Abspaltung ohne Conid – nur melden; ein anstehender Verkauf bleibt gesperrt
    # (tägliche Erinnerung) und wird nachgeholt, sobald Jakob die Conid in config/kontrakte.yaml übernommen hat.
    for n in fb:
        try:
            roh += _tochter_ohne_conid_pruefen(journal, n, nyse, kurse_laden, eurusd, erg)
        except Exception as f:  # noqa: BLE001 – Prüfung darf den Lauf nicht abbrechen
            erg.meldungen.append(mld.fehler(f"{n}: Prüfung Tochter ohne Conid nicht möglich ({type(f).__name__}: {f})"))

    # Vorläufiger Anspruch aus einer Abspaltung zwischen Ex-Tag und Flex-Buchung (G1, Jakob 21.12.2026): nur im Buchwert
    if vorwarnung and werte_buch:
        try:
            from tradingbot.betrieb import abspaltung_anspruch as _aa
            zu, zeilen_aa = _aa.ansprueche(journal, list(werte_buch), _av.lies(_av.VORWARNUNGEN), tag, nyse, kurse_laden, eurusd,
                                           b.get("abspaltung_abgesagt") or [])
            for n, w in zu.items():
                werte_buch[n] += w
            erg.meldungen += zeilen_aa
        except Exception as f:  # noqa: BLE001 – nur Meldung, der Lauf geht weiter
            erg.meldungen.append(mld.fehler(f"Vorläufiger Anspruch aus Abspaltung nicht berechnet ({type(f).__name__}: {f})"))

    # Devisentausch je Buch vor den USD-Käufen (Entscheidung Jakob 03.11.2026)
    puffer = float(b.get("waehrung", {}).get("tausch_puffer", 0.02))
    for n in werte_buch:
        t = tausch_vorschlag(n, tag, roh, kasse_frei(journal, n, fx)[1].get("USD", 0.0), eurusd, puffer,
                             lambda v: risk._gebuehr(v) * eurusd)
        if t is not None:
            roh.append(t)

    # Risk-Manager je Buch, Speichern
    uhr.abschnitt("Risk-Manager, Kontrakte, Speichern")
    kontexte = {n: kontext(journal, n, tag, werte_buch[n], offene=offene, fundamental=fundamental_gruende, fx=fx) for n in werte_buch}
    urteile = risk.pruefe_alle([x.vorschlag for x in roh], kontexte)
    nach_id = {x.vorschlag.id: x for x in roh}
    freigabe_bis = f"{jetzt.date()}T23:59:59"
    n_ersetzt = journal.offene_ersetzen(jetzt=jetzt)
    if n_ersetzt:
        journal.ereignis("ersetzt", f"{n_ersetzt} noch nicht freigegebene Vorschläge früherer Läufe ersetzt")
    if broker is not None and hasattr(broker, "kontrakt_aufloesen") and _verbunden(broker):
        urteile = kontrakte_pruefen(urteile, nach_id, broker, b, erg.meldungen)
    for v, u in urteile:
        bv = nach_id[v.id]
        journal.vorschlag_speichern(v, u, waehrung=bv.waehrung, freigabe_bis=freigabe_bis, limit_order=bv.limit_order, jetzt=jetzt,
                                    kern=bv.kern, details=bv.details)
        erg.vorschlaege.append((bv, u))
    erg.buchwerte = dict(werte_buch)
    for n, w in werte_buch.items():
        w_modell = w + journal.gebuehren_differenz(n)
        journal.buchwert_speichern(n, tag, w, journal.kasse_bewertet(n, fx), w_modell, fx)
        erg.meldungen.append(mld.info(f"{n}: Buchwert wie gebucht (Paper, Festpreis) {w:,.2f} €, mit Modellgebühr (Tiered, 1,25 € Minimum) "
                                      f"{w_modell:,.2f} € (maßgeblich für den Echtbetrieb)"))
    us_fx = [bv.vorschlag for bv, u in erg.vorschlaege if u.frei and (bv.vorschlag.art == "fx" or
             (bv.vorschlag.art == "aktie" and not bv.vorschlag.ticker.endswith(".DE") and bv.vorschlag.richtung > 0))]
    if us_fx:
        erg.meldungen.append(mld.hinweis("Zeitpunkt: US-Käufe (Limit-On-Open) und EUR→USD-Tausch nicht vor 22:00 Uhr (US-Handel offen) und nicht "
                                         "zwischen 22:55 und 23:15 Uhr (FX-Tagesschluss) freigeben; empfohlen 22:05–22:50 Uhr"))
        erg.meldungen += zeitfenster_hinweis(jetzt, us_fx)
    journal.ereignis("tageslauf", f"{len(erg.vorschlaege)} Vorschläge, Befunde in {sorted(erg.befunde)}; Xetra {xetra:%d.%m.%Y}, NYSE {nyse:%d.%m.%Y}")
    _risiko_uebersicht(risiko_uebersicht, journal, erg, tag, uhr)
    if sichern:
        uhr.abschnitt("Sicherung")
        ziel = journal.sichern(None, jetzt=jetzt)
        erg.meldungen.append(mld.ok(f"Journal gesichert: {ziel.name}") if ziel else
                             mld.fehler("Journal NICHT gesichert: JOURNAL_BACKUP_DIR fehlt in .env"))
    _quartalsreview(quartalsreview, journal, erg, jetzt, uhr)
    if sichern:
        _datensicherung(erg, jetzt, uhr)
    return mit_dauer(erg)


def _datensicherung(erg: Laufergebnis, jetzt, uhr) -> None:
    """Datensicherung (Jakob 22.12.2026, betrieb/datensicherung.py): nur im Betriebsmodus und bei eingeschaltetem Schalter
    (config/datensicherung.yaml, `taeglich.eingeschaltet`), sonst ohne jede Wirkung. Jede Ausnahme wird nur gemeldet."""
    from tradingbot.backtest.tresor import im_betriebsmodus
    from tradingbot.konfiguration import lade_konfiguration

    try:
        if not im_betriebsmodus() or lade_konfiguration("datensicherung")["taeglich"]["eingeschaltet"] is not True:
            return
        uhr.abschnitt("Datensicherung")
        from tradingbot.betrieb import datensicherung as ds
        ds.im_tageslauf(erg, jetzt, lade_konfiguration("datensicherung"))
    except Exception as f:  # noqa: BLE001 – die Sicherung darf den Lauf nie stoppen
        zeile = f"Datensicherung nicht ausgeführt ({type(f).__name__})"
        erg.meldungen.append(mld.fehler(zeile))
        erg.datensicherung.append(zeile)


def _quartalsreview(quartalsreview, journal, erg: Laufergebnis, jetzt, uhr) -> None:
    """Quartals-Review (Q1): letzter Schritt, nur lesend außer der eigenen Ablage; jede Ausnahme wird nur gemeldet."""
    if quartalsreview == "auto":
        from tradingbot.backtest.tresor import im_betriebsmodus
        quartalsreview = "auto" if im_betriebsmodus() else None
    if quartalsreview is None:
        return
    uhr.abschnitt("Quartals-Review")
    try:
        if callable(quartalsreview):
            quartalsreview(journal, erg, jetzt)
        else:
            from tradingbot.betrieb import quartalsreview as qr
            qr.im_tageslauf(journal, erg, jetzt, simulieren_bis=None if quartalsreview == "auto" else pd.Timestamp(quartalsreview).date())
    except Exception as f:  # noqa: BLE001 – das Review darf den Lauf nie stoppen
        zeile = f"Quartals-Review nicht erstellt: {type(f).__name__}: {f}; nächster echter Lauf versucht erneut"
        erg.meldungen.append(mld.fehler(zeile))
        erg.quartalsreview.append(zeile)


def _vorwarnung_ziele_ablegen(journal, buecher: list[str], top_fb: dict[str, list[str]], bewertung, tag) -> list[str]:
    """Ziele der Vorwarnung (Abspaltungen S5): Bestand aller Bücher und Top 40 A/B; je Rangliste ohne neue Bewertung die vom letzten Mal
    (Korrektur 23.12.2026: vorher nur, wenn beide fehlten). Gibt Meldungen zum Alter übernommener Listen."""
    from tradingbot.betrieb import abspaltung_vorwarnung as av
    from tradingbot.daten.universum import lade_universum

    u, _ = lade_universum(stand="betrieb")
    u = u[u["bis"].isna() & u["cik"].notna()]
    cik_je_symbol = {str(t).replace(".", "-"): int(c) for t, c in zip(u["ticker"], u["cik"])}
    cik_je_symbol.update({str(t): int(c) for t, c in zip(u["ticker"], u["cik"])})
    if bewertung is not None and "firma" in bewertung.columns:
        cik_je_symbol.update({str(s): int(f) for s, f in zip(bewertung["symbol"], bewertung["firma"]) if s and not isinstance(f, str)})
    name_je_cik = {int(c): str(n) for c, n in zip(u["cik"], u["name"])}
    top, stand = av.top_uebernehmen(top_fb, av.lies(av.ZIELE), tag)
    ziele = av.ziele_bilden({n: journal.bestand(n) for n in buecher}, top, cik_je_symbol, name_je_cik, tag, stand)
    av.schreibe(av.ZIELE, ziele)
    return av.top_meldungen(ziele)


def _risiko_uebersicht(risiko_uebersicht, journal, erg: Laufergebnis, tag, uhr) -> None:
    """Risiko-Übersicht (Schritt 4, Jakob 30.11.2026): reine Auswertung ohne Wirkung; jede Ausnahme wird nur gemeldet."""
    if risiko_uebersicht == "auto":
        from tradingbot.backtest.tresor import im_betriebsmodus
        risiko_uebersicht = risiko_uebersicht_betrieb if im_betriebsmodus() else None
    if risiko_uebersicht is None:
        return
    uhr.abschnitt("Risiko-Übersicht")
    try:
        erg.risiko = list(risiko_uebersicht(journal, erg, tag))
    except Exception as f:  # noqa: BLE001 – die Übersicht darf den Lauf nie abbrechen (Abschnitt 9)
        erg.risiko = [mld.fehler(f"Risiko-Übersicht nicht berechenbar ({type(f).__name__}: {f}) – Tageslauf läuft weiter")]
        erg.risiko_anzeige = {"fehler": f"nicht berechenbar ({type(f).__name__}: {f})"}


def risiko_uebersicht_betrieb(journal, erg: Laufergebnis, tag) -> list[str]:
    """Berechnung mit den Kursen und Devisenkursen des Laufs, Ablage in daten/betrieb/risiko (Probe: Schicht)."""
    from tradingbot.betrieb.speicher import betriebspfad
    from tradingbot.konfiguration import lade_konfiguration
    from tradingbot.risiko import schwellen, uebersicht, var as rv
    from tradingbot.risiko.zuordnung import SecStammdaten, zuordnen

    konfig = lade_konfiguration("risiko_uebersicht")
    kontrakte = lade_konfiguration("kontrakte")["kontrakte"]
    sec = SecStammdaten(betriebspfad("cache/sec"))
    zuordnungen: dict = {}

    def zuo(t):
        if t not in zuordnungen:
            zuordnungen[t] = zuordnen(t, etfs=konfig["etfs"], kontrakte=kontrakte, sec=sec)
        return zuordnungen[t]
    ordner = betriebspfad() / "risiko"                    # Ordner erst beim Schreiben (Probe: nur in der Schicht)
    ablage = uebersicht.lesen(ordner / "uebersicht.parquet")
    vorher = schwellen.vorheriger_stand(ablage, tag)
    aktiv = konfig["schwellen"].get("telegram") or []
    try:
        u = uebersicht.berechnen(journal, erg.kurse_eur, erg.fx, tag, betrieb=lade_konfiguration("betrieb"), konfig=konfig,
                                 zuordnen=zuo, kurse=rv.cache_kurse(), vorige=ablage)
        befunde = schwellen.auswerten(u, konfig)
        erg.risiko_telegram = schwellen.telegram(befunde, vorher, aktiv)
        uebersicht.ablegen(u, ordner, zusatz=schwellen.zeilen(befunde, u.stichtag))
    except Exception as f:                                # Abschnitt 9: Telegram „VaR nicht berechenbar“ (nur beim Wechsel)
        erg.risiko_telegram = schwellen.fehler_telegram(vorher, aktiv, f)
        try:
            from tradingbot.risiko.stress import speichern
            speichern(schwellen.fehler_zeilen(tag, f), ordner / "uebersicht.parquet")
        except Exception:  # noqa: BLE001
            pass
        raise
    erg.risiko_anzeige = schwellen.anzeige(u, befunde, uebersicht.lesen(ordner / "uebersicht.parquet"), aktiv)
    return uebersicht.berichtszeilen(u) + schwellen.berichtszeilen(befunde, erg.risiko_telegram)


def _regimebuch(journal, b: dict, tag, xetra, kurse_laden, k_real: dict, regime_daten, gest: dict, pruefen, werte_buch: dict, fx, aufschlag: float,
                gebuehr, erg: Laufergebnis) -> list[BuchVorschlag]:
    """Schattenbuch regime: Monatsbewertung (mit Protokoll im Journal) und Order zum Zustand. Ein Fehler in der Bewertung
    (z. B. FRED nicht erreichbar) bricht den Lauf nie ab: kein neuer Zustand, Position bleibt, Meldung."""
    from tradingbot.betrieb import regimebuch

    buch, bk = regimebuch.BUCH, b["buecher"]["regime"]
    ticker = bk.get("instrument", b["core"]["etf"])
    if buch in gest:
        return []
    kurse = k_real if ticker in k_real else {ticker: kurse_laden(ticker, tag.date(), "etf")}
    if not pruefen(buch, kurse, xetra):
        return []
    kurs = float(kurse[ticker]["close"].iloc[-1])
    erg.kurse_eur[ticker] = kurs
    bestand = journal.bestand(buch).get(ticker, 0.0)
    werte_buch[buch] = journal.kasse_bewertet(buch, fx) + bestand * kurs
    zustand = journal.zustand(buch)
    try:
        schluss, makro_laden = (regime_daten or regimebuch.daten_betrieb)(tag, ticker)
        from tradingbot.konfiguration import lade_konfiguration
        neu, stand = regimebuch.bewerten(tag, schluss, makro_laden, zustand, lade_konfiguration("daten")["kurse"]["luecken_ab"])
        if neu != zustand:
            journal.zustand_speichern(buch, neu)
            for m in stand.neu:
                journal.ereignis("regime_bewertung", next(x for x in stand.meldungen if f"Monatsbewertung {m}" in x), buch)
        for text in stand.laut:
            journal.ereignis("regime_meldung", text, buch)
    except Exception as f:  # noqa: BLE001 – Bewertung darf den Lauf der übrigen Bücher nie abbrechen
        protokoll = zustand.get("protokoll") or {}
        letzter = protokoll[max(protokoll)] if protokoll else None
        stand = regimebuch.Stand(risiko_aus=None if letzter is None else bool(letzter["risiko_aus"]), monat=max(protokoll) if protokoll else None,
                                 eintrag=letzter or {})
        text = (f"regime: Monatsbewertung nicht möglich ({type(f).__name__}: {str(f)[:200]}) – kein neuer Zustand, "
                f"{'Position bleibt (' + regimebuch.zustand_text(stand.risiko_aus) + ')' if letzter else 'Buch bleibt in Kasse'}; "
                "wird im nächsten Lauf nachgeholt")
        wiederholt = isinstance(f, regimebuch.MonatsschlussFehlt) and journal.db.execute(
            "SELECT 1 FROM ereignisse WHERE art='regime_meldung' AND buch=? AND text=?", (buch, text)).fetchone()
        if wiederholt:                                       # fehlender Monatsschluss: einmal laut, danach nur eine Zeile
            stand.meldungen.append(mld.hinweis(text))
        else:
            stand.laut.append(mld.fehler(text))
            journal.ereignis("regime_meldung", text, buch)
            erg.regime["fehler"] = text
    erg.meldungen += stand.meldungen + stand.laut
    erg.sofort += stand.laut
    erg.regime.update({"risiko_aus": stand.risiko_aus, "monat": stand.monat, "eintrag": dict(stand.eintrag), "neu": list(stand.neu),
                       "wechsel": stand.wechsel, "start": stand.start, "ticker": ticker,
                       "naechste_bewertung": regimebuch.naechste_bewertung(tag)})
    if any(z["ticker"] == ticker for z in journal.unterwegs(buch)):
        erg.meldungen.append(mld.info(f"regime: Order für {ticker} unterwegs – kein neuer Vorschlag"))
        return []
    frei, _ = kasse_frei(journal, buch, fx)
    abschlag = verkaufslimit_abschlag(b, buch)
    v = regimebuch.vorschlaege(tag, ticker, kurs, stand, bestand, frei, aufschlag, 0.02 if abschlag is None else abschlag, gebuehr)
    if stand.risiko_aus is not None:
        erg.meldungen.append(mld.info(f"regime: {regimebuch.zustand_text(stand.risiko_aus)} (Bewertung {stand.monat}), Bestand {bestand:g} Stück, "
                                      f"{len(v)} Vorschlag" + ("" if len(v) == 1 else "e")))
    return v


def verkauf_gesperrt_merken(z: dict, ohne_conid: set[str], bestand: dict[str, float], grund: str) -> dict:
    """A4: Am Quartalsstichtag fällt der Verkauf einer gehaltenen Tochter ohne Conid an, wenn sie nicht im neuen Ziel steht;
    der Titel war gesperrt (gesperrt_titel) und wird im Zustand `verkauf_gesperrt` für Erinnerung und Nachholen gemerkt."""
    if not (grund.startswith("Quartalsstichtag") or grund.startswith("Aufbau")):
        return z
    neu = sorted(t for t in ohne_conid if bestand.get(t, 0) > 0 and t not in (z.get("ziel") or {}))
    if not neu:
        return z
    return {**z, "verkauf_gesperrt": sorted(set(z.get("verkauf_gesperrt") or []) | set(neu))}


def _tochter_ohne_conid_pruefen(journal, n: str, nyse, kurse_laden, eurusd: float, erg) -> list:
    """A4: Gehaltene Tochter ohne Conid melden. Steht ihr Verkauf aus (Zustand `verkauf_gesperrt`): Erinnerung (Sofortmeldung)
    bis zur Übernahme der Conid, danach Verkaufsvorschlag; nicht mehr gehaltene Titel fallen aus der Liste."""
    from tradingbot.betrieb import kapitalmassnahmen as _km_a4

    ohne = _km_a4.tochter_ohne_conid(journal, n)
    for t in sorted(ohne):
        erg.meldungen.append(mld.hinweis(f"{n}: Tochter {t} aus einer Abspaltung ohne Conid in config/kontrakte.yaml – bitte übernehmen "
                                         "(Vorschlag im Journal); Buch läuft weiter"))
    z = journal.zustand(n) or {}
    offen = [t for t in (z.get("verkauf_gesperrt") or []) if journal.bestand(n).get(t, 0) > 0]
    vorschlaege = []
    for t in offen:
        if t in ohne:
            text = (f"{n}: Verkauf der Tochter {t} steht an (Quartalsstichtag), ist aber gesperrt – Conid fehlt in config/kontrakte.yaml. "
                    "Erinnerung bis zur Übernahme")
            erg.meldungen.append(mld.fehler(text))
            erg.sofort.append(text)
        elif t not in {u["ticker"] for u in journal.unterwegs(n)}:
            kurs = float(kurse_laden(t, nyse, "aktie_usd")["close"].iloc[-1])
            bv = _verkauf(n, pd.Timestamp(nyse), t, journal.bestand(n)[t], kurs / eurusd, "USD", "aktie",
                          f"Verkauf nachgeholt: Tochter {t} aus einer Abspaltung, am Quartalsstichtag fällig, war gesperrt, weil die "
                          "Conid fehlte (A4, Jakob 13.11.2026).", fx=eurusd, plan="USD")
            bv.kern = f"Verkauf nachgeholt: {t} kam durch eine Abspaltung ins Buch; die Conid ist jetzt übernommen."
            vorschlaege.append(bv)
            erg.meldungen.append(mld.info(f"{n}: Verkauf der Tochter {t} nachgeholt (Conid übernommen)"))
    if offen != list(z.get("verkauf_gesperrt") or []):
        journal.zustand_speichern(n, {**z, "verkauf_gesperrt": offen})
    return vorschlaege


def datenkorrektur_vermerken(journal, bewertung: pd.DataFrame, tag, jetzt: datetime | None = None) -> list[str]:
    """Datenkorrektur Piotroski EQ_OFFER (Jakob 13.11.2026): beim ersten Lauf, in dem die Bewertung sie anwendet
    (ab 04.01.2027), einmal das Ereignis „datenkorrektur_angewendet“ mit Stichtag ins Journal schreiben."""
    if bewertung is None or "eq_offer_korrektur_aktiv" not in getattr(bewertung, "columns", []) or not bewertung["eq_offer_korrektur_aktiv"].any():
        return []
    if journal.db.execute("SELECT 1 FROM ereignisse WHERE art='datenkorrektur_angewendet' LIMIT 1").fetchone():
        return []
    geaendert = bewertung[bewertung["eq_offer_alt"].notna() & (bewertung["eq_offer_alt"] != bewertung["eq_offer_neu"])]
    text = (f"Piotroski EQ_OFFER splitbereinigt erstmals angewendet am Stichtag {pd.Timestamp(tag).date()} (Auswahl Fundamental A/B und "
            f"Risk-Manager-Veto; Datenkorrektur vom 13.11.2026). Signal geändert bei {len(geaendert)} Firmen"
            + (f": {', '.join(sorted(str(s) for s in geaendert['symbol'].dropna()))[:300]}" if len(geaendert) else "") + ".")
    journal.ereignis("datenkorrektur_angewendet", text, jetzt=jetzt)
    return [mld.hinweis(text)]


def _verbunden(broker) -> bool:
    try:
        return bool(broker.verbunden())
    except Exception:  # noqa: BLE001
        return False


def kontrakte_pruefen(urteile, nach_id, broker, b, meldungen) -> list:
    """Kontrakte der freigebbaren Vorschläge in freigeschalteten Büchern schon im Tageslauf qualifizieren (nur lesend):
    conId in die Details und ins Protokoll; unbekannt → Veto „Kontrakt unbekannt“ (Jakob 03.11.2026)."""
    neu = []
    for v, u in urteile:
        if u.frei and buch_freigeschaltet(b, v.buch):
            bv = nach_id[v.id]
            try:
                k = broker.kontrakt_aufloesen(v.ticker, v.art, bv.waehrung if v.art != "fx" else "USD")
                text = (f"IBKR-Kontrakt: conId {k.conId}, Symbol {k.symbol}, Xetra-Kürzel/lokal {k.localSymbol}, "
                        f"Routing {k.exchange}/{getattr(k, 'primaryExchange', '') or '–'}, {k.currency}")
                if bv.limit_order and v.art != "fx" and hasattr(broker, "limit_runden"):
                    alt = bv.limit_order
                    gerundet, stufe = broker.limit_runden(v.ticker, alt, v.richtung)
                    bv.limit_order = gerundet
                    v = replace(v, limit=v.limit * gerundet / alt if v.limit else gerundet)
                    bv.vorschlag = v
                    text += f"; Limit {alt:.4f} → {gerundet:.4f} {bv.waehrung} (Kursstufe {stufe:g})"
                bv.details = (bv.details + "\n" if bv.details else "") + text
                meldungen.append(mld.info(f"{v.buch} {v.ticker}: {text}"))
            except KontraktUnbekannt as f:
                u = Urteil(False, u.gruende + [str(f)], u.hinweise)
                meldungen.append(mld.hinweis(f"{v.buch} {v.ticker}: Veto – {f}"))
        neu.append((v, u))
    return neu


# --- Freigabe und Senden ----------------------------------------------------------------------------------------------
def _gestoppte(journal) -> set[str]:
    from tradingbot.betrieb import buchstopp
    return set(buchstopp.gestoppt(journal))


READ_ONLY_MELDUNG = "Read-Only im Gateway ist aktiv – bitte ausschalten und Tageslauf neu starten"


def ist_read_only_ablehnung(text: str | None) -> bool:
    """IBKR-Ablehnung wegen Read-Only (Fehler 321, „schreibgeschützten Modus“)."""
    t = text or ""
    return "321" in t and ("schreibgesch" in t or "read-only" in t.lower() or "read only" in t.lower())


def freigeben_und_senden(journal, ids: list[str], broker, jetzt: datetime, *, risk: RiskManager | None = None,
                         konfig_betrieb: dict | None = None, kurse_laden=None, probe: bool = False, fortschritt=None) -> list[str]:
    """Gibt frei und sendet. Gibt Meldungen zurück; nie eine Ausnahme bis zur Oberfläche (sauberer Abbruch).

    Probe-Modus (03.11.2026): Freigabe jederzeit, nichts wird gesendet, kein Messbeginn. Messbeginn auch im echten
    Journal nur, wenn das Senden freigeschaltet ist.

    Vorfall 09.11.2026: Senden mit Read-Only im Gateway; die Wartezeiten auf die Ablehnungen froren das Fenster ein, Windows
    schloss es mitten im Senden. Seitdem: Schreibzugriff vor jedem Senden prüfen, bei Read-Only nichts an IBKR übergeben;
    `fortschritt()` wird zwischen den Orders aufgerufen (Fenster bleibt bedienbar); jede Ausnahme wird zur Meldung."""
    from tradingbot.konfiguration import lade_konfiguration

    b = konfig_betrieb or lade_konfiguration("betrieb")
    risk = risk or RiskManager.aus_konfig()
    meldungen = []
    if not probe and not (FREIGABE_VON <= jetzt.time()):
        return [f"Freigabe nur zwischen 18 und 24 Uhr (jetzt {jetzt:%H:%M})"]
    global_an = bool(b["ibkr"].get("senden_freigeschaltet", False))
    zeilen = [z for z in journal.vorschlaege() if z["id"] in set(ids)]
    meldungen += zeitfenster_hinweis(jetzt, zeilen)
    for i in ids:
        z = journal.db.execute("SELECT buch FROM vorschlaege WHERE id=?", (i,)).fetchone()
        buch_an = bool(z) and buch_freigeschaltet(b, z["buch"])
        if z and z["buch"] in _gestoppte(journal):
            meldungen.append(f"{i}: Buch {z['buch']} ist gestoppt (Abgleich) – nicht freigebbar")
            continue
        if not probe and z and not buch_an:
            meldungen.append(f"{i}: Buch {z['buch']} ist zum Senden noch nicht freigeschaltet – nicht freigebbar")
            continue
        try:
            journal.freigeben(i, jetzt=jetzt, messbeginn=False)           # Messbeginn erst mit der ersten angenommenen Order
        except ValueError as f:
            meldungen.append(str(f))
    messbeginn = (not probe) and global_an
    if probe:
        return meldungen + [f"Probe: {len(ids)} Vorschläge freigegeben, nichts gesendet, kein Messbeginn"]
    if not messbeginn:
        meldungen.append("Senden ist ausgeschaltet: Freigaben zählen nicht als Messbeginn")
    try:
        meldungen = _senden(journal, b, broker, jetzt, risk, kurse_laden, meldungen, fortschritt)
    except Exception as f:  # noqa: BLE001 – nie bis zur Oberfläche (Absturz 09.11.2026)
        journal.ereignis("senden_abbruch", f"{type(f).__name__}: {f}")
        meldungen.append(f"Senden abgebrochen ({type(f).__name__}: {f}) – Journal und offene Orders prüfen, Tageslauf neu starten")
    finally:                                                 # Verbindung nach Freigabe/Senden trennen (Jakob 04.11.2026)
        try:
            if broker is not None and broker.verbunden():
                broker.trennen()
                meldungen.append("Verbindung zum Gateway getrennt")
        except Exception as f:  # noqa: BLE001
            meldungen.append(f"Trennen fehlgeschlagen ({type(f).__name__}: {f})")
    try:                                                     # Sicherung nach Freigabe/Senden (Jakob 03.11.2026)
        ziel = journal.sichern(None, jetzt=datetime.now())
        meldungen.append(f"Journal gesichert nach Freigabe/Senden: {ziel.name}" if ziel else "Journal NICHT gesichert: JOURNAL_BACKUP_DIR fehlt in .env")
    except Exception as f:  # noqa: BLE001 – Sicherung darf das Senden nie rückgängig machen oder abbrechen
        meldungen.append(f"Journal-Sicherung fehlgeschlagen ({type(f).__name__}: {f})")
    return meldungen


def _senden(journal, b, broker, jetzt, risk, kurse_laden, meldungen, fortschritt=None) -> list[str]:
    """Senden nach der Freigabe (unverändert aus freigeben_und_senden ausgelagert, damit danach gesichert wird)."""
    def weiter():
        if fortschritt is not None:
            fortschritt()

    try:
        if not broker.verbunden():
            broker.verbinden()
        if not broker.verbunden():
            raise ConnectionError("nicht verbunden")
    except Exception as f:  # noqa: BLE001
        return meldungen + [f"Gateway nicht verbunden ({type(f).__name__}) – nichts gesendet. Freigaben bleiben bis 24 Uhr; Gateway starten und erneut senden."]
    # Schreibzugriff vor jedem Senden prüfen (Jakob 10.11.2026): bei Read-Only nichts an IBKR übergeben, auch keinen Tausch
    if hasattr(broker, "schreibzugriff"):
        ok, grund = broker.schreibzugriff()
        weiter()
        if not ok:
            journal.ereignis("read_only", f"Senden verweigert: {grund}")
            return meldungen + [f"{READ_ONLY_MELDUNG} ({grund}). Nichts gesendet; Freigaben bleiben bis 24 Uhr gültig."]
        meldungen.append(grund)
    if hasattr(broker, "waehrend_warten"):
        broker.waehrend_warten = fortschritt
    kurse_laden = kurse_laden or _yahoo_kurse
    from tradingbot.betrieb.zeitmessung import Zeitmessung
    uhr = Zeitmessung()                                               # Dauer je Abschnitt, nur Anzeige (Jakob 17.11.2026)
    uhr.abschnitt("Devisenkurs, Einlesen, Abgleich vor dem Senden")
    fx = {"USD": float(kurse_laden("EURUSD=X", jetzt.date(), "fx")["close"].iloc[-1])}
    zeilen: list[str] = []
    neu = einlesen(journal, broker, fx, kosten=risk.kosten, protokoll=zeilen)
    meldungen += zeilen
    freigegeben = journal.vorschlaege(status=("freigegeben",))
    betroffen = {z["buch"] for z in freigegeben} & set(neu)
    if betroffen:
        meldungen.append(f"Neue Ausführungen in {sorted(betroffen)} seit dem Tageslauf – Tageslauf neu starten, diese Bücher werden nicht gesendet")
    from tradingbot.betrieb import buchstopp
    diff, je_buch = buchstopp.zuordnen(journal, list(b["buecher"]), broker.positionen())
    if diff:
        return meldungen + ["Abgleich mit IBKR weicht ab – nichts gesendet: " + "; ".join(diff)]
    if je_buch:                                       # neue Abweichung seit dem Tageslauf: nur dieses Buch (A1)
        meldungen += buchstopp.aktualisieren(journal, je_buch, jetzt, aufheben=False)[0]
    gestoppte = _gestoppte(journal)
    if gestoppte:
        meldungen.append(f"Abgleich vor dem Senden: Bestände stimmen außer in gestoppten Büchern ({', '.join(sorted(gestoppte))}) – "
                         "diese werden nicht gesendet")
    else:
        meldungen.append(f"Abgleich vor dem Senden: Bestände aller Bücher stimmen mit IBKR überein ({_bestand_text(journal, b)})")
    offene_liste = broker.offene_orders()
    offene = [(o.order_ref.split(":")[0], o.ticker, o.richtung) for o in offene_liste]
    gesendet = journal.gesendete_refs()
    stand = {}                                                                     # Kasse je Buch und Währung im Durchgang
    # Befund 2 (Jakob 16.11.2026): keine gegenläufigen Orders im selben Titel aus verschiedenen Büchern (betrieb/gegenlaeufig.py)
    from tradingbot.betrieb import gegenlaeufig
    warten = gegenlaeufig.wartende([z for z in freigegeben if z["buch"] not in betroffen | gestoppte], journal.unterwegs(), offene)
    reihenfolge = lambda z: (z["buch"], 1 if z["art"] == "fx" else (0 if z["richtung"] < 0 else 2))   # noqa: E731 – Verkäufe, Tausch, Käufe
    uhr.abschnitt("Sendeschleife")
    for z in sorted(freigegeben, key=reihenfolge):
        weiter()
        if z["buch"] in betroffen:
            continue
        if z["buch"] in gestoppte:
            meldungen.append(f"{z['id']}: Buch {z['buch']} gestoppt – nicht gesendet")
            continue
        if z["id"] in warten:
            text = gegenlaeufig.meldung(z, warten[z["id"]])
            journal.ereignis("wartet_gegenlaeufig", text, z["buch"])
            meldungen.append(text)
            continue
        letzte = journal.buchwerte(z["buch"])
        wert = float(letzte.iloc[-1]) if len(letzte) else journal.kasse_bewertet(z["buch"], fx)
        fremd = z["waehrung"] != "EUR"
        v = OrderVorschlag(z["id"], pd.Timestamp(z["signaltag"]), z["buch"], z["ticker"], z["richtung"], z["stueck"], z["letzter_kurs_eur"],
                           z["art"], limit=(z["limit_preis"] / fx.get(z["waehrung"], 1.0) if fremd else z["limit_preis"]) if z["limit_preis"] else None,
                           stop=z["stop"], gebuehrenplan="USD" if z["art"] == "aktie" and z["waehrung"] == "USD" else "EUR",
                           eur_kurs=fx.get(z["waehrung"], 1.0) if fremd else 1.0, waehrung=z["waehrung"], these=z["these"])
        k = kontext(journal, z["buch"], pd.Timestamp(z["signaltag"]), wert, offene=offene, fx=fx)
        k.orders_heute -= 1                                          # die eigene Freigabe nicht doppelt zählen
        if z["buch"] in stand:                                       # Orders desselben Durchgangs verbrauchen die Kasse
            k.kasse, k.kasse_je_waehrung = stand[z["buch"]]
        u = risk.pruefe(v, k)
        if not u.frei:
            journal.status_setzen(z["id"], "veto")
            meldungen.append(f"{z['id']}: Veto bei der zweiten Prüfung – {'; '.join(u.gruende)}")
            continue
        # Limit: Käufe immer; Verkäufe nur in Büchern mit Verkaufslimit (regime, Jakob 15.11.2026), sonst ohne Limit
        mit_limit = z["richtung"] > 0 or (z["art"] != "fx" and verkaufslimit_abschlag(b, z["buch"]) is not None)
        auftrag = Auftrag(z["buch"], z["id"], z["ticker"], z["richtung"], z["stueck"], z["limit_preis"] if mit_limit else None,
                          z["art"], z["waehrung"])
        try:
            antwort = broker.sende(auftrag, gesendet)
        except KontraktUnbekannt as f:
            journal.status_setzen(z["id"], "veto", meldung=str(f))
            journal.ereignis("veto", f"{z['id']}: {f}", z["buch"])
            meldungen.append(f"{z['id']}: Veto „Kontrakt unbekannt“ – {f}")
            continue
        except SendenGesperrt as f:
            meldungen.append(f"{z['id']}: nicht gesendet – {f}")
            continue
        if isinstance(antwort, str):                                   # ältere Adapter/Attrappen: Order-ID = angenommen
            antwort = SendeErgebnis(antwort, "angenommen")
        if ist_read_only_ablehnung(antwort.text):
            # Read-Only erst während des Sendens (Prüfung davor bestanden): abbrechen, nichts weiter übergeben
            journal.status_setzen(z["id"], "abgelehnt", order_id=antwort.order_id, meldung=antwort.text)
            journal.ereignis("abgelehnt", f"{z['id']} (Order {antwort.order_id}): {antwort.text}", z["buch"])
            return meldungen + [f"{z['id']}: von IBKR ABGELEHNT – {antwort.text}", f"{READ_ONLY_MELDUNG}. Senden abgebrochen, "
                                "die übrigen Freigaben wurden nicht übergeben."]
        tif = getattr(antwort, "tif", "") or None                    # Gültigkeit der Order (DAY/OPG, 03.12.2026)
        if antwort.status == "abgelehnt":
            journal.status_setzen(z["id"], "abgelehnt", order_id=antwort.order_id, meldung=antwort.text, tif=tif)
            journal.ereignis("abgelehnt", f"{z['id']} (Order {antwort.order_id}): {antwort.text}", z["buch"])
            opg = " – Limit-On-Open (OPG) nicht angenommen; kein Ersatz-Ordertyp ohne Jakobs Zustimmung" if (
                z["art"] == "aktie" and not z["ticker"].endswith(".DE") and z["richtung"] > 0 and tif != "DAY") else ""
            meldungen.append(f"{z['id']}: von IBKR ABGELEHNT (Order {antwort.order_id}) – {antwort.text}{opg}")
            continue
        if antwort.status == "unbestaetigt":
            journal.status_setzen(z["id"], "unbestaetigt", order_id=antwort.order_id, meldung=antwort.text, jetzt=jetzt, tif=tif)
            journal.ereignis("unbestaetigt", f"{z['id']} (Order {antwort.order_id}): {antwort.text}", z["buch"])
            meldungen.append(f"{z['id']}: UNBESTÄTIGT (Order {antwort.order_id}) – {antwort.text}; bitte im Gateway/Client Portal prüfen")
        else:
            journal.status_setzen(z["id"], "gesendet", order_id=antwort.order_id, meldung=antwort.text or None, jetzt=jetzt, tif=tif)
            if buch_freigeschaltet(b, z["buch"]):
                journal.messbeginn_setzen(z["buch"], jetzt, "erste von IBKR angenommene Order")
        risk.verbuchen(v, k)
        stand[z["buch"]] = (k.kasse, k.kasse_je_waehrung)
        offene.append((z["buch"], z["ticker"], z["richtung"]))
        if antwort.status != "unbestaetigt":
            meldungen.append(f"{z['id']}: von IBKR angenommen (Order {antwort.order_id}, {antwort.text}" + (f", conId {antwort.con_id})" if antwort.con_id else ")"))
    uhr.abschnitt("Abgleich der offenen Orders")
    try:
        meldungen += offene_orders_abgleichen(journal, broker, jetzt)
    except Exception as f:  # noqa: BLE001 – der Abgleich darf das Senden nie nachträglich zum Abbruch machen
        journal.ereignis("order_offen_abgleich", f"Abgleich der offenen Orders fehlgeschlagen: {type(f).__name__}: {f}", jetzt=jetzt)
        meldungen.append(f"Abgleich der offenen Orders nach dem Senden fehlgeschlagen ({type(f).__name__}) – im Client Portal prüfen")
    meldungen.append(uhr.zeile("Dauer je Abschnitt (Senden)"))
    return meldungen


ORDER_OFFEN_MELDUNG = "Order bei IBKR offen, im Journal nicht unterwegs"
UNTERWEGS = ("gesendet", "unbestaetigt", "ausgefuehrt")      # ausgefuehrt: Teilausführung, Rest kann noch offen sein


def offene_orders_abgleichen(journal, broker, jetzt: datetime | None = None) -> list[str]:
    """Nach dem Senden (Jakob 13.11.2026, Lehre aus BF-B): alle bei IBKR offenen Orders (alle Client-IDs, reqAllOpenOrders
    in `broker.offene_orders`) mit dem Journal vergleichen. Eine offene Order, deren orderRef „<Buch>:<Vorschlag-ID>“ im
    Journal fehlt (auch ohne orderRef, etwa von Hand im Client Portal) oder deren Vorschlag nicht unterwegs ist (abgelehnt,
    verfallen, freigegeben, …), ergibt eine Meldung und je Order ein Ereignis „order_offen_nicht_unterwegs“.
    Nichts wird automatisch storniert."""
    funde, details = [], []
    for o in broker.offene_orders():
        buch, _, vid = (o.order_ref or "").partition(":")
        z = journal.db.execute("SELECT status FROM vorschlaege WHERE id=?", (vid,)).fetchone() if vid else None
        status = z["status"] if z else None
        if status in UNTERWEGS:
            continue
        journal_text = f"Journal: {status}" if status else "im Journal nicht vorhanden"
        journal.ereignis("order_offen_nicht_unterwegs",
                         f"{o.ticker} (orderRef {o.order_ref or '–'}, {'Kauf' if o.richtung > 0 else 'Verkauf'} {o.stueck:g}, "
                         f"IBKR-Status {o.status}) – {journal_text}; nichts storniert", buch or None, jetzt=jetzt)
        funde.append(o.ticker)
        details.append(f"{o.ticker}: {buch or 'ohne Kennung'}, {journal_text}")
    if not funde:
        return []
    return [f"{ORDER_OFFEN_MELDUNG}: {', '.join(funde)} – nichts storniert, bitte im Client Portal prüfen ({'; '.join(details)})"]


# --- Standard-Datenquellen (Yahoo, im Betriebsmodus) -----------------------------------------------------------------------
def _yahoo_kurse(ticker: str, bis, art: str) -> pd.DataFrame:
    """Kurse bis einschließlich `bis` (letzte abgeschlossene Sitzung) aus Yahoo; ETFs in EUR, Ersatzquellen laut
    config/technik.yaml (Order-Kurs in der Handelswährung in attrs['orderkurs']); US-Aktien in USD."""
    from tradingbot.daten.kurse import lade_kurse, lade_kurse_eur
    from tradingbot.konfiguration import lade_konfiguration

    bis = pd.Timestamp(bis).date()
    heute = bis + timedelta(days=1)
    start = "2023-01-01"
    if art == "fx":
        return lade_kurse(ticker, "2025-01-01", bis, heute=heute)
    if art == "etf":
        e = next((e for e in lade_konfiguration("technik")["universum"]["etfs"] if e["ticker"] == ticker), {})
        quelle = e.get("kursquelle")
        if quelle:
            k = lade_kurse_eur(quelle, start, bis, heute=heute)
            k.attrs["orderkurs"] = float(lade_kurse(quelle, start, bis, heute=heute)["close"].iloc[-1])
            return k
        if e.get("handelswaehrung", "EUR") != "EUR":
            return lade_kurse_eur(ticker, start, bis, heute=heute)
        return lade_kurse(ticker, start, bis, heute=heute)
    return lade_kurse(ticker, start, bis, heute=heute)


def _fundamental_bewertung(tag, splits_flex=None, abspaltungen_flex=None):
    from tradingbot.engines.fundamental.aktuell import bewertung_am

    return bewertung_am(tag, splits_flex=splits_flex or None, abspaltungen_flex=abspaltungen_flex or None)
