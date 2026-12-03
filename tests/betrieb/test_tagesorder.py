"""US-Käufe als Tagesorder statt Limit-On-Open für Titel einer Liste (Jakob 03.12.2026, Anlass P/Everpure): Orderaufbau,
Sperre während der US-Sitzung, TIF im Journal, Markierung der Ausführungen mit Abweichung zur Eröffnung und gesonderter
Kennzeichnung bei Eröffnung über dem Limit (Kauf, den der Backtest nicht kennt)."""
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from tradingbot.betrieb.journal import Journal
from tradingbot.betrieb.tageslauf import TAGESORDER_UEBER_LIMIT, einlesen
from tradingbot.broker.basis import Auftrag, SendenGesperrt
from tradingbot.broker.ibkr import IbkrBroker, tif_us_kauf, us_handel_offen
from tradingbot.konfiguration import lade_konfiguration

NACH_SCHLUSS = datetime(2026, 12, 3, 21, 30, tzinfo=timezone.utc)      # 16:30 New York
IN_SITZUNG = datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc)         # 10:00 New York


def _broker(tmp_path):
    from tests.broker.test_ibkr import IBAttrappe, betrieb
    return IbkrBroker(betrieb(True), tmp_path, host="127.0.0.1", port=4002, client_id=7, modus="paper", ib=IBAttrappe())


def test_konfiguration_nur_p():
    """Liste zunächst nur P; BF-B bleibt OPG, solange es geht (Jakob 03.12.2026)."""
    b = lade_konfiguration("betrieb")
    assert b["orders"]["kauf_tagesorder_statt_opg"] == ["P"]
    assert tif_us_kauf(Auftrag("fundamental_b", "x", "P", 1, 4, 113.71, "aktie", "USD"), b) == "DAY"
    assert tif_us_kauf(Auftrag("fundamental_a", "y", "BF-B", 1, 4, 31.0, "aktie", "USD"), b) == "OPG"


def test_us_handel_offen():
    assert us_handel_offen(IN_SITZUNG)
    assert us_handel_offen(datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc))          # vor der Eröffnung: Tagesorder liefe heute
    assert not us_handel_offen(NACH_SCHLUSS)
    assert not us_handel_offen(datetime(2026, 12, 5, 15, 0, tzinfo=timezone.utc))      # Samstag
    assert not us_handel_offen(datetime(2026, 12, 25, 15, 0, tzinfo=timezone.utc))     # Weihnachten, NYSE geschlossen


def test_p_als_tagesorder_mit_gleichem_limit(tmp_path):
    b = _broker(tmp_path)
    erg = b.sende(Auftrag("fundamental_b", "fundamental_b-20261203-P-K", "P", 1, 4, 113.71, "aktie", "USD"), set(), jetzt=NACH_SCHLUSS)
    k, o = b.ib.gesendet[-1]
    assert (o.orderType, o.tif, o.action) == ("LMT", "DAY", "BUY") and k.conId == 208813725
    assert 113.71 - 0.02 < o.lmtPrice <= 113.71                          # nur auf die Kursstufe abgerundet
    assert erg.tif == "DAY" and erg.status == "angenommen"
    erg2 = b.sende(Auftrag("fundamental_a", "u1", "AAPL", 1, 2, 150.0, "aktie", "USD"), set(), jetzt=IN_SITZUNG)
    assert b.ib.gesendet[-1][1].tif == "OPG" and erg2.tif == "OPG"     # übrige US-Käufe unverändert


def test_tagesorder_waehrend_us_sitzung_gesperrt(tmp_path):
    b = _broker(tmp_path)
    with pytest.raises(SendenGesperrt, match="nach dem US-Schluss"):
        b.sende(Auftrag("fundamental_b", "v", "P", 1, 4, 113.71, "aktie", "USD"), set(), jetzt=IN_SITZUNG)
    assert b.ib.gesendet == []


# --- Journal und Einlesen ----------------------------------------------------------------------------------------------
def _journal(tmp_path, tif="DAY", vid="fundamental_b-20261203-P-K", ticker="P", limit=113.71):
    j = Journal(tmp_path / "journal.sqlite")
    j.db.execute("INSERT INTO vorschlaege (id, erstellt, signaltag, buch, ticker, art, waehrung, richtung, stueck, limit_preis, "
                 "letzter_kurs_eur, frei, status, freigabe_bis) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (vid, "2026-12-03T22:20:00", "2026-12-03", "fundamental_b", ticker, "aktie", "USD", 1, 4, limit, 96.0, 1,
                  "freigegeben", "2026-12-03T23:59:59"))
    j.status_setzen(vid, "gesendet", order_id="350", tif=tif)
    return j


def _fill(preis, vid="fundamental_b-20261203-P-K", ticker="P", exec_id="e1"):
    return {"exec_id": exec_id, "order_ref": f"fundamental_b:{vid}", "ticker": ticker, "boerse": "NYSE", "richtung": 1, "stueck": 4.0,
            "preis": preis, "waehrung": "USD", "gebuehr": 1.0, "gebuehr_waehrung": "USD", "zeit": "2026-12-04 14:31:10+00:00"}


def _zeile(j, exec_id="e1"):
    return dict(j.db.execute("SELECT tagesorder, eroeffnung, abweichung_eroeffnung, eroeffnung_ueber_limit FROM ausfuehrungen "
                             "WHERE exec_id=?", (exec_id,)).fetchone())


def test_tif_im_journal(tmp_path):
    j = _journal(tmp_path)
    assert j.db.execute("SELECT tif FROM vorschlaege").fetchone()[0] == "DAY"
    j.status_setzen("fundamental_b-20261203-P-K", "ausgefuehrt")              # späterer Status lässt tif stehen
    assert j.db.execute("SELECT tif FROM vorschlaege").fetchone()[0] == "DAY"


def test_ausfuehrung_markiert_mit_abweichung(tmp_path):
    j = _journal(tmp_path)
    protokoll = []
    einlesen(j, SimpleNamespace(ausfuehrungen=lambda: [_fill(110.40)]), {"USD": 1.16}, protokoll=protokoll,
             eroeffnung=lambda t, d: 109.85)
    z = _zeile(j)
    assert z["tagesorder"] == 1 and z["eroeffnung_ueber_limit"] == 0
    assert z["abweichung_eroeffnung"] == pytest.approx(110.40 / 109.85 - 1)
    assert any("Tagesorder statt OPG" in p and "nicht über dem Limit" in p for p in protokoll)
    assert not j.db.execute("SELECT 1 FROM ereignisse WHERE art='tagesorder_ueber_limit'").fetchone()


def test_eroeffnung_ueber_limit_gesondert(tmp_path):
    """Eröffnung über dem Limit: der Backtest hätte die Order verfallen lassen – Kennzeichnung und Ereignis."""
    j = _journal(tmp_path)
    protokoll = []
    einlesen(j, SimpleNamespace(ausfuehrungen=lambda: [_fill(113.70)]), {"USD": 1.16}, protokoll=protokoll,
             eroeffnung=lambda t, d: 115.20)
    z = _zeile(j)
    assert z["tagesorder"] == 1 and z["eroeffnung_ueber_limit"] == 1
    assert any(TAGESORDER_UEBER_LIMIT in p for p in protokoll)
    e = j.db.execute("SELECT buch, text FROM ereignisse WHERE art='tagesorder_ueber_limit'").fetchone()
    assert e["buch"] == "fundamental_b" and "115.2000" in e["text"] and "113.7100" in e["text"]


def test_eroeffnung_fehlt_wird_nachgeholt(tmp_path):
    j = _journal(tmp_path)
    protokoll = []
    einlesen(j, SimpleNamespace(ausfuehrungen=lambda: [_fill(110.40)]), {"USD": 1.16}, protokoll=protokoll,
             eroeffnung=lambda t, d: None)
    z = _zeile(j)
    assert z["tagesorder"] == 1 and z["eroeffnung"] is None and z["eroeffnung_ueber_limit"] is None
    assert any("nachgeholt" in p for p in protokoll)
    protokoll = []
    einlesen(j, SimpleNamespace(ausfuehrungen=lambda: []), {"USD": 1.16}, protokoll=protokoll, eroeffnung=lambda t, d: 114.0)
    z = _zeile(j)
    assert z["eroeffnung"] == 114.0 and z["eroeffnung_ueber_limit"] == 1
    assert any(TAGESORDER_UEBER_LIMIT in p for p in protokoll)


def test_opg_ausfuehrung_nicht_markiert(tmp_path):
    j = _journal(tmp_path, tif="OPG")
    einlesen(j, SimpleNamespace(ausfuehrungen=lambda: [_fill(110.40)]), {"USD": 1.16}, protokoll=[], eroeffnung=lambda t, d: 115.0)
    z = _zeile(j)
    assert z["tagesorder"] == 0 and z["eroeffnung_ueber_limit"] is None
