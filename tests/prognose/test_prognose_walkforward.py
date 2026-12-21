"""Walk-forward (prognose/walkforward.py), Portfolio-Helfer und Auswertung/Bericht des Werkzeugs auf synthetischen Daten."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tradingbot.prognose import portfolio as pf
from tradingbot.prognose import walkforward as wf
from tradingbot.prognose.modell import sigmoid
from tradingbot.prognose.rang import rang_0_1
from tradingbot.prognose.schnittstelle import ablegen

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import prognose_walkforward as werkzeug  # noqa: E402

sys.path.pop(0)

MERKMALE = ["qualitaet", "bewertung", "momentum_12_1", "crossover_abstand", "groesse", "volatilitaet"]
STICHTAGE = [pd.Timestamp(d) for d in ["2016-10-03", "2017-01-02", "2017-04-03", "2017-07-03", "2017-10-02", "2018-01-02",
                               "2018-04-02", "2018-07-02", "2018-10-01", "2019-01-02", "2019-04-01", "2019-07-01"]]
ENDE = pd.Timestamp("2019-09-30")


def _synthetisch(tmp_path, n=80, seed=5):
    rng = np.random.default_rng(seed)
    merkmale = {m: [] for m in MERKMALE}
    ziel, ranglisten = [], {}
    for i, tag in enumerate(STICHTAGE):
        firmen = np.arange(1, n + 1)
        roh = {m: rng.normal(size=n) for m in MERKMALE}
        for m in MERKMALE:
            r = rang_0_1(pd.Series(roh[m]))
            merkmale[m].append(pd.DataFrame({"datum": tag, "ticker": [f"T{f}" for f in firmen], "firma": firmen,
                                             "anlageklasse": "aktie_us", "merkmal": m, "score": roh[m], "rang": r,
                                             "fehlt": False, "verfuegbar_ab": tag, "engine_version": "test"}))
        signal = 0.8 * rang_0_1(pd.Series(roh["qualitaet"])) - 0.4
        faktor = 1.0 + 0.05 * signal + rng.normal(0, 0.05, n)
        med = np.median(faktor)
        naechste = STICHTAGE[i + 1] + pd.Timedelta(days=1) if i + 1 < len(STICHTAGE) else pd.NaT
        ziel.append(pd.DataFrame({"datum": tag, "firma": firmen, "ticker": [f"T{f}" for f in firmen], "anlageklasse": "aktie_us",
                                  "signaltag": tag, "ausfuehrung": tag + pd.Timedelta(days=1), "ausfuehrung_naechste": naechste,
                                  "ende_art": "eroeffnung_naechste", "faktor": faktor, "median": med,
                                  "y": (faktor > med).astype(float)}))
        ranglisten[tag] = pd.DataFrame({"firma": firmen, "gesamt": rng.uniform(size=n), "sic": 2800})
    tabellen = {m: pd.concat(t, ignore_index=True) for m, t in merkmale.items()}
    ordner = ablegen(tabellen, tmp_path / "phase1", {"lauf": "test"}, zusatz={"ziel": pd.concat(ziel, ignore_index=True)})
    return ordner, ranglisten


def test_fensterregel_sperrt_das_vorquartal(tmp_path):
    ordner, ranglisten = _synthetisch(tmp_path)
    d = wf.lade_daten(ordner, MERKMALE, ranglisten, ENDE)
    tage = wf.trainingsstichtage(d, pd.Timestamp("2018-10-01"))
    # Label vom 02.07.2018 endet zur Eröffnung am 02.10.2018 (nach dem Stichtag) → gesperrt; erstes Training 7 Stichtage
    assert tage == STICHTAGE[:7] and pd.Timestamp("2018-07-02") not in tage
    assert wf.trainingsstichtage(d, pd.Timestamp("2019-01-02")) == STICHTAGE[:8]


def test_walk_forward_vorhersagen_und_schaetzungen(tmp_path):
    ordner, ranglisten = _synthetisch(tmp_path)
    d = wf.lade_daten(ordner, MERKMALE, ranglisten, ENDE)
    pruef = STICHTAGE[8:]
    v, s = wf.walk_forward(d, pruef, MERKMALE)
    assert len(v) == 4 * 80 and set(v["datum"]) == set(pruef)
    for spalte in werkzeug.P_SPALTEN:
        assert ((v[spalte] > 0) & (v[spalte] < 1)).all()
    assert set(s["modell"]) == {"modell", "grundrate", "kombination_k", *(f"einzel_{e}" for e in wf.EINZEL)}
    m = s[s["modell"] == "modell"]
    assert m["training_stichtage"].tolist() == [7, 8, 9, 10]
    assert len(m["namen"].iloc[0]) == 7                                       # Konstante + sechs Ränge
    # Grundrate = Anteil y = 1 im Training (gerade Titelzahl → genau 0,5)
    assert v["p_grundrate"].unique().tolist() == [0.5]
    # k = Mittel der vier Ränge
    erste = v.iloc[0]
    assert erste["k"] == pytest.approx(np.mean([erste[f"r_{x}"] for x in wf.KOMBINATION]))
    # Signal liegt in der Qualität: Koeffizient positiv
    assert m["beta"].iloc[-1][1] > 0
    # Determinismus
    v2, s2 = wf.walk_forward(d, pruef, MERKMALE)
    assert wf.pruefsumme_tabelle(v) == wf.pruefsumme_tabelle(v2)
    assert wf.pruefsumme_tabelle(s.astype(str)) == wf.pruefsumme_tabelle(s2.astype(str))
    vw = wf.vorwaertsmodell(d, MERKMALE)
    assert len(vw["stichtage"]) == 12 and len(vw["modell"]["beta"]) == 7


def test_lade_daten_prueft_vollstaendigkeit(tmp_path):
    ordner, ranglisten = _synthetisch(tmp_path)
    ranglisten[STICHTAGE[0]] = ranglisten[STICHTAGE[0]].iloc[:-1]
    with pytest.raises(ValueError, match="Ränge fehlen"):
        wf.lade_daten(ordner, MERKMALE, ranglisten, ENDE)


def test_auswertung_und_bericht_end_zu_end(tmp_path):
    ordner, ranglisten = _synthetisch(tmp_path)
    d = wf.lade_daten(ordner, MERKMALE, ranglisten, ENDE)
    v, s = wf.walk_forward(d, STICHTAGE[8:], MERKMALE)
    regime = pd.Series({t: (i % 2 == 0) for i, t in enumerate(STICHTAGE[8:])})
    a = werkzeug.auswerten(v, pd.Timestamp("2019-04-01"), 0.0015, {"a_max_abweichung_pp": 5.0, "a_klassen": 10}, regime)
    assert set(a["masse"]["teil"]) == {"gesamt", "haelfte_1", "haelfte_2"}
    assert len(a["masse"]) == 3 * len(werkzeug.P_SPALTEN)
    assert a["masse"].query("teil == 'haelfte_1'")["n"].iloc[0] == 160
    assert len(a["kriterium_a"]["kalibrierung"]) == 10 and set(a["regime_ic"]["risiko_aus"]) == {False, True}
    tage = pd.bdate_range("2018-10-02", "2019-09-30")
    reihe = pd.Series(np.linspace(100, 110, len(tage)), index=tage)
    kennz = {n: pf.renditen_je_haelfte(reihe * (1 + 0.01 * i), pd.Timestamp("2019-04-02"))
             for i, n in enumerate(["top20_p", "vergleich_k", "top20_p_steuern", "vergleich_k_steuern", "index", "kontroll", "msci"])}
    krit = pf.kriterien_b_c(kennz["top20_p"], kennz["vergleich_k"], kennz["index"])
    grenze = pd.Timestamp("2019-04-01")
    meta = {"datum": "21.12.2026", "ablage": "x", "git": "abc", "phase1": "p1", "grenze_tag": "02.04.2019", "deterministisch": True,
            "trades_p": 10, "trades_k": 12,
            "tilt": {s_: {"tilt": werkzeug.zusammenfassung_halbjahre(a["tilt"][s_], "rendite_tilt", grenze),
                          "gleich": werkzeug.zusammenfassung_halbjahre(a["tilt"][s_], "rendite_gleich", grenze)} for s_ in ("p_modell", "k")}}
    text = werkzeug.bericht_text(a, {}, kennz, krit, s, wf.vorwaertsmodell(d, MERKMALE), meta)
    assert "## Urteil" in text and "(c) Top 20 nach p" in text and "Tilt p" in text and "risiko_aus" in text
    ab = werkzeug.ablage(tmp_path / "lauf", {"vorhersagen": v, "schaetzungen": s.astype({c: str for c in ("namen", "beta", "standardfehler")}),
                                             "ic": a["ic_je_tag"].to_frame("ic"), "werte": pd.DataFrame({"a": reihe})},
                         {"k": {"x": 1}}, {"lauf": "t"})
    assert (ab / "manifest.json").exists() and len(list(ab.iterdir())) == 6
    with pytest.raises(FileExistsError):
        werkzeug.ablage(tmp_path / "lauf", {}, {}, {})


def test_portfolio_helfer():
    v = pd.DataFrame({"datum": pd.Timestamp("2018-10-01"), "firma": [3, 1, 2], "p_modell": [0.6, 0.6, 0.4], "k": [0.1, 0.9, 0.5]})
    sic = {(pd.Timestamp("2018-10-01"), f): 2800 + f for f in (1, 2, 3)}
    r = pf.ranglisten_nach(v, "p_modell", sic)[pd.Timestamp("2018-10-01")]
    assert r["ticker"].tolist() == ["CIK1", "CIK3", "CIK2"] and r["sic"].tolist() == [2801, 2803, 2802]
    assert pf.ranglisten_nach(v, "k", sic)[pd.Timestamp("2018-10-01")]["firma"].tolist() == [1, 2, 3]
    top = {"ganz": 0.10, "haelfte_1": 0.12, "haelfte_2": 0.08}
    assert pf.kriterien_b_c(top, {"ganz": 0, "haelfte_1": 0.11, "haelfte_2": 0.07}, {"ganz": 0.10}) == {"b": True, "c": True}
    assert pf.kriterien_b_c(top, {"ganz": 0, "haelfte_1": 0.11, "haelfte_2": 0.08}, {"ganz": 0.101}) == {"b": False, "c": False}


def test_haelften_grenze_und_regime(tmp_path):
    assert wf.haelfte("2021-07-01", "2021-10-01") == 1 and wf.haelfte("2021-10-01", "2021-10-01") == 2
    pfad = tmp_path / "verlauf.csv"
    pfad.write_text("monatsende,risiko_aus\n2018-08-31,False\n2018-09-28,True\n2018-10-31,False\n", encoding="utf-8")
    sha = werkzeug.sha_datei(pfad)
    r = werkzeug.regime_je_stichtag(pfad, sha, [pd.Timestamp("2018-10-01")])
    assert bool(r.iloc[0]) is True
    with pytest.raises(SystemExit):
        werkzeug.regime_je_stichtag(pfad, "falsch", [pd.Timestamp("2018-10-01")])


def test_varianten_zeilen(tmp_path):
    pfad = tmp_path / "varianten.csv"
    werkzeug.varianten_zeilen(pfad, [{"datum": "x", "variante": "v", "art": "gewertet"}])
    werkzeug.varianten_zeilen(pfad, [{"datum": "y", "variante": "d", "art": "diagnose"}])
    zeilen = pfad.read_text(encoding="utf-8").splitlines()
    assert zeilen[0].startswith("datum,variante,art") and len(zeilen) == 3
