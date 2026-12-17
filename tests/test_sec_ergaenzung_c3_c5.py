"""tools/sec_ergaenzung_c3_c5.py und `bewertung_vergleich.py --ergaenzung-aus` (SEC-Lücke A2, Abnahme C3–C5,
Umsetzungsplan Schritt 6): A2-Fälle mit Nachtrag 17.12.2026, Erklärung weiterer Funde, Vergleich ohne/mit Ergänzung,
SHA-Listen, Einlegen der Ergänzung in die Laufkopie. Ohne Netz."""
import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest

from tradingbot.betrieb.secergaenzung import Kandidat


def _werkzeug(name):
    pfad = Path(__file__).parents[1] / "tools" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"werkzeug_test_{name}", pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


w = _werkzeug("sec_ergaenzung_c3_c5")
bv = _werkzeug("bewertung_vergleich")


def _subs(*zeilen):
    return {"filings": {"recent": {"accessionNumber": [z[0] for z in zeilen], "form": [z[1] for z in zeilen],
                                   "reportDate": [z[2] for z in zeilen], "filingDate": [z[3] for z in zeilen]}}}


def test_a2_faelle_ohne_pge_juli():
    subs = {936340: _subs(("d7", "10-Q", "2026-06-30", "2026-07-28"), ("d10", "10-Q", "2026-09-30", "2026-10-29"),
                          ("d10a", "10-Q/A", "2026-09-30", "2026-11-02")),
            1004980: _subs(("p7", "10-Q", "2026-06-30", "2026-07-23"), ("p10", "10-Q", "2026-09-30", "2026-10-22")),
            92122: _subs(("s7", "10-Q", "2026-06-30", "2026-07-30"))}
    faelle, hinweise = w.a2_faelle(subs, {936340, 1004980, 92122})
    assert faelle == [(92122, "2026-06-30", "s7"), (936340, "2026-06-30", "d7"), (936340, "2026-09-30", "d10"),
                      (1004980, "2026-09-30", "p10")]
    assert hinweise == ["CIK 92122: kein 10-Q mit Periode 2026-09-30 in den submissions"]


def _k(form="10-Q"):
    return Kandidat(cik=1, accn="a", form=form, filed="2026-07-30", berichtsdatum="2026-06-30", primaerdokument="x.htm")


def test_erklaerung_weiterer_funde():
    assert w.erklaerung(_k("10-Q/A"), None, sic=4911, mitglied=True) == "Berichtigung"
    mit = {"mitanmelder": [("0000028385", ["dei:LegalEntityAxis"]), ("0000028385", [])]}
    assert w.erklaerung(_k(), mit, sic=4911, mitglied=True) == \
        "gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 28385"
    e = w.erklaerung(_k(), {"mitanmelder": []}, sic=6798, mitglied=False)
    assert e.startswith("Einzellücke ohne Mitanmelder") and "Finanzwert (SIC 6798)" in e and "nicht Mitglied" in e
    assert w.erklaerung(_k(), None, sic=None, mitglied=True) == "Instanz nicht gelesen"


def test_sha_liste_und_unterschied(tmp_path, monkeypatch):
    monkeypatch.setattr(w, "DATEN", tmp_path)
    (tmp_path / "cache" / "sec" / "a").mkdir(parents=True)
    (tmp_path / "cache" / "sec" / "a" / "x.gz").write_bytes(b"1")
    (tmp_path / "cache" / "universum").mkdir()
    (tmp_path / "cache" / "universum" / "sic_historie.parquet").write_bytes(b"2")
    (tmp_path / "cache" / "universum" / "sp500.parquet").write_bytes(b"3")             # nicht in den Bereichen
    vorher = w.sha_liste([tmp_path / "cache"])
    assert set(vorher) == {"cache/sec/a/x.gz", "cache/universum/sic_historie.parquet"}
    (tmp_path / "cache" / "sec" / "a" / "x.gz").write_bytes(b"9")
    (tmp_path / "cache" / "sec_erstmeldungen").mkdir()
    (tmp_path / "cache" / "sec_erstmeldungen" / "n.parquet").write_bytes(b"4")
    assert w.unterschied(vorher, w.sha_liste([tmp_path / "cache"])) == [
        "geändert: cache/sec/a/x.gz", "neu: cache/sec_erstmeldungen/n.parquet"]


def _bewertung(zeilen):
    return pd.DataFrame(zeilen, columns=["firma", "symbol", "marktwert_usd", "ep"])


def _ergebnis(bewertung):
    leer = pd.DataFrame({"symbol": []})
    return {"bewertung": bewertung, "rangliste_A": leer, "rangliste_B": leer, "symbole": dict(zip(bewertung["firma"], bewertung["symbol"])),
            "meldungen": []}


def test_c3_nur_firmen_mit_ergaenzung_duerfen_abweichen():
    ohne = _bewertung([(1, "A", 10.0, 0.1), (2, "DTE", 20.0, 0.05), (3, "C", 30.0, 0.2)])
    mit = _bewertung([(1, "A", 10.0, 0.1), (2, "DTE", 21.0, 0.048), (3, "C", 30.0, 0.2)])
    rl = lambda b, v: pd.DataFrame({"symbol": []})
    r = w.c3_vergleich(_ergebnis(ohne), _ergebnis(mit), {2}, rangliste=rl)
    assert r["abweichungen"] == []
    assert list(r["geaendert"]["symbol"]) == ["DTE"] and r["geaendert"]["spalten"].iloc[0] == ["marktwert_usd", "ep"]
    mit_c = mit.assign(ep=[0.1, 0.048, 0.25])                                     # Firma C ohne Ergänzung geändert
    r = w.c3_vergleich(_ergebnis(ohne), _ergebnis(mit_c), {2}, rangliste=rl)
    assert any("Firma ohne Ergänzung abweichend: C" in a for a in r["abweichungen"])


def test_ergaenzung_einlegen(tmp_path):
    schicht, lauf = tmp_path / "schicht", tmp_path / "lauf"
    erg = schicht / "betrieb" / "cache" / "sec" / "ergaenzung"
    erg.mkdir(parents=True)
    (erg / "INDEX.json").write_text(json.dumps({"ciks": {"0000936340": {"sha": "x"}}}), encoding="utf-8")
    (erg / "CIK0000936340.json.gz").write_bytes(b"e")
    with pytest.raises(bv.Abbruch, match="fehlt in der Schicht"):
        bv.ergaenzung_einlegen(lauf, schicht)
    for bereich in bv.ERGAENZUNG_TABELLEN:
        d = schicht / "betrieb" / "cache" / bereich
        d.mkdir(parents=True)
        (d / "0000936340.parquet").write_bytes(bereich.encode())
    (lauf / "betrieb" / "cache" / "sec_erstmeldungen").mkdir(parents=True)
    (lauf / "betrieb" / "cache" / "sec_erstmeldungen" / "0000936340.parquet").write_bytes(b"alt")
    zahl, ciks = bv.ergaenzung_einlegen(lauf, schicht)
    assert zahl == 5 and ciks == [936340]
    assert (lauf / "betrieb" / "cache" / "sec" / "ergaenzung" / "INDEX.json").exists()
    assert (lauf / "betrieb" / "cache" / "sec_erstmeldungen" / "0000936340.parquet").read_bytes() == b"sec_erstmeldungen"
    with pytest.raises(bv.Abbruch, match="Index fehlt"):
        bv.ergaenzung_einlegen(lauf, tmp_path / "leer")


def test_ergaenzung_aus_nur_mit_sec_betrieb(capsys):
    assert bv.vergleichen(bv.STICHTAG, sec_betrieb=False, ergaenzung_aus=Path("x")) == 2
    assert "nur zusammen mit --sec-betrieb" in capsys.readouterr().out


def test_zahlenformat_im_bericht():
    assert w._z(28470755044.15) == "28.470.755.044" and w._z(0.051351) == "0.051351"
    assert w._z(pd.Timestamp("2025-12-31")) == "2025-12-31" and w._z(None) == "–" and w._z(float("nan")) == "–"


def test_vorbedingung_verfuegbar_ab_auf_sekunden_normalisiert():
    """Entscheidung Jakob 17.12.2026: nur die Auflösung von verfuegbar_ab (Parquet ms, Neubau s) wird angeglichen."""
    neu = pd.DataFrame({"konzept": ["Assets"], "wert": [1.0], "verfuegbar_ab": pd.to_datetime(["2026-11-06"]).astype("datetime64[s]")})
    alt = neu.assign(verfuegbar_ab=neu["verfuegbar_ab"].astype("datetime64[ms]"))
    assert alt.dtypes["verfuegbar_ab"] != neu.dtypes["verfuegbar_ab"] and w.vorbedingung_gleich(alt, neu)
    assert not w.vorbedingung_gleich(alt.assign(wert=[2.0]), neu)                              # Wert anders
    assert not w.vorbedingung_gleich(alt.assign(verfuegbar_ab=pd.to_datetime(["2026-11-07"])), neu)   # Tag anders
    assert not w.vorbedingung_gleich(alt.assign(wert=alt["wert"].astype("float32")), neu)      # anderer Datentyp sonst
    assert not w.vorbedingung_gleich(None, neu)


def test_vollstaendigkeit_nicht_finanzfirmen():
    b = pd.DataFrame({"firma": [1, 2], "symbol": ["A", "B"], "ep": [0.1, None], "ebit_ev": [0.1, 0.2],
                      "marktwert_usd": [1.0, 2.0], "piotroski_filter": [5.0, 6.0]})
    erg = {"bewertung": b, "symbole": {1: "A", 2: "B", 3: "BANK", 4: "CLX", 5: "OHNE_SIC"}}
    sic = {1: 4911, 2: 2840, 3: 6021, 4: 2840}
    aus = w.vollstaendigkeit(erg, sic)
    assert {(f, g) for f, _, g in aus} == {(2, "ohne Wert: ep"), (4, "nicht in der Bewertung"), (5, "nicht in der Bewertung")}
