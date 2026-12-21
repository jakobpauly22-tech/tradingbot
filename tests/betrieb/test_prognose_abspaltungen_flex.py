"""PROGNOSE.md Nachtrag 21.12.2026 (5) mit Zusatz (2): gebuchte Abspaltungen laut Flex als ungeprüfte Einträge in einer
Datendatei im Betriebsbereich (hier tmp; nicht in Git, nur anhängen, Prüfsummenkette); Labels nutzen Konfiguration
(bestätigt) und Datei (ungeprüft); Quartals-Review listet die ungeprüften; übernommene bekommen einen Vermerk.

Handrechnung CMCSA/Versant (Abnahme S7): Kurstag 05.01.2026, CMCSA 28,13, VSNT 40,57, r = 0,04:
f = (28,13 + 0,04 · 40,57) / 28,13 = 1,057689."""
import json
import os
import stat
from datetime import datetime

import pytest

from tradingbot.betrieb import prognose_vorwaerts as pv
from tradingbot.konfiguration import PROJEKT_WURZEL
from tradingbot.prognose import vorwaerts as vw

from test_kapitalmassnahmen_a2 import j  # noqa: F401
from test_kapitalmassnahmen_a4 import BAR_S7, _s7_buchen, kauf_vor_ex, versant

F = (28.13 + 0.04 * 40.57) / 28.13
JETZT = datetime(2026, 1, 7, 22, 0)
BESTAETIGT_CMCSA = {"firma": 1166691, "ticker": "CMCSA", "datum": "2026-01-05", "kursfaktor": 1.057689, "quelle": "Flex CA:66, Jakob"}


@pytest.fixture
def gebucht(j):  # noqa: F811
    kauf_vor_ex(j)
    beleg = versant(0, BAR_S7)
    beleg[0]["reportDate"] = "20260105"
    erg, _ = _s7_buchen(j, beleg, "CA:66")
    assert erg[0].ok
    return j


def erfassen(journal, datei, bestaetigt=(), cik=lambda t: 1166691):
    return pv.abspaltungen_aus_flex(journal, datei=datei, bestaetigt=list(bestaetigt), cik=cik, jetzt=JETZT)


def test_ungepruefter_eintrag_in_der_datendatei_nicht_in_der_config(gebucht, tmp_path):
    config_vorher = (PROJEKT_WURZEL / pv.KONFIG_DATEI).read_bytes()
    datei = tmp_path / "abspaltungen_ungeprueft.jsonl"
    m = erfassen(gebucht, datei)
    assert len(m) == 1 and "CMCSA Ex-Tag 2026-01-05, Kursfaktor 1.057689 als ungeprüft erfasst" in m[0]
    assert (PROJEKT_WURZEL / pv.KONFIG_DATEI).read_bytes() == config_vorher
    (e,) = pv.offene_ungepruefte(pv.ungeprueft_lesen(datei))
    assert e["firma"] == 1166691 and e["datum"] == "2026-01-05" and e["kursfaktor"] == pytest.approx(F, abs=1e-6)
    assert e["quelle"].startswith("Flex CA:66") and e["vorher_sha256"] == pv._sha(b"")
    # zweiter Lauf: nichts doppelt, Datei unverändert
    vorher = datei.read_bytes()
    assert erfassen(gebucht, datei) == [] and datei.read_bytes() == vorher
    # Labels: Konfiguration (bestätigt) plus Datei (ungeprüft)
    fuer_labels = pv.abspaltungen_fuer_labels([], datei)
    assert [x["status"] for x in fuer_labels] == ["ungeprüft"]
    assert vw.abspaltungen_je_firma(fuer_labels)(1166691, "CMCSA")[0]["kursfaktor"] == pytest.approx(F, abs=1e-6)


def test_uebernahme_in_die_config_wird_vermerkt(gebucht, tmp_path):
    datei = tmp_path / "u.jsonl"
    erfassen(gebucht, datei)
    vorher = datei.read_bytes()
    m = erfassen(gebucht, datei, bestaetigt=[BESTAETIGT_CMCSA])
    assert any("übernommen" in x for x in m)
    assert datei.read_bytes().startswith(vorher)                                   # nur angehängt
    saetze = pv.ungeprueft_lesen(datei)
    assert [s["art"] for s in saetze] == ["eintrag", "übernommen"] and pv.offene_ungepruefte(saetze) == []
    assert pv.abspaltungen_fuer_labels([BESTAETIGT_CMCSA], datei) == [BESTAETIGT_CMCSA]    # nicht doppelt
    assert pv.ungepruefte_abspaltungen(datei) == []
    assert erfassen(gebucht, datei, bestaetigt=[BESTAETIGT_CMCSA]) == []


def test_schon_bestaetigt_wird_nicht_erfasst_und_ohne_cik_nichts(gebucht, tmp_path):
    datei = tmp_path / "u.jsonl"
    assert erfassen(gebucht, datei, bestaetigt=[{**BESTAETIGT_CMCSA, "datum": "2026-01-06"}]) == [] and not datei.exists()
    m = erfassen(gebucht, datei, cik=lambda t: None)
    assert "CIK unbekannt" in m[0] and not datei.exists()


def test_veraenderte_datei_faellt_auf(gebucht, tmp_path):
    datei = tmp_path / "u.jsonl"
    erfassen(gebucht, datei)
    satz = json.loads(datei.read_text(encoding="utf-8"))
    satz["kursfaktor"] = 1.2
    datei.write_text(json.dumps(satz) + "\n" + json.dumps({"art": "übernommen", "ticker": "X", "datum": "2026-01-01",
                                                          "vorher_sha256": "falsch"}) + "\n", encoding="utf-8")
    with pytest.raises(pv.UngeprueftKontrolle):
        pv.ungeprueft_lesen(datei)
    with pytest.raises(pv.UngeprueftKontrolle):
        erfassen(gebucht, datei, bestaetigt=[BESTAETIGT_CMCSA])


def test_probe_schreibt_in_die_schicht(gebucht, tmp_path):
    """Lese- und Schreibpfad getrennt (Schicht): das Original bleibt, die Kopie wächst."""
    original, schicht = tmp_path / "orig.jsonl", tmp_path / "schicht" / "u.jsonl"
    erfassen(gebucht, original, bestaetigt=[])
    vorher = original.read_bytes()
    m = pv.abspaltungen_aus_flex(gebucht, datei=original, schreibdatei=schicht, bestaetigt=[BESTAETIGT_CMCSA],
                                 cik=lambda t: 1166691, jetzt=JETZT)
    assert any("übernommen" in x for x in m) and original.read_bytes() == vorher
    assert schicht.read_bytes().startswith(vorher) and len(pv.ungeprueft_lesen(schicht)) == 2


def test_ohne_gebuchte_abspaltung_nichts(j, tmp_path):  # noqa: F811
    assert erfassen(j, tmp_path / "u.jsonl") == [] and not (tmp_path / "u.jsonl").exists()


def test_ohne_betriebsmodus_keine_pruefliste():
    assert pv.ungepruefte_abspaltungen() == []


def test_quartalsreview_listet_ungepruefte():
    from test_quartalsreview import GIT, JETZT as JR
    from tradingbot.betrieb import quartalsreview as qr

    r = qr.Review(qr.Quartal(2026, 4), JR, {}, [], {}, GIT)
    assert "Zur Bestätigung" not in qr.review_md(r)
    r.pruefliste = [{"firma": 1166691, "ticker": "CMCSA", "datum": "2026-01-05", "kursfaktor": F, "quelle": "Flex CA:66"}]
    md = qr.review_md(r)
    assert "## Zur Bestätigung durch Jakob (nicht gewertet)" in md and "| CMCSA | 1166691 | 2026-01-05 | 1.057689 | Flex CA:66 |" in md
    assert "abspaltungen_ungeprueft.jsonl" in md


def test_erstellen_uebernimmt_pruefliste_aus_der_konfiguration(tmp_path):
    import test_quartalsreview as tq
    from tradingbot.betrieb import quartalsreview as qr

    quellen = tq.aufbau.__wrapped__(tmp_path)
    konfig = {"betrieb": tq.BETRIEB, "etfs": tq.ETFS, "kosten": tq.KOSTEN, "tresor_ab": None,
              "abspaltungen_ungeprueft": [{"firma": 1, "ticker": "CMCSA", "datum": "2026-01-05", "kursfaktor": F, "quelle": "Flex CA:66"}]}
    ordner = tmp_path / "review"
    r, pfad = qr.erstellen(qr.Quartal(2026, 4), quellen.journal, tq.JETZT, ordner=ordner, quellen=quellen, konfig=konfig, git=tq.GIT)
    try:
        assert [x["ticker"] for x in r.pruefliste] == ["CMCSA"] and "Zur Bestätigung durch Jakob" in pfad.read_text(encoding="utf-8")
    finally:
        for p in ordner.glob("*"):
            os.chmod(p, stat.S_IWRITE | stat.S_IREAD)


def test_im_tageslauf_erfasst_vor_dem_protokoll(monkeypatch):
    from types import SimpleNamespace

    reihenfolge = []
    monkeypatch.setattr(pv, "abspaltungen_aus_flex", lambda journal: reihenfolge.append("flex") or ["erfasst X"])
    monkeypatch.setattr(pv, "verarbeiten", lambda *a, **k: reihenfolge.append("protokoll") or ([], []))
    erg = SimpleNamespace(meldungen=[], prognose=[], sofort=[])
    pv.im_tageslauf(SimpleNamespace(ereignis=lambda *a, **k: None), erg, "2027-01-04", None)
    assert reihenfolge == ["flex", "protokoll"] and "erfasst X" in erg.meldungen
