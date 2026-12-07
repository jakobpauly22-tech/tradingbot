"""tools/abspaltungen_betrieb_einordnen.py (Abspaltungen S1, Jakob 07.12.2026): Auswahl der offenen Ereignisse, Kurs am
Ereignistag, 8-K-Fenster und Fundstellen; nur lesend."""
import importlib.util
from pathlib import Path

import pandas as pd


def werkzeug():
    pfad = Path(__file__).parents[1] / "tools" / "abspaltungen_betrieb_einordnen.py"
    spec = importlib.util.spec_from_file_location("werkzeug_abspaltungen_s1", pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


w = werkzeug()


def _split(tage: dict) -> pd.Series:
    idx = pd.bdate_range("2024-12-02", "2026-12-04")
    s = pd.Series(0.0, index=idx)
    for d, f in tage.items():
        s[pd.Timestamp(d)] = f
    return s


def test_offene_ereignisse_nur_ab_2025_und_ohne_gepruefte_einordnung():
    reihen = {"HON": _split({"2024-12-16": 1.5, "2025-10-30": 1.061, "2026-06-29": 0.9535}),
              "SNDK": _split({"2026-11-20": 8.0}), "NEU": _split({"2026-03-02": 2.0}), "FREMD": _split({"2026-03-02": 3.0})}
    liste = [{"cik": 773840, "datum": "2025-10-30", "art": "abspaltung", "geprueft": False},
             {"cik": 773840, "datum": "2026-06-29", "art": "unklar", "geprueft": True},          # „unklar“ zählt nie als geprüft
             {"cik": 2023554, "datum": "2026-11-20", "art": "split", "geprueft": True}]
    ciks = {"HON": 773840, "SNDK": 2023554, "NEU": 1}                                          # FREMD: kein Mitglied
    o = w.offene_ereignisse(reihen, liste, ciks)
    assert [(z.ticker, str(z.datum.date()), z.liste_status, z.liste_art if isinstance(z.liste_art, str) else None)
            for z in o.itertuples()] == [
        ("HON", "2025-10-30", "ungeprüft", "abspaltung"), ("HON", "2026-06-29", "ungeprüft", "unklar"),
        ("NEU", "2026-03-02", "nicht in der Liste", None)]


def test_kurs_am_ereignis():
    k = pd.DataFrame({"close": [243.53, 227.8, 223.9]}, index=pd.to_datetime(["2026-06-26", "2026-06-29", "2026-06-30"]))
    r = w.kurs_am_ereignis(k, pd.Timestamp("2026-06-29"))
    assert r["schluss_vor"] == 243.53 and r["schluss_tag"] == 227.8 and abs(r["rendite"] - (227.8 / 243.53 - 1)) < 1e-12
    assert w.kurs_am_ereignis(k, pd.Timestamp("2026-06-26"))["rendite"] is None              # kein Vortag in der Reihe


def test_acht_k_fenster_und_fundstellen():
    e = pd.DataFrame({"cik": [1, 1, 1, 1, 2], "form": ["8-K", "10-Q", "8-K/A", "8-K", "8-K"],
                      "datum": pd.to_datetime(["2026-04-01", "2026-05-01", "2026-06-30", "2026-07-15", "2026-06-01"]),
                      "accn": list("abcde"), "items": [""] * 5})
    f = w.acht_k_im_fenster(e, 1, pd.Timestamp("2026-06-29"))
    assert list(f["accn"]) == ["c"]                                       # 01.04. außerhalb −60 Tage, 15.07. außerhalb +10
    doks = [{"typ": "EX-99.1", "text": "will receive one share for every two shares; a 1-for-2 reverse stock split and the spin-off"}]
    worte = [s["wort"].lower() for s in w.fundstellen(doks)]
    assert worte == ["1-for-2", "stock split", "spin-off"]
