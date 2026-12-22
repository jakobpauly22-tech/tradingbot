"""G1 (Jakob 21.12.2026): vorläufiger Anspruch aus einer Abspaltung zwischen Ex-Tag und Flex-Buchung, nur im Buchwert.

Nachgestellt mit CMCSA/Versant wie die Abnahme S7: 22 CMCSA in Buch A, 1 VSNT je 25 CMCSA, Ex-Tag 05.01.2026 (Yahoo-
Ereignis), VSNT schließt am 07.01.2026 bei 33,27 USD. Handrechnung: 22 × 0,04 = 0,88 VSNT × 33,27 = 29,2776 USD / 1,10
= 26,616 € im Buchwert."""
from pathlib import Path

import pandas as pd
import pytest

from tradingbot.betrieb import abspaltung_anspruch as aa
from tradingbot.betrieb import abspaltung_vorwarnung as av

from test_kapitalmassnahmen_a2 import j  # noqa: F401
from test_kapitalmassnahmen_a4 import BAR_S7, _s7_buchen, kauf_vor_ex, kurse_ohne_ereignis, kurse_s7, versant

WERT = 22 * 0.04 * 33.27 / 1.10


AKTIEN = {"verhaeltnis_einheit": "Aktie", "verhaeltnis_art": "endgültig", "kurs_einheit": "Aktie"}


def stand(verhaeltnis=0.04, symbol="VSNT", termin="2026-01-02", zusatz=(), **einheit):
    return {"stand": "2026-01-03T10:00:00", "eintraege": [
        {"schluessel": "0001166691-25-000999", "cik": 1166691, "symbol": "CMCSA", "quelle": "8-K der Mutter", "form": "8-K",
         "filed": "2025-12-10", "termin": termin, "tochter": None, "verhaeltnis": verhaeltnis, "tochter_symbol": None,
         **AKTIEN, **einheit, "ausschnitt": "", "url": ""},
        {"schluessel": "0001234567-25-000001", "cik": 1166691, "symbol": "CMCSA", "quelle": "Form 10 der Tochter", "form": "10-12B",
         "filed": "2025-11-20", "termin": None, "tochter": "VERSANT MEDIA GROUP", "verhaeltnis": None, "tochter_symbol": symbol,
         "ausschnitt": "", "url": ""}, *zusatz]}


def rechne(j, st=None, tag="2026-01-07", kurse=None, abgesagt=None, buecher=("crossover", "fundamental_a")):  # noqa: F811
    zwei = kurse or kurse_s7()                                     # S7-Attrappen nehmen (Ticker, Tag); Tageslauf (Ticker, Tag, Art)
    return aa.ansprueche(j, list(buecher), stand() if st is None else st, tag, tag, lambda t, bis, art: zwei(t, bis), 1.10, abgesagt)


@pytest.mark.parametrize("text, wert", [
    ("holders will receive one share of Corteva common stock for every three shares of DowDuPont common stock held", 1 / 3),
    ("one share of WK Kellogg Co common stock for every four shares of Kellanova common stock", 0.25),
    ("Comcast shareholders will receive 1 share of Versant Class A common stock for every 25 shares of Comcast Class A", 0.04),
    ("0.241917 shares of WBD common stock for each share of Magallanes common stock", 0.241917),
    ("one share of Carrier common stock and one-half share of Otis common stock for each share of UTC", None),   # zwei Töchter
    ("the board approved the spin-off; the distribution ratio will be announced later", None),
])
def test_verhaeltnis_aus_text(text, wert):
    r = aa.verhaeltnis_aus_text(text)
    assert r == (None if wert is None else pytest.approx(wert))


def test_symbol_aus_text():
    t = "Our common stock will be listed on Nasdaq under the symbol “VSNT”. Comcast trades under the symbol “CMCSA”."
    assert aa.symbol_aus_text(t, "CMCSA") == "VSNT"
    assert aa.symbol_aus_text(t + " Class B under the symbol “VSNTB”", "CMCSA") is None
    assert aa.symbol_aus_text("no listing yet", "CMCSA") is None


def test_anspruch_ab_ex_tag_im_buchwert(j):  # noqa: F811
    kauf_vor_ex(j)
    werte, m = rechne(j)
    assert werte == {"fundamental_a": pytest.approx(WERT)} and WERT == pytest.approx(26.616, abs=0.001)
    text = next(x for x in m if x.startswith("fundamental_a: vorläufiger Anspruch"))
    assert "Ex-Tag 05.01.2026, Ex-Tag laut Yahoo-Ereignis" in text and "0.8800 VSNT × 33.27 USD" in text and "vorläufig" in text
    g = aa.gespeichert(j)
    assert len(g) == 1 and g.iloc[0]["stueck"] == pytest.approx(0.88) and g.iloc[0]["tag"] == "2026-01-07"
    rechne(j)                                                       # zweiter Lauf am selben Tag ersetzt, verdoppelt nicht
    assert len(aa.gespeichert(j)) == 1
    assert rechne(j, tag="2026-01-02")[0] == {}                      # vor dem Ex-Tag kein Anspruch


def test_ex_tag_aus_vorwarnung_ohne_yahoo_ereignis(j):  # noqa: F811
    kauf_vor_ex(j)
    werte, m = rechne(j, kurse=kurse_ohne_ereignis())
    assert werte["fundamental_a"] == pytest.approx(WERT)
    assert any("Ex-Tag 05.01.2026, Ex-Tag laut Vorwarnung 0001166691-25-000999" in x for x in m)


def test_flex_buchung_loest_den_anspruch_ab(j):  # noqa: F811
    kauf_vor_ex(j)
    beleg = versant(0, BAR_S7)
    beleg[0]["reportDate"] = "20260105"
    erg, _ = _s7_buchen(j, beleg, "CA:66")
    assert erg[0].ok
    werte, m = rechne(j)
    assert werte == {} and not any("vorläufiger Anspruch" in x for x in m) and aa.gespeichert(j).empty   # keine Doppelzählung
    werte, m = rechne(j, st=stand(verhaeltnis=0.05))                 # Vorwarnung mit anderem Verhältnis: Meldung, Buchung gilt
    assert werte == {} and any("laut Flex CA:66 im Verhältnis 0.04" in x and "Flex-Buchung gilt" in x for x in m)


@pytest.mark.parametrize("st, kurse, erwartet", [
    (stand(verhaeltnis=None), None, "Verhältnis nicht lesbar"),
    (stand(symbol=None), None, "Tochtersymbol nicht lesbar"),
    (stand(zusatz=[{"schluessel": "x", "symbol": "CMCSA", "quelle": "8-K der Mutter", "form": "8-K", "filed": "2025-12-01",
                    "termin": "2026-01-02", "verhaeltnis": 0.05, "tochter_symbol": None, **AKTIEN}]), None, "Verhältnis uneinheitlich"),
    (stand(), "ohne_tochter", "kein Schlusskurs von VSNT"),
])
def test_ohne_vollstaendige_angaben_nur_meldung(j, st, kurse, erwartet):  # noqa: F811
    kauf_vor_ex(j)
    if kurse == "ohne_tochter":
        mit = kurse_s7()
        kurse = lambda t, tag: mit(t, tag) if t == "CMCSA" else (_ for _ in ()).throw(KeyError(t))  # noqa: E731
    werte, m = rechne(j, st=st, kurse=kurse)
    assert werte == {} and any(erwartet in x and "Scheinverlust" in x for x in m), m


@pytest.mark.parametrize("einheit, text", [
    ({"kurs_einheit": "ADS"}, "Verhältnis in Aktie, Kurs der Tochter in ADS"),
    ({"verhaeltnis_einheit": "ADS"}, "Verhältnis in ADS, Kurs der Tochter in Aktie"),
    ({"verhaeltnis_einheit": None, "kurs_einheit": None}, "unbekannter Einheit"),                 # Eintrag vor dem 22.12.2026
])
def test_verhaeltnis_und_kurs_in_verschiedenen_einheiten_kein_anspruch(j, einheit, text):  # noqa: F811
    kauf_vor_ex(j)
    werte, m = rechne(j, st=stand(**einheit))
    assert werte == {} and any("kein vorläufiger Anspruch" in x and text in x for x in m)
    assert not len(aa.gespeichert(j))
    ads = stand(verhaeltnis_einheit="ADS", kurs_einheit="ADS")
    assert rechne(j, st=ads)[0] == {"fundamental_a": pytest.approx(WERT)}                         # beide ADS: Anspruch


def test_kurs_nicht_in_usd_kein_anspruch(j):  # noqa: F811
    kauf_vor_ex(j)
    zwei = kurse_s7()

    def in_pence(t, bis):
        k = zwei(t, bis).copy()
        if t == "VSNT":
            k.attrs["waehrung"] = "GBp"
        return k
    werte, m = rechne(j, kurse=in_pence)
    assert werte == {} and any("in GBp statt USD" in x for x in m)


def test_endgueltiges_verhaeltnis_ersetzt_das_erwartete_im_anspruch(j):  # noqa: F811
    kauf_vor_ex(j)
    endg = {**stand()["eintraege"][0], "schluessel": "a-9", "filed": "2026-01-02", "termin": None, "verhaeltnis": 0.041}
    werte, m = rechne(j, st=stand(verhaeltnis_art="erwartet", zusatz=[endg]))
    assert werte == {"fundamental_a": pytest.approx(WERT * 0.041 / 0.04)}
    assert "Verhältnis endgültig, Aktie (a-9 vom 2026-01-02)" in aa.gespeichert(j).iloc[0]["quelle"]


def test_ohne_vorwarnung_bestand_oder_nach_absage_nichts(j):  # noqa: F811
    assert rechne(j) == ({}, [])                                     # kein Bestand
    kauf_vor_ex(j)
    assert rechne(j, st={"eintraege": []}) == ({}, [])
    assert rechne(j)[0] != {}                                        # Gegenprobe: mit Vorwarnung gibt es einen
    absage = [{"mutter": "CMCSA", "datum": "2026-01-06", "grund": "Abspaltung abgesagt (Test)"}]
    assert rechne(j, abgesagt=absage) == ({}, [])                    # abgesagt: Anspruch endet
    assert rechne(j, abgesagt=[{**absage[0], "datum": "2025-12-01"}])[0] != {}   # Absage vor der Vorwarnung zählt nicht
    assert rechne(j, abgesagt=[{**absage[0], "mutter": "XYZ"}])[0] != {}


def test_quittierte_echte_abspaltung_behaelt_anspruch_bis_flex_abgesagte_endet(j, monkeypatch):  # noqa: F811
    """Jakob 21.12.2026: quittiert = gesehen, in Ordnung; nur `abspaltung_abgesagt` beendet Anspruch, Meldung und Regel 5."""
    kauf_vor_ex(j)
    quittiert = [{"schluessel": "0001166691-25-000999", "symbol": "CMCSA", "grund": "gesehen", "datum": "2026-01-06", "von": "Jakob"}]
    absage = [{"mutter": "CMCSA", "datum": "2026-01-06", "grund": "abgesagt"}]
    ziele = {"titel": {"CMCSA": {"cik": 1166691, "gruende": ["Bestand fundamental_a"]}}}
    # Meldung und Regel 5: quittiert meldet weiter (mit „quittiert“), abgesagt meldet nicht mehr
    heute = pd.Timestamp("2026-01-09").date()
    assert any("quittiert" in x for x in av.meldungen(stand(), ziele, heute, quittiert))
    assert not any("CMCSA" in x for x in av.meldungen(stand(), ziele, heute, quittiert, absage))
    assert av.regel5(j, ["fundamental_a"], stand(), ziele, heute, [], {}) and not av.regel5(j, ["fundamental_a"], stand(), ziele, heute, [], {}, absage)
    # Anspruch: quittiert ändert nichts (bleibt bis zur Flex-Buchung), abgesagt beendet
    assert rechne(j)[0] != {} and rechne(j, abgesagt=absage)[0] == {}
    # Tageslauf reicht nur die Absage an den Anspruch weiter, nicht die Quittung
    from tradingbot.betrieb import tageslauf as tl
    gesehen = {}
    monkeypatch.setattr(aa, "ansprueche", lambda *a, **k: gesehen.update(abgesagt=a[-1]) or ({}, []))
    monkeypatch.setattr(av, "lies", lambda relativ: None)
    monkeypatch.setattr(av, "schreibe", lambda relativ, inhalt: None)
    monkeypatch.setattr(tl, "_vorwarnung_ziele_ablegen", lambda *a, **k: None)
    from test_tageslauf import KOSTEN, lauf
    from tradingbot.betrieb.journal import Journal
    from tradingbot.konfiguration import lade_konfiguration
    from tradingbot.risiko.manager import RiskManager

    ordner = Path(j.datei).parent
    for zusatz, erwartet in (({"abspaltung_vorwarnung_quittiert": quittiert}, []), ({"abspaltung_abgesagt": absage}, absage)):
        konfig = {n: lade_konfiguration(n) for n in ("betrieb", "technik", "fundamental", "backtest")}
        konfig["betrieb"].update(zusatz)
        jj = Journal(ordner / f"lauf{len(erwartet)}.sqlite")
        rm = RiskManager(lade_konfiguration("risiko"), lade_konfiguration("betrieb"), KOSTEN, ordner / f"rm{len(erwartet)}")
        lauf(jj, rm, vorwarnung=True, konfig=konfig)
        assert gesehen["abgesagt"] == erwartet
        jj.schliessen()


def test_vorwarnung_text_nennt_symbol_und_verhaeltnis():
    e = {**stand()["eintraege"][0], "tochter_symbol": "VSNT"}
    assert "(VSNT, Verhältnis 0.04)" in av.text_eintrag(e)
    assert "Verhältnis" not in av.text_eintrag({**e, "verhaeltnis": None, "tochter_symbol": None})


def test_tageslauf_rechnet_den_anspruch_in_den_buchwert(tmp_path, monkeypatch):
    from test_tageslauf import lauf
    from tradingbot.backtest.kosten import Kostenmodell  # noqa: F401
    from tradingbot.betrieb import tageslauf as tl
    from tradingbot.betrieb.journal import Journal
    from tradingbot.konfiguration import lade_konfiguration
    from tradingbot.risiko.manager import RiskManager
    from test_tageslauf import KOSTEN

    monkeypatch.setattr(av, "lies", lambda relativ: None)
    monkeypatch.setattr(av, "schreibe", lambda relativ, inhalt: None)
    monkeypatch.setattr(tl, "_vorwarnung_ziele_ablegen", lambda *a, **k: None)
    werte = {}
    for name, zu in (("ohne", {}), ("mit", {"fundamental_a": 123.0})):
        monkeypatch.setattr(aa, "ansprueche", lambda *a, _zu=zu, **k: (dict(_zu), ["fundamental_a: vorläufiger Anspruch Test"] if _zu else []))
        jj = Journal(tmp_path / f"{name}.sqlite")
        rm = RiskManager(lade_konfiguration("risiko"), lade_konfiguration("betrieb"), KOSTEN, tmp_path / name)
        e = lauf(jj, rm, vorwarnung=True)
        werte[name] = float(jj.buchwerte("fundamental_a").iloc[-1])
        assert ("fundamental_a: vorläufiger Anspruch Test" in e.meldungen) == bool(zu)
        jj.schliessen()
    assert werte["mit"] - werte["ohne"] == pytest.approx(123.0)
