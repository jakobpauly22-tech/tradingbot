"""Ausführungen außerhalb des API-Zeitfensters (Jakob 09.11.2026, Anlass: verpasste Abende 04.–08.11.2026).

Problem: reqExecutions liefert über das Gateway nur die Ausführungen des laufenden Tages. Läuft an einem Abend kein
Tageslauf, sieht der nächste Lauf die Ausführung nicht mehr. Ohne diese Prüfung würde die Order als „verfallen“ markiert
(und später als Nachkauf wieder vorgeschlagen), und die Kassenbasis würde den Kauf verschlucken.

Festgelegter Weg (je Order „unterwegs“, deren Handelstag vorbei ist und die bei IBKR nicht mehr offen ist):
1. Erkennen: IBKR-Position je Ticker minus Summe der Bücher. Abweichung 0 → die Order ist verfallen. Abweichung ≠ 0 →
   Verdacht auf eine Ausführung außerhalb des API-Zeitfensters. Tausch (EUR.USD): USD-Kasse gegen Kassenbasis plus Bücher.
2. Beleg suchen, in dieser Reihenfolge:
   a) IBKR-Flex-Abfrage (Trades; FLEX_TOKEN und FLEX_QUERY_ID in .env): Ausführungs-ID, Preis, Gebühr, Zeit und Platz wie
      von IBKR gemeldet. Vollwertiger Beleg.
   b) Position mit Einstand (nur Käufe, nur wenn die Order allein die Position erklärt: kein Bestand in den Büchern, genau
      eine Order unterwegs, Position = Stückzahl der Order). IBKR führt den Einstand inklusive Gebühr, also
      Preis = Einstand − Gebühr/Stück. Gebühr je Markt und Währung (config/betrieb.yaml `nachtrag.gebuehr`, Jakob 09.11.2026):
      Xetra EUR 3,00 € je Order (Paper-Festpreis); US-Aktien IBKR Pro Fixed: 0,005 USD je Aktie, mindestens 1,00 USD,
      höchstens 1 % des Orderwerts. Plausibilität: Preis höchstens Limit und innerhalb von Tief und Hoch des Ausführungstags
      (Yahoo). Abgeleiteter Beleg: Gebühr als „angenommen“ markiert (`ausfuehrungen.gebuehr_angenommen`), beim nächsten
      Flex-Abruf abgeglichen (`angenommene_abgleichen`); Uhrzeit und Platz sind unbekannt und so im Journal vermerkt.
3. Buchen über denselben Weg wie API-Ausführungen (`einlesen`), mit Quelle je Ausführung (`ausfuehrungen.quelle`) und
   Ereignis „nachtrag“ im Journal. Jede Nachbuchung steht im Protokoll des Laufs.
4. Bleibt ein Verdacht ohne Beleg, stoppt der Lauf (keine Vorschläge, Status bleibt „gesendet“).
5. Mehrere Orders im selben Titel (Befund 17 der unabhängigen Prüfung, Plan freigegeben von Jakob 16.11.2026): Die Abweichung
   wird je Titel gemessen, deshalb gelten nach einem verpassten Abend alle Orders des Titels als Verdacht. Eine Order ohne
   Flex-Treffer gilt als verfallen (Tagesorder, nicht ausgeführt), wenn der Flex-Bericht ihren Handelstag abdeckt
   (fromDate ≤ Handelstag ≤ toDate) UND die belegten Ausführungen die Abweichung des Titels genau erklären
   (Position − Bücher = Σ belegte Stück mit Vorzeichen). Sonst gilt der bisherige Weg (Position mit Einstand oder Stopp).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date, time, timedelta

import pandas as pd

from tradingbot import meldung as mld
from tradingbot.betrieb.kalender import boerse_von, ist_handelstag

QUELLE_FLEX = "IBKR Flex-Abfrage"
QUELLE_POSITION = "IBKR Position (Einstand)"

# Flex Web Service Version 3, Fehlercodes (interactivebrokers.com/docs/web-api/flex-web-service/error-codes, geprüft 23.12.2026)
TOKEN_FEHLER = {"1012": "abgelaufen", "1015": "ungültig"}
TOKEN_ANLEITUNG = ("Neuen Token erzeugen: Client Portal → Performance & Reports → Flex Queries → Flex Web Service Configuration; "
                   "in .env als FLEX_TOKEN eintragen, flex.token_gueltig_bis in config/betrieb.yaml anpassen "
                   "(docs/BETRIEB.md, „Flex-Token“)")


class FlexFehler(RuntimeError):
    """Flex-Abfrage fehlgeschlagen; der Text enthält nie den Token."""


class FlexTokenFehler(FlexFehler):
    """Der Flex-Token selbst ist abgelaufen oder ungültig (Fehler 1012, 1015): ein neuer Lauf hilft nicht, nur ein neuer Token."""


@dataclass
class Klaerung:
    verfallen: list = field(default_factory=list)        # Journalzeilen
    verdacht: list = field(default_factory=list)         # Journalzeilen: Ausführung außerhalb des API-Zeitfensters vermutet
    gebucht: list[str] = field(default_factory=list)     # Meldungen der Nachbuchungen
    ohne_beleg: list[str] = field(default_factory=list)  # Meldungen: Verdacht ohne Beleg → Stopp
    verfallen_flex: list = field(default_factory=list)   # (Journalzeile, Text): laut Flex nicht ausgeführt (Befund 17)
    hinweise: list[str] = field(default_factory=list)
    flex_weg: str = ""                                   # was bei `ohne_beleg` zu tun ist, je nach Zustand der Flex-Abfrage


def naechste_sitzung(boerse: str, d) -> date:
    """Erster Handelstag nach `d` (Orders werden nach Börsenschluss gesendet und gelten für den nächsten Handelstag)."""
    d = pd.Timestamp(d).date() + timedelta(days=1)
    while not ist_handelstag(boerse, d):
        d += timedelta(days=1)
    return d


def _ref(z) -> str:
    return f"{z['buch']}:{z['id']}"


ERÖFFNUNG = {"xetra": (time(9, 0), "Europe/Berlin"), "nyse": (time(9, 30), "America/New_York")}


def gueltig_fuer(z) -> date | None:
    """Handelstag, für den eine gesendete Order gilt (Korrektur 10.11.2026): die erste Sitzung des Heimatplatzes, deren
    Eröffnung nach dem Sendezeitpunkt liegt (Kauf zur Eröffnung, OPG bzw. Eröffnungsauktion). Beispiel: US-Kauf mit
    NYSE-Signaltag 06.11., gesendet 09.11. 22:07 Uhr (16:07 in New York) → gilt für NYSE 10.11. None ohne Sendezeit."""
    if not z["aktualisiert"]:
        return None
    boerse = "xetra" if z["art"] == "fx" else boerse_von(z["ticker"])
    eroeffnung, zone = ERÖFFNUNG[boerse]
    ts = pd.Timestamp(z["aktualisiert"])
    ts = (ts.tz_localize("Europe/Berlin") if ts.tzinfo is None else ts).tz_convert(zone)
    d = ts.date()
    if ist_handelstag(boerse, d) and ts.time() < eroeffnung:
        return d
    return naechste_sitzung(boerse, d)


def handelstag_vorbei(z, letzte_sitzung, jetzt=None) -> bool:
    """Ist der Handelstag der Order vorbei? Mit `jetzt`: die Sitzung, für die die Order gilt (`gueltig_fuer`), ist am
    Heimatplatz abgeschlossen. Ohne `jetzt` (oder ohne Sendezeit) wie bisher: Signaltag vor der letzten Xetra-Sitzung."""
    from tradingbot.betrieb.kalender import letzte_abgeschlossene_sitzung

    tag = gueltig_fuer(z) if jetzt is not None else None
    if tag is None:
        return pd.Timestamp(z["signaltag"]) < pd.Timestamp(letzte_sitzung)
    boerse = "xetra" if z["art"] == "fx" else boerse_von(z["ticker"])
    return letzte_abgeschlossene_sitzung(boerse, jetzt) >= tag


def klaeren(journal, buecher: list[str], offene_refs: set[str], positionen, letzte_sitzung, *, kasse_ibkr: dict | None = None,
            toleranz: float = 0.05, jetzt=None) -> Klaerung:
    """Schritt 1: Orders unterwegs, deren Handelstag vorbei ist und die nicht mehr offen sind → verfallen oder Verdacht.
    Eine Order, deren Handelstag noch läuft oder bevorsteht, bleibt unterwegs, auch wenn sie in `offene_refs` fehlt
    (z. B. andere Client-ID; Korrektur 10.11.2026)."""
    k = Klaerung()
    vorbei = [z for z in journal.unterwegs() if handelstag_vorbei(z, letzte_sitzung, jetzt) and _ref(z) not in offene_refs]
    if not vorbei:
        return k
    soll: dict[str, float] = {}
    for b in buecher:
        for t, s in journal.bestand(b).items():
            soll[t] = soll.get(t, 0.0) + s
    ist = {p.ticker: p.stueck for p in positionen}
    usd_abw = None
    if kasse_ibkr is not None:
        basis = journal.zustand("_konto").get("kassenbasis")
        bot_usd = sum(journal.kasse_je_waehrung(b).get("USD", 0.0) for b in buecher)
        usd_abw = kasse_ibkr.get("USD", 0.0) - ((basis or {}).get("USD", 0.0) + bot_usd)
    for z in vorbei:
        if z["art"] == "fx":
            if usd_abw is None or abs(usd_abw) <= toleranz:
                k.verfallen.append(z)
            else:
                k.verdacht.append(z)
        elif abs(ist.get(z["ticker"], 0.0) - soll.get(z["ticker"], 0.0)) > 1e-9:
            k.verdacht.append(z)
        else:
            k.verfallen.append(z)
    return k


# --- Belege ------------------------------------------------------------------------------------------------------------
def flex_aus_env():
    """Lädt die Trades der Flex-Abfrage aus .env (FLEX_TOKEN, FLEX_QUERY_ID; Jakob 09.11.2026); None, wenn nicht eingerichtet."""
    token, abfrage = os.getenv("FLEX_TOKEN"), os.getenv("FLEX_QUERY_ID")
    if not token or not abfrage:
        return None

    zwischenspeicher: dict = {}

    def bericht():
        """Einmal je Lauf abrufen (Trades und Bargeldtransaktionen aus demselben Bericht). Lehnt IBKR den Token
        ab, fragen die übrigen Schritte des Laufs nicht erneut ab (Grenze: 10 Anfragen je Minute und Token)."""
        if "token_fehler" in zwischenspeicher:
            raise zwischenspeicher["token_fehler"]
        if "root" not in zwischenspeicher:
            try:
                root = _flex_abrufen(token, abfrage)
            except FlexTokenFehler as f:
                zwischenspeicher["token_fehler"] = f
                raise
            kopf = next(iter(root.iter("FlexStatement")), None)
            stand = (kopf.attrib.get("whenGenerated") if kopf is not None else "") or "unbekannt"
            zwischenspeicher.update(root=root, quelle=f"{QUELLE_FLEX} {abfrage}, erstellt {stand}",
                                    von=(kopf.attrib.get("fromDate") if kopf is not None else None),
                                    bis=(kopf.attrib.get("toDate") if kopf is not None else None))
        return zwischenspeicher

    def laden() -> tuple[list[dict], str]:
        b = bericht()
        return [dict(t.attrib) for t in b["root"].iter("Trade")], b["quelle"]

    def bargeld() -> tuple[list[dict], str]:
        """Bargeldtransaktionen (Dividenden, Quellensteuer, Zinsen, Einzahlungen; A0, Jakob 12.11.2026)."""
        b = bericht()
        return [dict(t.attrib) for t in b["root"].iter("CashTransaction")], b["quelle"]
    def kapitalmassnahmen() -> tuple[list[dict], str]:
        """Kapitalmaßnahmen (Abschnitt Corporate Actions; A1, Jakob 12.11.2026)."""
        b = bericht()
        return [dict(t.attrib) for t in b["root"].iter("CorporateAction")], b["quelle"]
    def zeitraum() -> tuple[date | None, date | None]:
        """Abgedeckter Zeitraum des Berichts (fromDate, toDate; Befund 17)."""
        b = bericht()
        return flex_datum(b.get("von")), flex_datum(b.get("bis"))
    laden.bargeld = bargeld
    laden.kapitalmassnahmen = kapitalmassnahmen
    laden.zeitraum = zeitraum
    laden.bericht = bericht
    return laden


def _flex_fehler(code: str, text: str) -> FlexFehler:
    if code in TOKEN_FEHLER:
        return FlexTokenFehler(f"Flex-Token {TOKEN_FEHLER[code]} (IBKR-Fehler {code})")
    return FlexFehler(f"IBKR-Fehler {code}: {text}" if code else text or "unbekannter Fehler")


def _flex_abrufen(token: str, abfrage: str):
    """Bericht abrufen (XML-Wurzel). Fehler von IBKR werden zu FlexFehler, 1012 und 1015 zu FlexTokenFehler. ib_async prüft den
    zweiten Schritt nur auf das alte Format (Version 2); eine Fehlerantwort der Version 3 (z. B. 1019 „noch in Arbeit“) käme sonst als
    leerer Bericht durch. Steht der Token in einer anderen Ausnahme (z. B. in einer URL), wird er entfernt."""
    from ib_async import FlexReport
    from ib_async.flexreport import FlexError

    try:
        root = FlexReport(token=token, queryId=abfrage).root
    except FlexError as f:
        ganz = str(f).replace(token, "[Token]")
        code, _, text = ganz.partition(": ")
        raise (_flex_fehler(code, text) if code.isdigit() else _flex_fehler("", ganz)) from None
    except Exception as f:
        if token in str(f):
            raise FlexFehler(f"{type(f).__name__}: {str(f).replace(token, '[Token]')}") from None
        raise
    if root.tag == "FlexStatementResponse":
        raise _flex_fehler((root.findtext("ErrorCode") or "").strip(), (root.findtext("ErrorMessage") or "").strip())
    return root


def flex_fehlertext(f: BaseException) -> str:
    """Kurzer Grund für Meldungen: bei Flex-Fehlern der Text, sonst nur der Typ der Ausnahme."""
    return str(f) if isinstance(f, FlexFehler) else type(f).__name__


def token_pruefen(flex) -> str | None:
    """Sofortmeldung, wenn IBKR den Token ablehnt (Jakob 23.12.2026). Ruft den Bericht des Laufs ab, auch wenn kein Beleg gebraucht wird;
    er wird danach wiederverwendet, es entsteht kein zusätzlicher Abruf. Andere Fehler melden wie bisher die Aufrufer."""
    bericht = getattr(flex, "bericht", None) if flex is not None else None
    if bericht is None:
        return None
    try:
        bericht()
    except FlexTokenFehler as f:
        return f"{f}: keine Flex-Belege möglich. {TOKEN_ANLEITUNG}"
    except Exception:  # noqa: BLE001 – nicht erreichbar: Meldung und Zählung in dividenden.py
        return None
    return None


def token_ablauf(betrieb: dict, heute: date) -> str | None:
    """Warnung vor dem Ablauf des Tokens laut Konfiguration (`flex.token_gueltig_bis`, `flex.warnung_tage`), ohne Netzabruf."""
    k = betrieb.get("flex") or {}
    bis = flex_datum(k.get("token_gueltig_bis"))
    if bis is None:
        return "Flex-Token: Ablaufdatum fehlt oder ist unlesbar (flex.token_gueltig_bis in config/betrieb.yaml), keine Warnung vor dem Ablauf"
    tage = (bis - heute).days
    if tage > int(k.get("warnung_tage", 14)):
        return None
    wann = (f"laut Konfiguration seit {-tage} Tag{'' if tage == -1 else 'en'} abgelaufen ({bis:%d.%m.%Y})" if tage < 0 else
            f"läuft heute ab ({bis:%d.%m.%Y})" if tage == 0 else f"läuft in {tage} Tag{'' if tage == 1 else 'en'} ab ({bis:%d.%m.%Y})")
    return f"Flex-Token {wann}. {TOKEN_ANLEITUNG}"


def flex_datum(text) -> date | None:
    """Flex-Datum „20261116“ oder „2026-11-16“ → date; None, wenn leer oder unlesbar."""
    ziffern = "".join(c for c in str(text or "") if c.isdigit())[:8]
    if len(ziffern) != 8:
        return None
    try:
        return date(int(ziffern[:4]), int(ziffern[4:6]), int(ziffern[6:8]))
    except ValueError:
        return None


def flex_deckt(flex, tag: date) -> tuple[bool, str]:
    """Deckt der Flex-Bericht den Handelstag ab? (Befund 17) Ohne Zeitraumangabe: nein."""
    zeitraum = getattr(flex, "zeitraum", None)
    if zeitraum is None:
        return False, "Flex-Bericht ohne Zeitraum"
    try:
        von, bis = zeitraum()
    except Exception as f:  # noqa: BLE001
        return False, f"Zeitraum des Flex-Berichts unbekannt ({type(f).__name__})"
    if von is None or bis is None:
        return False, "Zeitraum des Flex-Berichts unbekannt"
    text = f"Flex-Bericht {von:%d.%m.%Y}–{bis:%d.%m.%Y}"
    return von <= tag <= bis, text


def _flex_zeit(text: str) -> str:
    """Flex-Zeitstempel „20261104;090012“ oder „2026-11-04;09:00:12“ → ISO (Zeitzone wie in der Abfrage eingestellt)."""
    datum, _, uhr = str(text).partition(";")
    datum = datum.replace("-", "")
    uhr = uhr.replace(":", "") or "000000"
    return f"{datum[:4]}-{datum[4:6]}-{datum[6:8]}T{uhr[:2]}:{uhr[2:4]}:{uhr[4:6]}"


def flex_ausfuehrungen(zeilen: list[dict], refs: set[str], ticker_je_conid: dict[int, str] | None = None) -> list[dict]:
    """Flex-Trades (Attribute als Text) → Ausführungen im Format von `broker.ausfuehrungen()`, nur für `refs`."""
    ticker_je_conid = ticker_je_conid or {}
    aus = []
    for t in zeilen:
        ref = t.get("orderReference") or ""
        if ref not in refs:
            continue
        menge = abs(float(t["quantity"]))
        gebuehr = -float(t.get("ibCommission") or 0.0)            # Flex meldet die Gebühr negativ
        gw = t.get("ibCommissionCurrency") or t.get("currency")
        zeit = _flex_zeit(t.get("dateTime") or t.get("tradeDate", ""))
        if t.get("assetCategory") == "CASH":
            von, _, nach = str(t.get("symbol", "EUR.USD")).partition(".")
            aus.append({"art": "fx", "exec_id": t["ibExecID"], "order_ref": ref, "von": von, "nach": nach, "betrag_von": menge,
                        "betrag_nach": menge * float(t["tradePrice"]), "kurs": float(t["tradePrice"]), "gebuehr": gebuehr,
                        "gebuehr_waehrung": gw, "zeit": zeit})
            continue
        cid = int(float(t.get("conid") or 0))
        ticker = ticker_je_conid.get(cid) or (f"{t['symbol']}.DE" if t.get("currency") == "EUR" else str(t["symbol"]).replace(" ", "-"))
        aus.append({"exec_id": t["ibExecID"], "order_ref": ref, "ticker": ticker, "boerse": t.get("exchange"),
                    "richtung": 1 if str(t.get("buySell", "")).upper().startswith("BUY") else -1, "stueck": menge,
                    "preis": float(t["tradePrice"]), "waehrung": t.get("currency", "EUR"), "gebuehr": gebuehr, "gebuehr_waehrung": gw,
                    "zeit": zeit})
    return aus


def nachtrag_gebuehr(plan: dict, ticker: str, stueck: float, einstand: float) -> tuple[float, str]:
    """Angenommene Gebühr für den Weg über die Position (Jakob 09.11.2026), in der Handelswährung.

    Xetra (EUR): fester Betrag je Order. US-Aktien (IBKR Pro Fixed): min(max(0,005 · Stück; 1,00); 1 % · Stück · Preis).
    Da der Einstand die Gebühr enthält (Einstand · Stück = Stück · Preis + Gebühr), wird der Preis mit der Gebühr aus dem
    Einstand geschätzt und einmal nachgerechnet. Quelle: config/betrieb.yaml `nachtrag.gebuehr`."""
    if ticker.endswith(".DE"):
        g = float(plan["xetra_eur"]["je_order"])
        return g, f"Xetra-Festpreis {g:.2f} EUR je Order"
    us = plan["us_usd"]
    preis = einstand
    for _ in range(2):
        g = min(max(float(us["je_aktie"]) * stueck, float(us["minimum"])), float(us["maximum_anteil"]) * stueck * preis)
        preis = (einstand * stueck - g) / stueck
    return g, (f"US-Festpreis {us['je_aktie']} USD × {stueck:g} Stück, mindestens {float(us['minimum']):.2f}, höchstens "
               f"{float(us['maximum_anteil']):.0%} des Orderwerts → {g:.2f} USD")


def position_ausfuehrung(z, positionen, soll: dict[str, float], verdacht: list, plan: dict, kurse_laden) -> tuple[dict | None, str]:
    """Beleg aus Position mit Einstand (Weg 2b). Gibt (Ausführung, Begründung) zurück; None = kein Beleg."""
    t = z["ticker"]
    if z["art"] == "fx" or z["richtung"] < 0:
        return None, "nur Käufe lassen sich aus dem Einstand belegen"
    if sum(1 for v in verdacht if v["ticker"] == t) != 1:
        return None, "mehrere Orders unterwegs für denselben Titel"
    if abs(soll.get(t, 0.0)) > 1e-9:
        return None, f"Bücher halten schon {soll[t]:g} Stück (Einstand gemischt)"
    pos = next((p for p in positionen if p.ticker == t), None)
    if pos is None or abs(pos.stueck - z["stueck"]) > 1e-9:
        return None, f"Position {0 if pos is None else pos.stueck:g} Stück ≠ Order {z['stueck']} Stück (Teilausführung?)"
    gebuehr, regel = nachtrag_gebuehr(plan, t, pos.stueck, pos.einstand)
    preis = (pos.einstand * pos.stueck - gebuehr) / pos.stueck
    tag = naechste_sitzung(boerse_von(t), z["signaltag"])
    if z["limit_preis"] is not None and preis > z["limit_preis"] + 1e-6:
        return None, f"abgeleiteter Preis {preis:.4f} über dem Limit {z['limit_preis']:.4f}"
    try:
        k = kurse_laden(t, tag, "etf" if t.endswith(".DE") else "aktie_usd")
        k = k[k.index.normalize() == pd.Timestamp(tag)]
    except Exception as f:  # noqa: BLE001
        return None, f"Tageskurse {tag:%d.%m.%Y} nicht verfügbar ({type(f).__name__})"
    if not len(k):
        return None, f"kein Tageskurs am {tag:%d.%m.%Y} zur Plausibilisierung"
    tief, hoch = float(k["low"].iloc[-1]), float(k["high"].iloc[-1])
    if not tief * 0.995 <= preis <= hoch * 1.005:
        return None, f"abgeleiteter Preis {preis:.4f} außerhalb Tief/Hoch {tief:.4f}–{hoch:.4f} am {tag:%d.%m.%Y}"
    a = {"exec_id": f"nachtrag-position:{_ref(z)}", "order_ref": _ref(z), "ticker": t, "boerse": None, "richtung": 1,
         "stueck": float(z["stueck"]), "preis": preis, "waehrung": z["waehrung"], "gebuehr": gebuehr, "gebuehr_waehrung": z["waehrung"],
         "zeit": tag.isoformat()}
    return a, (f"Einstand {pos.einstand:.6f} {z['waehrung']} × {pos.stueck:g} (inkl. Gebühr) − Gebühr {gebuehr:.2f} {z['waehrung']} "
               f"(angenommen: {regel}) → Preis {preis:.4f}; Tief/Hoch {tief:.4f}–{hoch:.4f} am {tag:%d.%m.%Y}; Uhrzeit und Platz unbekannt")


class _Liste:
    """Belege als Pseudo-Broker, damit sie über `einlesen` wie API-Ausführungen gebucht werden."""
    def __init__(self, a):
        self.a = a

    def ausfuehrungen(self):
        return self.a


def nachtragen(journal, buecher: list[str], k: Klaerung, positionen, fx, *, kosten, kurse_laden, flex=None,
               gebuehrenplan: dict | None = None, eroeffnung=None) -> Klaerung:
    """Schritte 2 und 3 für alle Verdachtsfälle in `k`; füllt `k.gebucht` und `k.ohne_beleg`."""
    from tradingbot.betrieb.tageslauf import einlesen
    from tradingbot.broker.ibkr import _ticker_je_conid

    if not k.verdacht:
        return k
    refs = {_ref(z) for z in k.verdacht}
    belege: dict[str, tuple[list[dict], str]] = {}
    if flex is not None:
        try:
            zeilen, quelle = flex()
            for a in flex_ausfuehrungen(zeilen, refs, _ticker_je_conid()):
                belege.setdefault(a["order_ref"], ([], quelle))[0].append(a)
        except Exception as f:  # noqa: BLE001
            k.hinweise.append(f"Flex-Abfrage fehlgeschlagen ({f if isinstance(f, FlexFehler) else f'{type(f).__name__}: {f}'})")
            k.flex_weg = (f"{f}. {TOKEN_ANLEITUNG}, dann den Tageslauf wiederholen" if isinstance(f, FlexTokenFehler) else
                          f"Flex war nicht abrufbar ({flex_fehlertext(f)}); Tageslauf später wiederholen")
        else:
            k.flex_weg = "Flex-Bericht abgerufen, aber ohne ausreichenden Beleg; Zeitraum der Flex-Abfrage prüfen"
    else:
        k.hinweise.append("Flex-Abfrage nicht eingerichtet (FLEX_TOKEN, FLEX_QUERY_ID in .env)")
        k.flex_weg = "Flex-Abfrage einrichten (docs/BETRIEB.md)"
    soll: dict[str, float] = {}
    for b in buecher:
        for t, s in journal.bestand(b).items():
            soll[t] = soll.get(t, 0.0) + s
    ohne_treffer = []
    for z in k.verdacht:
        r = _ref(z)
        if r in belege:
            menge = sum(a["betrag_von"] if a.get("art") == "fx" else a["stueck"] for a in belege[r][0])
            if abs(menge - z["stueck"]) > 1e-6 and z["art"] != "fx":
                k.ohne_beleg.append(f"{r}: Flex meldet {menge:g} von {z['stueck']} Stück (Teilausführung) – bitte prüfen")
                del belege[r]
            continue
        ohne_treffer.append(z)
    # Befund 17: ohne Flex-Treffer, Handelstag vom Flex-Bericht abgedeckt, Abweichung des Titels durch die Belege erklärt → verfallen
    ist = {p.ticker: p.stueck for p in positionen}
    belegt: dict[str, float] = {}
    for ausf, _ in belege.values():
        for a in ausf:
            if a.get("art") != "fx":
                belegt[a["ticker"]] = belegt.get(a["ticker"], 0.0) + a["richtung"] * a["stueck"]
    rest = []
    for z in ohne_treffer:
        if flex is None or z["art"] == "fx":
            rest.append(z)
            continue
        tag = gueltig_fuer(z) or naechste_sitzung(boerse_von(z["ticker"]), z["signaltag"])
        deckt, text = flex_deckt(flex, tag)
        abw = ist.get(z["ticker"], 0.0) - soll.get(z["ticker"], 0.0)
        if deckt and abs(abw - belegt.get(z["ticker"], 0.0)) <= 1e-9:
            z_text = (f"{_ref(z)}: laut {text} am {tag:%d.%m.%Y} nicht ausgeführt (kein Flex-Treffer; Abweichung {z['ticker']} "
                      f"{abw:g} Stück durch die belegten Ausführungen erklärt) – verfallen")
            k.verfallen_flex.append((z, z_text))
        else:
            rest.append(z)
    for z in rest:
        r = _ref(z)
        if not gebuehrenplan:
            k.ohne_beleg.append(f"{r}: kein Beleg (Flex ohne Treffer, Gebühr für den Weg über die Position nicht festgelegt)")
            continue
        a, grund = position_ausfuehrung(z, positionen, soll, k.verdacht, gebuehrenplan, kurse_laden)
        if a is None:
            k.ohne_beleg.append(f"{r}: kein Beleg – {grund}")
        else:
            belege[r] = ([a], f"{QUELLE_POSITION}: {grund}")
    if k.ohne_beleg:                                   # alles oder nichts: bei offenem Fall wird nichts gebucht
        k.verfallen_flex = []
        return k
    for z, text in k.verfallen_flex:
        journal.status_setzen(z["id"], "verfallen")
        journal.ereignis("verfallen", f"Order {z['id']} {text} (Befund 17)", z["buch"])
        k.gebucht.append(mld.info(f"Nachtrag: {text}"))
    for r, (ausf, quelle) in belege.items():
        zeilen: list[str] = []
        einlesen(journal, _Liste(ausf), fx, kosten=kosten, protokoll=zeilen, eroeffnung=eroeffnung)
        for a in ausf:
            journal.quelle_setzen(a["exec_id"], quelle, gebuehr_angenommen=quelle.startswith(QUELLE_POSITION))
        buch = r.split(":")[0]
        text = f"Nachtrag {r} (Ausführung außerhalb des API-Zeitfensters), Quelle: {quelle}"
        journal.ereignis("nachtrag", text + (" | " + " | ".join(zeilen) if zeilen else ""), buch)
        k.gebucht.append(mld.info(text))
        k.gebucht += [mld.info(f"  {x}") for x in zeilen]
    return k


def angenommene_abgleichen(journal, flex, fx, *, kosten, eroeffnung=None) -> tuple[list[str], list[str]]:
    """Nachgetragene Ausführungen mit angenommener Gebühr gegen die Flex-Abfrage abgleichen (Jakob 09.11.2026).

    Liefert Flex alle Ausführungen einer Order (gleiche Stückzahl), ersetzt das Journal die abgeleitete Zeile durch die
    Flex-Ausführungen (echte Ausführungs-ID, Preis, Gebühr, Zeit, Platz) und protokolliert alt und neu (Ereignis
    „nachtrag_abgleich“). Weicht die Stückzahl ab, bleibt die Zeile stehen und der Lauf stoppt. Orders, die Flex (noch) nicht
    enthält, bleiben „angenommen“. Gibt (Meldungen, Stoppgründe) zurück."""
    from tradingbot.betrieb.tageslauf import einlesen
    from tradingbot.broker.ibkr import _ticker_je_conid

    zeilen_j = journal.angenommene()
    if not zeilen_j or flex is None:
        return [], []
    meldungen, stopp = [], []
    try:
        zeilen, quelle = flex()
    except Exception as f:  # noqa: BLE001
        return [mld.fehler(f"Abgleich angenommener Gebühren: Flex-Abfrage fehlgeschlagen ({flex_fehlertext(f)}), bleibt angenommen")], []
    refs = {z["order_ref"] for z in zeilen_j}
    flex_je_ref: dict[str, list[dict]] = {}
    for a in flex_ausfuehrungen(zeilen, refs, _ticker_je_conid()):
        flex_je_ref.setdefault(a["order_ref"], []).append(a)
    for r in sorted(refs):
        alt = [z for z in zeilen_j if z["order_ref"] == r]
        neu = flex_je_ref.get(r)
        if not neu:
            meldungen.append(mld.hinweis(f"Abgleich angenommener Gebühren: {r} nicht in der Flex-Abfrage ({quelle}) – bleibt angenommen"))
            continue
        s_alt, s_neu = sum(z["stueck"] for z in alt), sum(a["stueck"] for a in neu)
        if abs(s_alt - s_neu) > 1e-9:
            stopp.append(f"{r}: Flex meldet {s_neu:g} Stück, Journal (Nachtrag) {s_alt:g} – bitte prüfen")
            continue
        text_alt = "; ".join(f"{z['stueck']:g} × {z['preis']:.4f}, Gebühr {z['gebuehr']:.2f} {z['gebuehr_waehrung']} (angenommen)" for z in alt)
        journal.ausfuehrungen_entfernen([z["exec_id"] for z in alt])
        protokoll: list[str] = []
        einlesen(journal, _Liste(neu), fx, kosten=kosten, protokoll=protokoll, eroeffnung=eroeffnung)
        for a in neu:
            journal.quelle_setzen(a["exec_id"], quelle)
        text_neu = "; ".join(f"{a['stueck']:g} × {a['preis']:.4f}, Gebühr {a['gebuehr']:.2f} {a['gebuehr_waehrung']}" for a in neu)
        text = f"Abgleich {r} mit {quelle}: vorher {text_alt} → jetzt {text_neu}"
        journal.ereignis("nachtrag_abgleich", text, r.split(":")[0])
        meldungen.append(mld.info(text))
    return meldungen, stopp
