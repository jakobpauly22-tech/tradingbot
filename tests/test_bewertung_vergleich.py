"""tools/bewertung_vergleich.py mit eingefrorenen Eingaben (Jakob 23.11.2026): Einfrieren, Prüfen, Laufkopie mit
Tagesstempel des Universums, Sichern der alten Referenz, Wache gegen direkte Lesezugriffe und Netz."""
import importlib.util
import json
import socket
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from tradingbot.daten import schicht
from tradingbot.daten.cache import ParquetCache


def werkzeug():
    pfad = Path(__file__).parents[1] / "tools" / "bewertung_vergleich.py"
    spec = importlib.util.spec_from_file_location("werkzeug_bewertung_vergleich", pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


bv = werkzeug()


@pytest.fixture
def daten(tmp_path, monkeypatch):
    wurzel = tmp_path / "daten"
    monkeypatch.setattr(schicht, "_daten", lambda: wurzel.resolve())
    (wurzel / "cache" / "kurse").mkdir(parents=True)
    (wurzel / "universum").mkdir()
    (wurzel / "cache" / "kurse" / "MDLZ.parquet").write_text("66.565")
    (wurzel / "universum" / "kursstatus.csv").write_text("ticker\nMDLZ\n")
    return wurzel


def test_einfrieren_und_pruefen_erkennt_spaetere_korrektur(daten):
    s = daten / "betrieb" / "probe" / "ref" / "eingefroren"
    s.mkdir(parents=True)
    (s / "cache").mkdir()
    (s / "cache" / "geschrieben.parquet").write_text("vom Lauf")         # vom Lauf selbst geschrieben: bleibt
    protokoll = {"cache/kurse/MDLZ.parquet": True, "cache/kurse/NEU.parquet": False, "cache/geschrieben.parquet": False}
    v = bv.einfrieren(protokoll, {"universum/kursstatus.csv", "cache/kurse/MDLZ.parquet"}, s, daten)
    assert set(v["dateien"]) == {"cache/kurse/MDLZ.parquet", "cache/geschrieben.parquet"}
    assert v["fehlend"] == ["cache/kurse/NEU.parquet"] and list(v["direkt"]) == ["universum/kursstatus.csv"]
    assert bv.pruefen(v, s, daten) == []
    (daten / "cache" / "kurse" / "MDLZ.parquet").write_text("66.570")      # Yahoo-Korrektur im Betriebscache: egal
    assert bv.pruefen(v, s, daten) == [] and (s / "cache" / "kurse" / "MDLZ.parquet").read_text() == "66.565"
    (daten / "universum" / "kursstatus.csv").write_text("ticker\nMDLZ\nNEU\n")
    (s / "cache" / "kurse" / "MDLZ.parquet").write_text("verändert")
    assert bv.pruefen(v, s, daten) == ["eingefroren/cache/kurse/MDLZ.parquet: geändert",
                                       "daten/universum/kursstatus.csv (direkt gelesen): geändert seit der Referenz"]


def test_laufkopie_setzt_nur_den_tagesstempel_des_universums(tmp_path):
    s, lauf = tmp_path / "eingefroren", tmp_path / "lauf"
    t = pd.DataFrame({"ticker": ["MDLZ", "KO"], "cik": [1103982, 21344]})
    ParquetCache(s / "betrieb" / "cache").schreiben("universum", "sp500", t, {"stand": "betrieb", "berechnet_am": "2026-11-23T10:00:00+00:00"})
    (lauf / "alt").mkdir(parents=True)
    alt = bv.laufkopie(s, lauf)
    assert alt == "2026-11-23T10:00:00+00:00" and not (lauf / "alt").exists()
    neu, meta = ParquetCache(lauf / "betrieb" / "cache").lesen("universum", "sp500")
    assert neu.equals(t) and meta["stand"] == "betrieb" and meta["eingefroren_berechnet_am"] == alt
    assert meta["berechnet_am"][:10] == pd.Timestamp.now(tz="UTC").date().isoformat()
    (tmp_path / "ohne_universum").mkdir()
    assert bv.laufkopie(tmp_path / "ohne_universum", tmp_path / "lauf2") is None


def test_alte_referenz_wird_mit_vermerk_gesichert_nicht_geloescht(tmp_path):
    (tmp_path / "referenz.pkl").write_bytes(b"alt")
    (tmp_path / "schicht" / "x").mkdir(parents=True)
    ziel = bv.archivieren(tmp_path, "Yahoo-Korrektur MDLZ 18.11. im Betriebscache", date(2026, 11, 23))
    assert ziel.name == "ersetzt_2026-11-23" and (ziel / "referenz.pkl").read_bytes() == b"alt" and (ziel / "schicht" / "x").is_dir()
    assert (ziel / "VERMERK.txt").read_text(encoding="utf-8") == "ersetzt 23.11.2026, Grund: Yahoo-Korrektur MDLZ 18.11. im Betriebscache\n"
    assert not (tmp_path / "referenz.pkl").exists()
    (tmp_path / "referenz.pkl").write_bytes(b"zweite")
    assert bv.archivieren(tmp_path, "nochmal", date(2026, 11, 23)).name == "ersetzt_2026-11-23_2"
    assert bv.archivieren(tmp_path, "nichts da", date(2026, 11, 23)) is None


def test_wache_erfasst_direkte_lesezugriffe_und_sperrt_im_vergleich(daten):
    with bv.wache("erfassen", daten) as gelesen:
        (daten / "universum" / "kursstatus.csv").read_text()
        (daten / "betrieb.log").open("a").close()                         # Schreiben/Anhängen zählt nicht
    assert gelesen == {"universum/kursstatus.csv"}
    with bv.wache("versiegelt", daten, erlaubt={"universum/kursstatus.csv"}):
        (daten / "universum" / "kursstatus.csv").read_text()
        with pytest.raises(schicht.SchichtLuecke, match="direkter Lesezugriff auf daten/cache/kurse/MDLZ.parquet"):
            (daten / "cache" / "kurse" / "MDLZ.parquet").read_text()
        with pytest.raises(bv.Abbruch, match="Netzzugriff"):
            socket.getaddrinfo("example.org", 443)
    (daten / "cache" / "kurse" / "MDLZ.parquet").read_text()              # danach wieder frei
    assert socket.getaddrinfo is not None and bv._WACHE["modus"] is None


def test_sec_abbildung_auf_den_betriebs_cache(tmp_path):
    """Abnahme A (Jakob 23.11.2026): eingefrorene SEC-Dateien zusätzlich am Pfad des Betriebs, byteweise; Fehlende auch dort."""
    lauf = tmp_path / "lauf"
    for rel, inhalt in (("cache/sec_erstmeldungen/0000000001.parquet", b"e"), ("cache/sec/submissions/CIK1.json.gz", b"s"),
                        ("cache/universum/sic_historie.parquet", b"h"), ("cache/universum/sec_cik_lookup.txt.gz", b"n"),
                        ("cache/kurse/A.parquet", b"k")):
        (lauf / rel).parent.mkdir(parents=True, exist_ok=True)
        (lauf / rel).write_bytes(inhalt)
    zahl, fehlend = bv.sec_abbilden(lauf, ["cache/sec_erstmeldungen/0000000009.parquet", "cache/kurse/B.parquet"])
    assert zahl == 3 and fehlend == ["betrieb/cache/sec_erstmeldungen/0000000009.parquet"]
    assert (lauf / "betrieb/cache/sec/submissions/CIK1.json.gz").read_bytes() == b"s"
    assert (lauf / "betrieb/cache/universum/sic_historie.parquet").read_bytes() == b"h"
    assert not (lauf / "betrieb/cache/universum/sec_cik_lookup.txt.gz").exists() and not (lauf / "betrieb/cache/kurse").exists()
    assert (lauf / "betrieb/cache/sec/UEBERNAHME.json").exists()
    (lauf / "betrieb/cache/sec/UEBERNAHME.json").unlink()
    with pytest.raises(bv.Abbruch, match="nicht eindeutig"):
        bv.sec_abbilden(lauf, [])


def test_sec_abbildung_aus_dem_betriebs_cache(tmp_path):
    """Abnahme B (Jakob 24.11.2026, --sec-betrieb): SEC-Dateien aus dem echten Betriebs-Cache, übrige Eingaben eingefroren."""
    lauf, quelle = tmp_path / "lauf", tmp_path / "betrieb"
    for rel, inhalt in (("cache/sec_erstmeldungen/0000000001.parquet", b"alt"), ("cache/kurse/A.parquet", b"k")):
        (lauf / rel).parent.mkdir(parents=True, exist_ok=True)
        (lauf / rel).write_bytes(inhalt)
    (quelle / "cache/sec_erstmeldungen").mkdir(parents=True)
    (quelle / "cache/sec_erstmeldungen/0000000001.parquet").write_bytes(b"neu")
    (quelle / "cache/kurse").mkdir(parents=True)
    (quelle / "cache/kurse/A.parquet").write_bytes(b"anders")
    zahl, _ = bv.sec_abbilden(lauf, [], quelle=quelle)
    assert zahl == 1 and (lauf / "betrieb/cache/sec_erstmeldungen/0000000001.parquet").read_bytes() == b"neu"
    assert (lauf / "cache/kurse/A.parquet").read_bytes() == b"k" and not (lauf / "betrieb/cache/kurse").exists()
    # fehlt eine eingefrorene SEC-Datei im Betriebs-Cache → Abbruch, nie still die alte nehmen
    lauf2 = tmp_path / "lauf2"
    (lauf2 / "cache/sec_erstmeldungen").mkdir(parents=True)
    (lauf2 / "cache/sec_erstmeldungen/0000000002.parquet").write_bytes(b"x")
    with pytest.raises(bv.Abbruch, match="fehlt im SEC-Cache des Betriebs"):
        bv.sec_abbilden(lauf2, [], quelle=quelle)


def test_firmen_abweichend():
    import pandas as pd
    alt = pd.DataFrame({"firma": [1, 2, 3], "symbol": ["A", "B", "C"], "ep": [0.1, float("nan"), 0.3], "gruende": [[], ["x"], []]})
    neu = pd.DataFrame({"firma": [1, 2, 4], "symbol": ["A", "B", "D"], "ep": [0.1, float("nan"), 0.5], "gruende": [[], ["y"], []]})
    f = bv.firmen_abweichend(alt, neu)
    assert [(z.symbol, z.art, z.spalten) for z in f.itertuples()] == [("B", "geändert", ["gruende"]), ("C", "weg", []), ("D", "neu", [])]


# --- Quittierte erwartete Abweichungen (Jakob 07.12.2026) ---------------------------------------------------------------
def _rangliste(b, v):
    """Ersatz für aktuell.rangliste: Rangfolge nach ep (A) bzw. Perzentil von ep innerhalb der Gruppe (B)."""
    r = b.copy()
    r["wert"] = r["ep"] if v == "A" else r.groupby("gruppe")["ep"].rank(pct=True)
    return r.sort_values(["wert", "firma"], ascending=[False, True], kind="mergesort").reset_index(drop=True)


def _stand(bewertung, rangliste=_rangliste, symbole=None, meldungen=()):
    return {"bewertung": bewertung, "rangliste_A": rangliste(bewertung, "A"), "rangliste_B": rangliste(bewertung, "B"),
            "symbole": symbole or {1: "AAA", 2: "BBB", 3: "CLX", 4: "DDD"}, "meldungen": list(meldungen)}


def _ref_bewertung():
    return pd.DataFrame({"firma": [1, 2, 3, 4], "symbol": ["AAA", "BBB", "CLX", "DDD"], "gruppe": ["x", "x", "x", "y"],
                         "ep": [0.30, 0.10, 0.20, 0.05], "gruende": [[], [], [], ["z"]]})


QUITTUNG_CLX = {"firma": 3, "symbol": "CLX", "art": "weg", "grund": "K1", "commit": "2ec2a45", "datum": "2026-12-07", "von": "Jakob"}


def test_quittierte_abweichung_ergibt_identisch_mit_rangverschiebung():
    ref = _stand(_ref_bewertung())
    lauf = _stand(_ref_bewertung().query("firma != 3").reset_index(drop=True))
    assert not lauf["rangliste_B"].equals(ref["rangliste_B"].query("firma != 3").reset_index(drop=True))   # Perzentile verschoben
    abw, quittiert = bv.mit_quittungen_vergleichen(ref, lauf, [QUITTUNG_CLX], rangliste=_rangliste)
    assert abw == [] and quittiert == ["CLX weg – K1, 2ec2a45, 2026-12-07, Jakob"]


def test_nicht_quittierte_abweichung_bleibt_nicht_identisch():
    ref = _stand(_ref_bewertung())
    b = _ref_bewertung().query("firma != 3").reset_index(drop=True)
    b.loc[b["firma"] == 2, "ep"] = 0.11                                     # zweite, echte Abweichung
    abw, _ = bv.mit_quittungen_vergleichen(ref, _stand(b), [QUITTUNG_CLX], rangliste=_rangliste)
    assert "nicht quittiert: BBB geändert (ep)" in abw


def test_quittung_anders_oder_nicht_aufgetreten_bleibt_nicht_identisch():
    ref = _stand(_ref_bewertung())
    abw, quittiert = bv.mit_quittungen_vergleichen(ref, _stand(_ref_bewertung()), [QUITTUNG_CLX], rangliste=_rangliste)
    assert abw == ["Quittung CLX weg – K1, 2ec2a45, 2026-12-07, Jakob: nicht aufgetreten"] and quittiert == []
    b = _ref_bewertung()
    b.loc[b["firma"] == 3, "ep"] = 0.25                                     # CLX geändert statt weg
    abw, _ = bv.mit_quittungen_vergleichen(ref, _stand(b), [QUITTUNG_CLX], rangliste=_rangliste)
    assert abw[0] == "Quittung CLX weg – K1, 2ec2a45, 2026-12-07, Jakob: zeigt sich als „geändert“"
    q = {**QUITTUNG_CLX, "art": "geändert", "spalten": ["gruende"]}
    abw, _ = bv.mit_quittungen_vergleichen(ref, _stand(b), [q], rangliste=_rangliste)
    assert abw[0].endswith("andere Spalten ['ep'] statt ['gruende']")
    abw, quittiert = bv.mit_quittungen_vergleichen(ref, _stand(b), [{**q, "spalten": ["ep"]}], rangliste=_rangliste)
    assert abw == [] and len(quittiert) == 1


def test_quittung_deckt_keine_aenderung_der_rangliste_oder_reihenfolge():
    ref = _stand(_ref_bewertung())
    lauf = _stand(_ref_bewertung().query("firma != 3").reset_index(drop=True))
    lauf["rangliste_A"] = lauf["rangliste_A"].iloc[::-1].reset_index(drop=True)          # Rangliste passt nicht zur Bewertung
    abw, _ = bv.mit_quittungen_vergleichen(ref, lauf, [QUITTUNG_CLX], rangliste=_rangliste)
    assert any(a.startswith("rangliste_A: Lauf nachgerechnet") for a in abw)
    anders = _stand(_ref_bewertung().query("firma != 3").reset_index(drop=True), rangliste=lambda b, v: _rangliste(b, "A"))
    abw, _ = bv.mit_quittungen_vergleichen(ref, anders, [QUITTUNG_CLX], rangliste=lambda b, v: _rangliste(b, "A"))
    assert any(a.startswith("rangliste_B: Referenz nachgerechnet") for a in abw)          # Ranglisten-Code geändert
    b = _ref_bewertung().query("firma != 3").iloc[[1, 0, 2]].reset_index(drop=True)       # Reihenfolge der übrigen anders
    abw, _ = bv.mit_quittungen_vergleichen(ref, _stand(b), [QUITTUNG_CLX], rangliste=_rangliste)
    assert any(a.startswith("bewertung ohne quittierte Firmen") for a in abw)


def test_symbole_und_meldungen_bleiben_streng():
    ref = _stand(_ref_bewertung())
    lauf = _stand(_ref_bewertung().query("firma != 3").reset_index(drop=True), meldungen=["neu"])
    abw, _ = bv.mit_quittungen_vergleichen(ref, lauf, [QUITTUNG_CLX], rangliste=_rangliste)
    assert abw == ["Meldungen verschieden: [] gegen ['neu']"]


def test_quittung_clx_in_der_konfiguration():
    q = [e for e in bv.lade_quittungen() if e["firma"] == 21076]
    assert len(q) == 1 and q[0]["art"] == "weg" and q[0]["commit"] == "2ec2a45" and q[0]["datum"] == "2026-12-07" \
        and q[0]["von"] == "Jakob" and "K1" in q[0]["grund"]
