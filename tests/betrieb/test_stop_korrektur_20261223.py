"""Korrektur der Stops von IUSA und EUNN (tools/stop_korrektur_20261223.py): Zweitquelle, Ausführungskurs, Abbruch bei gerissenem Stop."""
import importlib.util
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from tradingbot.betrieb import kursluecken
from tradingbot.betrieb.journal import Journal

spec = importlib.util.spec_from_file_location("stop_korrektur", Path(__file__).resolve().parents[2] / "tools" / "stop_korrektur_20261223.py")
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)
ATR = {"IUSA.DE": 1.0863974808488293, "EUNN.DE": 1.1372772763025707}


@pytest.fixture
def journal(tmp_path):
    j = Journal(tmp_path / "journal.sqlite")
    j.buch_anlegen("crossover", 10_000.0)
    pos = {}
    for t, preis, stueck in (("IUSA.DE", 68.6, 34), ("EUNN.DE", 72.7, 7)):
        falsch = w.FALSCHE_EROEFFNUNG[t]
        j.ausfuehrung(t, f"crossover:crossover-20261218-{t}-K", t, 1, stueck, preis, 3.0, "2026-12-21T03:01:57", eroeffnung=falsch)
        pos[t] = {"kauf_tag": "2026-12-21", "stop": falsch - 2 * ATR[t], "atr_signal": ATR[t]}
    j.zustand_speichern("crossover", {"signaltag": "2026-12-22", "vor": {"positionen": pos}, "nach": {"positionen": pos}})
    yield j
    j.schliessen()


def _reihe(monkeypatch, schluss=67.9):
    monkeypatch.setattr(kursluecken, "eroeffnung_aus_ablage",
                        lambda k, tag, t: kursluecken.Eroeffnung(68.34, "Alpha Vantage, abgerufen 22.12.2026") if t == "IUSA.DE" else None)
    return lambda t: pd.DataFrame({"open": [1.0, 1.0], "close": [70.0, schluss if t == "IUSA.DE" else 72.42]},
                                  index=pd.DatetimeIndex(["2026-12-18", "2026-12-22"]))


def test_korrektur_und_zweiter_aufruf_bricht_ab(journal, monkeypatch):
    reihe = _reihe(monkeypatch)
    k, fehler = w.plan(journal, reihe, 2.0, date(2026, 12, 22))
    assert fehler == [] and [round(x["neu"], 2) for x in k] == [66.17, 70.43] and k[0]["ohne_schluss"] == [date(2026, 12, 21)]
    w.anwenden(journal, k)
    z = journal.zustand("crossover")
    for teil in ("vor", "nach"):
        assert [round(z[teil]["positionen"][t]["stop"], 2) for t in ATR] == [66.17, 70.43]
        assert z[teil]["stops_vorlaeufig"]["EUNN.DE"]["quelle"] == kursluecken.AUSFUEHRUNG
    assert [tuple(r) for r in journal.db.execute("SELECT eroeffnung, eroeffnung_quelle FROM ausfuehrungen ORDER BY ticker")] == [
        (None, None), (68.34, "Alpha Vantage, abgerufen 22.12.2026")]
    assert journal.db.execute("SELECT COUNT(*) FROM ereignisse WHERE art='korrektur'").fetchone()[0] == 2
    assert len(w.plan(journal, reihe, 2.0, date(2026, 12, 22))[1]) == 2


def test_kein_rueckwirkender_ausstieg(journal, monkeypatch):
    _, fehler = w.plan(journal, _reihe(monkeypatch, schluss=66.10), 2.0, date(2026, 12, 22))    # über dem alten, unter dem neuen Stop
    assert len(fehler) == 1 and "rückwirkend" in fehler[0]
