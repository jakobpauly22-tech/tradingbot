"""Anzeige der Fundamental-Vorschläge: Zielwerte stimmen mit Konfiguration, Rechenkern und Ampel überein."""
import sys

import pandas as pd
import pytest

from tradingbot.betrieb.buecher import kennzahlen_fundamental
from tradingbot.engines.fundamental.filter import anwenden
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration
from tradingbot.oberflaeche import fundamental as fu

KONFIG = lade_konfiguration("fundamental")
Z = {"gesamt": 0.8, "qualitaet": 0.9, "bewertung": 0.7, "accruals": -0.03, "ep": 0.04, "ebit_ev": 0.05, "marktwert_usd": 1e11, "sic": 7372,
     "piotroski_filter": 7.0, "altman": 3.0, "altman_variante": "Z''", "altman_zone": "sicher", "beneish": -2.4}


def daten(variante="A", **werte):
    return kennzahlen_fundamental({**Z, **werte}, pd.Series({"accruals": 0.0, "ep": 0.05, "ebit_ev": 0.04}), variante, 3)


def filterzeilen(**werte):
    d = daten(**werte)
    return {z[0]: z for z in (fu.filterzeile(n, t, f, d["sic"]) for n, (t, f) in d["filter"].items())}


@pytest.mark.parametrize("variante", ["A", "B"])
def test_jede_bezeichnung_des_bots_ist_uebersetzt_und_erklaert(variante):
    """Fällt auf, wenn kennzahlen_fundamental eine neue oder umbenannte Kennzahl liefert."""
    namen = [k[0] for k in daten(variante)["kennzahlen"]]
    assert not [n for n in namen if n not in fu.KENNZAHLEN]
    texte = fu.erklaerungen()
    assert all(fu.kennzahlzeile(n, "1", "", "")[0] in texte for n in namen) and "Industry Median" in texte
    assert fu.kennzahlzeile("Neue Zahl", "1", "2", "gut") == ["Neue Zahl", "1", "2", "gut", ""]
    assert all(s in texte for _, _, _, s, _ in filterzeilen().values())


def test_piotroski_grenzen_wie_ampel_und_filter():
    farben = {p: filterzeilen(piotroski_filter=float(p))["Piotroski F-Score"][2] for p in range(10)}
    assert [farben[p] for p in (3, 4, fu.PIOTROSKI_GUT_AB - 1, fu.PIOTROSKI_GUT_AB)] == ["rot", "gelb", "gelb", "gruen"]
    assert int(KONFIG["filter"]["piotroski_min"]) == 4
    text = fu.erklaerungen()["Piotroski F-Score"]
    assert "7 bis 9 ist gut" in text and "4 bis 6 ist mittel" in text and "Bis 3 schließt" in text
    assert filterzeilen()["Piotroski F-Score"][1::3] == ["7 von 9", "gut ab 7"]


def test_altman_nur_die_genutzte_variante_und_ausschluss_wie_im_filter():
    texte = fu.erklaerungen()
    assert "2,99" in texte["Altman Z"] and "1,81" in texte["Altman Z"] and "2,60" not in texte["Altman Z"]
    assert "2,60" in texte["Altman Z''"] and "1,10" in texte["Altman Z''"] and "2,99" not in texte["Altman Z''"]
    assert filterzeilen()["Altman Z-Score"][3:] == ["Altman Z''", "sicher über 2,60"]
    assert filterzeilen(altman_variante="Z")["Altman Z-Score"][3:] == ["Altman Z", "sicher über 2,99"]
    versorger = filterzeilen(sic=4911, altman=0.5, altman_zone="gefahr")["Altman Z-Score"]
    assert versorger[1:3] == ["Versorger, wird nicht geprüft", "grau"] and versorger[4] == ""

    def raus(sic, cfo, f=8):
        return anwenden(sic=sic, piotroski={"wert": f}, altman={"wert": 0.5, "zone": "gefahr"}, beneish={"wert": None}, cfo_t=cfo, konfig=KONFIG).ausgeschlossen
    assert raus(2000, 1.0) and not raus(7372, 1.0) and raus(7372, -1.0) and raus(7372, 1.0, 3) and not raus(4911, -1.0)


def test_beneish_grenze_und_wirkung():
    grenze = float(KONFIG["filter"]["beneish_max"])
    assert filterzeilen(beneish=grenze)["Beneish M-Score"][2] == "gruen" and filterzeilen(beneish=grenze + 0.01)["Beneish M-Score"][2] == "rot"
    assert filterzeilen()["Beneish M-Score"][1::3] == ["−2,40", "unauffällig bis −1,78"]
    e = anwenden(sic=7372, piotroski={"wert": 8}, altman=None, beneish={"wert": grenze + 0.01}, cfo_t=1.0, konfig=KONFIG)
    assert e.ausgeschlossen and "Fundamental-Bücher aus" in fu.erklaerungen()["Beneish M-Score"]
    assert "beneish" in lade_konfiguration("risiko")["fundamental_veto"]["warnhinweis"]


def test_nicht_berechenbar():
    z = filterzeilen(piotroski_filter=None, altman=None, altman_zone=None, beneish=None)
    assert [x[1] for x in z.values()] == ["nicht berechenbar"] * 3 and [x[2] for x in z.values()] == ["grau"] * 3
    assert "nicht aus" in fu.erklaerungen()["nicht berechenbar"]
    e = anwenden(sic=7372, piotroski={"wert": None}, altman=None, beneish={"wert": None}, cfo_t=None, konfig=KONFIG)
    assert not e.ausgeschlossen


def test_vorschau_zeigt_nur_echte_kennzahlen_und_alle_ampelfarben():
    sys.path.insert(0, str(PROJEKT_WURZEL / "tools"))
    import oberflaeche_vorschau as ov

    farben, werte = set(), []
    for buch, _, _, _, rang, z, med, _ in ov.FUNDAMENTAL:
        d = kennzahlen_fundamental(z, pd.Series(med), "B" if buch == "fundamental_b" else "A", rang)
        assert not [k[0] for k in d["kennzahlen"] if k[0] not in fu.KENNZAHLEN]
        zeilen = [fu.filterzeile(n, t, f, d["sic"]) for n, (t, f) in d["filter"].items()]
        farben |= {x[2] for x in zeilen}
        werte += [x[1] for x in zeilen]
        ausschluss = anwenden(sic=z["sic"], piotroski={"wert": z["piotroski_filter"]}, altman={"wert": z["altman"], "zone": z["altman_zone"]},
                              beneish={"wert": z["beneish"]}, cfo_t=1.0, konfig=KONFIG).ausgeschlossen
        assert not ausschluss                  # ein vorgeschlagener Kauf darf durch keinen Filter fallen
    assert farben == {"gruen", "gelb", "rot", "grau"} and "nicht berechenbar" in werte
