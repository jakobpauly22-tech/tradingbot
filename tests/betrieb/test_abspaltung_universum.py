"""S5-Erweiterung auf das Prognose-Universum (Jakob 22.12.2026; docs/ABSPALTUNGEN.md, Abschnitt 9): Ex-Tag, Kursfaktor, Gegenprobe
des Rückgangs, Ersatz durch Flex, keine Meldung per Telegram."""
from datetime import date, datetime

import numpy as np
import pandas as pd
import pytest

import tradingbot.betrieb.speicher as speicher
from tradingbot.backtest.tresor import betriebsmodus
from tradingbot.betrieb import abspaltung_universum as au, abspaltung_vorwarnung as av, prognose_vorwaerts as pv
from tradingbot.daten.sec import SecGesperrt

from test_kapitalmassnahmen_a2 import j  # noqa: F401
from test_prognose_abspaltungen_flex import erfassen, gebucht  # noqa: F401

T = pd.Timestamp
EX = T("2026-10-01")
TAGE = pd.bdate_range("2026-05-25", "2026-10-09")


def _reihe(vor, ex, schwankung=0.01):
    """Kurse mit wechselnder Tagesrendite ±schwankung bis `vor` am Vortag, danach konstant `ex`."""
    k = pd.Series(float(ex), index=TAGE)
    n = (TAGE < EX).sum()
    r = np.where(np.arange(n) % 2 == 0, 1 + schwankung, 1 / (1 + schwankung))
    pfad = np.cumprod(r)
    k.iloc[:n] = vor * pfad / pfad[-1]
    return pd.DataFrame({"close": k, "split": 1.0, "dividende": 0.0})


def _quelle(**reihen):
    leer = pd.DataFrame(columns=["close", "split", "dividende"], index=pd.DatetimeIndex([]), dtype=float)
    return lambda s, von, bis: reihen.get(s, leer).loc[T(von):T(bis)] if s in reihen else leer


def _markt():
    return _reihe(100, 100, 0.0)


def _tochter(kurs, ab="2026-10-01"):
    k = _reihe(kurs, kurs, 0.0)
    return k[k.index >= T(ab)]


EREIGNIS = {"symbol": "MUT", "cik": 7, "termin": "2026-10-01", "belege": ["a-1"], "verhaeltnis": 0.5, "verhaeltnis_art": "endgültig",
            "verhaeltnis_quelle": "a-1 vom 2026-09-10", "verhaeltnis_erwartet": None, "tochter": "TOC", "unklar": []}


def _bewerten(c_ex=80.0, c_t=40.0, heute=date(2026, 10, 8), yahoo=(date(2026, 10, 1),), ereignis=EREIGNIS, tochter=None, schwankung=0.01):
    q = _quelle(MUT=_reihe(100, c_ex, schwankung), TOC=_tochter(c_t) if tochter is None else tochter, SPY=_markt())
    return au.bewerten(ereignis, heute, q, lambda *a: list(yahoo))


# --- Rechnung von Hand ----------------------------------------------------------------------------------------------------
def test_gegenprobe_von_hand_ip_dssmith():
    """8-K 0001628280-26-075360 und Tiingo-Rohkurse: (32,05 + 0,36 · 8,74) / 32,73 − 1 + 0,95 % = +8,5 %; abgegeben 9,6 %."""
    p = au.gegenprobe(32.73, 32.05, 8.74, 0.36, 721.14 / 728.08 - 1, sigma=1.0)        # σ so groß, dass nur d/2 entscheidet
    assert p["rest"] == pytest.approx(0.0849, abs=1e-4) and p["anteil"] == pytest.approx(0.0961, abs=1e-4) and not p["bestanden"]
    assert au.kursfaktor(32.05, 8.74, 0.36) == pytest.approx(1.09817, abs=1e-5)


@pytest.mark.parametrize("c_ex, sigma, ok", [(80, 0.01, True), (82.9, 0.01, True), (83.1, 0.01, False),   # 3 σ = 3 %
                                             (89.9, 0.2, True), (90.1, 0.2, False),                       # d / 2 = 10 %
                                             (100, 0.2, False)])                                          # gar kein Rückgang: falscher Tag
def test_gegenprobe_beide_grenzen(c_ex, sigma, ok):
    assert au.gegenprobe(100, c_ex, 40, 0.5, 0.0, sigma)["bestanden"] is ok


def test_marktbewegung_wird_herausgerechnet():
    assert not au.gegenprobe(100, 75, 40, 0.5, 0.0, 0.01)["bestanden"] and au.gegenprobe(100, 75, 40, 0.5, -0.05, 0.01)["bestanden"]


def test_sigma_nur_vor_dem_ex_tag_und_mit_mindestzahl():
    m, s = _reihe(100, 10), _markt()                         # der Sprung am Ex-Tag selbst darf nicht zählen
    assert au.sigma_vor(m, s, EX) == pytest.approx(0.01, rel=0.05)
    assert au.sigma_vor(m[m.index >= T("2026-08-10")], s, EX) is None
    m.loc[T("2026-09-01"):, "close"] /= 2                     # echter Split im Fenster: kein Sprung
    m.loc[T("2026-09-01"), "split"] = 2.0
    assert au.sigma_vor(m, s, EX) == pytest.approx(0.01, rel=0.05)


# --- Ex-Tag und Status -------------------------------------------------------------------------------------------------------
def test_ex_tag_yahoo_vor_tochter_sonst_nichts():
    t = _tochter(40, "2026-10-02")
    assert au.ex_tag_bestimmen(EX.date(), [date(2026, 10, 1)], t) == (date(2026, 10, 1), "Yahoo-Ereignis")
    assert au.ex_tag_bestimmen(EX.date(), [date(2026, 9, 20)], t) == (date(2026, 10, 2), "erster Handelstag der Tochter")
    assert au.ex_tag_bestimmen(EX.date(), [], _tochter(40, "2026-10-08")) is None


def test_eintrag_mit_quelle_sec():
    b = _bewerten()
    assert b["status"] == au.EINGETRAGEN
    e = b["eintrag"]
    assert e["quelle_art"] == "sec" and e["datum"] == "2026-10-01" and e["firma"] == 7 and e["quelle"].startswith("SEC a-1")
    assert e["kursfaktor"] == 1.25                           # (80 + 0,5 · 40) / 80


@pytest.mark.parametrize("kw, status, grund", [
    (dict(c_ex=98.0), au.ABGELEHNT, "Gegenprobe nicht bestanden"),
    (dict(heute=date(2026, 10, 1)), au.OFFEN, "steht noch aus"),
    (dict(ereignis={**EREIGNIS, "verhaeltnis": None, "unklar": ["Verhältnis"]}), au.OFFEN, "Verhältnis nicht eindeutig"),
    (dict(ereignis={**EREIGNIS, "verhaeltnis": None, "unklar": ["Verhältnis"]}, heute=date(2026, 11, 2)), au.ABGELEHNT, "Verhältnis"),
    (dict(yahoo=(), tochter=_tochter(40)[:0]), au.OFFEN, "Ex-Tag nicht belegt"),
    (dict(tochter=_tochter(40)[:0]), au.OFFEN, "Schlusskurs am Ex-Tag"),
])
def test_sonst_kein_eintrag(kw, status, grund):
    b = _bewerten(**kw)
    assert b["status"] == status and grund in b["grund"] and "eintrag" not in b


def test_ereignisse_nur_bei_eindeutigem_verhaeltnis():
    def m(**k):
        return {"symbol": "A", "cik": 1, "filed": "2026-09-01", "schluessel": "x", "termin": None, "verhaeltnis": None, "tochter_symbol": None,
                "verhaeltnis_einheit": "Aktie", "kurs_einheit": "Aktie", **k}
    (e,) = au.ereignisse([m(termin="2026-09-30"), m(filed="2026-09-10", termin="2026-10-01", verhaeltnis=0.5), m(tochter_symbol="B"), m(symbol="C")])
    assert e["termin"] == "2026-10-01" and e["unklar"] == [] and (e["verhaeltnis"], e["tochter"]) == (0.5, "B")
    (e,) = au.ereignisse([m(termin="2026-10-01", verhaeltnis=0.5, tochter_symbol="B"), m(verhaeltnis=1.0)])
    assert e["unklar"] == ["Verhältnis"] and e["verhaeltnis"] is None
    flex = au.ereignisse([m(filed="2026-12-11", termin="2027-01-04"), m(filed="2026-12-14", termin="2027-12-31")])
    assert [x["termin"] for x in flex] == ["2027-01-04", "2027-12-31"]     # Fehllesung verdeckt den richtigen Termin nicht


# --- Lauf --------------------------------------------------------------------------------------------------------------------
@pytest.fixture
def betrieb(tmp_path, monkeypatch):
    def betriebspfad(relativ="", **kw):
        p = tmp_path / "betrieb" / relativ
        p.parent.mkdir(parents=True, exist_ok=True)
        return p
    monkeypatch.setattr(speicher, "betriebspfad", betriebspfad)
    with betriebsmodus("Test", protokoll=tmp_path / "log"):
        yield


def _universum(*titel):
    return pd.DataFrame([{"ticker": t, "cik": c, "von": T("2020-01-01"), "bis": pd.NaT} for t, c in titel])


MELDUNG_8K = {"schluessel": "a-1", "cik": 7, "symbol": "MUT", "quelle": "8-K der Mutter", "form": "8-K", "filed": "2026-09-10", "termin": "2026-10-01",
              "tochter": None, "verhaeltnis": 0.5, "verhaeltnis_einheit": "Aktie", "verhaeltnis_art": "endgültig", "tochter_symbol": "TOC",
              "kurs_einheit": "Aktie", "ausschnitt": "", "url": ""}


def _lauf(monkeypatch, heute, *, c_ex=80.0, meldungen=None, uni=(("MUT", 7), ("ALT", 8)), abgefragt=None):
    def acht_k(client, cik, symbol, seit, bis, fehler):
        if abgefragt is not None:
            abgefragt.append((symbol, seit, bis))
        if meldungen == "gesperrt":
            raise SecGesperrt("HTTP 403")
        return [MELDUNG_8K] if symbol == "MUT" and seit <= date(2026, 9, 10) <= bis else []
    monkeypatch.setattr(av, "acht_k_pruefen", acht_k)
    q = _quelle(MUT=_reihe(100, c_ex), TOC=_tochter(40), SPY=_markt())
    return au.lauf(None, _universum(*uni), heute=heute, kurse=q, yahoo_tage=lambda *a: [date(2026, 10, 1)], bestaetigt=[])


def test_lauf_erst_offen_dann_genau_ein_eintrag_nie_telegram(betrieb, monkeypatch):
    z = _lauf(monkeypatch, date(2026, 9, 12))
    assert any("steht noch aus" in x for x in z) and pv.ungepruefte_abspaltungen() == []
    abgefragt = []
    z += _lauf(monkeypatch, date(2026, 10, 8), abgefragt=abgefragt)
    assert abgefragt[0][1] == date(2026, 9, 9)               # Fenster ab dem letzten Lauf minus 3 Tage
    (e,) = pv.ungepruefte_abspaltungen()
    assert e["quelle_art"] == "sec" and pv.abspaltungen_fuer_labels([])[0]["kursfaktor"] == 1.25
    z += _lauf(monkeypatch, date(2026, 10, 15))
    assert len(pv.ungepruefte_abspaltungen()) == 1 and av.meldungen_aus_zeilen(z) == []


def test_nicht_bestandene_gegenprobe_nur_im_protokoll_und_review(betrieb, monkeypatch):
    z = _lauf(monkeypatch, date(2026, 10, 8), c_ex=98.0)
    assert any("Gegenprobe nicht bestanden" in x for x in z) and pv.ungepruefte_abspaltungen() == [] and av.meldungen_aus_zeilen(z) == []
    assert [x["symbol"] for x in au.nicht_eingetragen()] == ["MUT"]
    assert not any("Gegenprobe" in x for x in _lauf(monkeypatch, date(2026, 10, 15), c_ex=98.0))        # einmal, nicht jede Woche

    from test_quartalsreview import GIT, JETZT
    from tradingbot.betrieb import quartalsreview as qr
    r = qr.Review(qr.Quartal(2026, 4), JETZT, {}, [], {}, GIT)
    assert "ohne Eintrag" not in qr.review_md(r)
    r.nicht_eingetragen = au.nicht_eingetragen()
    assert "| MUT | 2026-10-01 | Gegenprobe nicht bestanden" in qr.review_md(r)


def test_ziele_ohne_s5_titel_und_gehaltene_nie_erfasst(betrieb, monkeypatch):
    av.schreibe(av.ZIELE, {"titel": {"MUT": {"cik": 7, "gruende": ["Bestand fundamental_a"]}}})
    av.schreibe(av.VORWARNUNGEN, {"eintraege": [MELDUNG_8K]})
    abgefragt = []
    _lauf(monkeypatch, date(2026, 10, 8), abgefragt=abgefragt)
    assert [a[0] for a in abgefragt] == ["ALT"] and pv.ungepruefte_abspaltungen() == []
    av.schreibe(av.ZIELE, {"titel": {"MUT": {"cik": 7, "gruende": ["Top 40 A"]}}})            # Top 40 ohne Bestand: Meldung von S5 genutzt
    _lauf(monkeypatch, date(2026, 10, 8))
    assert len(pv.ungepruefte_abspaltungen()) == 1


def test_endgueltiges_verhaeltnis_ersetzt_das_erwartete_und_beide_bleiben_stehen(betrieb, monkeypatch):
    def meldung(accn, filed, wert, art, termin=None):
        return {**MELDUNG_8K, "schluessel": accn, "filed": filed, "termin": termin,
                "verhaeltnis": wert, "verhaeltnis_einheit": "ADS", "verhaeltnis_art": art, "tochter_symbol": "TOC", "kurs_einheit": "ADS"}
    erst = meldung("a-1", "2026-09-10", 0.5, "erwartet", "2026-10-01")
    spaeter = meldung("a-2", "2026-10-07", 0.49, "endgültig")
    liste = [erst]
    monkeypatch.setattr(av, "acht_k_pruefen", lambda client, cik, symbol, *a: list(liste) if symbol == "MUT" else [])
    q = _quelle(MUT=_reihe(100, 80), TOC=_tochter(40), SPY=_markt())

    def lauf(heute, quelle=q):
        return au.lauf(None, _universum(("MUT", 7)), heute=heute, kurse=quelle, yahoo_tage=lambda *a: [date(2026, 10, 1)], bestaetigt=[])
    lauf(date(2026, 10, 6))
    (e,) = pv.ungepruefte_abspaltungen()
    assert e["kursfaktor"] == 1.25 and "Verhältnis 0.5 erwartet (a-1 vom 2026-09-10)" in e["quelle"]
    liste.append(spaeter)
    z = lauf(date(2026, 10, 8), _quelle())                      # Kurse fehlen: alter Eintrag bleibt
    assert any("noch nicht übernommen" in x for x in z) and pv.ungepruefte_abspaltungen() == [e]
    lauf(date(2026, 10, 8))
    (n,) = pv.ungepruefte_abspaltungen()
    assert n["kursfaktor"] == pytest.approx(1.245) and "0.49 endgültig (a-2 vom 2026-10-07), zuvor erwartet 0.5 (a-1 vom 2026-09-10)" in n["quelle"]
    alle = pv.ungeprueft_lesen(speicher.betriebspfad(pv.UNGEPRUEFT_DATEI))
    assert [s["art"] for s in alle] == ["eintrag", "ersetzt", "eintrag"] and alle[0]["kursfaktor"] == 1.25
    lauf(date(2026, 10, 15))
    assert len(pv.ungeprueft_lesen(speicher.betriebspfad(pv.UNGEPRUEFT_DATEI))) == 3


def test_sperre_der_sec_bricht_nur_die_erweiterung_ab_und_wiederholt_das_fenster(betrieb, monkeypatch):
    _lauf(monkeypatch, date(2026, 9, 5))
    z = _lauf(monkeypatch, date(2026, 9, 12), meldungen="gesperrt")
    assert "abgebrochen" in z[0] and av.lies(au.ABLAGE)["bis"] == "2026-09-05"
    assert av.meldungen_aus_zeilen(z) == []


def test_werkzeug_faengt_jeden_fehler(monkeypatch):
    import importlib.util
    from tradingbot.konfiguration import PROJEKT_WURZEL

    spec = importlib.util.spec_from_file_location("sec_akt", PROJEKT_WURZEL / "tools" / "sec_aktualisieren.py")
    w = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(w)
    monkeypatch.setattr(au, "lauf", lambda *a, **k: 1 / 0)
    (z,) = w._universum_abspaltungen(None, None)
    assert "nicht geprüft (ZeroDivisionError" in z and not z.startswith("MELDUNG")


# --- Flex ersetzt SEC ----------------------------------------------------------------------------------------------------------
def test_flex_beleg_ersetzt_sec_eintrag_ohne_etwas_zu_loeschen(gebucht, tmp_path):  # noqa: F811
    datei = tmp_path / "u.jsonl"
    sec = {"art": "eintrag", "quelle_art": "sec", "firma": 1166691, "ticker": "CMCSA", "datum": "2026-01-06", "kursfaktor": 1.05, "quelle": "SEC x"}
    pv._ungeprueft_anhaengen(datei, datei, [sec])
    vorher = datei.read_bytes()
    m = erfassen(gebucht, datei)
    assert datei.read_bytes().startswith(vorher) and any("durch den Flex-Beleg ersetzt" in x for x in m)
    assert [s["art"] for s in pv.ungeprueft_lesen(datei)] == ["eintrag", "eintrag", "ersetzt"]
    (e,) = pv.abspaltungen_fuer_labels([], datei)
    assert e["quelle"].startswith("Flex CA:66") and e["kursfaktor"] == pytest.approx(1.057689)
    stand = datei.read_bytes()
    assert erfassen(gebucht, datei) == [] and datei.read_bytes() == stand
