"""Reparatur S&P-500-Liste des Betriebs (Auftrag Jakob 18.12.2026): angekündigte Indexwechsel, Formatänderungen der
Wikipedia-Tabellen ohne stillen Verlust. Anlass: MOS (und ARE) doppelt seit der Ankündigung vom 16.12. zum 21.12.2026,
„JCP“ statt „JCP |“."""
import pandas as pd
import pytest

from tradingbot.daten.universum import (
    TabelleUnerwartet,
    aenderungen_normalisieren,
    aktuelle_mitglieder,
    mitglieder_am,
    mitgliedschaften,
    ticker_bereinigen,
)


def _aktuell(zeilen):
    return pd.DataFrame(zeilen, columns=["ticker", "name", "sektor", "aufgenommen", "cik"]).assign(
        aufgenommen=lambda d: pd.to_datetime(d.aufgenommen), cik=lambda d: d.cik.astype("Int64"))


def _aenderungen(zeilen):
    return pd.DataFrame(zeilen, columns=["datum", "zugang_ticker", "zugang_name", "abgang_ticker", "abgang_name", "grund"]).assign(
        datum=lambda d: pd.to_datetime(d.datum))


# Lage wie im Abruf vom 17.12.2026: MOS (Zugang 2011 belegt) und ARE (Zugang 2017) gehen am 21.12., LNG und ROIV kommen;
# die heutige Liste führt noch MOS und ARE.
AKTUELL = _aktuell([("MOS", "Mosaic Company (The)", "Materials", "2011-09-26", 1285785),
                    ("ARE", "Alexandria Real Estate Equities", "Real Estate", "2017-03-20", 1035443),
                    ("SN", "SharkNinja", "Consumer", "2026-12-02", 1957132)])
AENDERUNGEN = _aenderungen([
    ("2011-09-23", "MOS", "The Mosaic Company", "NSM", "National Semiconductor", "Übernahme"),
    ("2017-03-20", "ARE", "Alexandria Real Estate Equities", None, None, None),
    ("2026-12-02", "SN", "SharkNinja", "AES", "AES Corporation", "Übernahme"),
    ("2026-12-21", "LNG", "Cheniere Energy", "ARE", "Alexandria Real Estate Equities", "Market capitalization changes."),
    ("2026-12-21", "ROIV", "Roivant Sciences", "MOS", "Mosaic", "Market capitalization changes."),
])
STAND = "2026-12-17T21:22:10+00:00"


def test_angekuendigter_abgang_beendet_heutige_mitgliedschaft_ohne_zweite_zeile():
    iv = mitgliedschaften(AKTUELL, AENDERUNGEN, stand=STAND)
    for ticker, von in (("MOS", "2011-09-23"), ("ARE", "2017-03-20")):
        zeilen = iv[iv.ticker == ticker]
        assert len(zeilen) == 1, f"{ticker} doppelt"
        z = zeilen.iloc[0]
        assert (z.von, z.bis) == (pd.Timestamp(von), pd.Timestamp("2026-12-21"))
        assert "angekündigt" in z.hinweis and z.grund_abgang == "Market capitalization changes."


def test_aenderung_erst_ab_morgen_wirksam():
    """Abruf am 20.12., Wechsel am 21.12.: heute noch MOS/ARE, ab morgen LNG/ROIV, nie beide und nie doppelt."""
    iv = mitgliedschaften(AKTUELL, AENDERUNGEN, stand="2026-12-20T22:00:00+00:00")
    heute, morgen = set(mitglieder_am(iv, "2026-12-20").ticker), set(mitglieder_am(iv, "2026-12-21").ticker)
    assert heute == {"MOS", "ARE", "SN"} and morgen == {"LNG", "ROIV", "SN"}
    for tag in ("2026-12-20", "2026-12-21"):
        assert not mitglieder_am(iv, tag).ticker.duplicated().any()
    lng = iv[iv.ticker == "LNG"].iloc[0]
    assert "angekündigt" in lng.hinweis and pd.isna(lng.bis)


def test_ohne_stand_bleibt_das_alte_verhalten():
    """Eingefrorener Stand und Werkzeuge rufen ohne Stand auf: unverändert (MOS zweimal, fällt im Wächter auf)."""
    iv = mitgliedschaften(AKTUELL, AENDERUNGEN)
    assert (iv.ticker == "MOS").sum() == 2


def test_heutige_liste_hinkt_wenige_tage_nach():
    """Abruf am 23.12., Liste führt MOS noch: Abgang am 21.12. gilt, eine Zeile."""
    iv = mitgliedschaften(AKTUELL, AENDERUNGEN, stand="2026-12-23T08:00:00+00:00")
    assert (iv.ticker == "MOS").sum() == 1 and "laut Änderungstabelle" in iv[iv.ticker == "MOS"].iloc[0].hinweis
    assert "MOS" not in set(mitglieder_am(iv, "2026-12-22").ticker)


def test_alter_abgang_bei_heutigem_eintrag_bleibt_laut():
    """Abgang länger als NACHLAUF_TAGE vor dem Abruf, Titel steht trotzdem in der heutigen Liste: keine stille
    Zusammenführung, sondern weiter zwei Zeilen (der Wächter hält an)."""
    iv = mitgliedschaften(AKTUELL, AENDERUNGEN, stand="2027-02-01T08:00:00+00:00")
    assert (iv.ticker == "MOS").sum() == 2


def test_anderer_name_unter_gleichem_ticker_wird_nicht_zusammengefuehrt():
    aktuell = _aktuell([("MOS", "Mosel Weinbau", "Staples", "2011-09-26", 42)])
    iv = mitgliedschaften(aktuell, AENDERUNGEN, stand=STAND)
    assert (iv.ticker == "MOS").sum() == 2


def test_spaeterer_wiedereintritt_wird_nicht_als_offener_abgang_gelesen():
    aenderungen = pd.concat([AENDERUNGEN, _aenderungen([("2026-12-28", "MOS", "Mosaic", None, None, None)])], ignore_index=True)
    iv = mitgliedschaften(AKTUELL, aenderungen, stand=STAND)
    mos = iv[iv.ticker == "MOS"].sort_values("von")
    assert list(mos.bis.isna()) == [False, True] and mos.iloc[1].von == pd.Timestamp("2026-12-28")


# --- Formatänderungen der Tabellen ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("roh, erwartet", [("JCP |", "JCP"), ("JCP", "JCP"), (" BRK.B\u00a0", "BRK.B"), ("MOS[a]", "MOS"),
                                           ("|", None), (None, None), (float("nan"), None)])
def test_ticker_bereinigen(roh, erwartet):
    assert ticker_bereinigen(roh) == erwartet


def _wiki_historie(zeilen):
    kopf = pd.MultiIndex.from_tuples([("Effective Date", "Effective Date"), ("Added", "Ticker"), ("Added", "Security"),
                                      ("Removed", "Ticker"), ("Removed", "Security"), ("Reason", "Reason"), ("Refs", "Refs")])
    return pd.DataFrame(zeilen, columns=kopf)


def test_jcp_altes_und_neues_format_ergeben_denselben_ticker():
    for roh in ("JCP |", "JCP"):
        t = aenderungen_normalisieren(_wiki_historie([("December 2, 2013", "ALLE", "Allegion", roh, "JCPenney", "Spin-off", "[1]")]))
        assert t.at[0, "abgang_ticker"] == "JCP"


def test_zeile_mit_ticker_ohne_lesbares_datum_geht_nicht_still_verloren():
    tabelle = _wiki_historie([("December 21, 2026", "LNG", "Cheniere", "ARE", "Alexandria", "Markt", "[2]"),
                              ("21.12.2026 (geplant)", "ROIV", "Roivant", "MOS", "Mosaic", "Markt", "[2]")])
    with pytest.raises(TabelleUnerwartet, match="ohne lesbares Datum"):
        aenderungen_normalisieren(tabelle)


def test_verschobener_kopf_der_aenderungstabelle_ist_laut():
    kopf = pd.MultiIndex.from_tuples([("Date", "Date"), ("Removed", "Ticker"), ("Removed", "Security"), ("Added", "Ticker"),
                                      ("Added", "Security"), ("Reason", "Reason"), ("Refs", "Refs")])
    with pytest.raises(TabelleUnerwartet, match="Kopf"):
        aenderungen_normalisieren(pd.DataFrame([("December 21, 2026", "MOS", "Mosaic", "ROIV", "Roivant", "x", "")], columns=kopf))


def test_heutige_liste_ohne_spalte_oder_ticker_ist_laut():
    roh = pd.DataFrame({"Symbol": ["MOS |", None], "Security": ["Mosaic", "Leer"], "GICS Sector": ["M", "M"],
                        "Date added": ["2011-09-26", "2020-01-01"], "CIK": [1285785, 1]})
    with pytest.raises(TabelleUnerwartet, match="ohne Ticker"):
        aktuelle_mitglieder(roh)
    assert list(aktuelle_mitglieder(roh.iloc[:1])["ticker"]) == ["MOS"]
    with pytest.raises(TabelleUnerwartet, match="Spalten"):
        aktuelle_mitglieder(roh.drop(columns=["CIK"]))
