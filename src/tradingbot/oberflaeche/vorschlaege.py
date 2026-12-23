"""Seitendaten für Vorschläge, Freigabe, Einsprüche und Protokoll (Jakob 23.12.2026, docs/OBERFLAECHE.md, Schritt 3). Nur lesend.

Inhalte kommen aus `ansicht.vorschlagszeilen` und den Werten, die der Bot am Vorschlag abgelegt hat (`BuchVorschlag.daten`). Sperren
folgen `ansicht.senden_erlaubt` und dem Freigabefenster des Sendewegs; die Entscheidung trifft unmittelbar vor dem Senden der Bot."""
from __future__ import annotations

import re
from datetime import datetime

import pandas as pd

from tradingbot import meldung as mld
from tradingbot.betrieb import ansicht
from tradingbot.oberflaeche import fundamental as fu
from tradingbot.oberflaeche.daten import einheitlich, euro, geld, kurzname, namen_verbinden, prozent, tag, zahl
from tradingbot.oberflaeche.texte import buchtext

ARTEN = {"KAUF": "Kaufen", "VERKAUF": "Verkaufen", "TAUSCH": "Tauschen"}
UNKLAR = "unklar, bitte in IBKR prüfen"
STATUS = {"vorgeschlagen": ("", "offen"), "freigegeben": ("Freigegeben, noch nicht gesendet", "hinweis"), "gesendet": ("Gesendet", "gut"),
          "ausgefuehrt": ("Ausgeführt", "gut"), "unbestaetigt": ("Unklar, bitte in IBKR prüfen", "hinweis"), "abgelehnt": ("Von IBKR abgelehnt", "fehler"),
          "veto": ("Vom Risk-Manager verboten", "fehler"), "abgelaufen": ("Abgelaufen", "fehler"), "verfallen": ("Verfallen", "fehler")}
SENDBAR = ("vorgeschlagen", "freigegeben")                 # „freigegeben“: Senden kam nicht zustande, bleibt bis 24 Uhr gültig
RICHTUNG = {1: "Käufe", -1: "Verkäufe"}


# --- Vorschläge -------------------------------------------------------------------------------------------------------------
def rueckkauf(journal, buch: str, ticker: str, kurs: float | None, heute) -> str | None:
    """Hinweis, wenn das Buch den Titel erst kürzlich ganz verkauft hat. Abstand und Grenze wie Whipsaw W1
    (betrieb/ausfuehrung_messung.py: N = 20 Handelstage, gezählt bis zum nächsten Handelstag). Unterschied = Kurs ÷ Verkaufspreis − 1,
    beides in der Handelswährung. Nur Information."""
    from tradingbot.betrieb import ausfuehrung_messung as am
    from tradingbot.betrieb.tageslauf import _ausfuehrungstag

    z = [dict(x) for x in journal.db.execute("SELECT order_ref, richtung, stueck, preis, preis_eur, waehrung, zeit FROM ausfuehrungen "
                                             "WHERE buch=? AND ticker=? ORDER BY zeit, exec_id", (buch, ticker))]
    if not z or z[-1]["richtung"] > 0 or abs(journal.bestand(buch).get(ticker, 0.0)) > am.EPS or not kurs:
        return None
    letzte = [x for x in z if x["order_ref"] == z[-1]["order_ref"]]
    verkauft, platz = _ausfuehrungstag(z[-1]["zeit"], ticker), am.boerse(ticker)
    if am.handelstage_zwischen(verkauft, am.naechster_handelstag(heute, platz), platz) > am.N_HANDELSTAGE:
        return None
    n = am.handelstage_zwischen(verkauft, heute, platz)
    preis = sum((x["preis"] if x["preis"] is not None else x["preis_eur"]) * x["stueck"] for x in letzte) / sum(x["stueck"] for x in letzte)
    wann = "heute" if n == 0 else "vor einem Handelstag" if n == 1 else f"vor {n} Handelstagen"
    x = kurs / preis - 1
    wie = "Der Rückkauf kostet ungefähr gleich viel." if abs(x) < 0.0005 else f"Der Rückkauf ist {zahl(100 * abs(x), 1)} % {'teurer' if x > 0 else 'günstiger'}."
    return f"Das Buch hat diesen Titel erst {wann} zu {geld(preis, z[-1]['waehrung'] or 'EUR')} verkauft. {wie}"


def _warum(d: dict, art: str, sonst: str) -> str:
    """Einfacher Satz für die Technikbücher aus den Werten des Bots, sonst die Begründung des Bots."""
    if d.get("typ") != "technik":
        return sonst
    if art == "KAUF":
        teile = []
        if d.get("abstand") is not None and d["abstand"] > 0:
            teile.append(f"Der Durchschnitt der letzten 50 Tage liegt {prozent(d['abstand'], vorzeichen=False)} über dem der letzten 200 Tage.")
        if d.get("mom") is not None and d["mom"] > 0:
            teile.append(f"Auf Jahressicht liegt der Kurs {prozent(d['mom'], vorzeichen=False)} im Plus, ohne den letzten Monat gerechnet.")
        return " ".join(teile) or sonst
    if d.get("ausstieg") == "stop":
        return "Der Kurs hat unter dem Stop geschlossen. Die Regel verkauft dann immer, damit aus einem kleinen Verlust kein großer wird."
    if d.get("ausstieg") == "zeit":
        return "Die Haltezeit ist um, und das Kaufsignal gilt nicht mehr."
    if d.get("regel") == "crossover":
        return "Der Aufwärtstrend ist vorbei. Der 50-Tage-Schnitt liegt nicht mehr über dem 200-Tage-Schnitt."
    if d.get("regel") == "momentum":
        return "Das Plus auf Jahressicht ist weg."
    return sonst


def _kurse(bv, d: dict) -> list[dict]:
    """Marken der Kursskala in EUR, nur für Technik-Vorschläge."""
    if d.get("typ") != "technik":
        return []
    v = bv.vorschlag
    werte = [("Stop", d.get("stop", d.get("stop_kurs")), "stop"), ("Kurs", d.get("kurs"), "kurs"), ("Limit", v.limit, "limit"),
             ("200-Tage-Schnitt", d.get("sma200"), "schnitt"), ("50-Tage-Schnitt", d.get("sma50"), "schnitt")]
    return [{"name": n, "wert": geld(w, "EUR"), "zahl": float(w), "art": a} for n, w, a in werte if w is not None and pd.notna(w)]


def _fakten(bv, d: dict, journal, erg, grenzen: dict) -> list[list[str]]:
    v = bv.vorschlag
    if v.art == "fx":
        return []
    aus = []
    if v.richtung > 0:
        if d.get("max_verlust") is not None:
            aus.append(["Verlust bis zum Stop", euro(d["max_verlust"]), f"Das sind {prozent(d['max_verlust_anteil'], vorzeichen=False)} des Buchs."])
        wert = (getattr(erg, "buchwerte", None) or {}).get(v.buch)
        if wert:
            danach = journal.bestand(v.buch).get(v.ticker, 0.0) * v.letzter_kurs + float(v.orderwert)
            grenze = grenzen.get("etf" if v.art in ("etf", "etc") else v.art)
            aus.append(["Anteil am Buch danach", prozent(danach / wert, vorzeichen=False),
                        f"Erlaubt sind {prozent(grenze, 0, False)}." if grenze else "Gerechnet mit dem Limit."])
    else:
        bestand = journal.bestand(v.buch).get(v.ticker, 0.0)
        stop, schluss = d.get("stop_kurs"), d.get("schluss_ausloese")
        if d.get("ausstieg") == "stop" and stop and schluss:
            aus.append(["Unter dem Stop", prozent(1 - schluss / stop, vorzeichen=False), f"Schluss {geld(schluss, 'EUR')} gegen Stop {geld(stop, 'EUR')}."])
        aus.append(["Bestand danach", f"{zahl(max(0.0, bestand - v.stueck))} Stück", f"Verkauft werden {zahl(v.stueck)} von {zahl(bestand)} Stück."])
    if d.get("mom") is not None:
        aus.append(["Plus auf Jahressicht" if d["mom"] >= 0 else "Minus auf Jahressicht", prozent(abs(d["mom"]), vorzeichen=False), "Ohne den letzten Monat gerechnet."])
    return aus


def _falsch(d: dict, art: str, stop, sonst: str) -> str:
    if d.get("typ") != "technik":
        return f"Wenn {sonst}" if sonst else ""
    if art == "VERKAUF":
        return "Wenn der Kurs bald wieder steigt und das Buch teurer zurückkauft. Das messen wir im Quartals-Review."
    dann = "das Jahresplus bei der Monatsprüfung weg ist" if "12−1" in sonst else "der 50-Tage-Schnitt unter den 200-Tage-Schnitt fällt"
    return f"Wenn der Kurs unter {geld(stop, 'EUR')} schließt oder {dann}." if stop else f"Wenn {dann}."


def vorschlaege(erg, journal, betrieb: dict, *, probe: bool, heute, einsprueche: dict[str, dict], grenzen: dict | None = None,
                cashflow: dict | None = None, meldungen=None) -> list[dict]:
    """Alle Vorschläge des Laufs. Optionale Blöcke `pruefungen` und `eingangswerte` ([[Name, Wert]]) füllt erst der Bot nach den
    Protokollschritten 3 und 4 (`BuchVorschlag.daten`); solange sie fehlen, zeigt die Seite sie nicht."""
    from tradingbot.oberflaeche import cashflow as cf

    if grenzen is None:
        from tradingbot.konfiguration import lade_konfiguration

        g = lade_konfiguration("risiko")["positionsgroesse"]
        grenzen = {"satellite": g["satellite"]["max_position"], "core": {"aktie": g["core"]["max_einzelaktie"]}}
    status = {z["id"]: z for z in journal.vorschlaege()}
    aus = []
    for (bv, u), z in zip(erg.vorschlaege, ansicht.vorschlagszeilen(erg, betrieb, probe=probe)):
        v, d, g, j = bv.vorschlag, getattr(bv, "daten", None) or {}, z.gliederung, status.get(z.id)
        text, art = STATUS.get(j["status"], (str(j["status"]), "hinweis")) if j else ("Steht nicht im Journal", "fehler")
        rk = rueckkauf(journal, v.buch, v.ticker, v.letzter_kurs * (v.eur_kurs if v.waehrung != "EUR" else 1.0), heute) if z.art == "KAUF" else None
        gestoppt = v.buch in (getattr(erg, "buchstopps", None) or {})
        e = einsprueche.get(z.id)
        warum = _warum(d, z.art, g["warum"])
        fx = z.art == "TAUSCH"
        texte = einheitlich({
            "warum": warum, "genauer": g["warum"] if warum != g["warum"] else "", "zahlen": list(g["zahlen"]), "dagegen": ([rk] if rk else []) + list(g["dagegen"]),
            "kennzahlen": [fu.kennzahlzeile(a, b, c, "" if x is None else "gut" if x else "schlecht") for a, b, c, x in g["kennzahlen"]],
            "filter": [fu.filterzeile(a, b, c, d.get("sic")) for a, b, c in g["filter"]], "falsch": _falsch(d, z.art, d.get("stop"), g["widerlegt"] or ""),
            "technisch": list(g["technisch"]), "veto": list(g["veto"])})
        aus.append({
            **texte, "id": z.id, "buch": z.buch, "buchname": buchtext(z.buch).name, "art": ARTEN[z.art], "verkauf": z.art == "VERKAUF", "kurz": "Euro in Dollar" if fx else kurzname(v.ticker),
            "titel": "Euro in Dollar" if fx else g["titel"], "stueck": f"{zahl(v.stueck)} €" if fx else zahl(v.stueck), "tausch": fx, "wert": euro(z.wert), "wert_zahl": float(z.wert),
            "limit": geld(bv.limit_order, bv.waehrung) if bv.limit_order else "ohne Limit",
            "wert_sub": f"{'höchstens' if v.richtung > 0 else 'mindestens'}, Limit {geld(bv.limit_order, bv.waehrung)}" if bv.limit_order else "ungefähr, ohne Limit",
            "kurse": _kurse(bv, d), "fakten": _fakten(bv, d, journal, erg, grenzen.get(betrieb["buecher"].get(v.buch, {}).get("rolle"), {})),
            "cashflow": cf.firma(cashflow, v.ticker) if v.buch.startswith("fundamental") and not fx else None, "meldungen": meldungen(v.ticker) if meldungen and not fx else None,
            "kennzahlen_median": any(k[2] for k in g["kennzahlen"]),
            "gesperrt": "Dieses Buch ist noch nicht zum Senden freigeschaltet." if z.gesperrt else "Dieses Buch ist gestoppt." if gestoppt else "",
            "waehlbar": bool(z.waehlbar and not gestoppt and not erg.gestoppt and j is not None and j["status"] in SENDBAR), "sammel": z.freigabe == "sammel",
            "status": text, "status_art": art, "order": str(j["order_id"] or "") if j else "",
            "einspruch": None if e is None or e["zurueckgenommen"] else {"grund": e["grund"], "text": e["text"], "spaet": bool(e["nachtraeglich"])},
            "einspruch_moeglich": not z.veto and not fx, "pruefungen": d.get("pruefungen"), "eingangswerte": d.get("eingangswerte")})
    return aus


# --- Bilanz der Einsprüche ----------------------------------------------------------------------------------------------------
def _kurse_leser():
    from tradingbot.betrieb.kurscache import betriebs_kurscache

    cache, gemerkt = betriebs_kurscache(), {}

    def kurse(ticker: str):
        if ticker not in gemerkt:
            df, _ = cache.lesen("kurse", ticker)
            if df is not None:
                df = df.set_index("datum") if "datum" in df.columns else df
                idx = pd.to_datetime(df.index)
                df.index = (idx.tz_convert(None) if idx.tz is not None else idx).normalize()
                df = df.sort_index()
            gemerkt[ticker] = df
        return gemerkt[ticker]
    return kurse


def einspruch_bilanz(journal, betrieb: dict, saetze: list[dict], stichtag, *, kurse=None) -> dict:
    """Mittelwerte je Buch und Richtung wie im Quartals-Review (E4, E5; `einspruch.auswerten`, bewertete Fälle, je Fall gleich
    gewichtet). Gezeigt wird ein Vergleich erst ab `MIN_FAELLE_VERGLEICH` Fällen je Gruppe. Positiv = Nichthandeln wäre besser gewesen."""
    from tradingbot.betrieb import ausfuehrung_messung as am, einspruch as es
    from tradingbot.betrieb.quartalsreview import MIN_FAELLE_VERGLEICH as MIN, WHIPSAW_BUECHER
    from tradingbot.betrieb.tageslauf import _ausfuehrungstag

    if not saetze:
        return {"text": f"Noch kein Einspruch. Eine Bilanz gibt es ab {MIN} bewerteten Fällen je Gruppe.", "zeilen": []}
    kurse = kurse or _kurse_leser()
    v = pd.DataFrame([dict(z) for z in journal.vorschlaege()])
    a = pd.DataFrame([dict(z) for z in journal.db.execute("SELECT * FROM ausfuehrungen ORDER BY zeit, exec_id")])
    if len(a):
        a["tag"] = [_ausfuehrungstag(z, t) for z, t in zip(a["zeit"], a["ticker"])]
    zeilen, mit, ohne = [], 0, 0
    for b in betrieb["buecher"]:
        ab = a[a["buch"] == b] if len(a) else a
        orders = am.orders_aus_journal(ab, kurse)
        d = es.auswerten(b, saetze, v[v["buch"] == b] if len(v) else v, ab, orders, kurse, stichtag, faelle=am.faelle(orders) if b in WHIPSAW_BUECHER else None)
        d = d[d["stand"] == es.BEWERTET]
        for r, name in RICHTUNG.items():
            x, y = (d[(d["richtung"] == r) & (d["gruppe"] == g)] for g in (es.G_EINSPRUCH, es.G_OHNE))
            mit, ohne = mit + len(x), ohne + len(y)
            if min(len(x), len(y)) >= MIN:
                zeilen.append([f"{buchtext(b).name}, {name}", f"{prozent(x['wert_bp'].mean() / 1e4, 2)} ({len(x)})", f"{prozent(y['wert_bp'].mean() / 1e4, 2)} ({len(y)})"])
    text = ("So viel hätte es je Order gebracht, sie nicht auszuführen. In Klammern die Zahl der Fälle." if zeilen else
            f"Noch zu wenige Fälle: {mit} bewertet mit Einspruch, {ohne} ohne. Einen Vergleich gibt es ab {MIN} je Gruppe, getrennt nach Buch und Richtung.")
    return {"text": text, "zeilen": zeilen}


# --- Freigabe -----------------------------------------------------------------------------------------------------------------
def fenster_offen(jetzt: datetime) -> bool:
    from tradingbot.betrieb.tageslauf import FREIGABE_VON

    return jetzt.time() >= FREIGABE_VON


def neuer_schluss(erg, vorschlaege, jetzt: datetime) -> list[str]:
    """Gelber Hinweis, wenn seit der Berechnung eine Börse geschlossen hat. Sperrt nicht (Jakob 23.12.2026): Die Vorschläge bleiben
    wie in der bisherigen Oberfläche bis zum Ende ihrer Freigabefrist sendbar."""
    from tradingbot.betrieb.kalender import boerse_von, letzte_abgeschlossene_sitzung

    uhr, aus = jetzt if jetzt.tzinfo else jetzt.astimezone(), []
    for platz, stand, name in (("xetra", erg.xetra, "Xetra"), ("nyse", erg.nyse, "Die US-Börse")):
        if stand is None or not any(v.art != "fx" and boerse_von(v.ticker) == platz for v in vorschlaege):
            continue
        if letzte_abgeschlossene_sitzung(platz, uhr) > pd.Timestamp(stand).date():
            aus.append(f"{name} hat inzwischen geschlossen. Diese Vorschläge beruhen auf dem Schluss vom {tag(stand).rstrip('.')}.")
    return aus


NICHT_NEU = "Nicht neu starten, sonst gehen diese Vorschläge verloren."


def nicht_neu_starten(journal, betrieb: dict, jetzt: datetime) -> str:
    """Warnung, solange Umschichtungsvorschläge noch freigebbar sind, die ein neuer Lauf ersetzen, aber nicht mehr rechnen würde
    (Rechenfenster aus betrieb/umschichtung.py). Sonst leer."""
    from tradingbot.betrieb import umschichtung as um

    t = um.termin(jetzt, betrieb)
    if t is None or t.rechenbar(jetzt):
        return ""
    namen = [buchtext(s.buch).name for s in um.staende(journal.db, betrieb, t, jetzt) if s.freigebbar]
    return f"Umschichtung {namen_verbinden(namen)}: {NICHT_NEU}" if namen else ""


def _abgelaufen(erg, betrieb: dict, jetzt: datetime) -> str:
    """Text am neuen Kalendertag. Zum Neustart rät er nur, wenn ein neuer Lauf dieselben Vorschläge noch rechnen kann."""
    from tradingbot.betrieb import umschichtung as um

    text, t = "Die Freigabefrist ist abgelaufen, die Vorschläge sind von gestern.", um.termin(jetzt, betrieb)
    if t is not None and not t.rechenbar(jetzt) and any(bv.vorschlag.buch in um.buecher(betrieb) and pd.Timestamp(bv.vorschlag.datum).date() == t.stichtag
                                                       for bv, _ in erg.vorschlaege):
        return f"{text} Die Umschichtung rechnet ein neuer Lauf nicht mehr."
    return f"{text} Bitte den Tageslauf neu starten."


def sperren(gateway: dict, erg, betrieb: dict, jetzt: datetime, *, probe: bool) -> list[str]:
    """Alles, was den Sendeknopf sperrt. Reihenfolge: das Wichtigste zuerst."""
    aus = []
    if erg.gestoppt:
        aus.append("Der Lauf ist gestoppt. Erst die Ursache klären.")
    if not gateway.get("verbunden"):
        aus.append("Keine Verbindung. Gateway starten, dann Status prüfen.")
    elif gateway.get("schreiben") is not True:
        aus.append("Im Gateway Read-Only ausschalten, dann Status prüfen." if gateway.get("schreiben") is False else "Bitte Status prüfen.")
    if not probe and not fenster_offen(jetzt):
        aus.append("Freigeben geht ab 18 Uhr, bis 24 Uhr.")
    if jetzt.date() != erg.jetzt.date():
        aus.append(_abgelaufen(erg, betrieb, jetzt))
    # letzte Instanz ist dieselbe Regel wie in der bisherigen Oberfläche
    ok, grund = ansicht.senden_erlaubt(gateway, probe, erg.gestoppt)
    return aus if ok or aus else [grund]


def freigabe(erg, journal, betrieb: dict, gateway: dict, jetzt: datetime, *, probe: bool, buecher: list[dict]) -> dict:
    """Prüfliste der Freigabeseite. Rot sperrt, gelb ist nur ein Hinweis."""
    from tradingbot.betrieb.tageslauf import zeitfenster_hinweis

    vs = [bv.vorschlag for bv, u in erg.vorschlaege if u.frei]
    s = sperren(gateway, erg, betrieb, jetzt, probe=probe)
    offen, us = fenster_offen(jetzt), zeitfenster_hinweis(jetzt, vs)
    us_da = any(v.art == "fx" or (v.art == "aktie" and not v.ticker.endswith(".DE")) for v in vs)
    kurse = [re.sub(r" \([A-Z0-9.\-]+(, [^)]*)?\)", "", str(m)) for m in getattr(erg, "kurse", [])] + [f"{buchtext(b).name}: {x}" for b, t in erg.befunde.items() for x in t[:2]]
    kurse += [f"{b['name']}: Kurse für heute fehlen" for b in buecher if b["wert_alt"] and not kurse]
    gestoppt = [b["name"] for b in buecher if b["stopp"]]
    schreiben = gateway.get("schreiben")
    vorbei = [x for x in s if x.startswith("Die Freigabefrist ist abgelaufen")]
    schluss = [] if vorbei else neuer_schluss(erg, vs, jetzt)
    p = [("Lauf", "gruen", "Ohne Stopp durchgelaufen") if not erg.gestoppt else ("Lauf", "rot", f"Gestoppt: {erg.gestoppt}"),
         ("Verbindung", "gruen", "Gateway verbunden, Paper-Konto") if gateway.get("verbunden") else ("Verbindung", "rot", "Keine Verbindung zum Gateway"),
         ("Schreibzugriff", "gruen", "Frei, der Bot darf senden") if schreiben is True else
         ("Schreibzugriff", "rot", "Read-Only ist noch an" if gateway.get("verbunden") and schreiben is False else "Noch nicht geprüft"),
         ("Freigabefenster", "gruen", "Offen bis 24 Uhr") if offen else ("Freigabefenster", "gelb" if probe else "rot", "Öffnet um 18 Uhr" + (", die Probe geht trotzdem" if probe else "")),
         *([("Alter der Vorschläge", "rot", vorbei[0])] if vorbei else [("Alter der Vorschläge", "gelb", " ".join(schluss))] if schluss else []),
         ("Bestände und Kasse", "gruen", "Stimmen mit Interactive Brokers überein") if erg.abgleich == "ok" else
         ("Bestände und Kasse", "gelb", "Noch nicht vollständig abgeglichen, der Bot prüft vor dem Senden"),
         ("Kurse", "gelb", "; ".join(kurse[:3])) if kurse else ("Kurse", "gruen", "Alle Schlusskurse sind da"),
         ("Uhrzeit für US-Orders", "gelb", "; ".join(str(x).removeprefix("HINWEIS Zeitpunkt: ") for x in us)) if us else
         ("Uhrzeit für US-Orders", "gruen", "Passt" if us_da else "Heute sind keine dabei"),
         ("Bücher", "gelb", f"Gestoppt: {', '.join(gestoppt)}. Nur diese Bücher sind gesperrt") if gestoppt else ("Bücher", "gruen", "Keins ist gestoppt")]
    gelb = sum(f == "gelb" for _, f, _ in p)
    hinweise = f", {gelb} {'Hinweis' if gelb == 1 else 'Hinweise'}" if gelb else ""
    titel = f"Du kannst freigeben{hinweise}" if not s else "Senden ist gesperrt" if len(s) > 1 or erg.gestoppt else "Eine Sache fehlt noch"
    return {"titel": titel, "unter": "Gelbe Hinweise sperren nicht." if not s and gelb else "Alle Prüfungen sind bestanden." if not s else " ".join(s),
            "gesperrt": bool(s), "nicht_neu": nicht_neu_starten(journal, betrieb, jetzt), "pruefungen": [{"name": n, "farbe": f, "text": t} for n, f, t in p],
            "status_pruefen": bool(not gateway.get("verbunden") or schreiben is not True)}


def orderzeile(z) -> dict:
    """Order aus einer Journalzeile für Rückfrage und Ergebnis."""
    fx = z["art"] == "fx"
    art = "TAUSCH" if fx else "KAUF" if z["richtung"] > 0 else "VERKAUF"
    return {"id": z["id"], "text": f"{ARTEN[art]}: {zahl(z['stueck'])} {'€ in Dollar' if fx else f'× {kurzname(z['ticker'])}'}", "buch": buchtext(z["buch"]).name, "art": art,
            "limit": geld(z["limit_preis"], z["waehrung"]) if z["limit_preis"] else "keins"}


def betrag_aus_journal(z, fx: dict) -> float | None:
    """Ungefährer Betrag in EUR für eine Order, die nicht im heutigen Lauf steht (schon früher freigegeben): Stück × Limit, sonst
    Stück × letzter Kurs. None, wenn beides fehlt. Beim Tausch ist die Stückzahl schon der Betrag in EUR."""
    stueck = float(z["stueck"])
    if z["art"] == "fx":
        return stueck
    satz = 1.0 if z["waehrung"] == "EUR" else (fx or {}).get(z["waehrung"])
    for preis, teiler in ((z["limit_preis"], satz), (z["letzter_kurs_eur"], 1.0)):
        if preis and pd.notna(preis) and preis > 0 and teiler:
            return stueck * float(preis) / float(teiler)
    return None


def rueckfrage(zeilen, werte: dict[str, float], fx: dict) -> dict:
    """Orders, Teilsummen und Gesamtbetrag der Rückfrage. `werte`: Beträge des heutigen Laufs je ID. Die Summe ist nie still zu
    niedrig: Beträge aus dem Journal heißen „etwa“, Orders ohne Betrag werden neben der Summe genannt."""
    orders, summen, etwa, fehlt = [], {}, {}, 0
    for z in zeilen:
        o = orderzeile(z)
        w = werte.get(z["id"])
        geschaetzt = w is None or pd.isna(w)
        w = betrag_aus_journal(z, fx) if geschaetzt else float(w)
        orders.append({**o, "wert": "unbekannt" if w is None else f"{'etwa ' if geschaetzt else ''}{euro(w)}", "schon_freigegeben": z["status"] == "freigegeben"})
        if w is None:
            fehlt += 1
        else:
            summen[o["art"]] = summen.get(o["art"], 0.0) + w
            etwa[o["art"]] = etwa.get(o["art"], False) or geschaetzt
    text = lambda arten: ("etwa " if any(etwa.get(a) for a in arten) else "") + euro(sum(summen.get(a, 0.0) for a in arten), 2)  # noqa: E731
    return {"orders": orders, "gesamt": text(("KAUF", "VERKAUF")) if len(orders) > fehlt else "unbekannt",
            "ohne_betrag": f"ohne {fehlt} {'Order' if fehlt == 1 else 'Orders'} mit unbekanntem Betrag" if fehlt else "",
            "teile": [[n, text((a,))] for a, n in (("KAUF", "Käufe"), ("VERKAUF", "Verkäufe"), ("TAUSCH", "Tausch in Dollar, nicht im Gesamtbetrag")) if a in summen]}


def ergebnis(journal, ids, meldungen: list[str], *, probe: bool, abbruch: bool) -> dict:
    """Ergebnis je Order aus dem Journal. Was sich nicht sicher sagen lässt, heißt „unklar“, nie „gesendet“."""
    status = {z["id"]: z for z in journal.vorschlaege()}
    zeilen = []
    for i in ids:
        z = status.get(i)
        s = z["status"] if z is not None else None
        if s in ("gesendet", "ausgefuehrt"):
            text, art = STATUS[s]
        elif s == "unbestaetigt" or s is None or (abbruch and s in SENDBAR):
            text, art = UNKLAR, "unklar"
        elif s == "freigegeben":
            text, art = ("Probe, nichts gesendet", "probe") if probe else ("Nicht gesendet, noch freigegeben", "hinweis")
        elif s == "vorgeschlagen":
            text, art = "Nicht freigegeben", "fehler"
        else:
            text, art = STATUS.get(s, (UNKLAR, "unklar"))
        zeilen.append({**(orderzeile(z) if z is not None else {"id": i, "text": i, "buch": "", "art": "", "limit": ""}), "ergebnis": text, "ergebnis_art": art,
                       "order": str(z["order_id"] or "") if z is not None else "", "meldung": str(z["meldung"] or "") if z is not None else ""})
    n, gut, unklar = len(zeilen), sum(z["ergebnis_art"] == "gut" for z in zeilen), sum(z["ergebnis_art"] == "unklar" for z in zeilen)
    orders = "Order" if n == 1 else "Orders"
    if probe and all(z["ergebnis_art"] == "probe" for z in zeilen):
        titel, unter = f"Probe: {n} {orders} freigegeben, nichts gesendet", "In der Probe geht nichts an Interactive Brokers."
    elif gut == n:
        titel, unter = f"{n} {orders} gesendet", "Alle Orders sind bei Interactive Brokers angekommen."
    else:
        titel = f"{gut} von {n} {orders} gesendet"
        unter = f"{unklar} {'Ergebnis ist' if unklar == 1 else 'Ergebnisse sind'} {UNKLAR}." if unklar else "Bitte die Gründe unten ansehen."
    read_only = any("Read-Only im Gateway ist aktiv" in m for m in meldungen)
    return {"titel": titel, "unter": unter, "zeilen": zeilen, "gut": gut == n, "meldungen": [str(m) for m in meldungen], "read_only": read_only, "probe": probe}


# --- Protokoll ----------------------------------------------------------------------------------------------------------------
def protokoll(text: str, meldungen: list[str], datei: str | None) -> dict:
    arten = [ansicht.meldungsart(m) for m in meldungen]
    f, h = arten.count(mld.FEHLER), arten.count(mld.HINWEIS)
    return {"text": text, "wichtig": [[a, str(m)] for a, m in zip(arten, meldungen) if a in (mld.FEHLER, mld.HINWEIS)], "datei": datei or "",
            "unter": f"{'Kein Fehler' if not f else 'Ein Fehler' if f == 1 else f'{f} Fehler'}, {'kein Hinweis' if not h else 'ein Hinweis' if h == 1 else f'{h} Hinweise'}."}
