"""Abspaltungen nicht gehaltener Titel des Prognose-Universums aus SEC-Meldungen (S5-Erweiterung, Jakob 22.12.2026;
Festlegung vor Code und Probe in docs/ABSPALTUNGEN.md, Abschnitt 9).

Läuft nur im wöchentlichen SEC-Lauf nach der Vorwarnung S5, mit derselben Drossel. Kein Stopp, kein Telegram: Zeilen
stehen nur im SEC-Protokoll, nicht eingetragene Ereignisse zusätzlich im Quartals-Review. Ergebnis ist höchstens ein
ungeprüfter Eintrag (`quelle_art: sec`) in der Datendatei der Prognose; ein späterer Flex-Beleg ersetzt ihn
(betrieb/prognose_vorwaerts.py). Die eigene Ex-Tag-Regel gilt nur hier, Regel 5 von S5 bleibt unverändert.

Unbereinigte Schlusskurse: Tiingo `close` (Yahoo rechnet nach einem Ereignis die Historie um, bei IP aber nicht; ob eine
Yahoo-Reihe unbereinigt ist, lässt sich also nicht verlässlich sagen). Yahoo liefert nur den Tag des Ereignisses.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Callable

import pandas as pd

from tradingbot.betrieb import abspaltung_text as at, abspaltung_vorwarnung as av

ABLAGE = "abspaltung/universum.json"
MARKT = "SPY"
EREIGNIS_HANDELSTAGE = 3
SIGMA_TAGE, SIGMA_MIN, SIGMA_FAKTOR = 60, 40, 3.0
AUFGEBEN_TAGE = 30               # so lange nach dem Verteilungstag wird auf Kurse gewartet
OFFEN, EINGETRAGEN, ABGELEHNT = "offen", "eingetragen", "nicht eingetragen"


# --- Rechnung -------------------------------------------------------------------------------------------------------------
def kursfaktor(c_mutter: float, c_tochter: float, r: float) -> float:
    """f = (C_M + r · C_T) / C_M, unbereinigte Schlusskurse am Ex-Tag, r = Tochteraktien je Mutteraktie. Annahme: die
    Tochteraktien werden zum Schluss des Ex-Tags in die Mutter reinvestiert (wie `abspaltungen_aus_flex`; docs/PROGNOSE.md,
    Nachtrag 21.12.2026 (5))."""
    return (c_mutter + r * c_tochter) / c_mutter


def gegenprobe(c_vor: float, c_ex: float, c_tochter: float, r: float, markt: float, sigma: float) -> dict:
    """Passt der Rückgang der Mutter zum abgegebenen Wert? (docs/ABSPALTUNGEN.md, Abschnitt 9)

    Rest e = (C_M,Ex + r · C_T,Ex) / C_M,Vortag − 1 − m; abgegebener Anteil d = r · C_T,Ex / C_M,Vortag.
    Bestanden, wenn |e| ≤ 3 σ und |e| < d / 2. Annahmen: Beta 1 gegen den Markt (m = SPY), σ = Standardabweichung der
    täglichen Rendite der Mutter minus Markt über 60 Handelstage vor dem Ex-Tag."""
    e = (c_ex + r * c_tochter) / c_vor - 1 - markt
    d = r * c_tochter / c_vor
    return {"rest": e, "anteil": d, "markt": markt, "sigma": sigma, "bestanden": abs(e) <= SIGMA_FAKTOR * sigma and abs(e) < d / 2}


def sigma_vor(mutter: pd.DataFrame, markt: pd.DataFrame, ex: pd.Timestamp) -> float | None:
    """Standardabweichung der täglichen Überrendite über die letzten 60 Handelstage vor `ex`; Splits und Ausschüttungen am
    Tag selbst eingerechnet. None bei weniger als 40 Tagen."""
    def rendite(k):
        return (k["close"] * k["split"] + k["dividende"]) / k["close"].shift() - 1

    u = (rendite(mutter) - rendite(markt)).dropna()
    u = u[u.index < ex].tail(SIGMA_TAGE)
    return float(u.std(ddof=1)) if len(u) >= SIGMA_MIN else None


def _nyse_tage(a: date, b: date) -> int:
    """Handelstage zwischen a und b (0 = derselbe Tag)."""
    from tradingbot.betrieb.kalender import ist_handelstag

    a, b = min(a, b), max(a, b)
    return sum(ist_handelstag("nyse", a + timedelta(days=i)) for i in range(1, (b - a).days + 1))


def ex_tag_bestimmen(termin: date, yahoo_tage: list[date], tochter: pd.DataFrame) -> tuple[date, str] | None:
    """Ex-Tag nur für das Prognose-Universum: Tag des Yahoo-Ereignisses (höchstens 3 Handelstage vom Verteilungstag), sonst
    erster Handelstag der Tochter ab dem Verteilungstag (ebenso höchstens 3), sonst None."""
    nah = sorted((t for t in yahoo_tage if _nyse_tage(t, termin) <= EREIGNIS_HANDELSTAGE), key=lambda t: _nyse_tage(t, termin))
    if nah:
        return nah[0], "Yahoo-Ereignis"
    ab = [t.date() for t in tochter.index if t.date() >= termin]
    if ab and _nyse_tage(ab[0], termin) <= EREIGNIS_HANDELSTAGE:
        return ab[0], "erster Handelstag der Tochter"
    return None


# --- Ereignisse aus den Meldungen --------------------------------------------------------------------------------------------
def ereignisse(eintraege: list[dict]) -> list[dict]:
    """Je Mutter und genanntem Termin ein Ereignis aus allen aufbewahrten 8-K; Kürzel der Tochter nur, wenn alle Meldungen, die
    eins nennen, dasselbe nennen. Verhältnis nach `abspaltung_text.auswaehlen`: endgültig ersetzt erwartet, beide mit Quelle
    (`verhaeltnis_art`, `verhaeltnis_quelle`, `verhaeltnis_erwartet`). Ohne Termin: kein Ereignis (nur Protokollzeile).

    Jeder Termin zählt einzeln, damit eine Fehllesung den richtigen nicht verdeckt (FLEX: 04.01.2027 aus der 8-K vom
    11.12.2026, 31.12.2027 aus der vom 14.12.); für den falschen gibt es keinen belegten Ex-Tag. Termine mit höchstens 3 Tagen
    Abstand sind dasselbe Ereignis, es gilt der zuletzt gemeldete."""
    aus = []
    for symbol in sorted({e["symbol"] for e in eintraege}):
        e = sorted((x for x in eintraege if x["symbol"] == symbol), key=lambda x: x["filed"])
        termine: list[str] = []
        for t in (x["termin"] for x in e if x.get("termin")):
            termine = [a for a in termine if abs((pd.Timestamp(a) - pd.Timestamp(t)).days) > 3] + [t]
        gelesen = [_gelesen(x) for x in e]
        r, erwartet = at.auswaehlen([v for v, _ in gelesen if v])
        s = {k for _, k in gelesen if k}
        aus += [{"symbol": symbol, "cik": int(e[-1]["cik"]), "termin": t, "belege": [x["schluessel"] for x in e],
                 "verhaeltnis": r and r["wert"], "verhaeltnis_art": r and r["art"], "verhaeltnis_quelle": r and r["quelle"],
                 "verhaeltnis_erwartet": erwartet and {"wert": erwartet["wert"], "quelle": erwartet["quelle"]},
                 "tochter": next(iter(s)) if len(s) == 1 else None,
                 "unklar": [n for n, ok in (("Verhältnis", r), ("Kürzel der Tochter", len(s) == 1)) if not ok]} for t in sorted(termine)]
    return aus


def _gelesen(x: dict) -> tuple[dict | None, str | None]:
    """(Verhältnis {wert, einheit, art, quelle} oder None, Kürzel der Tochter) einer Meldung nach der erweiterten Erkennung;
    Meldungen ohne das Feld `erweitert` (vor dem 22.12.2026 abgelegt) nach der alten, dann als erwartet."""
    if "erweitert" in x:
        v, kuerzel = x["erweitert"]["verhaeltnis"], x["erweitert"]["tochter_symbol"]
    else:
        v, kuerzel = x.get("verhaeltnis") and {"wert": x["verhaeltnis"], "einheit": at.AKTIE, "art": at.ERWARTET}, x.get("tochter_symbol")
    return (v | {"quelle": f"{x['schluessel']} vom {x['filed']}"} if v else None), kuerzel


def verhaeltnis_text(e: dict) -> str:
    """„0.359357 endgültig (<Meldung>), zuvor erwartet 0.36 (<Meldung>)“ für Beleg und Protokoll."""
    vorher = e.get("verhaeltnis_erwartet")
    return f"Verhältnis {e['verhaeltnis']:.6g} {e['verhaeltnis_art']} ({e['verhaeltnis_quelle']})" + (
        f", zuvor erwartet {vorher['wert']:.6g} ({vorher['quelle']})" if vorher and e["verhaeltnis_art"] == at.ENDGUELTIG else "")


def _endgueltig_geworden(alt: dict, neu: dict) -> bool:
    """Bewertet mit erwartetem Verhältnis, jetzt liegt ein anderes endgültiges vor."""
    return alt.get("verhaeltnis_art") == at.ERWARTET and neu["verhaeltnis_art"] == at.ENDGUELTIG and \
        abs(neu["verhaeltnis"] / alt["verhaeltnis"] - 1) > 1e-9


def bewerten(e: dict, heute: date, kurse: Callable, yahoo_tage: Callable) -> dict:
    """Status eines Ereignisses: offen (Tag oder Kurse stehen noch aus), eingetragen (mit `eintrag`) oder nicht eingetragen.
    `kurse(symbol, von, bis)` → unbereinigte close, split (1 = keiner), dividende; `yahoo_tage(symbol, von, bis)` → Ereignistage."""
    termin = date.fromisoformat(e["termin"])

    def ohne(grund: str, warten: bool = True) -> dict:
        status = OFFEN if warten and heute <= termin + timedelta(days=AUFGEBEN_TAGE) else ABGELEHNT
        return {**e, "status": status, "grund": grund}

    if termin >= heute:
        return ohne("Verteilungstag steht noch aus")
    if e["unklar"]:
        return ohne(f"{' und '.join(e['unklar'])} nicht eindeutig lesbar")
    von, bis = termin - timedelta(days=130), heute - timedelta(days=1)
    tochter = kurse(e["tochter"], termin - timedelta(days=10), bis)
    fund = ex_tag_bestimmen(termin, yahoo_tage(e["symbol"], termin - timedelta(days=10), min(bis, termin + timedelta(days=10))), tochter)
    if fund is None:
        return ohne("Ex-Tag nicht belegt (kein Yahoo-Ereignis, Tochter handelt nicht)")
    ex, woher = pd.Timestamp(fund[0]), fund[1]
    mutter, markt = kurse(e["symbol"], von, bis), kurse(MARKT, von, bis)
    if any(k.empty or ex not in k.index for k in (mutter, tochter, markt)) or not (mutter.index < ex).any():
        return ohne(f"Schlusskurs am Ex-Tag {ex:%d.%m.%Y} fehlt")
    vor = mutter.index[mutter.index < ex][-1]
    if vor not in markt.index:
        return ohne("Marktkurs am Vortag fehlt")
    sigma = sigma_vor(mutter, markt, ex)
    if sigma is None:
        return ohne(f"weniger als {SIGMA_MIN} Handelstage für die Gegenprobe", warten=False)
    c_vor, c_ex, c_t, r = float(mutter.loc[vor, "close"]), float(mutter.loc[ex, "close"]), float(tochter.loc[ex, "close"]), float(e["verhaeltnis"])
    p = gegenprobe(c_vor, c_ex, c_t, r, float(markt.loc[ex, "close"] / markt.loc[vor, "close"] - 1), sigma)
    rechnung = (f"{e['symbol']} {c_vor:.2f} → {c_ex:.2f}, {r:g} × {e['tochter']} {c_t:.2f}, Ex-Tag {ex:%d.%m.%Y} ({woher}); Rest "
                f"{p['rest']:+.1%}, abgegeben {p['anteil']:.1%}, Markt {p['markt']:+.1%}, σ {sigma:.1%}")
    if not p["bestanden"]:
        return ohne(f"Gegenprobe nicht bestanden: {rechnung}", warten=False)
    f = kursfaktor(c_ex, c_t, r)
    return {**e, "status": EINGETRAGEN, "grund": rechnung,
            "eintrag": {"art": "eintrag", "quelle_art": "sec", "firma": e["cik"], "ticker": e["symbol"], "datum": str(ex.date()),
                        "kursfaktor": round(f, 6), "quelle": f"SEC {', '.join(e['belege'])}; {verhaeltnis_text(e)}; {rechnung}"}}


# --- Kursquellen ------------------------------------------------------------------------------------------------------------
def tiingo_kurse(client=None) -> Callable:
    """Unbereinigte Tiingo-Kurse, je Symbol und Zeitraum einmal; am Stundenlimit wird nicht gewartet (nächster Lauf)."""
    from tradingbot.daten.abruf import VoruebergehenderFehler, DatenFehler
    from tradingbot.daten.tiingo import TIINGO_API, TiingoClient

    gemerkt: dict = {}

    def holen(symbol: str, von: date, bis: date) -> pd.DataFrame:
        nonlocal client
        client = client or TiingoClient(warten=False)
        if (symbol, von, bis) not in gemerkt:
            try:
                roh = client._holen(f"{TIINGO_API}/{symbol.lower().replace('.', '-')}/prices", {"startDate": str(von), "endDate": str(bis)})
            except VoruebergehenderFehler:
                raise
            except DatenFehler:                              # unbekanntes Kürzel: keine Kurse
                roh = []
            d = pd.DataFrame(roh, columns=["date", "close", "splitFactor", "divCash"])
            d.index = pd.DatetimeIndex(pd.to_datetime(d["date"], utc=True).dt.tz_localize(None).dt.normalize())
            gemerkt[symbol, von, bis] = pd.DataFrame({"close": d["close"], "split": d["splitFactor"], "dividende": d["divCash"]}).astype(float).sort_index()
        return gemerkt[symbol, von, bis]
    return holen


def yahoo_ereignistage(symbol: str, von: date, bis: date) -> list[date]:
    """Tage mit Split-Ereignis laut Yahoo (Abspaltungen führt Yahoo als Split); ohne Kurs-Cache."""
    from tradingbot.daten.kurse import normalisieren, yfinance_abruf

    k = normalisieren(yfinance_abruf(symbol, von, bis)[0])
    return [t.date() for t in k.index[(k["split"] != 0) & (k["split"] != 1)]]


# --- Lauf ---------------------------------------------------------------------------------------------------------------------
def ziele(universum: pd.DataFrame, tag: date, s5: dict | None) -> dict[str, int]:
    """Heutige Mitglieder des Betriebsuniversums (Yahoo-Schreibweise → CIK, je Firma ein Titel), ohne die Ziele von S5."""
    from tradingbot.daten.universum import mitglieder_am

    schon = {int(z["cik"]) for z in ((s5 or {}).get("titel") or {}).values()}
    aus: dict[str, int] = {}
    for z in mitglieder_am(universum, pd.Timestamp(tag)).dropna(subset=["cik"]).itertuples():
        if int(z.cik) not in schon:
            schon.add(int(z.cik))
            aus[str(z.ticker).replace(".", "-")] = int(z.cik)
    return aus


def lauf(client, universum: pd.DataFrame, *, heute: date | None = None, kurse: Callable | None = None, yahoo_tage: Callable | None = None,
         bestaetigt: list[dict] | None = None) -> list[str]:
    """Ein Durchgang im SEC-Lauf; gibt Protokollzeilen (nie „MELDUNG: “, also kein Telegram)."""
    from tradingbot.betrieb import prognose_vorwaerts as pv
    from tradingbot.daten.schicht import lesepfad, schreibpfad
    from tradingbot.daten.sec import SecGesperrt
    from tradingbot.konfiguration import lade_konfiguration

    heute = heute or date.today()
    kurse, yahoo_tage = kurse or tiingo_kurse(), yahoo_tage or yahoo_ereignistage
    alt = av.lies(ABLAGE) or {}
    s5 = av.lies(av.ZIELE) or {}
    titel = ziele(universum, heute, s5)
    seit, bis = av.fenster(alt.get("bis"), heute)
    fehler: list[str] = []
    neu: list[dict] = []
    abbruch = None
    try:
        for symbol, cik in sorted(titel.items()):
            neu += av.acht_k_pruefen(client, cik, symbol, seit, bis, fehler)
    except SecGesperrt as f:
        abbruch = str(f)
    grenze = (heute - timedelta(days=av.AUFBEWAHREN_TAGE)).isoformat()
    bekannt = {(e["schluessel"], e["symbol"]) for e in alt.get("eintraege", [])}
    eintraege = {(e["schluessel"], e["symbol"]): e for e in [*alt.get("eintraege", []), *neu] if e["filed"] >= grenze}
    # Top 40 ohne Bestand prüft S5 schon: seine 8-K mitverwenden, ohne neuen Abruf. Gehaltene Titel kommen über Flex.
    gehalten = {t for t, z in (s5.get("titel") or {}).items() if any(g.startswith("Bestand") for g in z.get("gruende", []))}
    aus_s5 = [e for e in (av.lies(av.VORWARNUNGEN) or {}).get("eintraege", []) if e["quelle"] == "8-K der Mutter" and e["symbol"] not in gehalten]
    alle = {**{(e["schluessel"], e["symbol"]): e for e in aus_s5}, **eintraege}

    zeilen = [f"Abspaltungen im Prognose-Universum: {len(titel)} weitere Titel, Fenster {seit} bis {bis}, neue Meldungen {len(neu)}, "
              f"Abruffehler {len(fehler)}" + (f" – abgebrochen ({abbruch}), nächster Lauf wiederholt das Fenster" if abbruch else "")]
    zeilen += [f"  neu: {av.text_eintrag(e)}" for k, e in eintraege.items() if k not in bekannt]
    zeilen += [f"  Abruffehler: {f}" for f in fehler[:20]]

    roh = pv.ungeprueft_datei()
    datei, schreibdatei = lesepfad(roh), schreibpfad(roh)
    bestaetigt = list(bestaetigt if bestaetigt is not None else lade_konfiguration("prognose_vorwaerts").get("abspaltungen") or [])
    erfasst = [s for s in pv.ungeprueft_lesen(datei) if s.get("art") == "eintrag"]
    stand = {k: v for k, v in (alt.get("ereignisse") or {}).items() if v["status"] != OFFEN and v["termin"] >= grenze}
    for e in ereignisse(list(alle.values())):
        k = f"{e['symbol']}:{e['termin']}"
        if e["symbol"] in gehalten:
            continue
        neu_rechnen = k in stand and _endgueltig_geworden(stand[k], e)          # endgültiges Verhältnis ersetzt das erwartete
        if k in stand and not neu_rechnen:
            continue
        schon = [*bestaetigt, *(x for x in erfasst if not (neu_rechnen and pv._ist_sec(x)))]
        if any(pv._gleich({"ticker": e["symbol"], "datum": e["termin"]}, x) for x in schon):
            continue
        try:
            b = bewerten(e, heute, kurse, yahoo_tage)
        except Exception as f:  # noqa: BLE001 – ein Ereignis hält die anderen nicht auf
            b = {**e, "status": OFFEN, "grund": f"Kurse nicht abrufbar ({type(f).__name__})"}
        eintrag = b.pop("eintrag", None)
        if neu_rechnen and not eintrag:                      # alter Stand bleibt, nächster Lauf versucht es wieder
            zeilen.append(f"  {e['symbol']}, Verteilungstag {pd.Timestamp(e['termin']):%d.%m.%Y}: {verhaeltnis_text(e)}, noch nicht "
                          f"übernommen – {b['grund']}")
            continue
        if eintrag:
            jetzt = datetime.now().isoformat(timespec="seconds")
            vermerk = [{"art": "ersetzt", "ticker": x["ticker"], "datum": x["datum"], "erfasst": jetzt, "durch": verhaeltnis_text(e)}
                       for x in erfasst if neu_rechnen and pv._ist_sec(x) and pv._gleich(x, eintrag)]
            pv._ungeprueft_anhaengen(datei, schreibdatei, [*vermerk, {**eintrag, "erfasst": jetzt}])
            datei = lesepfad(roh)                            # Probe: ab jetzt die Datei der Schicht
            erfasst.append(eintrag)
            b["kursfaktor"] = eintrag["kursfaktor"]
        stand[k] = b
        zeilen.append(f"  {b['symbol']}, Verteilungstag {pd.Timestamp(b['termin']):%d.%m.%Y}: {b['status']}"
                      + (f", Kursfaktor {b['kursfaktor']:.6f} (ungeprüft)" if eintrag else "") + f" – {b['grund']}")
    av.schreibe(ABLAGE, {"stand": datetime.now().isoformat(timespec="seconds"), "bis": alt.get("bis") if abbruch else bis.isoformat(),
                         "titel": len(titel), "fehler": fehler, "abbruch": abbruch, "ereignisse": stand,
                         "eintraege": sorted(eintraege.values(), key=lambda e: (e["filed"], e["symbol"]))})
    return zeilen


def nicht_eingetragen() -> list[dict]:
    """Ereignisse ohne Eintrag für den Quartals-Review; außerhalb des Betriebsmodus leer."""
    from tradingbot.betrieb.speicher import BetriebsbereichGesperrt

    try:
        stand = av.lies(ABLAGE) or {}
    except BetriebsbereichGesperrt:
        return []
    return [v for _, v in sorted((stand.get("ereignisse") or {}).items()) if v["status"] == ABGELEHNT]
