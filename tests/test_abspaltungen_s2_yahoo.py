"""tools/abspaltungen_s2_yahoo.py (Abspaltungen S2, Jakob 08.12.2026): Werkzeug-Korrekturen nach den verworfenen Läufen
(8-K und 8-K/A getrennt, Form 10 nur mit der Mutter als Verteilerin, frühere SEC-Namen), Form 10 der Reihe nach,
Stufe 2. Ohne Netz."""
import importlib.util
import socket
from pathlib import Path

import pandas as pd


def werkzeug():
    pfad = Path(__file__).parents[1] / "tools" / "abspaltungen_s2_yahoo.py"
    spec = importlib.util.spec_from_file_location("werkzeug_abspaltungen_s2", pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


w = werkzeug()


def test_import_sperrt_das_netz_nicht():
    """Die Netzsperre (nur sec.gov) greift erst in main(), nicht beim Import (sonst träfe sie die ganze Testsuite)."""
    assert socket.getaddrinfo is w._ORIG_GETADDRINFO


# --- Form 10: Mutter als Verteilerin an ihre Aktionäre -------------------------------------------------------------

def test_verteilerin_aktionaere_der_mutter():
    t = "we will distribute all of our common stock to BorgWarner Inc. stockholders on a pro rata basis"
    assert w.mutter_als_verteilerin(t, "BORGWARNER")


def test_verteilerin_holders_of_common_stock_und_separation_from():
    assert w.mutter_als_verteilerin("each holder of record ... holders of Western Digital common stock will receive",
                                    "WESTERN DIGITAL")
    assert w.mutter_als_verteilerin("following the separation from Western Digital, Sandisk will", "WESTERN DIGITAL")


def test_verteilerin_ueber_kurznamen_aus_dem_dokument():
    """Carrier/Otis-Muster: Kurzname im Dokument festgelegt, Anführungszeichen durch die Bereinigung entfernt, Einzahl."""
    t = ("the spin-off by United Technologies Corporation ( UTC ) of its wholly owned subsidiary ... "
         "we will distribute to UTC shareowners all of the outstanding shares. Dear UTC Shareowner:")
    assert w.mutter_als_verteilerin(t, "UNITED TECHNOLOGIES")


def test_lebenslauf_eines_direktors_zaehlt_nicht():
    """COP bei Carrier/Otis, MU bei Veoneer (zweiter Lauf, 08.12.2026)."""
    t = ("He is a director of ConocoPhillips Company, PPG Industries, Inc. and was a director of UTC prior to the "
         "separation. Mr. Durcan served as Chief Executive Officer of Micron Technology, Inc. until the spin-off.")
    assert w.mutter_als_verteilerin(t, "CONOCOPHILLIPS") is None
    assert w.mutter_als_verteilerin(t, "MICRON TECHNOLOGY") is None


def test_gattungswort_zaehlt_nicht():
    """TGT: „target“ als gewöhnliches Wort nahe „Separation“ (Sandisk, zweiter Lauf)."""
    t = ("shall be deemed achieved at target performance to the extent necessary to avoid distortions associated with "
         "the Separation; aligned with each company's target investor base after the distribution")
    assert w.mutter_als_verteilerin(t, "TARGET") is None


def test_kurzname_company_zaehlt_nicht():
    """„Micron Technology („Company“)“ darf „Company stockholders“ (die Tochter selbst) nicht zur Mutter machen."""
    t = "Micron Technology, Inc. ( Company ) ... the Company stockholders will receive"
    assert w.mutter_als_verteilerin(t, "MICRON TECHNOLOGY") is None


# --- frühere SEC-Namen ---------------------------------------------------------------------------------------------

def test_namen_ab_mit_frueheren_namen_ab_suchbeginn():
    sub = {"name": "RTX Corp", "formerNames": [
        {"name": "RAYTHEON TECHNOLOGIES CORP", "from": "2020-04-07T04:00:00.000Z", "to": "2023-06-29T04:00:00.000Z"},
        {"name": "UNITED TECHNOLOGIES CORP /DE/", "from": "1994-01-24T05:00:00.000Z", "to": "2020-04-06T04:00:00.000Z"}]}
    assert w.namen_ab(sub, w.SUCH_VON) == ["RTX", "RAYTHEON TECHNOLOGIES", "UNITED TECHNOLOGIES"]


def test_namen_ab_ohne_alte_namen_vor_suchbeginn():
    sub = {"name": "CONOCOPHILLIPS", "formerNames": [{"name": "CORVETTEPORSCHE CORP", "from": "2001-12-07", "to": "2001-12-07"}]}
    assert w.namen_ab(sub, w.SUCH_VON) == ["CONOCOPHILLIPS"]


# --- EFTS-Abfragen -------------------------------------------------------------------------------------------------

def test_8k_und_8k_a_je_eigene_abfrage(monkeypatch):
    """Erster Lauf: die Formularliste „8-K,8-K/A“ lieferte bei EFTS 0 Treffer. Jede Form einzeln, nie mit Komma."""
    abfragen = []

    def efts(client, params):
        abfragen.append(params)
        if params["forms"] == "8-K/A" and params["q"] == '"spin-off"':
            return [{"datum": "2019-06-03", "accn": "a-1", "form": "8-K/A", "datei": "x.htm", "ciks": [1], "namen": []}]
        return []

    monkeypatch.setattr(w, "efts", efts)
    aus = w.acht_k_treffer(None, [1])
    assert {p["forms"] for p in abfragen} == {"8-K", "8-K/A"}
    assert not any("," in p["forms"] for p in abfragen)
    assert aus["a-1"]["worte"] == {"spin-off"}


def test_form10_unter_allen_namen_ohne_eigene_einreichungen(monkeypatch):
    def efts(client, params):
        if params["forms"] != "10-12B":
            return []
        gemeinsam = {"datum": "2020-03-11", "accn": "c-1", "form": "10-12B/A", "datei": "ex99.htm", "ciks": [1783180], "namen": ["Carrier"]}
        eigen = {"datum": "2020-03-11", "accn": "e-1", "form": "10-12B", "datei": "f.htm", "ciks": [101829], "namen": ["RTX"]}
        return [gemeinsam, eigen] if params["q"] in ('"UNITED TECHNOLOGIES"', '"RTX"') else []

    monkeypatch.setattr(w, "efts", efts)
    aus = w.form10_treffer(None, ["RTX", "UNITED TECHNOLOGIES", "AB"], {101829})
    assert [(x["accn"], x["kerne"]) for x in aus] == [("c-1", ["RTX", "UNITED TECHNOLOGIES"])]   # „AB“ zu kurz


def test_form10_der_reihe_nach_nur_im_fenster(monkeypatch):
    geprueft = []

    def bestaetigt(client, e):
        geprueft.append(e["accn"])
        return {"in-ja": (True, "… UTC shareowners …"), "in-nein": (False, ""), "in-weg": (None, "")}[e["accn"]]

    monkeypatch.setattr(w, "form10_bestaetigt", bestaetigt)
    fenster = pd.DataFrame({"von": [pd.Timestamp("2020-03-02")], "bis": [pd.Timestamp("2020-03-30")]})
    treffer = [{"datum": d, "accn": a, "form": "10-12B", "datei": "x", "namen": ["T"], "ciks": [9], "kerne": ["K"]}
               for d, a in [("2020-03-11", "in-ja"), ("2020-03-12", "in-nein"), ("2020-03-13", "in-weg"), ("2020-06-01", "aussen")]]
    stat = [0, 0, 0]
    aus = w.form10_im_fenster_bestaetigt(None, treffer, fenster, stat)
    assert geprueft == ["in-ja", "in-nein", "in-weg"]                     # außerhalb des Fensters nie geladen
    assert stat == [3, 1, 1]
    assert [(x["accn"], x["ausschnitt"]) for x in aus] == [("in-ja", "… UTC shareowners …")]
    assert "kerne" not in aus[0] and "ciks" not in aus[0]                  # nur der Beleg bleibt im Speicher


# --- Stufe 2 -------------------------------------------------------------------------------------------------------

def test_stufe2_nur_tage_mit_form10_je_tag_mit_wirkung():
    treffer = pd.DataFrame([
        {"cik": 1, "tag": pd.Timestamp("2020-03-12"), "rendite": -0.10, "b10": ["10-12B 2020-03-11 (c-1, Carrier)"],
         "in_a": True, "in_index": True, "gewicht_a": 0.05, "gewicht_i": 0.002},
        {"cik": 2, "tag": pd.Timestamp("2023-07-05"), "rendite": -0.20, "b10": ["10-12B 2023-05-18 (p-1, PHINIA)"],
         "in_a": False, "in_index": True, "gewicht_a": 0.0, "gewicht_i": 0.001},
        {"cik": 3, "tag": pd.Timestamp("2021-01-05"), "rendite": -0.30, "b10": [],                 # nur 8-K: nicht in Stufe 2
         "in_a": True, "in_index": True, "gewicht_a": 0.05, "gewicht_i": 0.002}])
    treffer["wirkung_a"] = -treffer["gewicht_a"] * treffer["rendite"] * 100
    treffer["wirkung_i"] = -treffer["gewicht_i"] * treffer["rendite"] * 100
    text = w.stufe2_abschnitt(treffer, {1: {"ticker": "UTX"}, 2: {"ticker": "BWA"}, 3: {"ticker": "X"}})
    zeilen = [z for z in text if z.startswith("| UTX") or z.startswith("| BWA") or z.startswith("| X ")]
    assert [z.split(" |")[0] for z in zeilen] == ["| UTX (1)", "| BWA (2)"]
    assert "+0.500 Pp. (5.0%)" in zeilen[0] and "+0.0200 Pp. (0.20%)" in zeilen[0]
    assert "| – |" in zeilen[1]                                            # kein Bestand in A
    assert any("Backtest A +0.500 Pp., Index-Nachbau +0.0400 Pp." in z for z in text)
    assert any("keine Änderung der Kriterien und keine Korrektur" in z for z in text)
