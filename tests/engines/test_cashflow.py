"""Free Cash Flow, Gross Profitability und ROIC nach docs/PROGNOSE.md, E3; Handrechnung gegen drei Geschäftsberichte (10-K)."""
import pandas as pd
import pytest

from tradingbot.engines.fundamental import cashflow as cf
from tradingbot.konfiguration import lade_konfiguration

B, K = lade_konfiguration("cashflow"), lade_konfiguration("fundamental")
SACH, PROD = B["investitionen"]["sachanlagen"], B["investitionen"]["produktivvermoegen"]


def erst(ende, filed, form="10-K", **werte):
    """SEC-Erstmeldungen in Mio. USD; Bilanzbegriffe ohne Beginn."""
    bilanz = {"Assets", "StockholdersEquity", "LongTermDebt", "LongTermDebtAndCapitalLeaseObligations", "ShortTermBorrowings",
              "CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"}
    e, f = pd.Timestamp(ende), pd.Timestamp(filed)
    return pd.DataFrame([{"taxonomie": "us-gaap", "konzept": k, "einheit": "USD", "start": pd.NaT if k in bilanz else e - pd.Timedelta(days=364), "ende": e,
                          "wert": w * 1e6, "filed": f, "form": form, "accn": "a", "fy": 2025.0, "fp": "FY", "frame": None,
                          "verfuegbar_ab": f + pd.Timedelta(days=1)} for k, w in werte.items()])


def tabelle(**werte):
    return pd.DataFrame([{k: float(v) for k, v in werte.items()}], index=[pd.Timestamp("2025-12-31")])


# Zahlen von Hand aus Kapitalflussrechnung, Bilanz und Gewinn- und Verlustrechnung der Berichte (Mio. USD)
BERICHTE = {
    # Republic Services, 10-K 2025 (0001060391-26-000094): 4.296 − 1.887
    "RSG": (erst("2025-12-31", "2026-02-18", NetCashProvidedByUsedInOperatingActivities=4296, PaymentsToAcquirePropertyPlantAndEquipment=1887,
                 RevenueFromContractWithCustomerExcludingAssessedTax=16591, CostOfGoodsAndServicesSold=9630, OperatingIncomeLoss=3302, Assets=34366,
                 StockholdersEquity=11968, LongTermDebtAndCapitalLeaseObligations=12985, CashAndCashEquivalentsAtCarryingValue=76),
            cf.SACHANLAGEN, 4296 - 1887, (16591 - 9630) / 34366, 3302 * 0.79 / (11968 + 12985 - 76)),
    # McKesson, 10-K 2026 (0000927653-26-000069): 6.155 − 436 Sachanlagen − 309 Software
    "MCK": (erst("2026-03-31", "2026-05-08", NetCashProvidedByUsedInOperatingActivities=6155, PaymentsToAcquirePropertyPlantAndEquipment=436, PaymentsToDevelopSoftware=309,
                 RevenueFromContractWithCustomerExcludingAssessedTax=403430, GrossProfit=14550, OperatingIncomeLoss=6212, Assets=82323, StockholdersEquity=-2172,
                 LongTermDebt=6526, CashAndCashEquivalentsAtCarryingValue=3975),
            cf.SACHANLAGEN, 6155 - 436 - 309, 14550 / 82323, 6212 * 0.79 / (-2172 + 6526 - 3975)),
    # Henry Schein, 10-K 2025 (0001000228-26-000013): 712 − 139
    "HSIC": (erst("2025-12-27", "2026-02-24", NetCashProvidedByUsedInOperatingActivities=712, PaymentsToAcquireProductiveAssets=139,
                  RevenueFromContractWithCustomerExcludingAssessedTax=13184, GrossProfit=4105, OperatingIncomeLoss=653, Assets=11215, StockholdersEquity=3245,
                  LongTermDebtAndCapitalLeaseObligations=2310, ShortTermBorrowings=764, CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents=156),
             cf.PRODUKTIV, 712 - 139, 4105 / 11215, 653 * 0.79 / (3245 + 2310 + 764 - 156)),
}


@pytest.fixture
def betrieb(tmp_path):
    """Die Berichte sind von 2026, also hinter der Tresorgrenze: wie im Betrieb, Protokoll nur im Testordner."""
    from tradingbot.backtest.tresor import betriebsmodus
    with betriebsmodus("Test", protokoll=tmp_path / "freigaben.log"):
        yield


def test_ohne_betriebsmodus_gilt_die_tresorgrenze():
    assert cf.abschluesse(BERICHTE["RSG"][0], "2026-12-07", K, B)[0].empty


@pytest.mark.parametrize("name", BERICHTE)
def test_handrechnung_gegen_den_geschaeftsbericht(name, betrieb):
    e, stufe, fcf, gp, roic = BERICHTE[name]
    t, _ = cf.abschluesse(e, "2026-12-07", K, B)
    x = cf.kennzahlen_firma(t, 50e9, B)
    assert x["fcf"] == [pytest.approx(fcf * 1e6), None, None] and x["stufe"] == stufe
    assert x["fcf_yield"] == pytest.approx(fcf * 1e6 / 50e9)
    assert x["gross_profitability"] == pytest.approx(gp) and x["roic"] == pytest.approx(roic)


def test_wissensstand_des_stichtags_und_nur_jahresformulare(betrieb):
    e, *_ = BERICHTE["RSG"]
    assert cf.abschluesse(e, "2026-02-18", K, B)[0].empty                      # am Meldetag noch nicht bekannt
    assert len(cf.abschluesse(e, "2026-02-19", K, B)[0]) == 1
    e10q = erst("2025-12-31", "2026-02-18", form="10-Q", NetCashProvidedByUsedInOperatingActivities=1).assign(fp="Q3")
    assert cf.abschluesse(e10q, "2026-03-01", K, B)[0].empty


@pytest.mark.parametrize("werte, erwartet, stufe", [
    ({SACH: 5, PROD: 9, "PaymentsToAcquireBuildings": 9}, 5, cf.SACHANLAGEN),
    ({SACH: 5, "PaymentsForSoftware": 2, "PaymentsToAcquireSoftware": 9}, 7, cf.SACHANLAGEN),
    ({PROD: 9, "PaymentsToDevelopSoftware": 2}, 9, cf.PRODUKTIV),               # Software steckt schon darin
    ({"PaymentsForCapitalImprovements": 1, "PaymentsToAcquireBuildings": 2, "PaymentsToAcquireOilAndGasProperty": 4,
      "PaymentsToExploreAndDevelopOilAndGasProperties": 8, "PaymentsToDevelopSoftware": 3}, 10, cf.TEILE),
    ({SACH: 0}, 0, cf.SACHANLAGEN),
    ({"PaymentsToDevelopSoftware": 3}, None, None),                             # nur Software: Investitionen fehlen
    ({}, None, None), ({SACH: -1, PROD: 9}, None, cf.SACHANLAGEN), ({SACH: 5, "PaymentsForSoftware": -1}, None, cf.SACHANLAGEN)])
def test_rangfolge_der_investitionen(werte, erwartet, stufe):
    t = tabelle(operativer_cashflow=20, **werte)
    i, f = cf.investitionen(t, 0, B), cf.free_cash_flow_nach_zinsen(t, 0, B)
    assert (i["wert"], i["stufe"]) == (erwartet, stufe)
    assert f["wert"] == (None if erwartet is None else 20 - erwartet) and (f["grund"] is None) == (erwartet is not None)


def test_fehlende_werte_sind_nie_null():
    assert cf.free_cash_flow_nach_zinsen(tabelle(**{SACH: 5}), 0, B)["grund"] == "operativer Cashflow nicht gemeldet"
    assert cf.free_cash_flow_nach_zinsen(tabelle(operativer_cashflow=5, **{SACH: 1}), 1, B)["grund"] == "Geschäftsjahr fehlt"
    assert cf.fcf_yield(-5.0, 100.0) == -0.05 and cf.fcf_yield(5.0, None) is None and cf.fcf_yield(None, 1.0) is None
    assert cf.fcf_margin(5.0, 0.0) is None and cf.gross_profitability(tabelle(bruttoergebnis=-1, bilanzsumme=10)) == -0.1
    assert cf.gross_profitability(tabelle(bilanzsumme=10)) is None and cf.gross_profitability(tabelle(bruttoergebnis=1, bilanzsumme=0)) is None
    r = lambda **w: cf.roic(tabelle(**{"operatives_ergebnis": 10, "eigenkapital": 50, "langfristige_finanzschulden": 30, **w}), 0.21)  # noqa: E731
    assert r() == pytest.approx(7.9 / 80) and r(kurzfristige_finanzschulden=20, zahlungsmittel=10) == pytest.approx(7.9 / 90)
    assert r(zahlungsmittel=80) is None and r(eigenkapital=float("nan")) is None and r(langfristige_finanzschulden=float("nan")) is None


def test_begriffe_wie_in_e3():
    from tradingbot.konfiguration import PROJEKT_WURZEL
    text = (PROJEKT_WURZEL / "docs" / "PROGNOSE.md").read_text(encoding="utf-8").split("### E3.")[1].split("### E4.")[0]
    i = B["investitionen"]
    for liste in ([SACH, PROD, *i["teile"], *i["oel_gas"]], i["software"]):      # alle Begriffe, in dieser Reihenfolge
        stellen = [text.index(f"`{n}`") for n in liste]
        assert stellen == sorted(stellen)
    assert B["roic_steuersatz"] == 0.21 and "(1 − 21 %)" in text
