"""Einfrieren der Prognose-Engine vor dem gewerteten Walk-forward (docs/PROGNOSE.md 2.8, Nachtrag 21.12.2026).

Git-Blob-Prüfsummen (Zeilenenden normalisiert) von Modellcode, Prüfmaßen, Walk-forward, Portfolio-Teil, Rang,
Schnittstelle, Universum (Ranglisten), Laufwerkzeug und Konfiguration. Wer eine dieser Dateien ändert, ändert die
Vorab-Festlegung. Das darf nicht still geschehen; nur mit Jakobs Entscheidung, dann mit neuem Nachtrag in PROGNOSE.md.
"""
import hashlib

from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration

FESTLEGUNG = {
    "src/tradingbot/prognose/modell.py": "a4bfd302da6ff808d071f0df692ac3538031cbfe",
    "src/tradingbot/prognose/auswertung.py": "6e482a3b6f7fbd5fc76a0b1939153a7d652f86e6",
    "src/tradingbot/prognose/walkforward.py": "1729a2a51de55eef2d8928c037fb3719ab2cb711",
    "src/tradingbot/prognose/portfolio.py": "3581b7cc3cfa5c2a281f9b9182d940aa36d19aa3",
    "src/tradingbot/prognose/rang.py": "febe5e1e0f1ba1907a0536b75e7c848d37679702",
    "src/tradingbot/prognose/schnittstelle.py": "4a7bac06b4ec2a20f2405060e2fda08de7ce71e9",
    "src/tradingbot/engines/fundamental/ranglisten.py": "3a2f8c5b4ed0e14462366defc8eaf049dac86e94",
    "tools/prognose_walkforward.py": "2f17df44b787bc62802c015dfcda39a9bc644920",
    "config/prognose.yaml": "497ad79c93ecf75e42cdcf08a237884955dc442d",
}


def _blob(pfad) -> str:
    inhalt = (PROJEKT_WURZEL / pfad).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha1(b"blob %d\x00" % len(inhalt) + inhalt).hexdigest()


def test_pruefsummen_festlegung_21_12_2026():
    abweichend = {p: _blob(p) for p, sha in FESTLEGUNG.items() if _blob(p) != sha}
    assert not abweichend, f"Eingefrorene Dateien geändert (nur mit Jakobs Entscheidung): {abweichend}"


def test_festgelegte_werte():
    k = lade_konfiguration("prognose")
    w = k["walkforward"]
    assert list(k["merkmale"]) == ["qualitaet", "bewertung", "momentum_12_1", "crossover_abstand", "groesse", "volatilitaet"]
    assert (str(w["pruef_ab"]), w["pruef_stichtage"], w["erstes_training_stichtage"], str(w["haelfte_grenze"])) == \
        ("2018-10-01", 25, 7, "2021-10-01")
    assert (w["kriterien"]["a_max_abweichung_pp"], w["kriterien"]["a_klassen"]) == (5.0, 10)
    assert w["phase1_lauf"] == "daten/prognose/20261221T095357_phase1"
