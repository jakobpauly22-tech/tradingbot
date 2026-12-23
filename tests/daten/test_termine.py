"""Amtliche Termine 2027: Aufbau, Dubletten, Handelstage, noch ohne Wirkung im Bot."""
import copy
from collections import Counter
from datetime import date, timezone

import pytest

from tradingbot.daten import termine as tm
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration

KONFIG = lade_konfiguration("termine_2027")


@pytest.fixture
def k():
    return copy.deepcopy(KONFIG)


def test_liste_ist_fehlerfrei_und_vollstaendig():
    assert tm.pruefe(KONFIG) == ([], [])
    assert {n: len(r["termine"]) for n, r in KONFIG["reihen"].items()} == {
        "fed_zinsentscheid": 8, "ezb_zinsentscheid": 8, "us_arbeitsmarkt": 12, "us_cpi": 12, "us_pce": 12, "us_bip": 12,
        "euro_inflation_schnell": 12, "euro_inflation": 12}
    assert KONFIG["offen"] and all(t.abgerufen == date(2026, 12, 23) for t in tm.termine(KONFIG))


def test_jeder_monat_und_jede_schaetzung_genau_einmal():
    for name in ("us_arbeitsmarkt", "us_cpi", "us_pce", "euro_inflation_schnell", "euro_inflation"):
        assert [t["zeitraum"] for t in KONFIG["reihen"][name]["termine"]] == ["2026-12"] + [f"2027-{m:02d}" for m in range(1, 12)], name
    bip = [(t["zeitraum"], t["schaetzung"]) for t in KONFIG["reihen"]["us_bip"]["termine"]]
    assert bip == [(q, s) for q in ("2026-Q4", "2027-Q1", "2027-Q2", "2027-Q3") for s in ("erste", "zweite", "dritte")]


def test_uhrzeit_mit_zeitzone_und_sommerzeit():
    t = {(x.ereignis, x.datum): x for x in tm.termine(KONFIG)}
    utc = lambda e, *d: t[(e, date(*d))].zeitpunkt.astimezone(timezone.utc).strftime("%H:%M")  # noqa: E731
    assert (utc("Zinsentscheid der Fed", 2027, 1, 27), utc("Zinsentscheid der Fed", 2027, 3, 17)) == ("19:00", "18:00")
    assert (utc("Zinsentscheid der EZB", 2027, 3, 18), utc("Zinsentscheid der EZB", 2027, 4, 29)) == ("13:15", "12:15")
    assert t[("Inflation im Euroraum, Schnellschätzung", date(2027, 1, 6))].zeitpunkt is None


def aendern(reihe, i, **w):
    return lambda k: k["reihen"][reihe]["termine"][i].update(w)


@pytest.mark.parametrize("f, text", [
    (lambda k: k["reihen"]["us_cpi"]["termine"].append(dict(k["reihen"]["us_cpi"]["termine"][0])), "steht doppelt"),
    (aendern("us_cpi", 1, zeitraum="2026-12"), "Zeitraum 2026-12 steht doppelt"),
    (aendern("us_cpi", 1, zeitraum="Januar"), "unlesbar"),
    (aendern("us_cpi", 0, datum=date(2027, 1, 16)), "am Wochenende"),
    (aendern("us_cpi", 0, datum=date(2026, 12, 15)), "liegt nicht in 2027"),
    (lambda k: k["reihen"]["us_cpi"].update(uhrzeit=None), "Uhrzeit und Beleg"),
    (lambda k: k["reihen"]["euro_inflation"].update(uhrzeit="11:00"), "Uhrzeit und Beleg"),
    (lambda k: k["reihen"]["us_cpi"].update(region="Mond"), "unbekannte Region"),
    (lambda k: k["reihen"]["us_cpi"].update(quelle="blog"), "Quelle fehlt")])
def test_fehler_fallen_auf(k, f, text):
    f(k)
    assert any(text in x for x in tm.pruefe(k)[0])


@pytest.mark.parametrize("reihe, tag", [("us_arbeitsmarkt", date(2027, 3, 26)), ("euro_inflation", date(2027, 3, 29))])
def test_feiertag_ist_nur_ein_hinweis(k, reihe, tag):
    k["reihen"][reihe]["termine"][2]["datum"] = tag             # Karfreitag (NYSE) und Ostermontag (Xetra)
    fehler, hinweise = tm.pruefe(k)
    assert fehler == [] and len(hinweise) == 1 and "kein Handelstag" in hinweise[0]


def test_verschiedene_ereignisse_am_selben_tag_sind_keine_dublette():
    assert max(Counter(t.datum for t in tm.termine(KONFIG)).values()) >= 2 and tm.pruefe(KONFIG)[0] == []


def test_noch_ohne_wirkung_im_bot():
    nutzer = [p for o in ("src", "tools") for p in (PROJEKT_WURZEL / o).rglob("*.py")
              if p.name != "termine.py" and any(x in p.read_text(encoding="utf-8") for x in ("termine_2027", "daten.termine", "daten import termine"))]
    assert nutzer == []


def test_aufruf(capsys):
    assert tm.main([]) == 0
    aus = capsys.readouterr().out
    assert "88 Termine, 0 nicht an einem Handelstag" in aus and "offen: Eurostat nennt keine Uhrzeit" in aus
