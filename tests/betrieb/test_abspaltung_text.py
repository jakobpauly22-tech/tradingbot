"""Erweiterte Texterkennung (Jakob 22.12.2026; docs/ABSPALTUNGEN.md, Abschnitt 11). Sätze wörtlich aus den genannten 8-K."""
import pytest

from tradingbot.betrieb import abspaltung_anspruch as aa, abspaltung_text as at, abspaltung_vorwarnung as av

IP_1 = ("The distribution ratios are expected to be (i) 0.36 DS Smith ADSs for every share of International Paper common stock held at the "     # 0001628280-26-075360
        "record time, with each DS Smith ADS representing 5 DS Smith ordinary shares, and (ii) 1.80 DS Smith ordinary shares for every "
        "International Paper depositary interest held at the record time. International Paper will announce the definitive distribution "
        "ratio promptly after the record time.")
IP_2 = ("Each IP shareholder received approximately 9 DS Smith ordinary shares for every 5 shares of IP common stock held as of the close "       # 0001628280-26-078650
        "of business on December 3, 2026.")
FLEX = ("Immediately following the Distribution, each holder of Ordinary Shares will hold one share of Axiom common stock for each Ordinary "     # 0000866374-26-000048
        "Share held by such holder as of the Distribution Record Date. The Company anticipates that Axiom common stock will begin trading on "
        "Nasdaq under the ticker symbol AXMVV on a when-issued basis. Axiom common stock is expected to begin trading regular way on Nasdaq "
        "under the ticker symbol AXM on January 4, 2027. Flex ordinary shares will trade under the ticker symbol FLEX and in the "
        "ex-distribution market under the ticker symbol FLEXV.")


@pytest.mark.parametrize("text, wert, einheit, art", [
    (IP_1, 0.36, at.ADS, at.ERWARTET),
    (IP_2, 1.8, at.AKTIE, at.ERWARTET),
    (FLEX, 1.0, at.AKTIE, at.ENDGUELTIG),
    ("Flex shareholders of record will receive one share of Axiom common stock for every Flex ordinary share held.", 1.0, at.AKTIE, at.ENDGUELTIG),
    ("Each holder received one ordinary share of Versigent for every three ordinary shares of Aptiv held.", 1 / 3, at.AKTIE, at.ENDGUELTIG),
    ("HPE stockholders received 0.13732611 American Depositary Shares of Micro Focus ( Micro Focus ADSs ) for each share of HPE common stock.",
     0.13732611, at.ADS, at.ENDGUELTIG),
    ("Each WDC stockholder will receive one-third (1/3) of one share of Spinco common stock for each share of WDC common stock held.",
     1 / 3, at.AKTIE, at.ENDGUELTIG),
    ("The final distribution ratio, previously expected to be 0.36, is 0.359357 DS Smith ADSs for every share of IP common stock.",
     0.359357, at.ADS, at.ENDGUELTIG),
])
def test_verhaeltnis_mit_einheit_und_art(text, wert, einheit, art):
    v = at.angaben(text, "MUT")["verhaeltnis"]
    assert v["wert"] == pytest.approx(wert, abs=1e-8) and (v["einheit"], v["art"]) == (einheit, art)


def test_gegenwert_eines_ads_und_zwei_toechter_sind_kein_verhaeltnis():
    assert at.verhaeltnisse("ADSs, each of which represents one ordinary share of Micro Focus, for every one share of HPE common stock") == []
    assert at.verhaeltnisse("one share of Carrier common stock and one-half share of Otis common stock for each share of UTC") == []


def _v(wert, art, einheit=at.ADS):
    return {"wert": wert, "einheit": einheit, "art": art}


@pytest.mark.parametrize("liste, gilt, erwartet", [
    ([_v(0.36, at.ERWARTET)], 0.36, 0.36),
    ([_v(0.36, at.ERWARTET), _v(0.359357, at.ENDGUELTIG)], 0.359357, 0.36),
    ([_v(0.36, at.ERWARTET), _v(1.8, at.ERWARTET, at.AKTIE)], 0.36, 0.36),             # IP: Stammaktien verdrängen die ADS nicht
    ([_v(0.36, at.ERWARTET), _v(0.35, at.ERWARTET)], None, None),                      # zwei erwartete: unklar
    ([_v(0.36, at.ENDGUELTIG), _v(0.35, at.ENDGUELTIG)], None, None),
    ([_v(0.5, at.ERWARTET), _v(0.25, at.ENDGUELTIG)], None, 0.5),                      # HON: Rückblick auf eine andere Abspaltung
    ([], None, None),
])
def test_endgueltig_ersetzt_erwartet(liste, gilt, erwartet):
    g, e = at.auswaehlen(liste)
    assert (g and g["wert"], e and e["wert"]) == (gilt, erwartet)


def test_kuerzel_per_erscheinen_zaehlt_nicht():
    assert at.symbol(FLEX, "FLEX") == "AXM" and aa.symbol_aus_text(FLEX, "FLEX") is None
    assert at.symbol("under the symbol “VSNTV” when-issued", "CMCSA") is None
    assert at.symbol("under the symbol FTV and under the symbol RAL", "XYZ") is None                 # zwei echte Kürzel bleiben unklar


def test_alte_felder_der_vorwarnung_bleiben_unveraendert():
    """G1, S5 und Regel 5 lesen `verhaeltnis` und `tochter_symbol`: weiter alte Erkennung, die neue steht nur in `erweitert`."""
    roh = f"<DOCUMENT><TYPE>8-K <TEXT>The spin-off record date is set. {FLEX}</DOCUMENT>"

    class Client:
        def submissions(self, cik):
            return {"filings": {"recent": {"form": ["8-K"], "filingDate": ["2026-12-11"], "accessionNumber": ["0-26-1"]}}}, None

        def text_holen(self, url):
            return roh
    from datetime import date
    (e,) = av.acht_k_pruefen(Client(), 866374, "FLEX", date(2026, 12, 1), date(2026, 12, 20), [])
    assert e["verhaeltnis"] is None and e["tochter_symbol"] is None
    assert e["erweitert"] == {"verhaeltnis": {"wert": 1.0, "einheit": "Aktie", "art": "endgültig"}, "tochter_symbol": "AXM"}
    assert "Axiom" not in av.text_eintrag(e) and "AXM" not in av.text_eintrag(e)
