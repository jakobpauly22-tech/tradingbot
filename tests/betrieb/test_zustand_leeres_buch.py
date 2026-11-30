"""Zustandsverlust bei leerem Buch (Befund 26.11.2026, behoben 30.11.2026).

Ein Buch, das durch Ausstiege leer wird, behält seinen Strategiezustand (Monatsprüfung, Sperren nach Stops); „Aufbau wie
beim ersten Lauf“ nur, wenn das Buch laut Journal noch nie Bestand hatte. Nachkauf nach Verfall/Ablehnung nur für
Einstiege, die die Strategie selbst nach ihren Regeln erzeugt hat (`einstiege_zulaessig`).
"""
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from tradingbot.betrieb.buecher import fundamentalbuch, technikbuch
from tradingbot.betrieb.journal import Journal
from tradingbot.betrieb.tageslauf import freigeben_und_senden
from tradingbot.broker.basis import Position
from tradingbot.konfiguration import lade_konfiguration

from tests.betrieb.test_buecher import GEB, _kerzen
from tests.betrieb.test_tageslauf import AN, BrokerAttrappe, kurse_attrappe, lauf, umgebung  # noqa: F401 (Fixture)

BERLIN = ZoneInfo("Europe/Berlin")
ALLE_AN = {**AN, "buecher": {n: {**bk, "senden_freigeschaltet": True} for n, bk in AN["buecher"].items()}}


def _abend(tag: str) -> datetime:
    return datetime(*map(int, tag.split("-")), 23, 30, tzinfo=BERLIN)


def kurse_mit_einbruch(ab: str, titel: set[str], faktor: float = 0.9):
    """Kurse der Attrappe; `titel` ab dem Tag `ab` um 10 % tiefer (unter der Sprunggrenze von 15 %, reißt den Stop)."""
    basis = kurse_attrappe()

    def laden(ticker, bis, art):
        k = basis(ticker, bis, art)
        if ticker in titel:
            k = k.copy()
            m = k.index >= pd.Timestamp(ab)
            k.loc[m, ["open", "high", "low", "close"]] *= faktor
        return k
    return laden


def _senden(j, rm, buch, jetzt, kurse, richtung):
    ids = [z["id"] for z in j.vorschlaege(buch=buch) if z["status"] == "vorgeschlagen" and z["richtung"] * richtung > 0 and z["art"] != "fx"]
    assert ids, f"{buch}: keine Vorschläge (Richtung {richtung})"
    summe: dict[str, float] = {}                         # IBKR-Positionen = Journal-Bestand aller Bücher (Abgleich vor dem Senden)
    for n in AN["buecher"]:
        for t, st in j.bestand(n).items():
            summe[t] = summe.get(t, 0.0) + st
    positionen = [Position("DU1", t, st, 1.0) for t, st in summe.items() if st]
    m = freigeben_und_senden(j, ids, BrokerAttrappe(positionen=positionen), jetzt, risk=rm, kurse_laden=kurse, konfig_betrieb=ALLE_AN)
    assert not any("gestoppt" in x for x in m), m
    return [z for z in j.vorschlaege(buch=buch) if z["status"] == "gesendet"]


def _ausfuehren(j, gesendet, zeit, praefix):
    for i, z in enumerate(gesendet):
        j.ausfuehrung(f"{praefix}{i}", f"{z['buch']}:{z['id']}", z["ticker"], z["richtung"], z["stueck"], z["letzter_kurs_eur"], 1.25, zeit)


def _kaeufe(e, buch):
    return {bv.vorschlag.ticker for bv, _ in e.vorschlaege if bv.vorschlag.buch == buch and bv.vorschlag.richtung > 0 and bv.vorschlag.art != "fx"}


def _buch_durch_stops_leeren(j, rm, buch, kauf_tag):
    """Aufbau am Abend `kauf_tag`, Ausführung am nächsten Morgen, Stops am übernächsten Abend, Verkauf ausgeführt.
    Gibt (gestoppte Titel, Kursfunktion mit Einbruch, Tag des Einbruchs) zurück."""
    k = kurse_attrappe()
    lauf(j, rm, jetzt=_abend(kauf_tag), kurse=k)
    tage = pd.bdate_range(kauf_tag, periods=4)
    _ausfuehren(j, _senden(j, rm, buch, _abend(kauf_tag), k, +1), f"{tage[1]:%Y-%m-%d}T09:00", f"{buch}_k")
    lauf(j, rm, jetzt=_abend(f"{tage[1]:%Y-%m-%d}"), kurse=k)                    # Kauftag und Stop übernehmen
    gehalten = {t for t, s in j.bestand(buch).items() if s > 0}
    einbruch = f"{tage[2]:%Y-%m-%d}"
    k2 = kurse_mit_einbruch(einbruch, gehalten)
    e = lauf(j, rm, jetzt=_abend(einbruch), kurse=k2)
    verkauf = {bv.vorschlag.ticker for bv, _ in e.vorschlaege if bv.vorschlag.buch == buch and bv.vorschlag.richtung < 0}
    assert verkauf == gehalten, (verkauf, gehalten)
    _ausfuehren(j, [z for z in _senden(j, rm, buch, _abend(einbruch), k2, -1) if z["richtung"] < 0], f"{tage[3]:%Y-%m-%d}T09:00", f"{buch}_v")
    assert not any(s > 0 for s in j.bestand(buch).values()) and j.hatte_bestand(buch)
    return gehalten, k2, tage[3]


def test_momentum_leer_nach_stops_kein_neuaufbau_vor_monatspruefung(umgebung):
    """Momentum: Aufbau 17.11., Stops 19.11., Buch leer → kein Einstieg bis zur Monatsprüfung; pruefmonat bleibt erhalten;
    die Monatsprüfung am ersten Xetra-Handelstag des Folgemonats (01.12.2026) findet regulär statt."""
    j, rm = umgebung
    gestoppt, k2, leer_tag = _buch_durch_stops_leeren(j, rm, "momentum", "2026-11-17")
    e = lauf(j, rm, jetzt=_abend(f"{leer_tag:%Y-%m-%d}"), kurse=k2)
    assert not _kaeufe(e, "momentum")
    assert not any("Aufbau wie beim ersten Lauf" in m for m in e.meldungen if m.startswith("momentum"))
    pm = j.zustand("momentum")["nach"]["pruefmonat"]
    assert all(pm[t] == "2026-11" for t in gestoppt)
    e = lauf(j, rm, jetzt=_abend("2026-11-30"), kurse=k2)
    assert not _kaeufe(e, "momentum")
    e = lauf(j, rm, jetzt=_abend("2026-12-01"), kurse=k2)                         # Monatsprüfung Dezember
    assert _kaeufe(e, "momentum")
    assert all(v == "2026-12" for v in j.zustand("momentum")["nach"]["pruefmonat"].values())


def test_crossover_sperre_nach_stop_bleibt_bei_leerem_buch(umgebung):
    """Crossover: Stops machen das Buch leer → die Sperre bleibt; Wiedereinstieg erst, wenn der Kurs nach dem Stop-Tag über
    SMA50 schließt (bei SMA50 > SMA200)."""
    j, rm = umgebung
    gestoppt, k2, leer_tag = _buch_durch_stops_leeren(j, rm, "crossover", "2026-11-02")
    e = lauf(j, rm, jetzt=_abend(f"{leer_tag:%Y-%m-%d}"), kurse=k2)
    assert not (_kaeufe(e, "crossover") & gestoppt)                                # Schluss unter SMA50: gesperrt
    assert not any("Aufbau wie beim ersten Lauf" in m for m in e.meldungen if m.startswith("crossover"))
    assert gestoppt <= set(j.zustand("crossover")["nach"]["gesperrt"])
    naechster = pd.bdate_range(leer_tag, periods=2)[1]
    e = lauf(j, rm, jetzt=_abend(f"{naechster:%Y-%m-%d}"), kurse=kurse_attrappe())  # Erholung: Schluss über SMA50
    assert gestoppt <= _kaeufe(e, "crossover")
    assert not (gestoppt & set(j.zustand("crossover")["nach"]["gesperrt"]))


def test_nie_befuelltes_buch_baut_weiter_wie_beim_ersten_lauf_auf(umgebung):
    """Ohne je Bestand (nur Vorschläge, nichts ausgeführt) bleibt die Korrektur vom 04.11.2026: Aufbau wie beim ersten Lauf."""
    j, rm = umgebung
    lauf(j, rm)
    e = lauf(j, rm, jetzt=_abend("2026-11-03"))
    assert not j.hatte_bestand("momentum") and _kaeufe(e, "momentum")
    assert any("momentum: noch nie Bestand" in m for m in e.meldungen)


def test_fundamental_leer_nach_ausstiegen_kein_aufbau_mitten_im_quartal(umgebung):
    j, rm = umgebung
    lauf(j, rm)
    for i, z in enumerate([x for x in j.vorschlaege(buch="fundamental_a") if x["art"] != "fx"][:1]):         # früherer Bestand: Kauf und Verkauf
        j.ausfuehrung(f"fa{i}", f"fundamental_a:{z['id']}", z["ticker"], 1, 1, 70.0, 1.0, "2026-11-03T15:00")
        j.ausfuehrung(f"fv{i}", "fundamental_a:verkauf", z["ticker"], -1, 1, 70.0, 1.0, "2026-11-04T15:00")
    j.db.execute("UPDATE vorschlaege SET status='abgelaufen' WHERE buch='fundamental_a' AND status='vorgeschlagen'")
    j.db.commit()
    e = lauf(j, rm, jetzt=_abend("2026-11-05"))
    assert not any(bv.vorschlag.buch == "fundamental_a" for bv, _ in e.vorschlaege)
    assert any(bv.vorschlag.buch == "fundamental_b" for bv, _ in e.vorschlaege)   # nie befüllt: Aufbau wie bisher


def test_fundamentalbuch_hatte_bestand_kein_aufbau():
    kf = lade_konfiguration("fundamental")
    n = 30
    rl = pd.DataFrame({"ticker": [f"T{i}" for i in range(n)], "sic": [1000 + 100 * i for i in range(n)], "gesamt": np.linspace(0.9, 0.5, n),
                       "qualitaet": 0.8, "bewertung": 0.6, "ersetzt": ""})
    kurse = {f"T{i}": 50.0 for i in range(n)}
    v, _, grund = fundamentalbuch("fundamental_a", "A", "2026-11-05", rl, kurse, 1.10, 10_000.0, {}, {}, kf, 0.02, GEB, hatte_bestand=True)
    assert v == [] and grund == "kein Quartalsstichtag"
    v, _, grund = fundamentalbuch("fundamental_a", "A", "2026-11-05", rl, kurse, 1.10, 10_000.0, {}, {}, kf, 0.02, GEB)
    assert grund == "Aufbau" and len(v) == 20


# --- Nachkauf nur für zulässige Einstiege ----------------------------------------------------------------------------
def _momentum_kurse():
    return {"A.DE": _kerzen(np.linspace(100, 160, 330))}


def test_nachkauf_nur_mit_zulaessigem_ursprung():
    k = lade_konfiguration("technik")
    kurse = _momentum_kurse()
    tage = kurse["A.DE"].index
    mitte = next(t for t in reversed(tage) if t.day >= 10 and t.day <= 20)            # mitten im Monat, keine Monatsprüfung
    teil = {t: d.loc[:mitte] for t, d in kurse.items()}
    ok = {"A.DE": float(teil["A.DE"]["close"].iloc[-1])}
    pm = {"pruefmonat": {"A.DE": str(mitte.to_period("M"))}, "positionen": {}}
    # Zustand ohne Ursprung (z. B. Einstieg aus dem fehlerhaften Neuaufbau): kein Nachkauf
    v, z = technikbuch("momentum", "momentum", mitte, teil, ok, {}, {}, 10_000.0, {}, pm, k, 0.02, GEB, nachkauf={"A.DE"})
    assert v == [] and "A.DE" not in z["einstiege_zulaessig"]
    # zulässiger Einstieg vor 5 Tagen, verfallen: Nachkauf, Ursprungstag bleibt
    vor5 = str((mitte - pd.Timedelta(days=5)).date())
    v, z = technikbuch("momentum", "momentum", mitte, teil, ok, {}, {}, 10_000.0, {}, {**pm, "einstiege_zulaessig": {"A.DE": vor5}},
                       k, 0.02, GEB, nachkauf={"A.DE"})
    assert [x.vorschlag.ticker for x in v] == ["A.DE"] and z["einstiege_zulaessig"] == {"A.DE": vor5}
    # älter als das Nachkauf-Fenster: kein Nachkauf mehr
    alt = str((mitte - pd.Timedelta(days=46)).date())
    v, z = technikbuch("momentum", "momentum", mitte, teil, ok, {}, {}, 10_000.0, {}, {**pm, "einstiege_zulaessig": {"A.DE": alt}},
                       k, 0.02, GEB, nachkauf={"A.DE"})
    assert v == [] and z["einstiege_zulaessig"] == {}


def test_einstieg_der_strategie_wird_als_zulaessig_vermerkt_und_bei_bestand_geloescht():
    k = lade_konfiguration("technik")
    kurse = _momentum_kurse()
    tag = kurse["A.DE"].index[-2]
    teil = {t: d.loc[:tag] for t, d in kurse.items()}
    v, z = technikbuch("momentum", "momentum", tag, teil, {"A.DE": float(teil["A.DE"]["close"].iloc[-1])}, {}, {}, 10_000.0, {}, {}, k, 0.02, GEB)
    assert [x.vorschlag.ticker for x in v] == ["A.DE"] and z["einstiege_zulaessig"] == {"A.DE": str(tag.date())}
    tag2 = kurse["A.DE"].index[-1]
    _, z2 = technikbuch("momentum", "momentum", tag2, kurse, {"A.DE": float(kurse["A.DE"]["close"].iloc[-1])}, {}, {}, 5_000.0,
                        {"A.DE": v[0].vorschlag.stueck}, z, k, 0.02, GEB)
    assert z2["einstiege_zulaessig"] == {}


def test_hatte_bestand(tmp_path):
    j = Journal(tmp_path / "j.sqlite")
    assert not j.hatte_bestand("momentum")
    j.ausfuehrung("x1", "momentum:a", "A.DE", 1, 2, 10.0, 1.25, "2026-11-03T09:00")
    j.ausfuehrung("x2", "momentum:b", "A.DE", -1, 2, 10.0, 1.25, "2026-11-04T09:00")
    assert j.hatte_bestand("momentum") and not j.bestand("momentum") and not j.hatte_bestand("crossover")
    j.schliessen()
