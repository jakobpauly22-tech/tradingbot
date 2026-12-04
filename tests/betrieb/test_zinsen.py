"""Monatliche Zinsgutschrift (Jakob 04.12.2026): Erkennung mit robuster Zinsrate, Vormerkung „Flex-Beleg folgt“,
Bestätigung durch Flex (Broker Interest Received), Abweichung und Frist.

Nachgestellt nach dem Stopp vom 03.12.2026 (Gutschrift 1.554,52 € „EUR CREDIT INT FOR NOV-2026“, Zuwachs 54,82 €
bei Grenze 52,37 €)."""
from datetime import date

import pytest

from tradingbot.betrieb import zinsen
from tradingbot.betrieb.journal import Journal
from tradingbot.betrieb.tageslauf import kassenabgleich, zinsbilanz_grenze, zinsrate

TOL = 0.05
B = {"sicherheit": {"abgleich_kasse_toleranz": TOL, "abgleich_buchung_ohne_buchbezug_max": 10.0},
     "dividenden": {"vormerkung_frist_handelstage": 3}, "buecher": {"a": {}, "b": {}}}


class Konto:
    def __init__(self, kasse, zinsen):
        self.kasse, self.zinsen = kasse, zinsen

    def kasse_je_waehrung(self):
        return dict(self.kasse)

    def aufgelaufene_zinsen(self):
        return dict(self.zinsen)


class FlexAttrappe:
    def __init__(self, zeilen):
        self._z = zeilen

    def bargeld(self):
        return self._z, "Flex Test"


def beleg(betrag, tag="20261203", waehrung="EUR"):
    return {"type": "Broker Interest Received", "currency": waehrung, "amount": str(betrag), "dateTime": tag,
            "reportDate": tag, "settleDate": tag, "description": "EUR CREDIT INT FOR NOV-2026"}


@pytest.fixture
def journal(tmp_path):
    j = Journal(tmp_path / "journal.sqlite")
    for n in ("a", "b"):
        j.buch_anlegen(n, 10_000.0)
    yield j
    j.schliessen()


def stand_vom_02_12(j):
    """Journal wie am 03.12.2026: Zinsstand 1.554,52 vom 02.12., Einzelwert 51,37, noch keine 5 Zuwächse."""
    kassenabgleich(j, ["a", "b"], Konto({"EUR": 1_000_000.0}, {"EUR": 1503.15}), B, heute="2026-12-01")
    kassenabgleich(j, ["a", "b"], Konto({"EUR": 1_000_000.0}, {"EUR": 1554.52}), B, heute="2026-12-02")
    konto = j.zustand("_konto")
    assert konto["aufgelaufene_zinsen"] == {"EUR": 1554.52} and abs(konto["tageszins"]["EUR"] - 51.37) < 1e-9
    assert len(konto["zinszuwaechse"]["EUR"]) == 1


def test_grenze_mit_nachholtagen():
    assert zinsbilanz_grenze(51.37, 1) == pytest.approx(51.37 * 3 + 1)
    assert zinsbilanz_grenze(0.0, 5) == 1.0                                  # ohne Schätzung nur der Zuschlag


def test_zinsrate_median_ab_fuenf_zuwaechsen_sonst_einzelwert():
    assert zinsrate({"tageszins": {"EUR": 51.37}, "zinszuwaechse": {"EUR": [50, 55, 60, 70]}}, "EUR") == 51.37
    assert zinsrate({"tageszins": {"EUR": 51.37}, "zinszuwaechse": {"EUR": [17.56, 52.0, 163.77, 52.5, 53.0, 51.0]}}, "EUR") == 52.5
    assert zinsrate({}, "EUR") == 0.0


def test_gutschrift_vom_03_12_am_lauf_vom_03_12_ohne_stopp(journal):
    stand_vom_02_12(journal)
    diff, text = kassenabgleich(journal, ["a", "b"], Konto({"EUR": 1_001_554.52}, {"EUR": 54.82}), B, heute="2026-12-03")
    assert diff == [] and "Zinsbuchung belegt" in text and "Flex-Beleg folgt" in text


def test_lauf_vom_04_12_zwei_tage_vormerkung_und_bestaetigung(journal):
    stand_vom_02_12(journal)                                     # Stopp am 03.12.: Journal bleibt auf dem Stand vom 02.12.
    for zuwachs in (104.0, 110.0):
        j = journal
        diff, text = kassenabgleich(j, ["a", "b"], Konto({"EUR": 1_001_554.52}, {"EUR": zuwachs}), B, heute="2026-12-04")
        assert diff == [] and "Flex-Beleg folgt" in text
        konto = j.zustand("_konto")
        assert konto["zins_vormerkungen"][-1] == {"waehrung": "EUR", "betrag": 1554.52, "von": "2026-12-02", "bis": "2026-12-04"}
        assert abs(konto["kassenbasis"]["EUR"] - 1_001_554.52) < 1e-6
        # zurück auf den Stand vom 02.12. für den zweiten Durchlauf
        konto["kassenbasis"] = {"EUR": 1_000_000.0}
        konto.update(aufgelaufene_zinsen={"EUR": 1554.52}, zinsstand_tag="2026-12-02", letzter_kassenabgleich="2026-12-02", zins_vormerkungen=[])
        j.zustand_speichern("_konto", konto)
    # Bestätigung durch Flex am Folgetag
    kassenabgleich(journal, ["a", "b"], Konto({"EUR": 1_001_554.52}, {"EUR": 104.0}), B, heute="2026-12-04")
    meldungen: list[str] = []
    assert zinsen.zinsen_klaeren(journal, B, FlexAttrappe([beleg("1554.52")]), date(2026, 12, 4), meldungen) is None
    assert any("durch Flex bestätigt" in m for m in meldungen)
    assert journal.zustand("_konto")["zins_vormerkungen"] == []


def test_unerklaerte_einzahlung_stoppt_weiter(journal):
    stand_vom_02_12(journal)
    diff, _ = kassenabgleich(journal, ["a", "b"], Konto({"EUR": 1_001_000.0}, {"EUR": 1554.52}), B, heute="2026-12-03")   # keine Abnahme
    assert diff and "unerklärte Buchung" in diff[0]
    diff, _ = kassenabgleich(journal, ["a", "b"], Konto({"EUR": 1_002_054.52}, {"EUR": 54.82}), B, heute="2026-12-03")    # Gutschrift + 500 €
    assert diff and "unerklärte Buchung" in diff[0]
    diff, _ = kassenabgleich(journal, ["a", "b"], Konto({"EUR": 1_001_554.52}, {"EUR": 300.0}), B, heute="2026-12-03")    # Zuwachs 300
    assert diff and "unerklärte Buchung" in diff[0]


def vorgemerkt(journal):
    stand_vom_02_12(journal)
    kassenabgleich(journal, ["a", "b"], Konto({"EUR": 1_001_554.52}, {"EUR": 54.82}), B, heute="2026-12-03")


def test_abweichender_flex_betrag_stoppt(journal):
    vorgemerkt(journal)
    stopp = zinsen.zinsen_klaeren(journal, B, FlexAttrappe([beleg("1500.00")]), date(2026, 12, 4), [])
    assert stopp and zinsen.KAT_ABWEICHUNG in stopp


def test_frist_ohne_beleg_nach_drei_handelstagen(journal):
    vorgemerkt(journal)                                          # bis 2026-12-03 (Donnerstag)
    for tag in (date(2026, 12, 4), date(2026, 12, 7), date(2026, 12, 8)):
        assert zinsen.zinsen_klaeren(journal, B, FlexAttrappe([]), tag, []) is None     # 1.–3. Handelstag
    stopp = zinsen.zinsen_klaeren(journal, B, FlexAttrappe([]), date(2026, 12, 9), [])  # 4. Handelstag
    assert stopp and zinsen.KAT_FRIST in stopp and "kein Flex-Beleg" in stopp


def test_flex_nicht_eingerichtet_laesst_vormerkung_offen(journal):
    vorgemerkt(journal)
    meldungen: list[str] = []
    assert zinsen.zinsen_klaeren(journal, B, None, date(2026, 12, 4), meldungen) is None
    assert any("nicht eingerichtet" in m for m in meldungen)
    assert len(journal.zustand("_konto")["zins_vormerkungen"]) == 1


def test_keine_vormerkungen_nichts_zu_tun(journal):
    assert zinsen.zinsen_klaeren(journal, B, FlexAttrappe([]), date(2026, 12, 4), []) is None
