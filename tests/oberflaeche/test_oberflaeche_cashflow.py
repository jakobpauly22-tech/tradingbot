"""Cashflow-Anzeige: reine Anzeige, ohne Ablage voll nutzbar, gleiche Branchengruppe wie bisher, einheitliche Zahlen."""
import copy
import json
import subprocess
import sys
from datetime import date

import pandas as pd
import pytest

from test_ansicht import betrieb, erg_mit, journal, vorschlag  # noqa: F401
from tradingbot.engines.fundamental.gesamtscore import vergleichsgruppe
from tradingbot.konfiguration import lade_konfiguration
from tradingbot.oberflaeche import cashflow as an, cashflow_rechnen as cr, daten, vorschlaege as vs

B = lade_konfiguration("cashflow")


def ablage(**firma):
    f = {"fcf": [2.4e9, 2.1e9, -5e8], "fcf_grund": None, "fcf_yield": 0.034, "fcf_margin": -0.022, "roic": 0.1, "gross_profitability": None, "aktienverguetung_anteil": 0.05,
         "kurs": 210.5, "kursdatum": "2026-12-07", "abschluss": "2025-12-31", "gruppe": "SIC 73"}
    return {"version": cr.VERSION, "stichtag": "2026-12-07", "firmen": {"MSFT": {**f, **firma}}, "mediane": {"SIC 73": {"fcf_yield": {"median": 0.03, "n": 9}}}}


def test_block_einer_firma():
    x = an.firma(ablage(), "MSFT")
    z = {a: (w, m, n) for a, w, m, n in x["zeilen"]}
    assert x["satz"] == "Schätzung, zählt nicht für die Auswahl." and x["stand"] == "Abschluss bis 31. Dez. 2025. Kurs vom 7. Dez. 2026: 210,50 $."
    assert z["Free Cash Flow"] == ("2,4 Mrd. $", "", "Jahr davor 2,1 Mrd. $, zwei Jahre davor −500 Mio. $")
    assert z["FCF Yield"][:2] == ("3,4 %", "3,0 %") and z["FCF Margin"][:2] == ("−2,2 %", "–") and z["Gross Profitability"][0] == "–"
    assert x["hinweise"] == [] and set(z) <= set(an.ERKLAERUNGEN)


def test_hinweise_und_grobe_angaben():
    assert "20 %" in an.firma(ablage(aktienverguetung_anteil=0.20), "MSFT")["hinweise"][0] and not an.firma(ablage(aktienverguetung_anteil=0.199), "MSFT")["hinweise"]
    assert ["ROIC", "über 100 %", "–", ""] in an.firma(ablage(roic=12.9), "MSFT")["zeilen"]
    x = an.firma(ablage(fcf=[None] * 3, fcf_grund="Investitionen nicht gemeldet", fcf_yield=None, fcf_margin=None, aktienverguetung_anteil=None), "MSFT")
    assert x["zeilen"][0] == ["Free Cash Flow", "–", "", ""] and "Investitionen" in x["hinweise"][0]
    a = ablage()
    a["firmen"]["RSG"] = a["firmen"]["MSFT"]
    assert "Umsatz ist hier zu hoch" in an.firma(a, "RSG")["hinweise"][0]
    a["firmen"]["NTAP"] = a["firmen"]["MSFT"]
    assert "FCF Margin ist dadurch zu hoch" in an.firma(a, "NTAP")["hinweise"][0]


def test_ohne_ablage_oder_firma_nur_ein_satz(tmp_path):
    p = tmp_path / "x.json"
    assert an.laden(p) is None
    for inhalt in ("{kaputt", "[]", json.dumps({"version": 99, "firmen": {}})):
        p.write_text(inhalt, encoding="utf-8")
        assert an.laden(p) is None
    cr.ablegen(ablage(), p)
    assert an.laden(p) == ablage() and [x.name for x in tmp_path.iterdir()] == ["x.json"]
    assert an.firma(None, "MSFT")["fehlt"] == an.NICHT_DA and an.firma(ablage(), "KO")["fehlt"] == an.KEINE_FIRMA


def test_vorschlaege_und_ergebnis_sind_mit_und_ohne_anzeige_gleich(journal):  # noqa: F811
    e = erg_mit([vorschlag(1, "fundamental_a", "MSFT"), vorschlag(2, "crossover", "EUNK.DE")])
    vorher = copy.deepcopy([(vars(bv), vars(u)) for bv, u in e.vorschlaege])
    ohne, mit = (vs.vorschlaege(e, journal, betrieb(), probe=False, heute=date(2026, 12, 23), einsprueche={}, cashflow=c) for c in (None, ablage()))
    assert [v.pop("cashflow") for v in ohne] == [{"satz": an.SATZ, "fehlt": an.NICHT_DA}, None]
    assert mit[0].pop("cashflow")["zeilen"] and mit[1].pop("cashflow") is None
    assert ohne == mit and str([(vars(bv), vars(u)) for bv, u in e.vorschlaege]) == str(vorher)


def test_tageslauf_auswahl_risk_manager_und_bisherige_oberflaeche_laden_die_anzeige_nie():
    code = ("import sys, tradingbot.betrieb.tageslauf, tradingbot.betrieb.buecher, tradingbot.betrieb.ansicht, tradingbot.betrieb.oberflaeche_neu, "
            "tradingbot.risiko.manager, tradingbot.engines.fundamental.aktuell, tradingbot.engines.fundamental.schatten; "
            "print([m for m in sys.modules if 'cashflow' in m or m.endswith('.dcf') or m.startswith('tradingbot.oberflaeche')])")
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", code], capture_output=True, text=True, timeout=120, check=True)
    assert r.stdout.strip() == "[]"


def test_branchengruppe_und_median_wie_bisher():
    sic = [7372] * 5 + [7373, 2000, 2011, 3570]
    liste = pd.DataFrame({"symbol": [f"F{i}" for i in range(9)], "sic": sic})
    liste["gruppe"] = vergleichsgruppe(liste["sic"])
    assert [cr.gruppe(s, set(liste["gruppe"])) for s in sic] == list(liste["gruppe"])
    w = pd.DataFrame({"gruppe": liste["gruppe"], "fcf_yield": [1, 2, 3, 4, 100, None, 1, 2, 3], "fcf_margin": None, "gross_profitability": None, "roic": None})
    m = cr.mediane(w, 5)
    assert m["SIC 73"]["fcf_yield"] == {"median": 3.0, "n": 5} and m["Division D"]["fcf_yield"] == {"median": None, "n": 3}
    assert cr.stichtag_mit_kursen(pd.Series(pd.to_datetime(["2026-12-21"] * 5 + ["2026-12-07"] * 90 + ["2024-01-01"] * 5)), 0.95) == pd.Timestamp("2026-12-07")


def test_rechnen_ueberspringt_veraltete_und_kennt_kein_nan():
    bew = pd.DataFrame({"firma": [1, 2], "symbol": ["A", "B"], "sic": [7372, 7372], "marktwert_usd": [float("nan"), 1e9], "schluss_usd": [10.0, 5.0], "kursdatum": pd.Timestamp("2026-12-07")})
    t = pd.DataFrame([{"operativer_cashflow": 10.0, "umsatz": 100.0}], index=[pd.Timestamp("2025-12-31")])
    x = cr.rechnen(bew, bew.assign(gruppe="SIC 73"), lambda f: (t, {"veraltet": f == 2, "ende_t": t.index[0]}), B, "2026-12-07")
    assert list(x["firmen"]) == ["A"] and x["firmen"]["A"]["marktwert"] is None and x["firmen"]["A"]["fcf_grund"] == "Investitionen nicht gemeldet"
    json.dumps(x, allow_nan=False)


@pytest.mark.parametrize("alt, neu", [
    ("0.81", "0,81"), ("-2,2%", "−2,2 %"), ("Gesamtscore 0.81 (Qualität -0.90).", "Gesamtscore 0,81 (Qualität −0,90)."), ("1,234.50 USD", "1.234,50 USD"),
    ("Stand 23.12.2026, 1.250 € und 3.200,0 Mrd.", "Stand 23.12.2026, 1.250 € und 3.200,0 Mrd."), ("bis 04.01.27 um 22.12. 18:30", "bis 04.01.27 um 22.12. 18:30"),
    ("8-K, 2026-12-23, SIC 28", "8-K, 2026-12-23, SIC 28"), ("Beneish -2,41 (Grenze −1,78)", "Beneish −2,41 (Grenze −1,78)"), ("5 %", "5 %")])
def test_einheitliche_zahlen(alt, neu):
    assert daten.einheitlich(alt) == neu and daten.einheitlich([alt, {"a": alt}]) == [neu, {"a": neu}]


def dcf_werte(**w):
    return {"grund": None, "vorsichtig": 150.4, "mittel": 201.6, "optimistisch": 290.0, "implied": 0.084, "implied_ausserhalb": "", "diskontsatz": 0.0912, "beta": 1.02,
            "rf": 0.0402, "wachstum": 0.061, "umsatzwachstum": 0.061, "umsatz_jahre": 5, "fcf_start": 2.2e9, **w}


def test_dcf_mit_spanne_kursdatum_annahmen_und_warnung():
    d = an.firma(ablage(dcf=dcf_werte()), "MSFT")["dcf"]
    assert [x[:2] for x in d["werte"]] == [["Vorsichtig", "150 $"], ["Mittel", "202 $"], ["Optimistisch", "290 $"], ["Kurs vom 7. Dez. 2026", "210,50 $"], ["Implied Growth", "etwa 8 %"]]
    assert d["werte"][4][2] == "Umsatz zuletzt +6,1 % im Jahr" and d["satz"] == an.EMPFINDLICH
    a = dict(d["annahmen"])
    assert set(a) == {"Cost of Equity", "Startwert", "Wachstum", "Spanne", "Schulden"}
    assert a["Cost of Equity"] == "9,1 % = 10-jährige US-Rendite 4,0 % + Beta 1,02 × 5 % Risikoprämie" and "6,1 % in Jahr 1 bis 5, fällt bis Jahr 10 auf 2 %" in a["Wachstum"]


@pytest.mark.parametrize("ausserhalb, text", [("ueber", "über 30 %"), ("unter", "unter −10 %")])
def test_implied_growth_ausserhalb_ohne_genaue_zahl(ausserhalb, text):
    d = an.firma(ablage(dcf=dcf_werte(implied=None, implied_ausserhalb=ausserhalb)), "MSFT")["dcf"]
    assert d["werte"][4][1] == text


def test_ohne_dcf_nur_ein_satz_je_grund():
    from tradingbot.engines.fundamental import dcf

    gruende = {dcf.FCF_FEHLT, dcf.FCF_NEGATIV, dcf.FCF_SCHWANKT, dcf.UMSATZ_FEHLT, dcf.MARKTWERT_FEHLT, dcf.BETA_FEHLT, dcf.ZINS_ZU_NAH}
    assert gruende == set(an.DCF_GRUENDE)
    for g in gruende:
        assert an.firma(ablage(dcf={"grund": g}), "MSFT")["dcf"] == {"grund": an.DCF_GRUENDE[g]}
    assert an.firma(ablage(), "MSFT")["dcf"] is None


def test_ablage_enthaelt_nur_das_beta_und_keine_renditen():
    bew = pd.DataFrame({"firma": [1], "symbol": ["A"], "sic": [7372], "marktwert_usd": [200.0], "schluss_usd": [50.0], "kursdatum": pd.Timestamp("2026-12-07")})
    t = pd.DataFrame([{"operativer_cashflow": 10.0 - i, "PaymentsToAcquirePropertyPlantAndEquipment": 1.0, "umsatz": 100.0 - i} for i in range(4)],
                     index=pd.to_datetime(["2025-12-31", "2024-12-31", "2023-12-31", "2022-12-31"]))
    grund, regeln = lade_konfiguration("fundamental")["dcf"], lade_konfiguration("cashflow_anzeige")["dcf"]
    x = cr.rechnen(bew, bew.assign(gruppe="SIC 73"), lambda f: (t, {"veraltet": False, "ende_t": t.index[0]}), B, "2026-12-07",
                   dcf_fn=lambda z, tt, w: cr.dcf_firma(z, tt, w, 1.0, 0.04, grund, regeln))
    d = x["firmen"]["A"]["dcf"]
    assert d["grund"] is None and d["umsatz_jahre"] == 3 and d["vorsichtig"] < d["mittel"] < d["optimistisch"]
    assert set(d) == set(dcf_werte())
    json.dumps(x, allow_nan=False)
