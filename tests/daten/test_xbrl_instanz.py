"""Leser für XBRL-Instanzen (SEC-Lücke A2, Umsetzungsplan Schritt 1, Jakob 01.12.2026; docs/BETRIEB.md).

Testdaten: verkleinerte Instanzen der Probe-Einreichungen (tests/daten/xbrl, erzeugt mit tools/sec_instanz_probe.py
testdateien aus den am 01.12.2026 neu abgerufenen Instanzen): alle dei-Fakten und alle Fakten der genutzten Begriffe,
mit und ohne Dimension, dazu ihre Kontexte und Einheiten.
"""
import gzip
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest
from xml.parsers import expat
import xml.etree.ElementTree as ET

from tradingbot.daten.abruf import DatenFehler
from tradingbot.daten.xbrl_instanz import (InstanzUnsicher, doppelte_aufloesen, fakten_aus_instanz, genutzte_begriffe,
                                           sicher_parsen, verkleinern, vorpruefung)
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration

XBRL = Path(__file__).parent / "xbrl"
DTE, SOUTHERN = 936340, 92122
DTE_10Q_JULI, DTE_10K = "0000936340-26-000146", "0000936340-26-000054"
SO_10Q_JULI, SO_10Q_OKT, SO_10K = "0000092122-26-000054", "0000092122-26-000069", "0000092122-26-000006"
PROBE = [(DTE, DTE_10Q_JULI), (DTE, DTE_10K), (SOUTHERN, SO_10Q_JULI), (SOUTHERN, SO_10Q_OKT), (SOUTHERN, SO_10K)]


def probedatei(accn: str) -> bytes:
    return gzip.decompress((XBRL / f"{accn}.xml.gz").read_bytes())


@pytest.fixture(scope="module")
def begriffe():
    return genutzte_begriffe(lade_konfiguration("fundamental"))


def lesen(accn, cik, begriffe, **kw):
    return fakten_aus_instanz(probedatei(accn), cik, begriffe, filed=kw.get("filed", "2026-07-28"),
                              form=kw.get("form", "10-Q"), accn=accn)


# --- Sicherheit des Parsers (Jakob 01.12.2026) --------------------------------------------------------------------
BILLION_LAUGHS = b"""<?xml version="1.0"?>
<!DOCTYPE lolz [
 <!ENTITY lol "lol">
 <!ENTITY lol1 "&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;">
 <!ENTITY lol2 "&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;">
 <!ENTITY lol3 "&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;">
 <!ENTITY lol4 "&lol3;&lol3;&lol3;&lol3;&lol3;&lol3;&lol3;&lol3;&lol3;&lol3;">
 <!ENTITY lol5 "&lol4;&lol4;&lol4;&lol4;&lol4;&lol4;&lol4;&lol4;&lol4;&lol4;">
 <!ENTITY lol6 "&lol5;&lol5;&lol5;&lol5;&lol5;&lol5;&lol5;&lol5;&lol5;&lol5;">
 <!ENTITY lol7 "&lol6;&lol6;&lol6;&lol6;&lol6;&lol6;&lol6;&lol6;&lol6;&lol6;">
 <!ENTITY lol8 "&lol7;&lol7;&lol7;&lol7;&lol7;&lol7;&lol7;&lol7;&lol7;&lol7;">
 <!ENTITY lol9 "&lol8;&lol8;&lol8;&lol8;&lol8;&lol8;&lol8;&lol8;&lol8;&lol8;">
]>
<xbrl>&lol9;</xbrl>"""


def quadratisch() -> bytes:
    """Quadratische Aufblähung: eine große Entität sehr oft referenziert (ohne Verschachtelung)."""
    return (b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "' + b"A" * 50_000 + b'">]><xbrl>'
            + b"&a;" * 2_000 + b"</xbrl>")


def extern(geheim: Path) -> bytes:
    return (f'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "{geheim.as_uri()}">]><xbrl>&e;</xbrl>').encode()


def test_expat_version_mit_schutz_gegen_entity_expansion():
    """Schutz gegen Billion Laughs und quadratische Aufblähung hat expat ab 2.4.1 (Python-Doku, xml-Sicherheit)."""
    assert expat.version_info >= (2, 4, 1), expat.EXPAT_VERSION


def test_billion_laughs_abgewiesen_und_expat_bricht_selbst_ab():
    with pytest.raises(InstanzUnsicher):
        sicher_parsen(BILLION_LAUGHS)
    with pytest.raises(ET.ParseError):           # auch ohne eigene Vorprüfung: Grenze der Verstärkung in expat
        ET.fromstring(BILLION_LAUGHS)


def test_quadratische_aufblaehung_abgewiesen_und_expat_bricht_selbst_ab():
    with pytest.raises(InstanzUnsicher):
        sicher_parsen(quadratisch())
    with pytest.raises(ET.ParseError):
        ET.fromstring(quadratisch())


def test_externe_entitaet_wird_nie_gelesen(tmp_path):
    geheim = tmp_path / "geheim.txt"
    geheim.write_text("GEHEIMNIS-1234", encoding="utf-8")
    with pytest.raises(InstanzUnsicher):
        sicher_parsen(extern(geheim))
    try:                                          # ElementTree allein lädt externe Entitäten ebenfalls nicht
        wurzel = ET.fromstring(extern(geheim))
        assert "GEHEIMNIS" not in ET.tostring(wurzel, encoding="unicode")
    except ET.ParseError:
        pass


def test_externe_dtd_und_jede_doctype_abgewiesen():
    with pytest.raises(InstanzUnsicher):
        sicher_parsen(b'<?xml version="1.0"?><!DOCTYPE xbrl SYSTEM "http://127.0.0.1:9/x.dtd"><xbrl/>')
    with pytest.raises(InstanzUnsicher):
        sicher_parsen(b'<?xml version="1.0"?><!DOCTYPE xbrl><xbrl/>')


def test_kaputtes_xml_und_unbekannte_entitaet_sind_datenfehler():
    with pytest.raises(DatenFehler):
        sicher_parsen(b"<xbrl><a></xbrl>")
    with pytest.raises(DatenFehler):
        sicher_parsen(b"<xbrl>&nichtda;</xbrl>")


def test_echte_instanzen_bestehen_die_sicherheitspruefung():
    for _, accn in PROBE:
        assert sicher_parsen(probedatei(accn)).tag.endswith("}xbrl")


# --- Vorprüfung an den Probe-Instanzen -----------------------------------------------------------------------------
@pytest.mark.parametrize("cik,accn", PROBE)
def test_vorpruefung_konzern_ist_mutter_cik(cik, accn):
    e = vorpruefung(probedatei(accn), cik)
    assert e["bestanden"], e["text"]
    assert e["ecik_ohne_dimension"] == [f"{cik:010d}"]
    assert e["identifier"] == [("http://www.sec.gov/CIK", f"{cik:010d}")]


def test_vorpruefung_mitanmelder_nur_mit_achse():
    dte = vorpruefung(probedatei(DTE_10Q_JULI), DTE)
    assert dte["mitanmelder"] == [("0000028385", ["dte:DTEElectricMember"])]
    so = {c for c, _ in vorpruefung(probedatei(SO_10Q_OKT), SOUTHERN)["mitanmelder"]}
    assert {"0000066904", "0001004155"} <= so          # Mississippi Power, Southern Company Gas (Befund 25.11.2026)


def test_vorpruefung_mit_tochter_cik_scheitert_und_liefert_nichts(begriffe):
    e = fakten_aus_instanz(probedatei(DTE_10Q_JULI), 28385, begriffe, filed="2026-07-28", form="10-Q", accn=DTE_10Q_JULI)
    assert not e.vorpruefung["bestanden"] and e.fakten.empty
    assert "keine Ergänzung" in e.meldungen[0]


# --- Fakten aus den Probe-Instanzen ----------------------------------------------------------------------------------
def test_dte_jahresueberschuss_erstes_halbjahr_2026(begriffe):
    """Fixpunkt des Befunds vom 25.11.2026: 529 Mio. USD (Konzern, Kontext ohne Rechtsträger-Achse)."""
    f = lesen(DTE_10Q_JULI, DTE, begriffe).fakten
    z = f[(f["konzept"] == "NetIncomeLoss") & (f["start"] == "2026-01-01") & (f["ende"] == "2026-06-30")]
    assert len(z) == 1 and z["wert"].iloc[0] == 529_000_000 and z["einheit"].iloc[0] == "USD"


def test_dimensionen_der_mitanmelder_bleiben_draussen(begriffe):
    roh = probedatei(DTE_10Q_JULI).decode()
    assert "DTEElectricMember" in roh                 # Gegenfälle sind in der Testdatei enthalten
    f = lesen(DTE_10Q_JULI, DTE, begriffe).fakten
    assert not f.duplicated(["taxonomie", "konzept", "einheit", "start", "ende"]).any()
    assert set(f["accn"]) == {DTE_10Q_JULI}


def test_format_wie_fakten_tabelle(begriffe):
    from tradingbot.daten.sec import SPALTEN

    e = lesen(DTE_10Q_JULI, DTE, begriffe, filed="2026-07-28", form="10-Q")
    f = e.fakten
    assert list(f.columns) == SPALTEN and e.meldungen == []
    for spalte in ("start", "ende", "filed"):
        assert pd.api.types.is_datetime64_any_dtype(f[spalte])
    assert pd.api.types.is_float_dtype(f["wert"])
    assert set(f["filed"]) == {pd.Timestamp("2026-07-28")} and set(f["form"]) == {"10-Q"}
    assert set(f["fy"]) == {2026} and set(f["fp"]) == {"Q2"} and f["frame"].isna().all()
    assert {f"{t}:{k}" for t, k in zip(f["taxonomie"], f["konzept"])} <= begriffe
    aktien = f[f["konzept"] == "EntityCommonStockSharesOutstanding"]
    assert len(aktien) == 1 and aktien["start"].isna().all() and aktien["einheit"].iloc[0] == "shares"


def test_doppelter_fakt_mit_verschiedener_genauigkeit_dte_10k(begriffe):
    """Gewinnrücklage 31.12.2025 einmal genau (decimals −6) und einmal gerundet (−8): der genaue Wert gilt, wie in den
    companyfacts (Präzisierung Jakob 01.12.2026)."""
    e = lesen(DTE_10K, DTE, begriffe, filed="2026-02-17", form="10-K")
    f = e.fakten
    z = f[(f["konzept"] == "RetainedEarningsAccumulatedDeficit") & (f["ende"] == "2025-12-31")]
    assert list(z["wert"]) == [5_484_000_000] and e.meldungen == []


@pytest.mark.parametrize("cik,accn,zeilen", [(DTE, DTE_10Q_JULI, 69), (DTE, DTE_10K, 64), (SOUTHERN, SO_10Q_JULI, 61),
                                             (SOUTHERN, SO_10Q_OKT, 65), (SOUTHERN, SO_10K, 56)])
def test_zeilenzahl_je_probe_einreichung(begriffe, cik, accn, zeilen):
    """Stand 01.12.2026; die 10-Ks vom Februar 2026 stimmen in allen Zeilen mit den companyfacts überein (Gegencheck
    vor C1 an daten/betrieb/cache, nicht Teil der Abnahme)."""
    assert len(lesen(accn, cik, begriffe).fakten) == zeilen


@pytest.mark.parametrize("cik,accn", PROBE)
def test_testdatei_liefert_dasselbe_wie_volle_instanz(begriffe, cik, accn):
    """Nur, wenn die vollen Instanzen lokal liegen (daten/sec_ergaenzung_probe, nicht in Git)."""
    treffer = sorted((PROJEKT_WURZEL / "daten" / "sec_ergaenzung_probe" / accn).glob("*_htm.xml"))
    if not treffer:
        pytest.skip("volle Instanz nicht lokal vorhanden")
    voll = fakten_aus_instanz(treffer[0].read_bytes(), cik, begriffe, filed="2026-07-28", form="10-Q", accn=accn)
    klein = lesen(accn, cik, begriffe)
    pd.testing.assert_frame_equal(voll.fakten, klein.fakten)
    assert voll.meldungen == klein.meldungen


# --- Regeln an kleinen, gebauten Instanzen ---------------------------------------------------------------------------
def instanz(fakten: str, *, kontexte: str = "", ecik: str = "0000000001", ident: str = "0000000001",
            gaap="http://fasb.org/us-gaap/2026") -> bytes:
    return f"""<?xml version="1.0" encoding="utf-8"?>
<xbrli:xbrl xmlns:xbrli="http://www.xbrl.org/2003/instance" xmlns:dei="http://xbrl.sec.gov/dei/2025"
  xmlns:us-gaap="{gaap}" xmlns:iso4217="http://www.xbrl.org/2003/iso4217" xmlns:xbrldi="http://xbrl.org/2006/xbrldi"
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:x="http://example.com/x">
 <xbrli:context id="d"><xbrli:entity><xbrli:identifier scheme="http://www.sec.gov/CIK">{ident}</xbrli:identifier>
  </xbrli:entity><xbrli:period><xbrli:startDate>2026-01-01</xbrli:startDate><xbrli:endDate>2026-06-30</xbrli:endDate>
  </xbrli:period></xbrli:context>
 <xbrli:context id="i"><xbrli:entity><xbrli:identifier scheme="http://www.sec.gov/CIK">0000000001</xbrli:identifier>
  </xbrli:entity><xbrli:period><xbrli:instant>2026-06-30</xbrli:instant></xbrli:period></xbrli:context>
 <xbrli:context id="s"><xbrli:entity><xbrli:identifier scheme="http://www.sec.gov/CIK">0000000001</xbrli:identifier>
  </xbrli:entity><xbrli:period><xbrli:instant>2026-06-30</xbrli:instant></xbrli:period>
  <xbrli:scenario><xbrldi:explicitMember dimension="x:Achse">x:Teil</xbrldi:explicitMember></xbrli:scenario></xbrli:context>
 {kontexte}
 <xbrli:unit id="usd"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>
 <xbrli:unit id="sh"><xbrli:measure>xbrli:shares</xbrli:measure></xbrli:unit>
 <xbrli:unit id="eps"><xbrli:divide><xbrli:unitNumerator><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unitNumerator>
  <xbrli:unitDenominator><xbrli:measure>xbrli:shares</xbrli:measure></xbrli:unitDenominator></xbrli:divide></xbrli:unit>
 <dei:EntityCentralIndexKey contextRef="d">{ecik}</dei:EntityCentralIndexKey>
 <dei:DocumentFiscalYearFocus contextRef="d">2026</dei:DocumentFiscalYearFocus>
 <dei:DocumentFiscalPeriodFocus contextRef="d">Q2</dei:DocumentFiscalPeriodFocus>
 {fakten}
</xbrli:xbrl>""".encode()


BEGRIFFE = {"us-gaap:NetIncomeLoss", "us-gaap:Assets", "us-gaap:EarningsPerShareBasic", "dei:EntityCommonStockSharesOutstanding"}


def lies(daten, cik=1):
    return fakten_aus_instanz(daten, cik, BEGRIFFE, filed="2026-07-28", form="10-Q", accn="0000000001-26-000001")


def test_einheiten_perioden_und_nur_genutzte_begriffe():
    e = lies(instanz("""
      <us-gaap:NetIncomeLoss contextRef="d" unitRef="usd" decimals="-6">529000000</us-gaap:NetIncomeLoss>
      <us-gaap:Assets contextRef="i" unitRef="usd" decimals="-6">1000000</us-gaap:Assets>
      <us-gaap:EarningsPerShareBasic contextRef="d" unitRef="eps" decimals="2">2.55</us-gaap:EarningsPerShareBasic>
      <dei:EntityCommonStockSharesOutstanding contextRef="i" unitRef="sh" decimals="INF">208088069</dei:EntityCommonStockSharesOutstanding>
      <us-gaap:Revenues contextRef="d" unitRef="usd" decimals="-6">7</us-gaap:Revenues>
      <x:NetIncomeLoss contextRef="d" unitRef="usd" decimals="-6">8</x:NetIncomeLoss>"""))
    f = e.fakten.set_index("konzept")
    assert sorted(f.index) == ["Assets", "EarningsPerShareBasic", "EntityCommonStockSharesOutstanding", "NetIncomeLoss"]
    assert f.loc["EarningsPerShareBasic", "einheit"] == "USD/shares" and f.loc["EarningsPerShareBasic", "wert"] == 2.55
    assert f.loc["EntityCommonStockSharesOutstanding", "einheit"] == "shares"
    assert f.loc["EntityCommonStockSharesOutstanding", "taxonomie"] == "dei"
    assert pd.isna(f.loc["Assets", "start"]) and f.loc["Assets", "ende"] == pd.Timestamp("2026-06-30")
    assert f.loc["NetIncomeLoss", "start"] == pd.Timestamp("2026-01-01")


def test_dimension_nil_und_fehlende_einheit_uebersprungen():
    e = lies(instanz("""
      <us-gaap:Assets contextRef="s" unitRef="usd" decimals="-6">5</us-gaap:Assets>
      <us-gaap:Assets contextRef="i" unitRef="usd" xsi:nil="true"/>
      <us-gaap:NetIncomeLoss contextRef="d">9</us-gaap:NetIncomeLoss>"""))
    assert e.fakten.empty and e.vorpruefung["bestanden"]


def test_anderer_jahrgang_der_taxonomie_wird_erkannt():
    e = lies(instanz('<us-gaap:Assets contextRef="i" unitRef="usd" decimals="0">3</us-gaap:Assets>',
                     gaap="http://fasb.org/us-gaap/2024"))
    assert list(e.fakten["taxonomie"]) == ["us-gaap"]


def test_widerspruechliche_doppelte_werden_verworfen_und_gemeldet():
    e = lies(instanz("""
      <us-gaap:Assets contextRef="i" unitRef="usd" decimals="-6">5484000000</us-gaap:Assets>
      <us-gaap:Assets contextRef="i" unitRef="usd" decimals="-8">5400000000</us-gaap:Assets>
      <us-gaap:NetIncomeLoss contextRef="d" unitRef="usd" decimals="-6">7000000</us-gaap:NetIncomeLoss>
      <us-gaap:NetIncomeLoss contextRef="d" unitRef="usd" decimals="-6">7000000</us-gaap:NetIncomeLoss>"""))
    assert list(e.fakten["konzept"]) == ["NetIncomeLoss"]
    assert len(e.meldungen) == 1 and "Assets" in e.meldungen[0] and "verworfen" in e.meldungen[0]


@pytest.mark.parametrize("liste,erwartet", [
    ([("5484000000", -6), ("5500000000", -8)], "5484000000"),       # DTE: verträglich, genauer Wert
    ([("5484000000", -6), ("5400000000", -8)], None),               # gerundet 5.500 ≠ 5.400
    ([("250", float("inf")), ("300", -2)], "250"),                   # kaufmännisch: 250 → 300
    ([("249", float("inf")), ("300", -2)], None),
    ([("7", -6), ("7", -6)], "7"),
    ([("7000000", -6), ("8000000", -6)], None),                     # gleich genau, verschieden
])
def test_doppelte_aufloesen(liste, erwartet):
    ergebnis = doppelte_aufloesen([(Decimal(w), g) for w, g in liste])
    assert ergebnis == (None if erwartet is None else Decimal(erwartet))


def test_vorpruefung_tochter_als_ecik_oder_fremder_identifier():
    assert not lies(instanz("", ecik="0000000002")).vorpruefung["bestanden"]
    e = lies(instanz('<us-gaap:Assets contextRef="i" unitRef="usd" decimals="0">3</us-gaap:Assets>', ident="0000000002"))
    assert not e.vorpruefung["bestanden"] and e.fakten.empty and "Identifier" in e.vorpruefung["text"]


def test_vorpruefung_zwei_ecik_ohne_dimension_scheitert():
    zweiter = """<xbrli:context id="d2"><xbrli:entity><xbrli:identifier scheme="http://www.sec.gov/CIK">0000000001
      </xbrli:identifier></xbrli:entity><xbrli:period><xbrli:instant>2026-06-30</xbrli:instant></xbrli:period></xbrli:context>"""
    e = lies(instanz('<dei:EntityCentralIndexKey contextRef="d2">0000000001</dei:EntityCentralIndexKey>', kontexte=zweiter))
    assert not e.vorpruefung["bestanden"] and "2 EntityCentralIndexKey" in e.vorpruefung["text"]


def test_verkleinern_behaelt_regeln_bei():
    daten = instanz("""
      <us-gaap:Assets contextRef="s" unitRef="usd" decimals="-6">5</us-gaap:Assets>
      <us-gaap:Assets contextRef="i" unitRef="usd" decimals="-6">6</us-gaap:Assets>
      <us-gaap:Revenues contextRef="d" unitRef="usd" decimals="-6">7</us-gaap:Revenues>""")
    klein = verkleinern(daten, BEGRIFFE)
    assert b"Revenues" not in klein and b'id="s"' in klein and b'id="eps"' not in klein
    pd.testing.assert_frame_equal(lies(daten).fakten, lies(klein).fakten)
