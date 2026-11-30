"""Risiko-Übersicht Schritt 3: Stresstests (docs/RISIKO_UEBERSICHT.md, Abschnitt 7; Annahmen A1–A9, Jakob 30.11.2026).
Synthetische Reihen mit bekanntem Ergebnis."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration
from tradingbot.risiko import stress as rs
from tradingbot.risiko import var as rv
from tradingbot.risiko.klumpen import Basis, Posten, gesamtblock
from tradingbot.risiko.zuordnung import Zuordnung

SZ = rs.Szenario("T", date(2020, 2, 19), date(2020, 3, 23))          # 24 Xetra-Tage
SZ_USD = rs.Szenario("U", date(2020, 2, 19), date(2020, 3, 23), "USD", us_index="_SP500TR", us_titel=("IUSA.DE", "SPYI.DE"))
TAGE = rs.fenster_tage(SZ)
VORLAUF = pd.DatetimeIndex([pd.Timestamp("2020-02-17"), pd.Timestamp("2020-02-18")])   # Reihe beginnt vor dem Fenster
ETFS = {"IUSA.DE": {"region": "USA", "anlageklasse": "Aktien"}, "EUNK.DE": {"region": "Europa", "anlageklasse": "Aktien"},
        "SPYI.DE": {"region": "Welt (ACWI IMI)", "anlageklasse": "Aktien"}}


def _aktie(t):
    return Zuordnung(t, "Einzelaktie", "Aktie", "USA", "D", waehrung_notierung="USD", waehrung_wirtschaftlich="USD", kennzeichen="exakt")


def _etf(t, region="USA"):
    return Zuordnung(t, "ETF", "Aktien", region, "breit gestreut", waehrung_notierung="EUR", kennzeichen="Näherung: Indexregion")


def _reihe(preise_fenster, vorlauf=True, dividende=None):
    """Kurse an den Fenstertagen (plus zwei Vorlauftage mit dem ersten Kurs)."""
    preise = np.asarray(preise_fenster, dtype=float)
    idx = VORLAUF.append(TAGE) if vorlauf else TAGE
    werte = np.concatenate([[preise[0], preise[0]], preise]) if vorlauf else preise
    div = np.zeros(len(werte)) if dividende is None else dividende
    return pd.DataFrame({"close": werte, "dividende": div}, index=idx)


def _linear(a, b):
    return np.linspace(a, b, len(TAGE))


def _basis(posten, kasse_w=None, fx=None, name="b"):
    kasse_w = kasse_w or {"EUR": 0.0}
    fx = fx or {"USD": 1.0}
    kasse_eur = sum(b if w == "EUR" else b / fx[w] for w, b in kasse_w.items())
    return Basis(name, "core", posten, kasse_eur, kasse_w, fx, (name,))


def _quelle(d):
    return lambda t: d.get(t)


def test_fenster_tage_und_pruefung():
    assert len(TAGE) == 24 and TAGE[0] == pd.Timestamp("2020-02-19") and TAGE[-1] == pd.Timestamp("2020-03-23")
    with pytest.raises(ValueError, match="Tresor"):
        rs.pruefe_szenario(rs.Szenario("X", date(2024, 12, 2), date(2025, 1, 2)))
    with pytest.raises(ValueError, match="Handelstag"):
        rs.pruefe_szenario(rs.Szenario("X", date(2020, 2, 16), date(2020, 3, 23)))      # Sonntag
    with pytest.raises(ValueError):
        rs.pruefe_szenario(rs.Szenario("X", date(2020, 3, 23), date(2020, 2, 19)))
    with pytest.raises(ValueError, match="us_index"):
        rs.pruefe_szenario(rs.Szenario("X", date(2020, 2, 19), date(2020, 3, 23), "USD"))


def test_konfiguration_entspricht_abschnitt_7():
    sz = {s.name: s for s in rs.szenarien_aus_konfig(lade_konfiguration("risiko_uebersicht"))}
    assert [(n, s.von, s.bis, s.sicht) for n, s in sz.items()] == [
        ("2008", date(2007, 10, 9), date(2009, 3, 9), "USD"), ("2020", date(2020, 2, 19), date(2020, 3, 23), "EUR"),
        ("2022", date(2022, 1, 3), date(2022, 12, 30), "EUR")]
    assert sz["2008"].us_index == "^SP500TR" and set(sz["2008"].us_titel) == {"IUSA.DE", "SPYI.DE"}
    doku = (PROJEKT_WURZEL / "docs" / "RISIKO_UEBERSICHT.md").read_text(encoding="utf-8")
    for z in ("| 2008 | 09.10.2007 | 09.03.2009 |", "| 2020 | 19.02.2020 | 23.03.2020 |", "| 2022 | 03.01.2022 | 30.12.2022 |"):
        assert z in doku
    assert rs.ZEILE_2008 in doku


def test_handrechnung_buch_real_ein_etf_mit_kasse():
    preise = _linear(5.7432, 3.7560)
    b = _basis([Posten("SPYI.DE", 42, 11.41, _etf("SPYI.DE", "Welt (ACWI IMI)"))], {"EUR": 11.98})
    e = rs.stress(b, SZ, _quelle({"SPYI.DE": _reihe(preise)}), etfs=ETFS)
    wert = 42 * 11.41
    assert e.status == rs.OK and e.buchwert_eur == pytest.approx(wert + 11.98)
    assert e.guv_eur == pytest.approx(wert * (3.7560 / 5.7432 - 1))
    assert e.guv_eur == pytest.approx(-165.81, abs=0.005)
    assert e.guv_prozent == pytest.approx(e.guv_eur / (wert + 11.98))
    assert e.mdd_eur == pytest.approx(e.guv_eur) and e.tief_tag == TAGE[-1]          # monoton fallend
    z = e.posten.set_index("posten").loc["SPYI.DE"]
    assert (z["schluss_von"], z["schluss_bis"], z["quelle"]) == (pytest.approx(5.7432), pytest.approx(3.7560), rv.EIGEN)
    assert e.pfad["wert_eur"].iloc[0] == pytest.approx(wert + 11.98)


def test_drawdown_mit_tief_vor_dem_ende_und_gewinne_ungekappt():
    preise = np.full(len(TAGE), 100.0)
    preise[10] = 70.0                                                    # Tief am 11. Tag, danach Erholung über Start
    preise[11:] = 110.0
    b = _basis([Posten("EUNK.DE", 10, 100.0, _etf("EUNK.DE", "Europa"))], {"EUR": 1000.0})
    e = rs.stress(b, SZ, _quelle({"EUNK.DE": _reihe(preise)}), etfs=ETFS)
    assert e.guv_eur == pytest.approx(100.0) and e.guv_prozent == pytest.approx(0.05)     # Gewinn bleibt Gewinn (A9)
    assert e.mdd_eur == pytest.approx(-300.0) and e.mdd_prozent == pytest.approx(-300 / 2000) and e.tief_tag == TAGE[10]
    assert e.schlechteste_10t_eur == pytest.approx(-300.0) and e.schlechteste_10t_ab == TAGE[0]
    assert e.schlechteste_10t_prozent == pytest.approx(-0.15)
    assert any("EUNK.DE Tagesrendite -30.0%" in h for h in e.hinweise)                             # Sprung (A7)


def test_usd_titel_und_usd_kasse_in_euro():
    usd = _linear(100.0, 80.0)
    fx = _linear(1.10, 1.00)                                              # Dollar wertet auf
    b = _basis([Posten("AAA", 5, 100.0 / 1.10, _aktie("AAA"))], {"EUR": 0.0, "USD": 220.0}, {"USD": 1.10})
    e = rs.stress(b, SZ, _quelle({"AAA": _reihe(usd), "EURUSD=X": _reihe(fx)}), etfs=ETFS)
    wert_aktie, wert_kasse = 5 * 100.0 / 1.10, 220.0 / 1.10
    r_aktie = (80.0 / 1.00) / (100.0 / 1.10) - 1                           # (1 + r_USD)(1 + r_FX) − 1
    r_kasse = 1.10 / 1.00 - 1
    assert e.guv_eur == pytest.approx(wert_aktie * r_aktie + wert_kasse * r_kasse)
    p = e.posten.set_index("posten")
    assert p.loc["Kasse USD", "rendite"] == pytest.approx(0.10) and p.loc["AAA", "eurusd_von"] == pytest.approx(1.10)
    assert e.status == rs.OK


def test_ersatz_kurze_reihe_mit_titelhinweis():
    kurz = _reihe(_linear(50.0, 40.0)).iloc[10:]                         # beginnt mitten im Fenster
    b = _basis([Posten("EXE", 2, 100.0, _aktie("EXE")), Posten("IUSA.DE", 1, 100.0, _etf("IUSA.DE"))])
    e = rs.stress(b, SZ, _quelle({"EXE": kurz, "IUSA.DE": _reihe(_linear(100.0, 70.0))}), etfs=ETFS,
                  titel_hinweise={"EXE": "EXE: Insolvenz-Hinweis"})
    assert e.posten.set_index("posten").loc["EXE", "quelle"] == rv.ERSATZ
    assert e.ersatz_anteil == pytest.approx(200 / 300) and e.status == rs.EINGESCHRAENKT
    assert e.guv_eur == pytest.approx(300 * -0.30)
    assert any("Ersatz IUSA.DE" in h and "EXE: Insolvenz-Hinweis" in h for h in e.hinweise)


def test_luecke_nie_mit_null_gerechnet():
    b = _basis([Posten("IUSA.DE", 1, 100.0, _etf("IUSA.DE")), Posten("EUNN.DE", 1, 30.0, _etf("EUNN.DE", "Japan"))],
               {"EUR": 70.0})                                            # Buchwert 200, Lücke 30 = 15 %
    e = rs.stress(b, SZ, _quelle({"IUSA.DE": _reihe(_linear(100.0, 90.0))}), etfs=ETFS)
    assert e.status == rs.UNVOLLSTAENDIG and e.luecke_eur == pytest.approx(30.0) and e.luecke_anteil == pytest.approx(0.15)
    assert e.guv_eur == pytest.approx(-10.0) and e.guv_prozent == pytest.approx(-0.05)       # % auf den ganzen Buchwert
    assert np.isnan(e.posten.set_index("posten").loc["EUNN.DE", "guv_eur"])
    b2 = _basis([Posten("IUSA.DE", 1, 100.0, _etf("IUSA.DE")), Posten("EUNN.DE", 1, 60.0, _etf("EUNN.DE", "Japan"))])
    assert rs.stress(b2, SZ, _quelle({"IUSA.DE": _reihe(_linear(100.0, 90.0))}), etfs=ETFS).status == rs.NICHT_AUSSAGEKRAEFTIG


def test_usd_sicht_2008_variante_b():
    idx = _linear(2447.03, 1095.04)
    b = _basis([Posten("AAA", 1, 100.0, _aktie("AAA")), Posten("SPYI.DE", 1, 100.0, _etf("SPYI.DE", "Welt (ACWI IMI)")),
                Posten("EUNK.DE", 1, 50.0, _etf("EUNK.DE", "Europa"))], {"EUR": 50.0, "USD": 110.0}, {"USD": 1.10})
    e = rs.stress(b, SZ_USD, _quelle({"_SP500TR": _reihe(idx), "EUNK.DE": _reihe(_linear(100, 50))}), etfs=ETFS)
    r = 1095.04 / 2447.03 - 1
    assert e.guv_eur == pytest.approx(200 * r)                           # EUNK Lücke, USD-Kasse 0 %
    assert e.luecke_eur == pytest.approx(50.0) and e.status == rs.UNVOLLSTAENDIG
    p = e.posten.set_index("posten")
    assert p.loc["Kasse USD", "rendite"] == 0.0 and p.loc["EUNK.DE", "quelle"] == rs.LUECKE
    assert p.loc["SPYI.DE", "genutzt"] == "_SP500TR" and p.loc["AAA", "quelle"] == rv.ERSATZ
    assert any("Welt (ACWI IMI) über USA" in h for h in e.hinweise)
    assert any(rs.KENNZEICHEN_USD in h for h in e.hinweise)
    e2 = rs.stress(b, SZ_USD, _quelle({"_SP500TR": _reihe(idx)}), etfs=ETFS, titel_hinweise={"AAA": "nur bei IUSA.DE"})
    assert not any("nur bei IUSA.DE" in h for h in e2.hinweise)          # Titelhinweis (A8) nur beim Ersatz IUSA.DE


def test_gesamtblock_gleich_summe_der_buecher():
    kurse = _quelle({"IUSA.DE": _reihe(_linear(100, 80)), "EUNK.DE": _reihe(_linear(50, 45)), "AAA": _reihe(_linear(10, 12)),
                     "EURUSD=X": _reihe(_linear(1.1, 1.05))})
    a = _basis([Posten("IUSA.DE", 2, 100.0, _etf("IUSA.DE"), ("a",)), Posten("AAA", 3, 10 / 1.1, _aktie("AAA"), ("a",))],
               {"EUR": 10.0, "USD": 5.0}, {"USD": 1.1}, "a")
    b = _basis([Posten("IUSA.DE", 1, 100.0, _etf("IUSA.DE"), ("b",)), Posten("EUNK.DE", 4, 50.0, _etf("EUNK.DE", "Europa"), ("b",))],
               {"EUR": 20.0}, {"USD": 1.1}, "b")
    ea, eb = rs.stress(a, SZ, kurse, etfs=ETFS), rs.stress(b, SZ, kurse, etfs=ETFS)
    blk = gesamtblock("gesamt", [a, b])
    eg = rs.stress(blk, SZ, kurse, etfs=ETFS)
    assert blk.doppelt == ("IUSA.DE",)
    assert eg.guv_eur == pytest.approx(ea.guv_eur + eb.guv_eur)
    assert eg.pfad["wert_eur"].to_numpy() == pytest.approx((ea.pfad["wert_eur"] + eb.pfad["wert_eur"]).to_numpy())


def test_kurs_fehlt_nicht_berechenbar_und_nur_kasse():
    b = _basis([Posten("IUSA.DE", 1, None, _etf("IUSA.DE"))])
    assert rs.stress(b, SZ, _quelle({}), etfs=ETFS).status == rs.NICHT_BERECHENBAR
    e = rs.stress(_basis([], {"EUR": 100.0}), SZ, _quelle({}), etfs=ETFS)
    assert e.status == rs.OK and e.guv_eur == 0.0 and e.mdd_prozent == 0.0


def test_vergleich_mit_var():
    b = _basis([Posten("IUSA.DE", 10, 100.0, _etf("IUSA.DE"))])
    v = rv.VarErgebnis("b", rv.OK, 1000.0, kennzahlen={(10, 0.99): {"var": 50.0, "es": 80.0}})
    e = rs.stress(b, SZ, _quelle({"IUSA.DE": _reihe(_linear(100, 60))}), etfs=ETFS, var_erg=v)
    assert e.vergleich["es_10_99_eur"] == 80.0 and e.vergleich["guv_zu_es"] == pytest.approx(400 / 80)
    assert e.vergleich["schlechteste_10t_zu_var"] == pytest.approx(-e.schlechteste_10t_eur / 50)
    assert rs.vergleich_var(e, None) == {}


def test_ablage_ersetzt_nur_denselben_tag(tmp_path):
    b = _basis([Posten("IUSA.DE", 1, 100.0, _etf("IUSA.DE"))])
    e = rs.stress(b, SZ, _quelle({"IUSA.DE": _reihe(_linear(100, 90))}), etfs=ETFS)
    pfad = tmp_path / "risiko" / "stress.parquet"
    rs.speichern(rs.zeilen("2026-11-27", [e]), pfad)
    rs.speichern(rs.zeilen("2026-11-30", [e]), pfad)
    rs.speichern(rs.zeilen("2026-11-30", [e]), pfad)
    df = pd.read_parquet(pfad)
    assert len(df) == 2 * len(rs.KENNZAHLEN) and set(df["tag"]) == {"2026-11-27", "2026-11-30"}
    z = df[(df["tag"] == "2026-11-30") & (df["kennzahl"] == "guv_eur")].iloc[0]
    assert z["wert"] == pytest.approx(-10.0) and z["szenario"] == "T" and z["tief_tag"] == "2020-03-23"


def test_luecke_ueber_haelfte_der_positionen_nicht_aussagekraeftig():
    """Ergänzung A1 (Jakob 30.11.2026): crossover 2008 – Lücke 22 % des Buchwerts, aber 100 % der Positionen."""
    b = _basis([Posten("IUSP.DE", 53, 40.11, _etf("IUSP.DE", "Schwellenländer"))], {"EUR": 7614.55}, name="crossover")
    e = rs.stress(b, SZ_USD, _quelle({"_SP500TR": _reihe(_linear(100, 50))}), etfs=ETFS)
    assert e.luecke_anteil == pytest.approx(2125.83 / 9740.38, abs=1e-4) and e.luecke_anteil < rs.LUECKE_SCHWELLE
    assert e.luecke_anteil_positionen == pytest.approx(1.0) and e.status == rs.NICHT_AUSSAGEKRAEFTIG
    assert any("Positionen 100% Lücke" in h for h in e.hinweise)
    # genau 50 % der Positionen: noch „unvollständig“ (Schwelle „mehr als“)
    b2 = _basis([Posten("IUSA.DE", 1, 100.0, _etf("IUSA.DE")), Posten("EUNK.DE", 1, 100.0, _etf("EUNK.DE", "Europa"))], {"EUR": 1000.0})
    e2 = rs.stress(b2, SZ_USD, _quelle({"_SP500TR": _reihe(_linear(100, 50))}), etfs=ETFS)
    assert e2.luecke_anteil_positionen == pytest.approx(0.5) and e2.status == rs.UNVOLLSTAENDIG


def test_luecke_positionen_gilt_auch_fuer_bloecke():
    kurse = _quelle({"_SP500TR": _reihe(_linear(100, 50))})
    a = _basis([Posten("IUSP.DE", 10, 40.0, _etf("IUSP.DE", "Schwellenländer"), ("a",))], {"EUR": 5000.0}, name="a")
    b = _basis([Posten("EUNK.DE", 10, 50.0, _etf("EUNK.DE", "Europa"), ("b",)), Posten("IUSA.DE", 1, 100.0, _etf("IUSA.DE"), ("b",))],
               {"EUR": 5000.0}, name="b")
    eg = rs.stress(gesamtblock("gesamt", [a, b]), SZ_USD, kurse, etfs=ETFS)
    assert eg.luecke_anteil < rs.LUECKE_SCHWELLE                       # 900 von 11.000
    assert eg.luecke_anteil_positionen == pytest.approx(900 / 1000) and eg.status == rs.NICHT_AUSSAGEKRAEFTIG


def test_ablage_echter_pfad_mit_und_ohne_schicht(tmp_path, monkeypatch):
    """Pfad der späteren Ablage: ohne Schicht genau daten/betrieb/risiko/stress.parquet unter der Wurzel; in der Probe
    genau einmal Schicht + Pfad relativ zu daten/ (Spiegel), das Original bleibt unverändert."""
    import tradingbot.konfiguration as konf
    from tradingbot.daten.schicht import lesepfad, probe_schicht

    monkeypatch.setattr(konf, "PROJEKT_WURZEL", tmp_path)
    echt = tmp_path / "daten" / "betrieb" / "risiko" / "stress.parquet"
    b = _basis([Posten("IUSA.DE", 1, 100.0, _etf("IUSA.DE"))])
    e = rs.stress(b, SZ, _quelle({"IUSA.DE": _reihe(_linear(100, 90))}), etfs=ETFS)
    assert rs.speichern(rs.zeilen("2026-11-27", [e]), echt) == echt and echt.exists()
    original = echt.read_bytes()
    schicht = tmp_path / "daten" / "betrieb" / "probe" / "cache"
    with probe_schicht(schicht):
        ziel = rs.speichern(rs.zeilen("2026-11-30", [e]), echt)
        assert ziel == (schicht / "betrieb" / "risiko" / "stress.parquet").resolve()
        assert ziel.relative_to(schicht.resolve()).as_posix() == "betrieb/risiko/stress.parquet"
        assert lesepfad(echt) == ziel
        assert set(pd.read_parquet(ziel)["tag"]) == {"2026-11-27", "2026-11-30"}         # Original gelesen, ergänzt
    assert echt.read_bytes() == original
    assert set(pd.read_parquet(echt)["tag"]) == {"2026-11-27"}
