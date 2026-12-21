"""Score-Schnittstelle (docs/PROGNOSE.md 2.3): Prüfer, Ablage, Prüfsummen, Rang (2.4)."""
import json

import numpy as np
import pandas as pd
import pytest

from tradingbot.prognose import schnittstelle as s
from tradingbot.prognose.rang import fehlend_je_stichtag, rang_0_1, score_tabelle

T1, T2 = pd.Timestamp("2018-10-01"), pd.Timestamp("2019-01-02")


def _universum():
    return {T1: pd.DataFrame({"firma": [1, 2, 3, 4], "ticker": ["A", "B", "C", "D"]}),
            T2: pd.DataFrame({"firma": [1, 2, 5], "ticker": ["A", "B", "E"]})}


def _roh():
    return pd.DataFrame({"datum": [T1, T1, T1, T1, T2, T2, T2, T2],
                         "firma": [1, 2, 3, 4, 1, 2, 5, 9],          # 9 ist nicht im Universum
                         "score": [0.3, 0.1, 0.3, np.nan, 5.0, 1.0, 3.0, 99.0],
                         "verfuegbar_ab": [T1 - pd.Timedelta(days=30)] * 4 + [T2] * 4})


def _tabelle():
    return score_tabelle(_universum(), _roh(), merkmal="m", anlageklasse="aktie_us", engine_version="test v1")


def test_rang_formel_und_gleichstand():
    r = rang_0_1(pd.Series([0.3, 0.1, 0.3, np.nan, 0.7]))
    # Werte 0,1 < 0,3 = 0,3 < 0,7: Ränge 1, 2,5, 2,5, 4 → (Rang − 1) / 3
    assert r.tolist()[:3] == pytest.approx([1.5 / 3, 0.0, 1.5 / 3])
    assert np.isnan(r.iloc[3]) and r.iloc[4] == pytest.approx(1.0)
    assert rang_0_1(pd.Series([np.nan, 2.0])).iloc[1] == 0.5          # N = 1
    assert rang_0_1(pd.Series([np.nan, np.nan])).isna().all()


def test_score_tabelle_nur_universum_fehlend_neutral():
    t = _tabelle()
    assert list(t.columns) == s.SPALTEN
    assert 9 not in set(t["firma"])                                     # außerhalb des Universums ignoriert
    a = t[t["datum"] == T1].set_index("firma")
    # N = 3 mit Wert: 0,1 → Rang 1; 0,3 und 0,3 → Durchschnittsrang 2,5 → (2,5 − 1) / 2 = 0,75
    assert a.loc[2, "rang"] == 0.0 and a.loc[1, "rang"] == a.loc[3, "rang"] == pytest.approx(0.75)
    assert a.loc[4, "fehlt"] and a.loc[4, "rang"] == 0.5 and np.isnan(a.loc[4, "score"])
    assert a.loc[4, "verfuegbar_ab"] == T1                              # fehlender Wert: Stichtag
    b = t[t["datum"] == T2].set_index("firma")
    assert b["rang"].to_dict() == {1: 1.0, 2: 0.0, 5: 0.5}
    s.pruefe_tabelle(t, {T1: T1, T2: T2})
    f = fehlend_je_stichtag(t).set_index("datum")
    assert f.loc[T1, "fehlend"] == 1 and f.loc[T1, "anteil_fehlend"] == pytest.approx(0.25)


@pytest.mark.parametrize("aenderung, text", [
    (lambda t: t.drop(columns="engine_version"), "Spalten fehlen"),
    (lambda t: pd.concat([t, t.iloc[[0]]]), "doppelt"),
    (lambda t: t.assign(rang=t["rang"].where(t.index != 0, 1.2)), "außerhalb"),
    (lambda t: t.assign(rang=t["rang"].where(~t["fehlt"], 0.4)), "neutralen Rang"),
    (lambda t: t.assign(verfuegbar_ab=t["verfuegbar_ab"].where(t.index != 0, pd.NaT)), "fehlende Werte"),
])
def test_pruefer_lehnt_ab(aenderung, text):
    with pytest.raises(s.SchnittstellenFehler, match=text):
        s.pruefe_tabelle(aenderung(_tabelle()))


def test_pruefer_erzwingt_verfuegbar_bis_signaltag():
    t = _tabelle()
    t.loc[0, "verfuegbar_ab"] = T1 + pd.Timedelta(days=2)
    s.pruefe_tabelle(t, {T1: T1 + pd.Timedelta(days=2), T2: T2})      # genau am Signaltag erlaubt
    with pytest.raises(s.SchnittstellenFehler, match="Look-ahead"):
        s.pruefe_tabelle(t, {T1: T1 + pd.Timedelta(days=1), T2: T2})
    with pytest.raises(s.SchnittstellenFehler, match="kein Signaltag"):
        s.pruefe_tabelle(t, {T1: T1})


def test_ablage_mit_pruefsumme_ohne_ueberschreiben(tmp_path):
    ordner = s.ablegen({"m": _tabelle()}, tmp_path / "lauf", {"lauf": "test"})
    manifest = json.loads((ordner / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["lauf"] == "test" and "merkmale/m.parquet" in manifest["dateien"]
    gelesen = s.lesen(ordner, "m")
    pd.testing.assert_frame_equal(gelesen, _tabelle().reset_index(drop=True), check_dtype=False)
    with pytest.raises(FileExistsError):
        s.ablegen({"m": _tabelle()}, tmp_path / "lauf", {})
    (ordner / "merkmale" / "m.parquet").write_bytes(b"kaputt")
    with pytest.raises(s.SchnittstellenFehler, match="Prüfsumme"):
        s.lesen(ordner, "m")


def test_ablage_lehnt_falschen_namen_ab(tmp_path):
    with pytest.raises(s.SchnittstellenFehler, match="andere Merkmale"):
        s.ablegen({"anders": _tabelle()}, tmp_path / "lauf", {})
    assert not (tmp_path / "lauf").exists()


def test_engine_version_und_pruefsumme():
    k1, k2 = {"a": 1, "b": [1, 2]}, {"b": [1, 2], "a": 1}
    assert s.pruefsumme_konfiguration(k1) == s.pruefsumme_konfiguration(k2)    # Reihenfolge egal
    assert s.pruefsumme_konfiguration(k1) != s.pruefsumme_konfiguration({"a": 2, "b": [1, 2]})
    v = s.engine_version("fundamental", 1, k1, "abc1234")
    assert v.startswith("fundamental v1 git abc1234 cfg ") and len(v.split()[-1]) == 12


def test_konfiguration_prognose_vorab_festlegungen():
    from tradingbot.konfiguration import lade_konfiguration

    k = lade_konfiguration("prognose")
    assert k["modell_universum"]["score_cache"] == "scores_eq_offer_marktwert_roh_bewertung"   # Nachtrag 18.12.2026
    assert k["modell_universum"]["anlageklasse"] == "aktie_us"
    assert k["ziel"]["halten"] == "eroeffnung_bis_eroeffnung" and k["ziel"]["waehrung"] == "USD"  # Präzisierung 21.12.
    assert str(k["ziel"]["ende"]) == "2024-12-31" and k["rang"]["fehlend"] == 0.5
