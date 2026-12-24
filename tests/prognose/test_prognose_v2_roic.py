"""Zählung der ROIC-Abdeckung für Version 2: nur künstliche Zahlen (docs/PROGNOSE.md, E3)."""
import pandas as pd
import pytest

from tradingbot.prognose import v2_roic as z

AKTUELL = {"veraltet": False}


def _t(**werte):
    return pd.DataFrame([{"operatives_ergebnis": 10.0, "eigenkapital": 50.0, "langfristige_finanzschulden": 20.0, "zahlungsmittel": 5.0, **werte}])


@pytest.mark.parametrize("werte, erwartet", [
    ({}, z.BERECHENBAR),
    ({"operatives_ergebnis": -10.0}, z.BERECHENBAR),                    # Verlust ist ein gültiger Wert
    ({"zahlungsmittel": 70.0}, z.KAPITAL),                              # genau 0
    ({"eigenkapital": -30.0}, z.KAPITAL),
    ({"langfristige_finanzschulden": None}, z.FEHLT),
    ({"operatives_ergebnis": None, "eigenkapital": -30.0}, z.FEHLT),    # fehlende Angabe geht vor
])
def test_lage_trennt_kapital_und_fehlende_angabe(werte, erwartet):
    assert z.lage(_t(**werte), AKTUELL, 0.21) == erwartet


def test_ohne_aktuellen_abschluss():
    assert z.lage(_t(), {"veraltet": True}, 0.21) == z.KEIN_ABSCHLUSS
    assert z.lage(pd.DataFrame(), {"veraltet": True}, 0.21) == z.KEIN_ABSCHLUSS


def test_quote_je_stichtag_nenner_alle_firmen():
    e = pd.DataFrame({"stichtag": ["a", "a", "a", "a", "b"], "lage": [z.BERECHENBAR, z.KAPITAL, z.FEHLT, z.BERECHENBAR, z.KEIN_ABSCHLUSS]})
    assert z.quoten(e).to_dict() == {"a": 0.5, "b": 0.0}
