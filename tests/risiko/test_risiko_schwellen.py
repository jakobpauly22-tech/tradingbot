"""Risiko-Übersicht Schritt 5: Schwellen, Telegram beim Wechsel, Anzeige (docs/RISIKO_UEBERSICHT.md, Abschnitt 8;
Plan freigegeben von Jakob 22.12.2026)."""
from datetime import date, datetime
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from tradingbot.risiko import schwellen as sw, stress as rs, uebersicht as ru, var as rv
from tradingbot.risiko.klumpen import Basis, Posten
from tradingbot.risiko.zuordnung import Zuordnung

from test_risiko_uebersicht import TAG, _berechnen, _buchwerte, _konfig, journal  # noqa: F401

KONFIG = {"schwellen": {"var_10_99": {"core": 0.15, "satellite": 0.10}, "stress_mdd": 0.20,
                        "telegram": ["var_nicht_berechenbar", "ersatz_anteil"]},
          "drift": {"core_einzelaktie": 0.075, "satellite_einzelaktie": 0.125}}
AKTIV = KONFIG["schwellen"]["telegram"]


def _aktie(t):
    return Zuordnung(t, "Einzelaktie", "Aktie", "USA", "D", waehrung_notierung="EUR", waehrung_wirtschaftlich="USD",
                     kennzeichen="exakt")


def _etf(t):
    return Zuordnung(t, "ETF", "Aktien", "USA", "breit gestreut", waehrung_notierung="EUR", waehrung_wirtschaftlich="USD",
                     kennzeichen="Näherung: Indexregion")


def _basis(name, rolle, posten, kasse):
    return Basis(name, rolle, [Posten(t, 1.0, w, z, (name,)) for t, w, z in posten], kasse, {"EUR": kasse}, {})


def _var(name, wert, var10=None, status=rv.OK, ersatz=0.0):
    v = rv.VarErgebnis(name, status, wert, ersatz_anteil=ersatz)
    if var10 is not None:
        v.kennzahlen = {(1, 0.95): {"var": 1.0, "es": 1.2}, (10, 0.99): {"var": var10, "es": var10 * 1.1}}
    return v


def _stress(name, wert, mdds):
    return [rs.StressErgebnis(name, sz, "EUR", st, wert, mdd_prozent=m) for sz, (m, st) in mdds.items()]


def _u(basen, var, stress, bloecke=None):
    return SimpleNamespace(stichtag=TAG, basen=basen, bloecke=bloecke or {}, var=var, stress=stress)


def _befund(befunde, name, schwelle):
    treffer = [b for b in befunde if b.name == name and b.schwelle == schwelle]
    return treffer[0] if treffer else None


def test_grenzen_gleich_ist_unter_knapp_darueber_ist_ueber():
    """VaR(10 T, 99 %) 15 %/10 %, Einzelaktie 7,5 %/12,5 %, Ersatz 25 %, Stress 20 %: Gleichheit gilt als „unter“."""
    core_gleich = _basis("core_gleich", "core", [("AAA", 75.0, _aktie("AAA")), ("SPYI.DE", 825.0, _etf("SPYI.DE"))], 100.0)
    core_ueber = _basis("core_ueber", "core", [("AAA", 75.1, _aktie("AAA")), ("SPYI.DE", 824.9, _etf("SPYI.DE"))], 100.0)
    sat_gleich = _basis("sat_gleich", "satellite", [("BBB", 125.0, _aktie("BBB")), ("IUSA.DE", 775.0, _etf("IUSA.DE"))], 100.0)
    sat_ueber = _basis("sat_ueber", "satellite", [("BBB", 125.1, _aktie("BBB")), ("IUSA.DE", 774.9, _etf("IUSA.DE"))], 100.0)
    basen = {b.name: b for b in (core_gleich, core_ueber, sat_gleich, sat_ueber)}
    var = {"core_gleich": _var("core_gleich", 1000, 150.0, ersatz=0.25), "core_ueber": _var("core_ueber", 1000, 150.1, ersatz=0.2501),
           "sat_gleich": _var("sat_gleich", 1000, 100.0), "sat_ueber": _var("sat_ueber", 1000, 100.1)}
    stress = {"core_gleich": _stress("core_gleich", 1000, {"2020": (-0.20, rs.OK)}),
              "core_ueber": _stress("core_ueber", 1000, {"2020": (-0.2001, rs.EINGESCHRAENKT), "2008": (-0.5, rs.NICHT_AUSSAGEKRAEFTIG)}),
              "sat_gleich": _stress("sat_gleich", 1000, {"2008": (-0.9, rs.NICHT_AUSSAGEKRAEFTIG)}), "sat_ueber": []}
    b = sw.auswerten(_u(basen, var, stress), KONFIG)
    for name, erwartet in (("core_gleich", False), ("core_ueber", True)):
        assert _befund(b, name, sw.VAR10).ueber is erwartet
        assert _befund(b, name, sw.EINZELAKTIE).ueber is erwartet
        assert _befund(b, name, sw.ERSATZ).ueber is erwartet
        assert _befund(b, name, sw.STRESS).ueber is erwartet
    for name, erwartet in (("sat_gleich", False), ("sat_ueber", True)):
        assert _befund(b, name, sw.VAR10).ueber is erwartet
        assert _befund(b, name, sw.EINZELAKTIE).ueber is erwartet
    assert "2020" in _befund(b, "core_ueber", sw.STRESS).text           # nicht aussagekräftiges 2008 zählt nicht
    assert _befund(b, "sat_gleich", sw.STRESS).ueber is None           # nur nicht aussagekräftige Szenarien
    assert "AAA 7,5 %" in _befund(b, "core_ueber", sw.EINZELAKTIE).text
    assert not any(x.ueber for x in b if x.schwelle == sw.VAR_NB)


def test_etf_ohne_drift_rolle_unbekannt_und_bloecke_ohne_rollenschwelle():
    etf = _basis("sat", "satellite", [("IUSA.DE", 900.0, _etf("IUSA.DE"))], 100.0)        # ETF 90 %: keine Drift-Schwelle
    ohne = _basis("neu", None, [("AAA", 900.0, _aktie("AAA"))], 100.0)
    block = _basis("Skalierungsbücher zusammen", None, [("AAA", 900.0, _aktie("AAA"))], 100.0)
    var = {n: _var(n, 1000, 500.0) for n in ("sat", "neu", "Skalierungsbücher zusammen")}
    b = sw.auswerten(_u({"sat": etf, "neu": ohne}, var, {}, bloecke={"skalierung": block}), KONFIG)
    assert _befund(b, "sat", sw.EINZELAKTIE).ueber is False and _befund(b, "sat", sw.VAR10).ueber is True
    for name in ("neu", "Skalierungsbücher zusammen"):
        assert _befund(b, name, sw.VAR10) is None and _befund(b, name, sw.EINZELAKTIE) is None
        assert _befund(b, name, sw.VAR_NB) is not None
    assert _befund(b, "Skalierungsbücher zusammen", sw.VAR_NB).art == "block"


def test_var_nicht_berechenbar_macht_uebrige_var_schwellen_unanwendbar():
    basis = _basis("real", "core", [("SPYI.DE", 500.0, _etf("SPYI.DE"))], 0.0)
    b = sw.auswerten(_u({"real": basis}, {"real": _var("real", 500, status=rv.NICHT_BERECHENBAR)}, {}), KONFIG)
    assert _befund(b, "real", sw.VAR_NB).ueber is True
    assert _befund(b, "real", sw.ERSATZ).ueber is None and _befund(b, "real", sw.VAR10).ueber is None
    z = sw.zeilen(b, TAG)
    assert set(z["kennzahl"]) >= {"schwelle:var_nicht_berechenbar", "schwelle:ersatz_anteil"}
    assert z.loc[z["kennzahl"] == "schwelle:ersatz_anteil", "wert"].isna().all()


def _nb(name, ueber):
    return sw.Befund(name, "buch", sw.VAR_NB, ueber, float(ueber), 1.0, "VaR nicht berechenbar (Details im Bericht)")


def test_telegram_nur_beim_wechsel_unter_ueber():
    """Abschnitt 8: Meldung beim Wechsel; danach erst wieder, wenn der Wert zwischendurch unter die Schwelle fiel."""
    ablage = None
    gesendet = []
    for tag, ueber in (("2026-12-01", True), ("2026-12-02", True), ("2026-12-03", False), ("2026-12-04", True)):
        befunde = [_nb("real", ueber)]
        gesendet.append(sw.telegram(befunde, sw.vorheriger_stand(ablage, tag), AKTIV))
        neu = sw.zeilen(befunde, tag)
        ablage = neu if ablage is None else pd.concat([ablage, neu], ignore_index=True)
    assert [len(g) for g in gesendet] == [1, 0, 0, 1]
    assert gesendet[0] == ["⚠️ Risiko real: VaR nicht berechenbar (Details im Bericht)"]
    assert "€" not in gesendet[0][0]


def test_telegram_nur_aktive_schwellen_und_nur_buecher():
    befunde = [sw.Befund("real", "buch", sw.VAR10, True, 0.2, 0.15, "VaR(10 T, 99 %) 20,0 %"),
               sw.Befund("real", "buch", sw.STRESS, True, 0.3, 0.2, "Stress"),
               sw.Befund("real gesamt", "block", sw.VAR_NB, True, 1.0, 1.0, "VaR nicht berechenbar"),
               sw.Befund("momentum", "buch", sw.ERSATZ, True, 0.3, 0.25, "Ersatzanteil 30,0 %")]
    assert sw.telegram(befunde, None, AKTIV) == ["⚠️ Risiko momentum: Ersatzanteil 30,0 %"]
    assert sw.telegram(befunde, None, []) == []


def test_zweiter_lauf_am_selben_tag_meldet_nicht_doppelt():
    ablage = pd.concat([sw.zeilen([_nb("real", False)], "2026-12-01"), sw.zeilen([_nb("real", True)], "2026-12-02")],
                       ignore_index=True)
    vorher = sw.vorheriger_stand(ablage, "2026-12-02")
    assert set(vorher["tag"]) == {"2026-12-02"}
    assert sw.telegram([_nb("real", True)], vorher, AKTIV) == []
    assert set(sw.vorheriger_stand(ablage, "2026-12-03")["tag"]) == {"2026-12-02"}
    assert sw.vorheriger_stand(None, "2026-12-03") is None


def test_stand_vor_schritt5_aus_var_status_und_ersatzanteil():
    """Tage vor Schritt 5 haben keine Zeilen `schwelle:*`: Stand aus `var_status` und `var_ersatz_anteil`."""
    alt = pd.DataFrame([{"tag": "2026-12-21", "buch": "real", "art": "buch", "kennzahl": "var_status", "wert": np.nan,
                         "text": rv.NICHT_BERECHENBAR},
                        {"tag": "2026-12-21", "buch": "momentum", "art": "buch", "kennzahl": "var_ersatz_anteil", "wert": 0.30, "text": None},
                        {"tag": "2026-12-21", "buch": "crossover", "art": "buch", "kennzahl": "var_ersatz_anteil", "wert": 0.10, "text": None}])
    vorher = sw.vorheriger_stand(alt, "2026-12-22")
    assert sw.war_ueber(vorher, "real", sw.VAR_NB) and sw.war_ueber(vorher, "momentum", sw.ERSATZ)
    assert not sw.war_ueber(vorher, "crossover", sw.ERSATZ) and not sw.war_ueber(vorher, "momentum", sw.VAR_NB)


def test_fehler_der_ganzen_uebersicht_meldet_einmal():
    f = RuntimeError("absichtlich")
    assert sw.fehler_telegram(None, AKTIV, f) == [
        "⚠️ Risiko: VaR nicht berechenbar – Risiko-Übersicht fehlgeschlagen (RuntimeError); Tageslauf lief weiter"]
    vorher = sw.fehler_zeilen("2026-12-01", f)
    assert sw.fehler_telegram(vorher, AKTIV, f) == []
    assert sw.fehler_telegram(None, ["ersatz_anteil"], f) == []
    assert sw.telegram([_nb("real", True)], vorher, AKTIV) == []          # Fehler am Vortag gilt schon als „über“


def test_anzeige_und_bericht_aus_echter_berechnung(journal, tmp_path):   # noqa: F811
    k = {"SPYI.DE": 110.0, "EUNK.DE": 90.0}
    _buchwerte(journal, k, TAG)
    u = _berechnen(journal, k)
    konfig = _konfig()
    befunde = sw.auswerten(u, konfig)
    ru.ablegen(u, tmp_path, zusatz=sw.zeilen(befunde, u.stichtag))
    ablage = ru.lesen(tmp_path / "uebersicht.parquet")
    assert (ablage["kennzahl"] == "schwelle:var_nicht_berechenbar").sum() == 4          # 2 Bücher + 2 Blöcke
    a = sw.anzeige(u, befunde, ablage, konfig["schwellen"]["telegram"])
    namen = [n for n, _ in a["buecher"]["real"]]
    assert namen[:4] == ["Risiko", "Klumpen", "Stress", "VaR-Kontrolle"]
    assert a["stichtag"] == "27.11.2026" and [n for n, _ in a["gesamt"]] == ["real gesamt", "Skalierungsbücher zusammen"]
    for block, zeilen in a["gesamt"]:
        assert zeilen and not any(n == "VaR-Kontrolle" or t.startswith(block) for n, t in zeilen)
    assert "Schwellen (Abschnitt 8" in sw.berichtszeilen(befunde, [])[0]


def test_ansicht_zeilen_und_fehler():
    from tradingbot.betrieb import ansicht

    erg = SimpleNamespace(risiko_anzeige={"stichtag": "22.12.2026", "buecher": {"real": [("Risiko", "VaR …")]},
                                          "gesamt": [("real gesamt", [("Risiko", "VaR …")])]})
    assert ansicht.risiko_zeilen(erg, "real") == [("Risiko", "VaR …")] and ansicht.risiko_zeilen(erg, "momentum") == []
    assert ansicht.risiko_gesamt(erg) == ("22.12.2026", [("real gesamt", [("Risiko", "VaR …")])])
    fehler = SimpleNamespace(risiko_anzeige={"fehler": "nicht berechenbar (RuntimeError: x)"})
    assert ansicht.risiko_zeilen(fehler, "real") == [("Risiko", "Risiko-Übersicht nicht berechenbar (RuntimeError: x)")]
    assert ansicht.risiko_gesamt(fehler) == (None, [("", [("Risiko", "Risiko-Übersicht nicht berechenbar (RuntimeError: x)")])])
    assert ansicht.risiko_zeilen(SimpleNamespace(), "real") == [] and ansicht.risiko_gesamt(SimpleNamespace()) == (None, [])


def test_anzeige_breiter_etf_und_stress_beim_index_buch():
    """Ein breiter ETF erklärt „effektive Titel 1,0“; bei reinen Aktien-Index-Büchern steht der Stress über der Grenze als
    Zusatz in der Stress-Zeile. Einzelaktien, Gemischtes und Anleihen-ETFs bleiben unverändert."""
    anleihe = Zuordnung("EUNH.DE", "ETF", "Anleihen Staaten", "Eurozone", "–")
    basen = {b.name: b for b in (
        _basis("index", "core", [("SPYI.DE", 500.0, _etf("SPYI.DE"))], 0.0),
        _basis("zwei", "satellite", [("SPYI.DE", 500.0, _etf("SPYI.DE")), ("IUSA.DE", 500.0, _etf("IUSA.DE"))], 0.0),
        _basis("aktie", "core", [("AAA", 500.0, _aktie("AAA"))], 0.0),
        _basis("gemischt", "core", [("SPYI.DE", 500.0, _etf("SPYI.DE")), ("AAA", 50.0, _aktie("AAA"))], 0.0),
        _basis("anleihe", "satellite", [("EUNH.DE", 500.0, anleihe)], 0.0))}
    u = _u(basen, {}, {n: _stress(n, 1000, {"2020": (-0.33, rs.OK)}) for n in basen})
    befunde = sw.auswerten(u, KONFIG)
    a = sw.anzeige(u, befunde, None, AKTIV)["buecher"]
    zusatz = "über Grenze 20 %, bei Aktien-Index normal"
    for name, z in a.items():
        texte = dict((n, t) for n, t in z if n != "Hinweis")
        hinweis = any(n == "Hinweis" and "Stressverlust" in t for n, t in z)
        ist_index = name in ("index", "zwei")
        assert (zusatz in texte["Stress"]) is ist_index and hinweis is not ist_index
        assert ("(1 ETF, breit gestreut)" in texte["Klumpen"]) is (name == "index")
    assert _befund(befunde, "index", sw.STRESS).ueber is True              # Befund und Ablage unverändert


def test_kurzfassung_enthaelt_risiko_telegram(tmp_path):
    from tradingbot.betrieb import benachrichtigung as bn
    from tradingbot.betrieb.journal import Journal
    from tradingbot.betrieb.tageslauf import Laufergebnis

    j = Journal(tmp_path / "j.sqlite")
    j.buch_anlegen("real", 500.0)
    erg = Laufergebnis(datetime(2026, 12, 22, 18, 40), xetra=date(2026, 12, 22), nyse=date(2026, 12, 21), abgleich="ok")
    ohne = bn.kurzfassung(erg, j, {"buecher": {"real": {}}})
    erg.risiko_telegram = ["⚠️ Risiko momentum: Ersatzanteil 30,0 %"]
    mit = bn.kurzfassung(erg, j, {"buecher": {"real": {}}}, eurobetraege=False)
    assert "Risiko" not in ohne and "⚠️ Risiko momentum: Ersatzanteil 30,0 %" in mit
    j.schliessen()


def test_tageslauf_fehler_der_uebersicht_vermerkt_und_meldet(tmp_path, monkeypatch):
    """Abschnitt 9: Ausnahme → Telegram „VaR nicht berechenbar“ (einmal), Vermerk in der Ablage, Ausnahme geht weiter."""
    from tradingbot.betrieb import speicher, tageslauf as tl
    from tradingbot.betrieb.journal import Journal

    monkeypatch.setattr(speicher, "betriebspfad", lambda relativ="", **kw: tmp_path / relativ if relativ else tmp_path)

    def kaputt(*a, **kw):
        raise RuntimeError("absichtlich")
    monkeypatch.setattr(ru, "berechnen", kaputt)
    j = Journal(tmp_path / "j.sqlite")
    for runde, erwartet in ((1, 1), (2, 0)):
        erg = tl.Laufergebnis(datetime(2026, 12, 22, 18, 40))
        with pytest.raises(RuntimeError):
            tl.risiko_uebersicht_betrieb(j, erg, pd.Timestamp("2026-12-22") + pd.Timedelta(days=runde))
        assert len(erg.risiko_telegram) == erwartet
    ablage = pd.read_parquet(tmp_path / "risiko" / "uebersicht.parquet")
    assert list(ablage["kennzahl"]) == [sw.FEHLER, sw.FEHLER]
    j.schliessen()
