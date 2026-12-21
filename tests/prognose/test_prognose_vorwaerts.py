"""Vorwärtsprotokoll Phase 1b (prognose/vorwaerts.py, betrieb/prognose_vorwaerts.py; PROGNOSE.md Nachtrag 21.12.2026 (2))."""
import hashlib
import json
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

from tradingbot.betrieb import prognose_schnappschuss as ps
from tradingbot.betrieb import prognose_vorwaerts as pv
from tradingbot.daten.schicht import probe_schicht
from tradingbot.konfiguration import lade_konfiguration
from tradingbot.prognose import vorwaerts as vw

MERKMALE = ["qualitaet", "bewertung", "momentum_12_1", "crossover_abstand", "groesse", "volatilitaet"]
STICHTAG = "2027-01-04"
BERLIN = ZoneInfo("Europe/Berlin")
VERSIONEN = {"fundamental": "fundamental test", "technik": "technik test", "markt": "markt test"}


def _konfig():
    return {"prognose": lade_konfiguration("prognose"), "fundamental": lade_konfiguration("fundamental"),
            "technik": lade_konfiguration("technik")}


def _schnappschuss_teile(n=30, seed=3, stichtag=STICHTAG):
    rng = np.random.default_rng(seed)
    firmen = np.arange(1, n + 1)
    bewertung = pd.DataFrame({
        "firma": firmen, "symbol": [f"S{f}" for f in firmen], "sic": 2800, "piotroski_filter": rng.integers(4, 9, n).astype(float),
        "accruals": rng.normal(0, 0.05, n), "ep": rng.normal(0.05, 0.02, n), "ebit_ev": rng.normal(0.08, 0.03, n),
        "ausgeschlossen": [f in (1, 2) for f in firmen], "piotroski_hoch": False, "marktwert_usd": rng.uniform(1e9, 1e11, n),
        "bekannt_ab": [pd.Timestamp("2026-11-02") if f != 5 else pd.NaT for f in firmen]})
    tage = pd.bdate_range("2025-01-06", stichtag)
    teile = []
    for f in firmen:
        if f == 7:                                              # zu kurze Reihe → Momentum und Volatilität fehlen
            t = tage[-60:]
        else:
            t = tage
        c = 50 * np.exp(np.cumsum(rng.normal(0.0004, 0.015, len(t))))
        teile.append(pd.DataFrame({"ticker": f"S{f}", "datum": t, "open": c * 0.999, "high": c, "low": c, "close": c,
                                   "volume": 1e6, "dividende": 0.0, "split": 0.0}))
    return bewertung, pd.concat(teile, ignore_index=True)


def _modell_lauf(ordner: Path, beta=None) -> tuple[Path, str]:
    ordner.mkdir(parents=True, exist_ok=True)
    m = {"modell": {"namen": ["konstante", *MERKMALE], "beta": beta or [-0.1, 0.2, 0.1, -0.3, 0.3, 0.05, 0.05]},
         "kombination_k": {"namen": ["konstante", "k"], "beta": [-0.2, 0.4]}, "grundrate": 0.4992, "stichtage": []}
    datei = ordner / "vorwaertsmodell.json"
    datei.write_text(json.dumps(m), encoding="utf-8")
    sha = hashlib.sha256(datei.read_bytes()).hexdigest()
    (ordner / "manifest.json").write_text(json.dumps({"dateien": {"vorwaertsmodell.json": sha}}), encoding="utf-8")
    return ordner, sha


def test_reservierung_2012_bis_2016():
    with pytest.raises(vw.ReserviertFuerVersion2):
        vw.pruefe_nicht_reserviert("2016-09-30")
    vw.pruefe_nicht_reserviert("2016-10-01")
    b, k = _schnappschuss_teile(stichtag="2015-01-02")
    kf = _konfig()
    with pytest.raises(vw.ReserviertFuerVersion2):
        vw.merkmale_aus_schnappschuss("2015-01-02", b, k, konfig_prognose=kf["prognose"], konfig_fundamental=kf["fundamental"],
                                      konfig_technik=kf["technik"], versionen=VERSIONEN)
    with pytest.raises(vw.ReserviertFuerVersion2):
        pv.label_ablegen("2014-01-02", Path("x"), Path("y"), horizont=3, kurse_quelle=None, abgang=None, git={},
                         jetzt=datetime(2026, 12, 21), schreibschutz=False)


def test_merkmale_und_prognose_aus_dem_schnappschuss(tmp_path):
    b, k = _schnappschuss_teile()
    kf = _konfig()
    breit, z = vw.merkmale_aus_schnappschuss(STICHTAG, b, k, konfig_prognose=kf["prognose"], konfig_fundamental=kf["fundamental"],
                                             konfig_technik=kf["technik"], versionen=VERSIONEN)
    assert z["titel"] == 28 and 1 not in set(breit["firma"]) and 2 not in set(breit["firma"])   # Filter wie Buch A
    assert z["ohne_bekannt_ab"] == 1 and z["fehlend"]["momentum_12_1"] == 1 and z["fehlend"]["volatilitaet"] == 1
    r7 = breit.set_index("firma").loc[7]
    assert r7["r_momentum_12_1"] == 0.5 and bool(r7["fehlt_momentum_12_1"])
    assert breit["verfuegbar_ab_qualitaet"].max() == pd.Timestamp("2027-01-04")          # Firma 5 ohne bekannt_ab → Stichtag
    for m in MERKMALE:
        assert breit[f"r_{m}"].between(0, 1).all()
    # Größe = Rang des Marktwerts
    mw = b.set_index("firma").loc[breit["firma"], "marktwert_usd"].to_numpy()
    assert breit["r_groesse"].to_numpy()[np.argmax(mw)] == 1.0
    lauf, _ = _modell_lauf(tmp_path / "lauf")
    modell = vw.lade_vorwaertsmodell(lauf, MERKMALE)
    t = vw.prognose_rechnen(breit, modell, MERKMALE)
    z0 = t.iloc[0]
    beta = modell["modell"]["beta"]
    lin = beta[0] + sum(b_ * z0[f"r_{m}"] for b_, m in zip(beta[1:], MERKMALE))
    assert z0["p_modell"] == pytest.approx(1 / (1 + np.exp(-lin)))
    k_hand = np.mean([z0[f"r_{m}"] for m in vw.KOMBINATION])
    assert z0["k"] == pytest.approx(k_hand) and z0["p_k"] == pytest.approx(1 / (1 + np.exp(-(-0.2 + 0.4 * k_hand))))
    assert (t["p_grundrate"] == 0.4992).all() and t["rang_p"].max() == 1.0 and t["rang_k"].min() == 0.0
    assert t.loc[t["p_modell"].idxmax(), "rang_p"] == 1.0


def test_vorwaertsmodell_pruefsumme_und_namen(tmp_path):
    lauf, _ = _modell_lauf(tmp_path / "a")
    (lauf / "vorwaertsmodell.json").write_text((lauf / "vorwaertsmodell.json").read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(ValueError, match="Prüfsumme"):
        vw.lade_vorwaertsmodell(lauf, MERKMALE)
    lauf, _ = _modell_lauf(tmp_path / "b")
    with pytest.raises(ValueError, match="Namen"):
        vw.lade_vorwaertsmodell(lauf, MERKMALE[::-1])


def test_label_termine_drei_monate():
    assert vw.label_termine("2027-01-04") == (date(2027, 1, 5), date(2027, 4, 2))       # 3. folgender Stichtag 01.04.2027
    assert vw.label_termine("2027-02-01")[1] == vw.naechster_nyse_tag(vw.monatsstichtag_spaeter("2027-02-01", 3))


def _kerzen(tage, start=100.0, schritt=1.0, dividende=None):
    c = start + schritt * np.arange(len(tage))
    k = pd.DataFrame({"open": c - 0.5, "close": c, "dividende": 0.0}, index=pd.DatetimeIndex(tage))
    if dividende:
        for t, d in dividende.items():
            k.loc[pd.Timestamp(t), "dividende"] = d
    return k


def test_labels_wie_im_training_mit_abgang():
    e, e2 = pd.Timestamp("2027-01-05"), pd.Timestamp("2027-04-02")
    tage = pd.bdate_range("2026-12-20", "2027-04-05")
    kurse = {"A": _kerzen(tage), "B": _kerzen(tage[tage <= "2027-02-26"], start=80.0),          # Übernahme, Abgang belegt
             "C": _kerzen(tage[tage <= "2027-03-10"], start=60.0),                              # endet ohne Abgang → Lücke
             "E": _kerzen(tage[tage <= "2027-02-10"], start=40.0)}                              # Pleite, −30 %
    prognose = pd.DataFrame({"datum": pd.Timestamp("2027-01-04"), "firma": [1, 2, 3, 4, 5], "ticker": ["A", "B", "C", "D", "E"]})
    abgaenge = {2: vw.Abgang(pd.Timestamp("2027-02-26"), 0.0, "uebernahme", "test"),
                5: vw.Abgang(pd.Timestamp("2027-02-10"), -0.30, "pleite", "test")}
    aufrufe = []

    def abgang(firma, symbol, letzter, bis):
        aufrufe.append((firma, letzter, bis))
        return abgaenge.get(firma)

    t = vw.labels_rechnen(prognose, e, e2, kurse_quelle=lambda s, a, b: kurse.get(s), abgang=abgang).set_index("ticker")
    a = kurse["A"]
    assert t.loc["A", "faktor"] == pytest.approx(a.loc[e2, "open"] / a.loc[e, "open"]) and t.loc["A", "ende_art"] == "eroeffnung_naechste"
    b = kurse["B"]
    assert t.loc["B", "faktor"] == pytest.approx(b["close"].iloc[-1] / b.loc[e, "open"]) and t.loc["B", "ende_art"] == "delisting"
    assert t.loc["B", "abgang_grund"] == "uebernahme"
    ee = kurse["E"]
    assert t.loc["E", "faktor"] == pytest.approx(ee["close"].iloc[-1] / ee.loc[e, "open"] * 0.7)
    assert t.loc["C", "ende_art"] == "datenluecke" and np.isnan(t.loc["C", "y"])
    assert t.loc["D", "ende_art"] == "keine_kurse" and np.isnan(t.loc["D", "faktor"])
    mit = t["faktor"].dropna()
    assert t["median"].iloc[0] == pytest.approx(mit.median())
    assert (t.loc[mit.index, "y"] == (mit > mit.median()).astype(float)).all()
    assert {f for f, _, _ in aufrufe} == {2, 3, 5}                                            # nur Reihen, die vor V enden
    # Dividende wird reinvestiert wie im Training (label_faktor)
    kurse["A"] = _kerzen(tage, dividende={"2027-02-15": 2.0})
    t2 = vw.labels_rechnen(prognose.iloc[:1], e, e2, kurse_quelle=lambda s, a, b: kurse.get(s), abgang=abgang)
    assert t2["faktor"].iloc[0] > t.loc["A", "faktor"]


def test_abspaltung_im_horizont_roh_und_ergaenzt():
    """G2 (Nachtrag 21.12.2026 (3)): Ex-Tag in (e, e'] → faktor_roh wie geladen, faktor mit Tochterwert als Ausschüttung
    (wie buche_abspaltungen), markiert; Reihe mit Ereignis → nur markiert; Auswertung nutzt faktor/y."""
    e, e2 = pd.Timestamp("2027-01-05"), pd.Timestamp("2027-04-02")
    tage = pd.bdate_range("2026-12-20", "2027-04-05")
    ex = pd.Timestamp("2027-02-16")
    a = _kerzen(tage, schritt=0.0)                                   # Mutter A: APTV-Muster, Kurs fällt am Ex-Tag um 20 %
    a.loc[a.index >= ex, ["open", "close"]] *= 0.8
    b = _kerzen(tage, schritt=0.0).assign(split=0.0)                 # Mutter B: Yahoo führt das Ereignis, Reihe bereinigt
    b.loc[ex, "split"] = 1.25
    c, d = _kerzen(tage, schritt=0.05), _kerzen(tage, schritt=0.02)
    kurse = {"A": a, "B": b, "C": c, "D": d}
    prognose = pd.DataFrame({"datum": pd.Timestamp("2027-01-04"), "firma": [1, 2, 3, 4], "ticker": ["A", "B", "C", "D"]})
    liste = [{"firma": 1, "ticker": "A", "datum": "2027-02-16", "kursfaktor": 1.25, "quelle": "test"},
             {"firma": 2, "ticker": "B", "datum": "2027-02-16", "kursfaktor": 1.25, "quelle": "test"},
             {"firma": 3, "ticker": "C", "datum": "2027-04-05", "kursfaktor": 1.1, "quelle": "nach e'"}]
    t = vw.labels_rechnen(prognose, e, e2, kurse_quelle=lambda s, x, y: kurse.get(s), abgang=lambda *x: None,
                          abspaltungen=vw.abspaltungen_je_firma(liste)).set_index("ticker")
    roh_a = a.loc[e2, "open"] / a.loc[e, "open"]
    assert t.loc["A", "faktor_roh"] == pytest.approx(roh_a) and roh_a == pytest.approx(0.8 * 99.5 / 99.5)
    # Tochterwert D = 100 · (1 − 1/1,25) = 20 am Ex-Tag, reinvestiert zum Schluss 80 → Faktor 0,8 · (1 + 20/80) = 1,0
    assert t.loc["A", "faktor"] == pytest.approx(roh_a * (1 + 20 / 80)) and "ergaenzt" in t.loc["A", "abspaltung"]
    assert t.loc["B", "faktor"] == t.loc["B", "faktor_roh"] and "yahoo_ereignis" in t.loc["B", "abspaltung"]
    assert pd.isna(t.loc["C", "abspaltung"]) and t.loc["C", "faktor"] == t.loc["C", "faktor_roh"]    # Ex-Tag nach e'
    assert pd.isna(t.loc["D", "abspaltung"])
    assert t.loc["A", "y_roh"] == 0.0 and t["y"].sum() == 2 and t["y_roh"].sum() == 2
    assert t["median"].iloc[0] == pytest.approx(t["faktor"].median())
    assert t["median_roh"].iloc[0] == pytest.approx(t["faktor_roh"].median())
    ohne = vw.labels_rechnen(prognose, e, e2, kurse_quelle=lambda s, x, y: kurse.get(s), abgang=lambda *x: None)
    assert ohne["abspaltung"].isna().all() and (ohne["faktor"] == ohne["faktor_roh"]).all()
    with pytest.raises(ValueError):
        vw.abspaltungen_je_firma([{"firma": 1, "datum": "2027-02-16", "kursfaktor": 1.0}])


def test_abgang_aus_dem_betriebsuniversum():
    u = pd.DataFrame({"cik": [10, 20, 30, 30], "ticker": ["X", "Y", "Z", "Z"],
                      "von": pd.to_datetime(["2010-01-01", "2010-01-01", "2010-01-01", "2020-01-01"]),
                      "bis": pd.to_datetime(["2027-02-27", None, "2015-01-01", "2027-03-01"]),
                      "grund_abgang": ["Acquired by Big Corp", None, None, "market capitalization change"]})
    kf = lade_konfiguration("fundamental")

    def subs(cik):
        raise OSError("kein Netz")

    f = vw.abgang_betrieb(u, kf, submissions=subs, korrekturen=[])
    a = f(10, "X", pd.Timestamp("2027-02-26"), pd.Timestamp("2027-04-02"))
    assert a.grund == "uebernahme" and a.rendite == 0.0                                       # Abfindung zum letzten Kurs
    assert f(20, "Y", pd.Timestamp("2027-02-26"), pd.Timestamp("2027-04-02")) is None         # noch Mitglied → Lücke
    z = f(30, "Z", pd.Timestamp("2027-02-26"), pd.Timestamp("2027-04-02"))
    assert z.grund == "unbekannt" and z.rendite == pytest.approx(-0.30)
    assert f(99, "Q", pd.Timestamp("2027-02-26"), pd.Timestamp("2027-04-02")) is None
    assert f(10, "X", pd.Timestamp("2027-02-26"), pd.Timestamp("2027-02-20")) is None         # Abgang nach e'


def test_auswertung_erst_ab_zwoelf_quartalen():
    rng = np.random.default_rng(1)
    tage = [pd.Timestamp(f"{2027 + i // 4}-{1 + 3 * (i % 4):02d}-01") for i in range(12)]
    teile = []
    for t in tage:
        n = 40
        d = pd.DataFrame({"datum": t, "firma": range(n), "faktor": rng.normal(1, 0.1, n), "p_modell": rng.uniform(0.4, 0.6, n),
                          "p_k": rng.uniform(0.4, 0.6, n), "p_grundrate": 0.5, "k": rng.uniform(size=n),
                          **{f"r_{m}": rng.uniform(size=n) for m in MERKMALE}})
        d["y"] = (d["faktor"] > d["faktor"].median()).astype(float)
        teile.append(d)
    daten = pd.concat(teile, ignore_index=True)
    with pytest.raises(vw.AuswertungZuFrueh):
        vw.auswerten(daten[daten["datum"] < tage[-1]], tage, MERKMALE)
    e = vw.auswerten(daten, tage, MERKMALE)
    assert e["haupt"]["k"]["stichtage"] == 12 and "t_wert" not in e["monat"]["k"] and set(e["log_loss"]) == {"p_modell", "p_k", "p_grundrate"}
    z = vw.zaehlung({"2027-01-04": pd.DataFrame({"y": [1.0, np.nan], "ende_art": ["eroeffnung_naechste", "datenluecke"]})},
                    {"2027-01-04": True})
    assert z == {"stichtage_mit_label": 1, "quartals_stichtage_mit_label": 1, "titel": 2, "mit_label": 1,
                 "kein_label": {"keine_kurse": 0, "ohne_eroeffnung": 0, "datenluecke": 1}}


# --- Betrieb -----------------------------------------------------------------------------------------------------
def _betrieb_konfig(lauf: Path, sha: str) -> dict:
    return {**_konfig(), "vorwaerts": {**lade_konfiguration("prognose_vorwaerts"), "modell_lauf": str(lauf), "modell_sha256": sha}}


def _schnappschuss_ablegen(eingaenge: Path, stichtag=STICHTAG):
    b, k = _schnappschuss_teile()
    ps.schreiben(eingaenge / stichtag, {"universum.parquet": pd.DataFrame({"cik": [1]}), "bewertung.parquet": b,
                                        "kurse.parquet": k}, {"stichtag": stichtag, "quartalsstichtag": True, "vermerk": "test"},
                 schreibschutz=False)
    return k


def test_verarbeiten_prognose_dann_label_nie_ueberschrieben(tmp_path):
    lauf, sha = _modell_lauf(tmp_path / "lauf")
    eingaenge, ablage = tmp_path / "eingaenge", tmp_path / "vorwaerts"
    k_lang = _schnappschuss_ablegen(eingaenge)
    kurse = vw.kurse_je_symbol(k_lang)
    tage = pd.bdate_range("2027-01-05", "2027-04-05")
    for s in list(kurse):
        kurse[s] = pd.concat([kurse[s], _kerzen(tage, start=float(kurse[s]["close"].iloc[-1]), schritt=0.01 * int(s[1:]))])
    kw = dict(k=_betrieb_konfig(lauf, sha), eingaenge=eingaenge, ablage=ablage, git={"commit": "abc1234"},
              kurse_quelle=lambda s, a, b: kurse.get(s), abgang=lambda *a: None)
    jetzt = datetime(2027, 1, 4, 23, 0, tzinfo=BERLIN)
    with probe_schicht(tmp_path / "schicht"):
        m, f = pv.verarbeiten(date(2027, 1, 4), jetzt, **kw)
        assert f == [] and len(m) == 1 and "Prognose für 28 Titel" in m[0]
        assert (ablage / STICHTAG / "prognose" / "manifest.json").exists() and not (ablage / STICHTAG / "label").exists()
        manifest = json.loads((ablage / STICHTAG / "prognose" / "manifest.json").read_text(encoding="utf-8"))
        assert manifest["vorwaertsmodell"]["sha256"] == sha and manifest["schnappschuss"]["manifest_sha256"]
        assert pv.verarbeiten(date(2027, 4, 1), jetzt, **kw) == ([], [])                     # e' (02.04.) noch nicht erreicht
        m, f = pv.verarbeiten(date(2027, 4, 2), jetzt, **kw)
        assert f == [] and "Labels für 28 von 28" in m[0]
        lab = pd.read_parquet(ablage / STICHTAG / "label" / "label.parquet")
        assert lab["y"].notna().all() and lab["y"].sum() == 14
        assert pv.verarbeiten(date(2027, 5, 3), jetzt, **kw) == ([], [])                     # nichts doppelt
        # ein beschädigter Schnappschuss blockiert die anderen nicht
        _schnappschuss_ablegen(eingaenge, "2027-02-01")
        (eingaenge / "2027-02-01" / "fremd.txt").write_text("x", encoding="utf-8")
        _schnappschuss_ablegen(eingaenge, "2027-03-01")
        m, f = pv.verarbeiten(date(2027, 3, 1), jetzt, **kw)
        assert len(f) == 1 and "2027-02-01" in f[0] and "beschädigt" in f[0]
        assert any("01.03.2027" in z for z in m)


def test_im_tageslauf_wirft_nie(monkeypatch):
    from tradingbot.betrieb.tageslauf import Laufergebnis

    class J:
        def __init__(self):
            self.ereignisse = []

        def ereignis(self, art, text):
            self.ereignisse.append((art, text))

    def kaputt(*a, **kw):
        raise RuntimeError("Absicht")

    monkeypatch.setattr(pv, "verarbeiten", kaputt)
    erg, j = Laufergebnis(datetime(2027, 1, 4, 23, tzinfo=BERLIN)), J()
    pv.im_tageslauf(j, erg, date(2027, 1, 4), datetime(2027, 1, 4, 23, tzinfo=BERLIN))
    assert erg.sofort and "Absicht" in erg.sofort[0] and "Lauf geht weiter" in erg.sofort[0] and j.ereignisse


def test_fehler_im_vorwaerts_schritt_bricht_den_tageslauf_nicht_ab(tmp_path):
    from tests.betrieb.test_tageslauf import KOSTEN, lauf
    from tradingbot.betrieb.journal import Journal
    from tradingbot.risiko.manager import RiskManager

    aufrufe = []

    def kaputt(journal, erg, nyse, jetzt):
        aufrufe.append(nyse)
        raise RuntimeError("Vorwärtsprotokoll kaputt")

    j = Journal(tmp_path / "journal.sqlite")
    rm = RiskManager(lade_konfiguration("risiko"), lade_konfiguration("betrieb"), KOSTEN, tmp_path)
    try:
        e = lauf(j, rm, prognose_vorwaerts=kaputt)
        assert aufrufe and any("Prognose-Vorwärtsprotokoll fehlgeschlagen" in s for s in e.sofort)
        assert e.vorschlaege and not e.gestoppt                                              # Lauf vollständig
        aufrufe.clear()
        lauf(j, rm)                                                                          # „auto“ außerhalb des Betriebs: aus
        assert aufrufe == []
    finally:
        j.schliessen()
