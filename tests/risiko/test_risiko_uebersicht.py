"""Risiko-Übersicht Schritt 4: gemeinsamer Kern, Ablage, VaR-Kontrolle (docs/RISIKO_UEBERSICHT.md; B1–B5, Jakob 30.11.2026)."""
import numpy as np
import pandas as pd
import pytest

from tradingbot.betrieb.journal import Journal
from tradingbot.konfiguration import lade_konfiguration
from tradingbot.risiko import stress as rs, uebersicht as ru, var as rv
from tradingbot.risiko.zuordnung import Zuordnung

TAG = pd.Timestamp("2026-11-27")                                   # Freitag; Vortag Donnerstag 26.11.
BETRIEB = {"buecher": {"real": {"art": "real", "rolle": "core"}, "momentum": {"art": "skalierung", "rolle": "satellite"}}}


def _konfig(**kw):
    k = lade_konfiguration("risiko_uebersicht")
    return {**k, **kw}


def _zuo(t):
    return Zuordnung(t, "ETF", "Aktien", {"SPYI.DE": "Welt (ACWI IMI)", "EUNK.DE": "Europa"}[t], "breit gestreut",
                     waehrung_notierung="EUR", waehrung_wirtschaftlich="gemischt", kennzeichen="Näherung: Indexregion")


def _kurse():
    tage = pd.bdate_range("2005-01-03", TAG)
    rng = np.random.default_rng(3)
    d = {}
    for t in ("SPYI.DE", "EUNK.DE", "^SP500TR"):
        c = 100 * np.cumprod(1 + rng.normal(0.0003, 0.01, len(tage)))
        d[t] = pd.DataFrame({"close": c, "dividende": 0.0}, index=tage)
    return lambda t: d.get(t)


@pytest.fixture
def journal(tmp_path):
    j = Journal(tmp_path / "journal.sqlite")
    j.buch_anlegen("real", 500.0)
    j.buch_anlegen("momentum", 1000.0)
    j.ausfuehrung("e1", "real:v1", "SPYI.DE", 1, 4, 100.0, 1.25, "2026-11-10 09:00:00")
    j.ausfuehrung("e2", "momentum:v2", "EUNK.DE", 1, 5, 100.0, 1.25, "2026-11-10 09:00:00")
    yield j
    j.schliessen()


def _buchwerte(j, kurse_eur, tag):
    for b in ("real", "momentum"):
        wert = sum(s * kurse_eur[t] for t, s in j.bestand(b).items()) + j.kasse(b)
        j.buchwert_speichern(b, tag, wert, j.kasse(b))


def _berechnen(j, kurse_eur, tag=TAG, vorige=None, konfig=None):
    return ru.berechnen(j, kurse_eur, {"USD": 1.1}, tag, betrieb=BETRIEB, konfig=konfig or _konfig(), zuordnen=_zuo,
                        kurse=_kurse(), vorige=vorige)


def test_vortag_ist_vorheriger_xetra_tag():
    assert ru.vortag("2026-11-27") == pd.Timestamp("2026-11-26")
    assert ru.vortag("2026-11-30") == pd.Timestamp("2026-11-27")          # Montag → Freitag
    assert ru.vortag("2026-12-28") == pd.Timestamp("2026-12-23")          # 24.–26.12. kein Xetra-Handel


def test_berechnen_buecher_bloecke_abgleich_und_bericht(journal):
    k = {"SPYI.DE": 110.0, "EUNK.DE": 90.0}
    _buchwerte(journal, k, TAG)
    u = _berechnen(journal, k)
    assert set(u.basen) == {"real", "momentum"} and set(u.bloecke) == {"real", "skalierung"}
    assert u.abgleich["real"][1] == pytest.approx(0.0) and not u.meldungen
    assert u.var["real"].status == rv.OK and len(u.stress["momentum"]) == 3
    text = "\n".join(ru.berichtszeilen(u))
    assert "Risiko-Übersicht" in text and rs.ZEILE_2008 in text and "momentum:" in text


def test_abgleich_meldet_erst_ueber_schwelle(journal):
    """B5: Meldung erst bei Abweichung > 0,05 € je Buch, kein Angleichen."""
    k = {"SPYI.DE": 110.0, "EUNK.DE": 90.0}
    _buchwerte(journal, k, TAG)
    journal.buchwert_speichern("real", TAG, journal.buchwerte("real").iloc[-1] + 0.04, 0.0)
    journal.buchwert_speichern("momentum", TAG, journal.buchwerte("momentum").iloc[-1] - 0.06, 0.0)
    u = _berechnen(journal, k)
    assert _konfig()["buchwert_meldung_ab_eur"] == 0.05
    assert len(u.meldungen) == 1 and "momentum" in u.meldungen[0]
    assert u.abgleich["real"][1] == pytest.approx(-0.04)                # Unterschied bleibt sichtbar
    z = ru.zeilen(u)
    assert z[(z["buch"] == "real") & (z["kennzahl"] == "buchwert_unterschied_eur")]["wert"].iloc[0] == pytest.approx(-0.04)


def test_ablage_format_und_anteile(journal, tmp_path):
    k = {"SPYI.DE": 110.0, "EUNK.DE": 90.0}
    _buchwerte(journal, k, TAG)
    u = _berechnen(journal, k)
    pu, ps = ru.ablegen(u, tmp_path / "risiko")
    df = pd.read_parquet(pu)
    assert list(df.columns) == ru.SPALTEN and set(df["tag"]) == {"2026-11-27"}
    real = df[df["buch"] == "real"].set_index("kennzahl")
    assert {"var_1_95", "es_10_99", "hhi", "anteil:titel:SPYI.DE", "anteil:titel:Kasse", "kontrolle_ueberschreitung"} <= set(real.index)
    assert real.loc["var_1_99", "text"] == "unsicher"
    anteile = df[(df["buch"] == "real") & df["kennzahl"].str.startswith("anteil:titel:")]["wert"].sum()
    assert anteile == pytest.approx(1.0)
    assert set(df["art"]) == {"buch", "block"}
    assert set(pd.read_parquet(ps)["szenario"]) == {"2008", "2020", "2022"}
    ru.ablegen(u, tmp_path / "risiko")                                  # zweiter Lauf am selben Tag ersetzt
    assert len(pd.read_parquet(pu)) == len(df)


def test_var_kontrolle_mit_vortag_und_ausschlussgruenden(journal, tmp_path):
    vortag = ru.vortag(TAG)
    k0 = {"SPYI.DE": 110.0, "EUNK.DE": 90.0}
    _buchwerte(journal, k0, vortag)
    u0 = _berechnen(journal, k0, tag=vortag)
    ru.ablegen(u0, tmp_path / "risiko")
    # Erster Tag: kein Buchwert am Vor-Vortag und kein VaR davor → ausgeschlossen mit Grund
    assert np.isnan(u0.kontrolle["real"]["ueberschreitung"])
    assert "kein Tageslauf" in u0.kontrolle["real"]["ausschluss"] and "kein VaR vom Vortag" in u0.kontrolle["real"]["ausschluss"]

    var_vortag = u0.var["real"].kennzahlen[(1, 0.99)]["var"]
    k1 = {"SPYI.DE": 110.0 - (var_vortag + 1.0) / 4, "EUNK.DE": 90.0}  # Verlust größer als VaR
    _buchwerte(journal, k1, TAG)
    journal.db.execute("INSERT INTO dividenden VALUES ('momentum','EUNK.DE',?,5,2.5)", (f"{TAG:%Y-%m-%d}",))
    journal.db.commit()
    u1 = _berechnen(journal, k1, vorige=ru.lesen(tmp_path / "risiko" / "uebersicht.parquet"))
    kr = u1.kontrolle["real"]
    assert kr["ausschluss"] is None and kr["ueberschreitung"] == 1.0
    assert kr["var_vortag"] == pytest.approx(var_vortag) and kr["wertaenderung"] == pytest.approx(-(var_vortag + 1.0))
    km = u1.kontrolle["momentum"]
    assert np.isnan(km["ueberschreitung"]) and km["ausschluss"] == "Dividende"
    z = ru.zeilen(u1)
    zm = z[(z["buch"] == "momentum") & (z["kennzahl"] == "kontrolle_ueberschreitung")].iloc[0]
    assert np.isnan(zm["wert"]) and zm["text"] == "Dividende"                   # Grund je Tag abgelegt


def test_ausschlussgruende_ausfuehrung_tausch_kassenbuchung_kapitalmassnahme(journal):
    assert ru.ausschlussgruende(journal, "real", TAG) == []
    journal.ausfuehrung("e3", "real:v3", "SPYI.DE", 1, 1, 100.0, 1.25, "2026-11-26 21:00:00")     # Vortag zählt (konservativ)
    journal.db.execute("INSERT INTO tausche (exec_id, order_ref, buch, von, nach, betrag_von, betrag_nach, gebuehr_eur, zeit) "
                       "VALUES ('t1','real:fx','real','EUR','USD',100,110,2,'2026-11-27 22:10:00')")
    journal.db.execute("INSERT INTO kassenbuchungen (beleg_id, buch, art, waehrung, betrag, betrag_eur, zahltag, gebucht) "
                       "VALUES ('k1','real','einzahlung','EUR',100,100,'2026-11-27','2026-11-27T22:00:00')")
    journal.db.execute("INSERT INTO kapitalmassnahmen (beleg_id, buch, art, tag, status, erkannt) VALUES ('m1','real','split','2026-11-27','gebucht','x')")
    journal.db.commit()
    g = ru.ausschlussgruende(journal, "real", TAG)
    assert g == ["Ausführung (1)", "Devisentausch (1)", "Kassenbuchung (einzahlung)", "Kapitalmaßnahme"]
    assert ru.ausschlussgruende(journal, "real", "2026-11-25") == []       # Zeitraum 24.–25.11.: nichts
