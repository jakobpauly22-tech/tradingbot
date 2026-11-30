"""Briefing-Zeile im Tageslauf (Jakob 30.11.2026): veraltet, fehlend, ungültig, quittiert; nur Meldung, nie Stopp."""
import copy
import json
from datetime import date, datetime

import pytest

from tradingbot.betrieb import benachrichtigung as bn
from tradingbot.betrieb.briefingstand import briefing_zeilen
from tradingbot.betrieb.journal import Journal
from tradingbot.betrieb.tageslauf import Laufergebnis

GUELTIG = {
    "schema_version": "1.1", "datum": "2026-11-27", "erstellt_um": "2026-11-27T21:44:00+01:00",
    "bloecke": ["2026-11-27_0700"],
    "nachrichten": [{
        "titel": "B", "anlage": "DAX", "ticker": None, "region": "Deutschland", "ereignistyp": "Politik",
        "richtung": "neutral", "staerke": 2, "wirkungsdauer": "Tage", "quelle": None, "quellen": ["N"],
        "block_id": "2026-11-27_0700", "item_key": "s0-i0", "story_id": None}],
    "makro_kalender": [{"datum": "2026-11-30", "ereignis": "EZB", "region": "Eurozone", "bedeutung": 3}],
}
KONFIG = {"meldung_max_alter_tage": 2, "quittiert": [{"datei": "2026-11-19.json", "grund": "alt", "datum": "2026-11-30"}]}


def schreibe(ordner, tag, **aendern):
    """Gültige Datei für `tag` (Folgetag als Makro-Termin, Block-ID passend zum Datum)."""
    d = copy.deepcopy(GUELTIG)
    block = f"{tag}_0700"
    d.update(datum=tag, erstellt_um=f"{tag}T21:44:00+01:00", bloecke=[block])
    d["nachrichten"][0]["block_id"] = block
    d["makro_kalender"][0]["datum"] = date.fromordinal(date.fromisoformat(tag).toordinal() + 1).isoformat()
    d.update(aendern)
    (ordner / f"{tag}.json").write_text(json.dumps(d), encoding="utf-8")


def test_aktuell_und_gueltig_keine_zeile(tmp_path):
    schreibe(tmp_path, "2026-11-27")
    assert briefing_zeilen(date(2026, 11, 29), KONFIG, tmp_path) == []          # genau 2 Tage: noch in Ordnung


def test_drei_tage_alt_meldet(tmp_path):
    schreibe(tmp_path, "2026-11-27")
    (z,) = briefing_zeilen(date(2026, 11, 30), KONFIG, tmp_path)
    assert "27.11.2026" in z and "3 Tage alt" in z


@pytest.mark.parametrize("anlegen", [False, True])
def test_fehlender_oder_leerer_ordner_meldet(tmp_path, anlegen):
    ordner = tmp_path / "briefings"
    if anlegen:
        ordner.mkdir()
    assert briefing_zeilen(date(2026, 11, 30), KONFIG, ordner) == ["Briefing-Archiv: keine Datei in daten/briefings"]


def test_ungueltige_nicht_quittierte_datei_wird_genannt(tmp_path):
    schreibe(tmp_path, "2026-12-03")
    (tmp_path / "2026-12-02.json").write_text("{kaputt", encoding="utf-8")
    assert briefing_zeilen(date(2026, 12, 3), KONFIG, tmp_path) == ["Briefing-Archiv: 2026-12-02.json ungültig"]


def test_neue_ungueltige_datei_als_neueste(tmp_path):
    schreibe(tmp_path, "2026-12-02")
    (tmp_path / "2026-12-03.json").write_text("{kaputt", encoding="utf-8")
    assert briefing_zeilen(date(2026, 12, 3), KONFIG, tmp_path) == ["Briefing-Archiv: 2026-12-03.json ungültig"]


def test_quittierte_ungueltige_datei_wird_nicht_gemeldet(tmp_path):
    schreibe(tmp_path, "2026-11-30")
    (tmp_path / "2026-11-19.json").write_text("{kaputt", encoding="utf-8")
    assert briefing_zeilen(date(2026, 11, 30), KONFIG, tmp_path) == []


def test_warnung_ist_keine_meldung(tmp_path):
    schreibe(tmp_path, "2026-11-30", nachrichten=[])                              # „keine Nachrichten“ = Warnung, gültig
    assert briefing_zeilen(date(2026, 11, 30), KONFIG, tmp_path) == []


# --- Kurzfassung ---------------------------------------------------------------------------------------------------
@pytest.fixture
def journal(tmp_path):
    j = Journal(tmp_path / "journal.sqlite")
    j.buch_anlegen("real", 500.0)
    j.buchwert_speichern("real", "2026-12-03", 512.34, 5.0, 513.10)
    yield j
    j.schliessen()


def test_kurzfassung_zeigt_briefing_zeilen_ohne_sofortmeldung(journal):
    jetzt = datetime(2026, 12, 3, 18, 40)
    erg = Laufergebnis(jetzt, xetra=date(2026, 12, 3), nyse=date(2026, 12, 2), abgleich="ok",
                       briefing=["Briefing-Archiv: 2026-12-03.json ungültig"])
    assert "Briefing-Archiv: 2026-12-03.json ungültig" in bn.kurzfassung(erg, journal, {"buecher": {"real": {}}})
    assert erg.sofort == []
    ohne = Laufergebnis(jetzt, xetra=date(2026, 12, 3), nyse=date(2026, 12, 2), abgleich="ok")
    assert "Briefing-Archiv" not in bn.kurzfassung(ohne, journal, {"buecher": {"real": {}}})
