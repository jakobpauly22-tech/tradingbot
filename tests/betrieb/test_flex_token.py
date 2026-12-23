"""Flex-Token (Jakob 23.12.2026; Anlass: Probe vom 22.12.2026, Fehler 1012, Meldung riet „Flex-Abfrage einrichten“): Ein abgelehnter
Token wird eindeutig und am ersten Tag gemeldet, das Ablaufdatum warnt vorher, der Token selbst steht in keiner Meldung."""
import xml.etree.ElementTree as et
from datetime import date

import ib_async
import pytest
from ib_async.flexreport import FlexError

from test_nachtrag import SPAETER, _gesendet, _konfig
from test_tageslauf import KontoAttrappe, lauf, umgebung  # noqa: F401
from tradingbot.betrieb import benachrichtigung as bn
from tradingbot.betrieb import nachtrag as n
from tradingbot.broker.basis import Position
from tradingbot.konfiguration import lade_konfiguration

TOKEN = "123456789012345678901234"
LEER = "<FlexQueryResponse><FlexStatements><FlexStatement fromDate='20261001' toDate='20261104'/></FlexStatements></FlexQueryResponse>"
ANTWORT = "<FlexStatementResponse><Status>{}</Status><ErrorCode>{}</ErrorCode><ErrorMessage>{}</ErrorMessage></FlexStatementResponse>"


@pytest.fixture
def flex(monkeypatch):
    """flex_aus_env() mit gefälschtem FlexReport; `flex(antwort)` → (Quelle, Liste der Abrufe). antwort: Ausnahme oder XML."""
    def bauen(antwort):
        abrufe = []

        class Report:
            def __init__(self, token, queryId):
                abrufe.append(queryId)
                if isinstance(antwort, Exception):
                    raise antwort
                self.root = et.fromstring(antwort)
        monkeypatch.setenv("FLEX_TOKEN", TOKEN)
        monkeypatch.setenv("FLEX_QUERY_ID", "1234567")
        monkeypatch.setattr(ib_async, "FlexReport", Report)
        return n.flex_aus_env(), abrufe
    return bauen


@pytest.mark.parametrize("antwort, wort", [
    (FlexError("1012: Token has expired."), "abgelaufen"), (FlexError("1015: Token is invalid."), "ungültig"),
    (ANTWORT.format("Fail", 1012, "Token has expired."), "abgelaufen")])                 # auch im zweiten Schritt der Abfrage
def test_abgelehnter_token_eindeutig_und_nur_ein_abruf(flex, antwort, wort):
    quelle, abrufe = flex(antwort)
    text = n.token_pruefen(quelle)
    assert text.startswith(f"Flex-Token {wort} (IBKR-Fehler 10") and "Flex Web Service Configuration" in text and "FLEX_TOKEN" in text
    for abruf in (quelle, quelle.bargeld, quelle.kapitalmassnahmen, quelle.zeitraum):
        with pytest.raises(n.FlexTokenFehler):
            abruf()
    assert len(abrufe) == 1 and TOKEN not in text


def test_andere_fehler_sind_kein_tokenfehler_und_zeigen_den_token_nie(flex):
    for antwort in (FlexError("1018: Too many requests."), FlexError(f"kaputt {TOKEN}"), ANTWORT.format("Warn", 1019, "in progress"),
                    ValueError(f"URL can't contain control characters. '/x?t={TOKEN}'"), OSError("Netz weg")):
        quelle, abrufe = flex(antwort)
        assert n.token_pruefen(quelle) is None
        with pytest.raises(Exception) as f:
            quelle()
        assert not isinstance(f.value, n.FlexTokenFehler) and TOKEN not in str(f.value) and len(abrufe) == 2   # neuer Versuch erlaubt
    assert isinstance(f.value, OSError) and n.flex_fehlertext(f.value) == "OSError"


def test_gueltiger_token_ohne_zusaetzlichen_abruf(flex):
    quelle, abrufe = flex(LEER)
    assert n.token_pruefen(quelle) is None and quelle()[0] == [] and quelle.zeitraum() == (date(2026, 10, 1), date(2026, 11, 4))
    assert len(abrufe) == 1 and n.token_pruefen(None) is None and n.token_pruefen(lambda: ([], "")) is None


def test_ablaufdatum_warnt_ab_14_tagen(monkeypatch):
    b = lade_konfiguration("betrieb")
    assert str(b["flex"]["token_gueltig_bis"]) == "2027-12-22" and b["flex"]["warnung_tage"] == 14
    assert n.token_ablauf(b, date(2027, 12, 7)) is None
    assert "läuft in 14 Tagen ab (22.12.2027)" in n.token_ablauf(b, date(2027, 12, 8))
    assert "in 1 Tag ab" in n.token_ablauf(b, date(2027, 12, 21)) and "läuft heute ab" in n.token_ablauf(b, date(2027, 12, 22))
    assert "seit 2 Tagen abgelaufen" in n.token_ablauf(b, date(2027, 12, 24))
    for k in ({}, {"flex": {"token_gueltig_bis": "demnächst"}}):
        assert "Ablaufdatum fehlt oder ist unlesbar" in n.token_ablauf(k, date(2027, 1, 1))


def test_tageslauf_warnt_vor_ablauf_auch_ohne_gateway(umgebung):
    j, rm = umgebung
    k = _konfig()
    assert lauf(j, rm, konfig=k).flex == []
    k["betrieb"]["flex"] = {"token_gueltig_bis": "2026-11-10", "warnung_tage": 14}
    e = lauf(j, rm, konfig=k)
    assert e.gestoppt is None and len(e.flex) == 1 and e.flex[0] in e.meldungen and e.flex[0] not in e.sofort
    assert "Flex-Token läuft in" in bn.kurzfassung(e, j, k["betrieb"])


def test_tageslauf_meldet_abgelehnten_token_sofort_ohne_belegbedarf(umgebung, flex):
    j, rm = umgebung
    quelle, abrufe = flex(FlexError("1012: Token has expired."))
    e = lauf(j, rm, broker=KontoAttrappe({"EUR": 1_000_000.0}), konfig=_konfig(), flex=quelle)
    assert e.gestoppt is None and len(abrufe) == 1
    assert [s for s in e.sofort if s.startswith("Flex-Token abgelaufen (IBKR-Fehler 1012)")]
    assert j.db.execute("SELECT COUNT(*) FROM ereignisse WHERE art='flex_token'").fetchone()[0] == 1
    alles = "\n".join([*e.meldungen, *e.sofort, *(z[0] for z in j.db.execute("SELECT text FROM ereignisse"))])
    assert TOKEN not in alles and "einrichten" not in alles


@pytest.mark.parametrize("antwort, soll, nicht", [
    (FlexError("1012: Token has expired."), ("Flex-Token abgelaufen (IBKR-Fehler 1012)", "Tageslauf wiederholen"), "einrichten"),
    (OSError("Netz weg"), ("Flex war nicht abrufbar (OSError)",), "einrichten"),
    (LEER, ("ohne ausreichenden Beleg",), "einrichten"),
    (None, ("Flex-Abfrage einrichten",), "abgelaufen")])
def test_stopp_ohne_beleg_nennt_den_passenden_weg(umgebung, flex, antwort, soll, nicht):
    """Fall vom 22.12.2026: Ausführung außerhalb des API-Zeitfensters, Flex liefert nichts, der Weg über die Position scheitert."""
    j, rm = umgebung
    z = _gesendet(j, rm)
    quelle = None if antwort is None else flex(antwort)[0]
    broker = KontoAttrappe({"EUR": 1_000_000.0}, positionen=[Position("DU1", "SPYI.DE", z["stueck"], 999.0)])   # Einstand unplausibel
    e = lauf(j, rm, jetzt=SPAETER, broker=broker, konfig=_konfig(), flex=quelle)
    assert "ohne Beleg – Tageslauf gestoppt, nichts gebucht" in e.gestoppt
    assert all(s in e.gestoppt for s in soll) and nicht not in e.gestoppt and TOKEN not in e.gestoppt
    assert j.vorschlaege(buch="real")[0]["status"] == "gesendet"
