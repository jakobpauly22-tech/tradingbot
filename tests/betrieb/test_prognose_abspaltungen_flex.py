"""PROGNOSE.md Nachtrag 21.12.2026 (5): gebuchte Abspaltungen laut Flex automatisch als „ungeprüft“ in
config/prognose_vorwaerts.yaml (hier eine Kopie), Liste im Quartals-Review.

Handrechnung CMCSA/Versant (Abnahme S7): Kurstag 05.01.2026, CMCSA 28,13, VSNT 40,57, r = 0,04:
f = (28,13 + 0,04 · 40,57) / 28,13 = 1,057690."""
import os
import shutil
import stat

import pytest
from ruamel.yaml import YAML

from tradingbot.betrieb import prognose_vorwaerts as pv
from tradingbot.konfiguration import PROJEKT_WURZEL
from tradingbot.prognose import vorwaerts as vw

from test_kapitalmassnahmen_a2 import j  # noqa: F401
from test_kapitalmassnahmen_a4 import BAR_S7, _s7_buchen, kauf_vor_ex, versant

F = (28.13 + 0.04 * 40.57) / 28.13


def _lesen(datei):
    return YAML(typ="safe", pure=True).load(datei.read_text(encoding="utf-8"))


@pytest.fixture
def kopie(tmp_path):
    ziel = tmp_path / "prognose_vorwaerts.yaml"
    shutil.copy(PROJEKT_WURZEL / pv.KONFIG_DATEI, ziel)
    return ziel


@pytest.fixture
def gebucht(j):  # noqa: F811
    kauf_vor_ex(j)
    beleg = versant(0, BAR_S7)
    beleg[0]["reportDate"] = "20260105"
    erg, _ = _s7_buchen(j, beleg, "CA:66")
    assert erg[0].ok
    return j


def test_gebuchte_abspaltung_wird_ungeprueft_eingetragen(gebucht, kopie):
    alt_text, alt = kopie.read_text(encoding="utf-8"), _lesen(kopie)
    m = pv.abspaltungen_aus_flex(gebucht, datei=kopie, cik=lambda t: 1166691)
    assert len(m) == 1 and "CMCSA Ex-Tag 2026-01-05, Kursfaktor 1.057689 in config/prognose_vorwaerts.yaml eingetragen (ungeprüft" in m[0]
    neu = _lesen(kopie)
    assert {k: v for k, v in neu.items() if k != "abspaltungen"} == {k: v for k, v in alt.items() if k != "abspaltungen"}
    (e,) = neu["abspaltungen"]
    assert e["firma"] == 1166691 and e["ticker"] == "CMCSA" and str(e["datum"]) == "2026-01-05" and e["status"] == "ungeprüft"
    assert e["kursfaktor"] == pytest.approx(F, abs=1e-6) and e["quelle"].startswith("Flex CA:66")
    assert kopie.read_text(encoding="utf-8").startswith(alt_text.split("abspaltungen:")[0])      # Kommentare bleiben
    # die Auswertung nutzt den Eintrag (Status egal)
    assert vw.abspaltungen_je_firma(neu["abspaltungen"])(1166691, "CMCSA")[0]["kursfaktor"] == pytest.approx(F, abs=1e-6)
    # zweiter Lauf: nichts doppelt
    vorher = kopie.read_text(encoding="utf-8")
    assert pv.abspaltungen_aus_flex(gebucht, datei=kopie, cik=lambda t: 1166691) == []
    assert kopie.read_text(encoding="utf-8") == vorher


def test_probe_nur_meldung_und_ohne_cik_nichts(gebucht, kopie):
    vorher = kopie.read_text(encoding="utf-8")
    m = pv.abspaltungen_aus_flex(gebucht, datei=kopie, schreiben=False, cik=lambda t: 1166691)
    assert "Probe: würde eingetragen" in m[0] and kopie.read_text(encoding="utf-8") == vorher
    m = pv.abspaltungen_aus_flex(gebucht, datei=kopie, cik=lambda t: None)
    assert "CIK unbekannt" in m[0] and kopie.read_text(encoding="utf-8") == vorher


def test_vorhandener_handeintrag_wird_nicht_ueberschrieben(gebucht, kopie):
    text = kopie.read_text(encoding="utf-8").replace("abspaltungen: []", "abspaltungen:\n  - {firma: 1166691, ticker: CMCSA, "
                                                     "datum: 2026-01-06, kursfaktor: 1.06, status: bestätigt, quelle: Hand}")
    kopie.write_text(text, encoding="utf-8")
    assert pv.abspaltungen_aus_flex(gebucht, datei=kopie, cik=lambda t: 1166691) == []
    assert kopie.read_text(encoding="utf-8") == text


def test_ohne_gebuchte_abspaltung_nichts(j, kopie):  # noqa: F811
    vorher = kopie.read_text(encoding="utf-8")
    assert pv.abspaltungen_aus_flex(j, datei=kopie, cik=lambda t: 1) == [] and kopie.read_text(encoding="utf-8") == vorher


def test_im_tageslauf_schreibt_nur_ohne_probe_schicht(monkeypatch):
    from types import SimpleNamespace

    from tradingbot.daten import schicht

    gesehen = []
    monkeypatch.setattr(pv, "abspaltungen_aus_flex", lambda journal, schreiben: gesehen.append(schreiben) or ["eingetragen X"])
    monkeypatch.setattr(pv, "verarbeiten", lambda *a, **k: ([], []))
    erg = SimpleNamespace(meldungen=[], prognose=[], sofort=[])
    journal = SimpleNamespace(ereignis=lambda *a, **k: None)
    pv.im_tageslauf(journal, erg, "2027-01-04", None)
    assert gesehen == [schicht.aktive_schicht() is None] and "eingetragen X" in erg.meldungen


def test_quartalsreview_listet_ungepruefte(tmp_path):
    from test_quartalsreview import BETRIEB, ETFS, GIT, JETZT, KOSTEN, aufbau  # noqa: F401
    from tradingbot.betrieb import quartalsreview as qr

    eintraege = {"abspaltungen": [
        {"firma": 1166691, "ticker": "CMCSA", "datum": "2026-01-05", "kursfaktor": F, "status": "ungeprüft", "quelle": "Flex CA:66"},
        {"firma": 55067, "ticker": "K", "datum": "2023-10-02", "kursfaktor": 1.06, "status": "bestätigt", "quelle": "Hand"}]}
    assert [x["ticker"] for x in pv.ungepruefte_abspaltungen(eintraege)] == ["CMCSA"]
    r = qr.Review(qr.Quartal(2026, 4), JETZT, {}, [], {}, GIT)
    assert "Zur Bestätigung" not in qr.review_md(r)                          # ohne ungeprüfte Einträge kein Abschnitt
    r.pruefliste = pv.ungepruefte_abspaltungen(eintraege)
    md = qr.review_md(r)
    assert "## Zur Bestätigung durch Jakob (nicht gewertet)" in md and "| CMCSA | 1166691 | 2026-01-05 | 1.057689 | Flex CA:66 |" in md
    assert "| K |" not in md


def test_erstellen_uebernimmt_pruefliste_aus_der_konfiguration(tmp_path):
    import test_quartalsreview as tq
    from tradingbot.betrieb import quartalsreview as qr

    quellen = tq.aufbau.__wrapped__(tmp_path) if hasattr(tq.aufbau, "__wrapped__") else None
    if quellen is None:
        pytest.skip("Fixture nicht direkt aufrufbar")
    konfig = {"betrieb": tq.BETRIEB, "etfs": tq.ETFS, "kosten": tq.KOSTEN, "tresor_ab": None,
              "prognose_vorwaerts": {"abspaltungen": [{"firma": 1, "ticker": "CMCSA", "datum": "2026-01-05", "kursfaktor": F,
                                                       "status": "ungeprüft", "quelle": "Flex CA:66"}]}}
    ordner = tmp_path / "review"
    r, pfad = qr.erstellen(qr.Quartal(2026, 4), quellen.journal, tq.JETZT, ordner=ordner, quellen=quellen, konfig=konfig, git=tq.GIT)
    try:
        assert [x["ticker"] for x in r.pruefliste] == ["CMCSA"] and "Zur Bestätigung durch Jakob" in pfad.read_text(encoding="utf-8")
    finally:
        for p in ordner.glob("*"):
            os.chmod(p, stat.S_IWRITE | stat.S_IREAD)
