"""Datenkorrektur Bewertung (Plan freigegeben von Jakob 18.12.2026, config `bewertung_korrektur`).

Grundlage: docs/berichte/2026-12-17_diagnose_vollstaendigkeit.md. Geprüft werden die fünf Teile (Schulden, Zinsaufwand,
Zinssaldo, Ergebnis vor Steuern, Jahreswerte nur aus Jahresformularen) und der Datumsschalter. Ohne `korrektur` bleibt
alles wie bisher.
"""
import tempfile
from pathlib import Path

import pandas as pd
import pytest

from tradingbot.backtest.tresor import betriebsmodus
from tradingbot.daten.sec import erstmeldungen
from tradingbot.engines.fundamental.aktienzahl import bewertung_korrektur_aktiv
from tradingbot.engines.fundamental.kennzahlen import (abschluesse_am, definitionen_mit_korrektur, ist_jahreswert_formular,
                                                       jahreswerte_firma)
from tradingbot.engines.fundamental.multiples import multiples
from tradingbot.konfiguration import lade_konfiguration

KONFIG = lade_konfiguration("fundamental")
K = KONFIG["kennzahlen"]
KORR = KONFIG["bewertung_korrektur"]
ENDE, VJ = "2025-12-31", "2024-12-31"
STICHTAG = "2026-11-18"


def _dauer(konzept, wert, ende=ENDE, start=None, form="10-K", filed="2026-02-20", fp="FY", accn="k25"):
    start = start or str(pd.Timestamp(ende) - pd.Timedelta(days=364))[:10]
    return {"taxonomie": "us-gaap", "konzept": konzept, "einheit": "USD", "start": pd.Timestamp(start), "ende": pd.Timestamp(ende),
            "wert": float(wert), "filed": pd.Timestamp(filed), "form": form, "fp": fp, "accn": accn}


def _bilanz(konzept, wert, ende=ENDE, form="10-K", filed="2026-02-20", fp="FY", accn="k25"):
    return {**_dauer(konzept, wert, ende, form=form, filed=filed, fp=fp, accn=accn), "start": pd.NaT}


def _firma(*zusatz, basis=True):
    f = []
    if basis:
        f += [_dauer("Revenues", 1000), _dauer("NetIncomeLoss", 100), _dauer("NetCashProvidedByUsedInOperatingActivities", 150),
              _bilanz("Assets", 2000), _bilanz("CashAndCashEquivalentsAtCarryingValue", 50)]
    f += list(zusatz)
    return erstmeldungen(pd.DataFrame(f))


def _t(erst, korrektur=True, stichtag=STICHTAG):
    werte = jahreswerte_firma(erst, K, korrektur=KORR if korrektur else None)
    return abschluesse_am(werte, stichtag, korrektur=korrektur)


@pytest.fixture(autouse=True)
def betrieb():
    with betriebsmodus("Test Datenkorrektur Bewertung", protokoll=Path(tempfile.mkdtemp()) / "freigaben.log"):
        yield


# --- 1. Schulden -----------------------------------------------------------------------------------------------------
def test_schulden_neuer_begriff_ko_muster():
    """KO: nur LongTermDebtAndCapitalLeaseObligations → bisher 0, jetzt der gemeldete Wert."""
    erst = _firma(_bilanz("LongTermDebtAndCapitalLeaseObligations", 420), _bilanz("LongTermDebtAndCapitalLeaseObligationsCurrent", 18))
    assert _t(erst, korrektur=False)[0]["langfristige_finanzschulden"].iloc[0] == 0
    t, info = _t(erst)
    assert t["langfristige_finanzschulden"].iloc[0] == 420
    assert f"langfristige_finanzschulden@{ENDE}" not in info["abgeleitet"]


def test_schulden_rangfolge_bisherige_begriffe_vorn():
    erst = _firma(_bilanz("LongTermDebtNoncurrent", 300), _bilanz("LongTermDebtAndCapitalLeaseObligations", 320),
                  _bilanz("ConvertibleLongTermNotesPayable", 50))
    assert _t(erst)[0]["langfristige_finanzschulden"].iloc[0] == 300


def test_schulden_rangfolge_innerhalb_der_neuen_begriffe():
    erst = _firma(_bilanz("SeniorLongTermNotes", 70), _bilanz("LongTermNotesPayable", 80))
    assert _t(erst)[0]["langfristige_finanzschulden"].iloc[0] == 80


def test_schulden_nur_ausserhalb_der_rangfolge_gilt_fehlt():
    """AES/F-Muster: nur Leasing oder kurzfristige Schulden gemeldet → fehlt, kein EV, kein EBIT/EV."""
    erst = _firma(_bilanz("FinanceLeaseLiabilityNoncurrent", 714), _dauer("OperatingIncomeLoss", 120))
    t, info = _t(erst)
    assert pd.isna(t["langfristige_finanzschulden"].iloc[0])
    m = multiples(t, 1000.0)
    assert m["ev"] is None and m["ebit_ev"] is None and m["ep"] == pytest.approx(0.1)


def test_schulden_kurzfristiger_begriff_zaehlt_als_gemeldet():
    erst = _firma(_bilanz("DebtCurrent", 30))
    assert pd.isna(_t(erst)[0]["langfristige_finanzschulden"].iloc[0])


def test_schulden_kein_begriff_gilt_null():
    """ANET-Muster: kein Schuldenbegriff im Jahr t → 0 (abgeleitet, markiert)."""
    t, info = _t(_firma())
    assert t["langfristige_finanzschulden"].iloc[0] == 0
    assert f"langfristige_finanzschulden@{ENDE}" in info["abgeleitet"]


def test_schulden_begriff_mit_null_gilt_nicht_als_gemeldet():
    """Ein Begriff mit Wert 0 (z. B. ConvertibleNotesPayableCurrent = 0) meldet keine Schulden."""
    t, _ = _t(_firma(_bilanz("ConvertibleNotesPayableCurrent", 0), _bilanz("LongTermDebtCurrent", 0)))
    assert t["langfristige_finanzschulden"].iloc[0] == 0


def test_schulden_ausdrueckliche_null_der_rangfolge_bleibt_null():
    """OKTA-Muster: ConvertibleDebtNoncurrent = 0 gemeldet, daneben kurzfristige Wandelanleihe → 0 (nicht abgeleitet)."""
    t, info = _t(_firma(_bilanz("ConvertibleDebtNoncurrent", 0), _bilanz("ConvertibleDebtCurrent", 350)))
    assert t["langfristige_finanzschulden"].iloc[0] == 0
    assert f"langfristige_finanzschulden@{ENDE}" not in info["abgeleitet"]


def test_schulden_gemeldet_point_in_time():
    """Ein Schuldenbegriff aus einer späteren Einreichung wirkt erst ab deren Bekanntwerden."""
    erst = _firma(_bilanz("DebtCurrent", 30, filed="2026-08-01", form="10-K/A", accn="a25"))
    assert _t(erst, stichtag="2026-05-01")[0]["langfristige_finanzschulden"].iloc[0] == 0
    assert pd.isna(_t(erst, stichtag=STICHTAG)[0]["langfristige_finanzschulden"].iloc[0])


def test_schulden_je_jahr_getrennt():
    erst = _firma(_dauer("Revenues", 900, ende=VJ, filed="2025-02-20", accn="k24"),
                  _bilanz("Assets", 1900, ende=VJ, filed="2025-02-20", accn="k24"),
                  _bilanz("DebtCurrent", 30, ende=VJ, filed="2025-02-20", accn="k24"))
    t, _ = _t(erst)
    assert t["langfristige_finanzschulden"].iloc[0] == 0 and pd.isna(t["langfristige_finanzschulden"].iloc[1])


# --- 2. Zinsaufwand --------------------------------------------------------------------------------------------------
def test_zinsaufwand_neue_begriffe_cop_reihenfolge():
    """COP: InterestAndDebtExpense (GuV, 855) vor InterestExpenseDebt (vor Aktivierung, 1.176)."""
    erst = _firma(_dauer("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest", 12656),
                  _dauer("InterestAndDebtExpense", 855), _dauer("InterestExpenseDebt", 1176))
    assert pd.isna(_t(erst, korrektur=False)[0]["operatives_ergebnis"].iloc[0])
    t, info = _t(erst)
    assert t["zinsaufwand"].iloc[0] == 855 and t["operatives_ergebnis"].iloc[0] == 13511
    assert info["naeherung"] == []


def test_zinsaufwand_operating():
    erst = _firma(_dauer("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest", 100),
                  _dauer("InterestExpenseOperating", 7))
    assert _t(erst)[0]["operatives_ergebnis"].iloc[0] == 107


# --- 3. Zinssaldo ----------------------------------------------------------------------------------------------------
def test_zinssaldo_negativ_ist_aufwand():
    erst = _firma(_dauer("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest", 100),
                  _dauer("InterestIncomeExpenseNonoperatingNet", -12))
    t, info = _t(erst)
    assert t["operatives_ergebnis"].iloc[0] == 112
    assert f"ebit_zinssaldo@{ENDE}" in info["naeherung"]


def test_zinssaldo_positiv_mindert_ebit():
    erst = _firma(_dauer("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest", 100),
                  _dauer("InterestIncomeExpenseNet", 5))
    assert _t(erst)[0]["operatives_ergebnis"].iloc[0] == 95


def test_zinssaldo_nur_ohne_zinsaufwand():
    erst = _firma(_dauer("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest", 100),
                  _dauer("InterestExpense", 10), _dauer("InterestIncomeExpenseNet", -4))
    t, info = _t(erst)
    assert t["operatives_ergebnis"].iloc[0] == 110 and info["naeherung"] == []


def test_operating_income_hat_vorrang():
    erst = _firma(_dauer("OperatingIncomeLoss", 130),
                  _dauer("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest", 100),
                  _dauer("InterestIncomeExpenseNet", -12))
    t, info = _t(erst)
    assert t["operatives_ergebnis"].iloc[0] == 130 and info["naeherung"] == []


# --- 4. Ergebnis vor Steuern -----------------------------------------------------------------------------------------
def test_ergebnis_vor_steuern_aus_jahresueberschuss_nvr_probe():
    """NVR-Probe aus der Diagnose: 1.340 + 422 = 1.762; mit Zinsaufwand vollständiges EBIT."""
    erst = _firma(_dauer("NetIncomeLoss", 1340, accn="k25b"), _dauer("IncomeTaxExpenseBenefit", 422), _dauer("InterestExpense", 10),
                  basis=False)
    erst = pd.concat([erst, _firma()[lambda e: e["konzept"] != "NetIncomeLoss"]], ignore_index=True)
    t, info = _t(erstmeldungen(erst.drop(columns="verfuegbar_ab")))
    assert t["ergebnis_vor_steuern"].iloc[0] == 1762 and t["operatives_ergebnis"].iloc[0] == 1772
    assert f"ergebnis_vor_steuern_aus_jahresueberschuss@{ENDE}" in info["naeherung"]


def test_ergebnis_vor_steuern_abgeleitet_ohne_wirkung_aufs_ebit_nicht_gekennzeichnet():
    """MCD-Muster: EBIT aus OperatingIncomeLoss; die Ableitung des Ergebnisses vor Steuern ist dann keine EBIT-Näherung."""
    t, info = _t(_firma(_dauer("OperatingIncomeLoss", 130), _dauer("IncomeTaxExpenseBenefit", 20)))
    assert t["operatives_ergebnis"].iloc[0] == 130 and t["ergebnis_vor_steuern"].iloc[0] == 120
    assert info["naeherung"] == []


def test_ergebnis_vor_steuern_gemeldet_hat_vorrang():
    erst = _firma(_dauer("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest", 140),
                  _dauer("IncomeTaxExpenseBenefit", 30))
    t, info = _t(erst)
    assert t["ergebnis_vor_steuern"].iloc[0] == 140 and info["naeherung"] == []


# --- 5. Jahreswerte nur aus Jahresformularen (AMZN) ----------------------------------------------------------------
def _amzn():
    """AMZN-Muster: 10-K für 2025, danach 10-Q mit 12-Monats-Werten bis 30.09.2026 (Free-Cashflow-Tabelle)."""
    return _firma(_dauer("OperatingIncomeLoss", 80),
                  _dauer("NetIncomeLoss", 135, ende="2026-09-30", form="10-Q", fp="Q3", filed="2026-10-30", accn="q3"),
                  _dauer("NetCashProvidedByUsedInOperatingActivities", 168, ende="2026-09-30", form="10-Q", fp="Q3",
                         filed="2026-10-30", accn="q3"),
                  _bilanz("Assets", 2500, ende="2026-09-30", form="10-Q", fp="Q3", filed="2026-10-30", accn="q3"))


def test_amzn_bisher_rumpfjahr_aus_10q():
    t, info = _t(_amzn(), korrektur=False)
    assert info["ende_t"] == pd.Timestamp("2026-09-30") and pd.isna(t["operatives_ergebnis"].iloc[0])


def test_amzn_jahr_t_aus_dem_10k():
    t, info = _t(_amzn())
    assert info["ende_t"] == pd.Timestamp(ENDE)
    assert t["operatives_ergebnis"].iloc[0] == 80 and t["jahresueberschuss"].iloc[0] == 100
    assert pd.Timestamp("2026-09-30") not in t.index


def test_8k_mit_fy_und_10k_a_bleiben():
    erst = _firma(_dauer("NetIncomeLoss", 90, ende="2026-06-30", form="8-K", fp="FY", filed="2026-07-20", accn="e"),
                  _dauer("Revenues", 950, ende="2026-06-30", form="10-K/A", fp="Q4", filed="2026-09-01", accn="a"))
    werte = jahreswerte_firma(erst, K, korrektur=KORR)
    assert {"jahresueberschuss", "umsatz"} <= set(werte.loc[werte["ende"] == pd.Timestamp("2026-06-30"), "kennzahl"])


def test_maske_jahresformulare():
    form = pd.Series(["10-K", "10-K/A", "10-KT", "20-F/A", "40-F", "10-Q", "10-Q/A", "8-K", "8-K", None])
    fp = pd.Series(["FY", "FY", "FY", "FY", "FY", "Q3", "FY", "FY", "Q1", None])
    assert ist_jahreswert_formular(form, fp, KORR["jahreswert_formulare"]).tolist() == [True] * 5 + [False, True, True, False, False]
    assert ist_jahreswert_formular(form, None, KORR["jahreswert_formulare"]).tolist() == [True] * 5 + [False] * 5


# --- ohne Korrektur unverändert, Definitionen, Schalter -------------------------------------------------------------
def test_ohne_korrektur_wie_bisher():
    erst = _firma(_bilanz("DebtCurrent", 30), _dauer("InterestIncomeExpenseNet", -12),
                  _dauer("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest", 100))
    werte = jahreswerte_firma(erst, K)
    assert "meldet_schulden" not in set(werte["kennzahl"])
    t, info = abschluesse_am(werte, STICHTAG)
    assert t["langfristige_finanzschulden"].iloc[0] == 0 and pd.isna(t["operatives_ergebnis"].iloc[0])
    assert "meldet_schulden" not in t.columns and info["naeherung"] == []


def test_definitionen_bisherige_listen_unveraendert():
    neu = definitionen_mit_korrektur(K, KORR)
    assert neu["zinsaufwand"]["konzepte"][:2] == K["zinsaufwand"]["konzepte"] == ["us-gaap:InterestExpense",
                                                                                   "us-gaap:InterestExpenseNonoperating"]
    assert neu["langfristige_finanzschulden"]["konzepte"][:2] == K["langfristige_finanzschulden"]["konzepte"]
    assert len(K["langfristige_finanzschulden"]["konzepte"]) == 2 and "ertragsteuern" not in K
    assert definitionen_mit_korrektur(K, None) is K


def test_meldet_schulden_umfasst_die_rangfolge():
    rangfolge = definitionen_mit_korrektur(K, KORR)["langfristige_finanzschulden"]["konzepte"]
    assert set(rangfolge) <= set(KORR["meldet_schulden"])


def test_schalter_ab_4_januar_2027():
    assert not bewertung_korrektur_aktiv("2027-01-03", KONFIG)
    assert bewertung_korrektur_aktiv("2027-01-04", KONFIG)
    assert str(KORR["ab"]) == "2027-01-04"
