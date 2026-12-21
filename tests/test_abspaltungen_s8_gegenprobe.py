"""tools/abspaltungen_s8_gegenprobe.py (Abspaltungen S8a, Jakob 21.12.2026): Einordnung je Fall an der Kursreihe der
Mutter. Ohne Netz."""
import importlib.util
import socket
from pathlib import Path

import pandas as pd
import pytest


def werkzeug():
    pfad = Path(__file__).parents[1] / "tools" / "abspaltungen_s8_gegenprobe.py"
    spec = importlib.util.spec_from_file_location("werkzeug_abspaltungen_s8", pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


VORHER = socket.getaddrinfo
w = werkzeug()
TAGE = pd.bdate_range("2023-01-02", "2023-01-20")
EX = pd.Timestamp("2023-01-10")


def _reihe(sprung=1.0, split=None, dividende=0.0, leer=0.0):
    """Konstanter Kurs 100; ab dem Ex-Tag mal `sprung`; Eintrag `split` (Yahoo: 0 = keins) am Ex-Tag."""
    c = pd.Series(100.0, index=TAGE)
    c[c.index >= EX] *= sprung
    k = pd.DataFrame({"open": c, "close": c, "split": leer, "dividende": 0.0})
    if split is not None:
        k.loc[EX, "split"] = split
    k.loc[EX, "dividende"] = dividende
    return k


def test_import_sperrt_das_netz_nicht():
    assert socket.getaddrinfo is VORHER


def test_einordnung_der_klassen():
    assert w.einordnen(_reihe(split=1.25), EX)["klasse"] == "passt"                         # bereinigte Reihe, keine Lücke
    f = w.einordnen(_reihe(sprung=0.9, split=1.25), EX)                                     # Faktor zu klein: Lücke −10 %
    assert f["klasse"] == "faktor_fraglich" and f["luecke"] == pytest.approx(-0.10) and f["faktor"] == 1.25
    d = w.einordnen(_reihe(sprung=0.9, dividende=10.0), EX)                                  # JCI-Muster
    assert d["klasse"] == "als_dividende" and d["schluss_rendite"] == pytest.approx(-0.10) and d["luecke"] == pytest.approx(0.0)
    assert w.einordnen(_reihe(sprung=0.8), EX)["klasse"] == "fehlt"                          # APTV-Muster
    assert w.einordnen(_reihe(), EX)["klasse"] == "kein_sprung"
    assert w.einordnen(None, EX)["klasse"] == "nicht_pruefbar"
    assert w.einordnen(_reihe(), "2024-05-01")["klasse"] == "nicht_pruefbar"


def test_ereignis_bis_drei_tage_daneben_und_tiingo_eins():
    k = _reihe(split=None, leer=1.0)                                                        # Tiingo: 1 = keins
    k.loc[k.index >= pd.Timestamp("2023-01-12"), ["open", "close"]] *= 0.8                   # Ereignis zwei Tage später
    k.loc[pd.Timestamp("2023-01-12"), "split"] = 1.25
    k.loc[k.index < pd.Timestamp("2023-01-12"), ["open", "close"]] /= 1.25                   # davor bereinigt
    e = w.einordnen(k, EX)
    assert e["klasse"] == "passt" and e["ereignis_tag"] == pd.Timestamp("2023-01-12")
    assert w.einordnen(_reihe(sprung=0.8, leer=1.0), EX)["klasse"] == "fehlt"


def test_name_ohne_backslash_zusatz():
    assert w.name_kern_s8("US BANCORP \\DE\\") == "US BANCORP"
    assert w.name_kern_s8("HONEYWELL INTERNATIONAL INC /DE/") == "HONEYWELL INTERNATIONAL"


def test_wirkung_nur_benannt():
    assert w.wirkung("passt", True, True, True) == "–"
    assert "Momentum" in w.wirkung("als_dividende", True, False, True)
    assert w.wirkung("fehlt", True, True, True) == "Index-Nachbau; Backtest A; Prognose V1 Labels und Kursmerkmale"


def test_vorfilter_einreicher_neu_und_berichtend():
    sub = {"filings": {"recent": {"form": ["10-Q", "10-12B", "10-12B/A", "10-K"],
                                  "filingDate": ["2023-08-10", "2023-01-05", "2023-03-01", "2025-02-20"]}, "files": []}}
    m = w.einreicher_merkmale(sub, "2023-01-05")
    assert m["neu"] and m["berichtet"] and m["erster_bericht"] == "2023-08-10"
    alt = {"filings": {"recent": {"form": ["10-12G", "10-K"], "filingDate": ["2020-01-05", "2021-03-01"]},
                       "files": [{"filingFrom": "2001-01-01"}]}}
    assert not w.einreicher_merkmale(alt, "2020-01-05")["neu"]
    nur_tresor = {"filings": {"recent": {"form": ["10-12B", "10-Q"], "filingDate": ["2024-11-01", "2025-01-15"]}}}
    assert not w.einreicher_merkmale(nur_tresor, "2024-11-01")["berichtet"]                  # nichts nach 2024 lesen


def test_doppelt_und_sprung_ohne_ereignis():
    k = _reihe(sprung=1.0, split=1.065, dividende=6.5)                                       # K/Tiingo-Muster
    assert w.einordnen(k, EX)["klasse"] == "doppelt"
    assert w.einordnen(_reihe(sprung=1.25), EX)["klasse"] == "sprung_ohne_ereignis"           # HWM-Muster


def test_tag_im_fenster():
    k = _reihe(split=1.25)
    assert w.tag_im_fenster(k, "2023-01-02", "2023-01-20", "2023-01-17") == (EX, "Ereignis im Fenster")
    d = _reihe(sprung=0.9, dividende=10.0)
    assert w.tag_im_fenster(d, "2023-01-02", "2023-01-20")[0] == EX
    assert w.tag_im_fenster(_reihe(), "2023-01-02", "2023-01-20", "2023-01-12") == (pd.Timestamp("2023-01-12"), "Ex-Tag aus dem Text")
    assert w.tag_im_fenster(_reihe(), "2023-01-02", "2023-01-20")[0] is None
    assert w.tag_im_fenster(None, "2023-01-02", "2023-01-20")[0] is None
