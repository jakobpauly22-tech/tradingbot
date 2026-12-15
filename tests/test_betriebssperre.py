"""Testsperre Betriebsbereich (Jakob 15.12.2026): Schreiben unter daten/betrieb/ bricht ab und wird erfasst; Lesen und
Schreiben anderswo bleiben erlaubt. Jeder Test räumt `VERSUCHE` selbst, damit die Fixture ihn nicht fehlschlagen lässt."""
import os
import shutil
import sqlite3
from pathlib import Path

import pytest

import _betriebssperre as sperre

BETRIEB = Path(__file__).parents[1] / "daten" / "betrieb"
ZIEL = BETRIEB / "_testsperre_darf_nie_entstehen.txt"


@pytest.mark.parametrize("versuch", [
    lambda: open(ZIEL, "w"),
    lambda: open(ZIEL, "a", encoding="utf-8"),
    lambda: ZIEL.write_text("x"),
    lambda: os.open(ZIEL, os.O_WRONLY | os.O_CREAT),
    lambda: (BETRIEB / "_testsperre_ordner").mkdir(),
    lambda: sqlite3.connect(ZIEL.with_suffix(".sqlite")),
    lambda: shutil.copyfile(__file__, ZIEL),
])
def test_schreiben_im_betriebsbereich_gesperrt(versuch):
    with pytest.raises(sperre.BetriebSchreibGesperrt):
        versuch()
    assert sperre.VERSUCHE and not ZIEL.exists() and not (BETRIEB / "_testsperre_ordner").exists()
    sperre.VERSUCHE.clear()


def test_abgefangener_versuch_bleibt_erfasst():
    try:
        open(ZIEL, "w")
    except Exception:  # noqa: BLE001 – wie Code, der „nie wirft“
        pass
    assert len(sperre.VERSUCHE) == 1 and "_testsperre_darf_nie_entstehen" in sperre.VERSUCHE[0]
    sperre.VERSUCHE.clear()


def test_lesen_und_anderswo_schreiben_erlaubt(tmp_path):
    log = BETRIEB / "betriebsfreigaben.log"
    if log.exists():
        log.read_bytes()
    BETRIEB.mkdir(parents=True, exist_ok=True)                     # vorhandener Ordner: kein neuer Ordner, erlaubt
    (tmp_path / "x.txt").write_text("ok")
    sqlite3.connect(tmp_path / "j.sqlite").close()
    journal = BETRIEB / "journal.sqlite"
    if journal.exists():
        sqlite3.connect(f"file:{journal.as_posix()}?mode=ro", uri=True).close()
    assert sperre.VERSUCHE == []
