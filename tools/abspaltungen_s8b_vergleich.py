r"""Abspaltungen S8b: Vergleichslauf Index-Nachbau mit Kurskorrektur Version 1 gegen die c3-Basis (Jakob 21.12.2026).

Aufruf:  .venv\Scripts\python tools\abspaltungen_s8b_vergleich.py
Ergebnis: docs/berichte/2026-12-21_abspaltungen_s8b_vergleich.md

Ablauf (nur lokale Dateien, kein Netz):
1. Nachbau wie c3 (`lade_firmendaten(..., rohkurse=True)`, `baue_nachbau(..., marktwert_korrektur=True)`) ohne Korrektur.
   Reproduzierbarkeit: Der Indexstand muss mit dem c3-Lauf (daten/universum/gegenprobe_index.csv, Lauf 5) übereinstimmen.
2. Derselbe Nachbau mit `kurskorrektur=1` (config/kurskorrekturen.yaml).
3. Abnahmekriterien beider gegen den S&P 500 Total Return (nur Information; Kriterien und Urteil der Gegenprobe c3
   bleiben unverändert), Unterschied der annualisierten Rendite, Wirkung je Korrekturtag (Gewicht × Renditeänderung).
Keine neue Variante, kein Eintrag in varianten.csv.
"""
from __future__ import annotations

import sys
import warnings

import pandas as pd

from tradingbot.konfiguration import PROJEKT_WURZEL

warnings.simplefilter("ignore")
BERICHT = PROJEKT_WURZEL / "docs" / "berichte" / "2026-12-21_abspaltungen_s8b_vergleich.md"


def main() -> int:
    from tradingbot.daten.index_nachbau import ABNAHME_ZEITRAUM, abnahme_gegenprobe
    from tradingbot.daten.kurse import lade_kurse
    from tradingbot.daten.kurskorrekturen import lade_version, pruefsumme_version
    from tradingbot.daten.kursstatus import lade_kursstatus
    from tradingbot.daten.rohkurse_marktwert import c3_sperre_melden
    from tradingbot.daten.sp500_nachbau import ENDE, VORLAUF, baue_nachbau, lade_firmendaten
    from tradingbot.daten.universum import lade_sic_historien, lade_universum
    from tradingbot.kennzahlen.performance import cagr

    sperre = c3_sperre_melden(True, False)
    if sperre:
        print(sperre)
        return 1
    universum, _ = lade_universum()
    status = lade_kursstatus(universum)
    sic = lade_sic_historien(universum)
    ergebnisse = {}
    for name, version in (("c3", None), ("korrigiert", 1)):
        daten = lade_firmendaten(universum, status, sic, rohkurse=True, kurskorrektur=version)
        ergebnisse[name] = (daten, baue_nachbau(daten, marktwert_korrektur=True))
        print(f"Nachbau {name} fertig", flush=True)
    referenz = lade_kurse("^SP500TR", VORLAUF, ENDE)["close"]
    alt = pd.read_csv(PROJEKT_WURZEL / "daten" / "universum" / "gegenprobe_index.csv", index_col=0, parse_dates=True)["nachbau"]
    neu_c3 = ergebnisse["c3"][1]["nachbau"]["index"]
    gemeinsam = alt.dropna().index.intersection(neu_c3.dropna().index)
    repro = float((neu_c3.reindex(gemeinsam) / alt.reindex(gemeinsam) - 1).abs().max())
    g = {n: abnahme_gegenprobe(e[1]["nachbau"]["index"], referenz) for n, e in ergebnisse.items()}
    von, bis = (pd.Timestamp(z) for z in ABNAHME_ZEITRAUM)
    idx = {n: e[1]["nachbau"]["index"].loc[von:bis].dropna() for n, e in ergebnisse.items()}
    cagr_n = {n: cagr(i) for n, i in idx.items()}
    gewichte = ergebnisse["c3"][1]["gewichte"]
    zeilen = []
    for cik, eintraege in lade_version(1).items():
        for e in eintraege:
            t = pd.Timestamp(str(e["datum"]))
            k_alt, k_neu = ergebnisse["c3"][0].kurse.get(cik), ergebnisse["korrigiert"][0].kurse.get(cik)
            d_alt = float(k_alt.loc[t, "dividende"]) if k_alt is not None and t in k_alt.index else float("nan")
            d_neu = float(k_neu.loc[t, "dividende"]) if k_neu is not None and t in k_neu.index else float("nan")
            w = float(gewichte.at[t, cik]) if t in gewichte.index and cik in gewichte.columns else 0.0
            vor = k_alt["close"].shift(1).loc[t] if k_alt is not None and t in k_alt.index else float("nan")
            r_alt = (float(k_alt.loc[t, "close"]) + d_alt) / vor - 1 if vor == vor else float("nan")
            r_neu = (float(k_neu.loc[t, "close"]) + d_neu) / vor - 1 if vor == vor else float("nan")
            r_idx = {n: float(e2[1]["nachbau"]["index"].pct_change().get(t, float("nan"))) for n, e2 in ergebnisse.items()}
            zeilen.append(f"| {e['ticker']} | {t.date()} | {r_alt:+.2%} | {r_neu:+.2%} | {w:.3%} | {w * (r_neu - r_alt) * 100:+.4f} | "
                          f"{r_idx['c3']:+.4%} | {r_idx['korrigiert']:+.4%} |")

    def krit(x):
        k = x["kriterien"]
        return (f"{k['korrelation']['wert']:.5f} | {k['jahresabweichung_max']['wert'] * 100:.2f} Pp. | "
                f"{k['annualisiert_abweichung']['wert'] * 100:+.3f} Pp. | {'bestanden' if x['bestanden'] else 'NICHT bestanden'}")

    jahre = pd.concat({n: x["jahre"]["nachbau"] for n, x in g.items()}, axis=1)
    jahre["differenz"] = jahre["korrigiert"] - jahre["c3"]
    text = ["# Abspaltungen S8b: Vergleichslauf Index-Nachbau mit Kurskorrektur Version 1", "",
            f"Werkzeug `tools/abspaltungen_s8b_vergleich.py`; Korrekturschicht `config/kurskorrekturen.yaml` Version 1 "
            f"(SHA-256 {pruefsumme_version(1)[:16]}…). Nur Information: Kriterien und Urteil der c3-Gegenprobe bleiben "
            "unverändert, keine neue Variante, kein Eintrag in `varianten.csv`.", "",
            f"**Reproduzierbarkeit:** Nachbau ohne Korrektur gegen c3-Lauf (daten/universum/gegenprobe_index.csv), "
            f"{len(gemeinsam)} Tage, größte relative Abweichung des Indexstands {repro:.2e}"
            f" – {'identisch' if repro < 1e-12 else 'ABWEICHUNG, prüfen'}.", "",
            f"Zeitraum {ABNAHME_ZEITRAUM[0]} bis {ABNAHME_ZEITRAUM[1]}.", "",
            "| Lauf | Korrelation | größte Jahresabweichung | Abweichung annualisiert | Gesamt |", "| --- | --- | --- | --- | --- |",
            f"| c3 (ohne Korrektur) | {krit(g['c3'])} |", f"| mit Kurskorrektur 1 | {krit(g['korrigiert'])} |", "",
            f"Annualisierte Rendite Nachbau: c3 {cagr_n['c3']:.4%}, korrigiert {cagr_n['korrigiert']:.4%}, "
            f"Unterschied {(cagr_n['korrigiert'] - cagr_n['c3']) * 100:+.4f} Pp. p.a.", "",
            "## Je Korrekturtag", "",
            "| Titel | Ex-Tag | Rendite Reihe c3 | Rendite korrigiert | Gewicht im Nachbau | Wirkung Indextag (Pp.) | Index c3 | Index korrigiert |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |"] + zeilen + [
            "", "## Jahresrenditen des Nachbaus", "", "| Jahr | c3 | korrigiert | Differenz |", "| --- | --- | --- | --- |"]
    text += [f"| {j} | {r.c3:.4%} | {r.korrigiert:.4%} | {r.differenz * 100:+.4f} Pp. |" for j, r in jahre.iterrows()]
    BERICHT.write_text("\n".join(text) + "\n", encoding="utf-8")
    print("\n".join(text))
    return 0


if __name__ == "__main__":
    sys.exit(main())
