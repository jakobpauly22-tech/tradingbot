# Abnahme der Rohreihen für den Marktwert (c2 (2))

Erstellt 02.12.2026 10:31 mit `tools/pruefe_rohkurse.py`. Kriterien vor dem Lauf festgehalten (docs/FUNDAMENTAL.md, „c2 (2): Marktwert aus Rohkursen – Abnahme und Stichprobe“): Vergleich nur gegen splitbereinigte Reihen, ≥ 250 Tage, |v/(H·Πf) − 1| ≤ 1 % an ≥ 99 % der Tage; Yahoo-Reihen zusätzlich Kriterium „Splitspalte“ (Befund 10, festgehalten 16.11.2026 11:21: Tiingo-Splitfaktoren gegen Yahoo-Ereignisse und Kapitalmaßnahmen-Liste, ±1 Handelstag, ±1 %; geändert nach dem ersten Lauf, festgehalten 12:45: Tiingo-Faktor genau am Datum einer Abspaltung der Liste gilt als bestanden). Nichts wurde angepasst.

Gültige Reihen: 721. Mit Rohreihe: 714, davon bestanden 690, nicht bestanden 24. Ohne Rohreihe: 7. Ausnahmen nach der Tresorgrenze (Jakob 02.12.2026): 6, Rückfall auf Teil b entschieden: 1. Für c3 noch offen (ohne Abnahme, nicht dauerhaft unverfügbar, keine Ausnahme): 0.

Davon nur am Kriterium „Splitspalte“ gescheitert: 14. Fehlerschwelle (Befund 14, sperrt c3): nicht überschritten.

## Nicht bestanden (24; davon mit H ≠ 1: 2)

| Symbol (Quelle) | Tage | Anteil ≤ 1 % | größte Abweichung | Grund |
| --- | --- | --- | --- | --- |
| GOOG (yfinance) | 2710 | 100.0% | 0.1% | Splitspalte: 2014-03-27: Split 2.002 fehlt bei Tiingo (Art split) |
| GOOGL (yfinance) | 3522 | 100.0% | 0.2% | Splitspalte: 2014-04-03: Split 1.998 fehlt bei Tiingo (nicht in der Liste) |
| HWM (yfinance) | 2054 | 58.2% | 30.5% | nur 58.2% der Tage innerhalb 1 %; Splitspalte: 2016-10-06: Tiingo-Faktor 0.333333 ohne Yahoo-Ereignis; 2020-04-01: Tiingo-Faktor 1.304 ohne Yahoo-Ereignis |
| WTW (yfinance) | 2263 | 100.0% | 4.7% | Splitspalte: 2016-01-05: Split 0.3775 fehlt bei Tiingo (Art split) |
| VIAV (yfinance) | 2369 | 100.0% | 0.1% | Splitspalte: 2015-08-04: Split 1.758 fehlt bei Tiingo (nicht in der Liste) |
| EXPE (yfinance) | 3522 | 100.0% | 0.0% | Splitspalte: 2011-12-21: Split 0.5 fehlt bei Tiingo (nicht in der Liste) |
| BX (yfinance) | 3522 | 66.1% | 1.9% | nur 66.1% der Tage innerhalb 1 % |
| SOLV (yfinance) | 194 | 100.0% | 0.0% | nur 194 gemeinsame Tage |
| GEV (yfinance) | 193 | 100.0% | 0.0% | nur 193 gemeinsame Tage |
| MTCH (yfinance) | 2293 | 50.6% | 250.2% | nur 50.6% der Tage innerhalb 1 %; Splitspalte: 2020-07-01: Split 2.1584 fehlt bei Tiingo (Art kombiniert) |
| SW (yfinance) | 124 | 100.0% | 0.0% | nur 124 gemeinsame Tage |
| FERG (yfinance) | 3437 | 99.7% | 4.2% | Splitspalte: 2018-06-11: Yahoo 0.947 in der Liste unklar (nicht eingeordnet); 2013-11-29: Tiingo-Faktor 0.967742 ohne Yahoo-Ereignis |
| RDDT (yfinance) | 197 | 100.0% | 0.0% | nur 197 gemeinsame Tage |
| DELL (yfinance) | 1516 | 99.7% | 58.9% | Splitspalte: 2018-12-28: Yahoo 1.806 in der Liste unklar (nicht eingeordnet) |
| AMTM (yfinance) | 69 | 100.0% | 0.0% | nur 69 gemeinsame Tage |
| DD (yfinance) | 3522 | 52.4% | 80.9% | nur 52.4% der Tage innerhalb 1 %; Splitspalte: 2017-09-01: Tiingo-Faktor 1.282 ohne Yahoo-Ereignis |
| CNX (yfinance) | 3522 | 100.0% | 9.0% | Splitspalte: 2017-11-29: Split 1.2 fehlt bei Tiingo (nicht in der Liste) |
| MAR (yfinance) | 3522 | 100.0% | 0.0% | Splitspalte: 2011-11-22: Split 1.061 fehlt bei Tiingo (nicht in der Liste) |
| EL (yfinance) | 3522 | 100.0% | 2.9% | Splitspalte: 2011-11-23: Tiingo-Faktor 1.05 ohne Yahoo-Ereignis |
| GHC (yfinance) | 3522 | 99.9% | 3.9% | Splitspalte: 2015-07-01: Split 1.655 fehlt bei Tiingo (nicht in der Liste) |
| MSI (yfinance) | 3522 | 100.0% | 3.2% | Splitspalte: 2011-01-04: Tiingo 0.142857 statt 0.247372 |
| SLM (yfinance) | 3522 | 100.0% | 3.6% | Splitspalte: 2014-05-01: Split 2.798 fehlt bei Tiingo (nicht in der Liste) |
| NOC (yfinance) | 3522 | 100.0% | 0.0% | Splitspalte: 2011-03-31: Split 1.10681 fehlt bei Tiingo (nicht in der Liste) |
| BXLT (tiingo) | 242 | 100.0% | 0.0% | nur 242 gemeinsame Tage |

## Bestanden mit Tiingo-Faktor an einer Abspaltung der Liste (über K behandelt) (30)

| Symbol (Quelle) | Hinweis |
| --- | --- |
| BFH (yfinance) | 2021-11-08: Tiingo-Faktor 1.253 an Abspaltung der Liste (über K behandelt) |
| PNR (yfinance) | 2018-05-01: Tiingo-Faktor 1.489 an Abspaltung der Liste (über K behandelt) |
| HSIC (yfinance) | 2019-02-08: Tiingo-Faktor 1.275 an Abspaltung der Liste (über K behandelt) |
| FBIN (yfinance) | 2022-12-15: Tiingo-Faktor 1.17 an Abspaltung der Liste (über K behandelt) |
| FTV (yfinance) | 2020-10-09: Tiingo-Faktor 1.195 an Abspaltung der Liste (über K behandelt) |
| O (yfinance) | 2021-11-15: Tiingo-Faktor 1.032 an Abspaltung der Liste (über K behandelt) |
| ILMN (yfinance) | 2024-06-25: Tiingo-Faktor 1.028 an Abspaltung der Liste (über K behandelt) |
| BWA (yfinance) | 2023-07-05: Tiingo-Faktor 1.136 an Abspaltung der Liste (über K behandelt) |
| ZBH (yfinance) | 2022-03-01: Tiingo-Faktor 1.03 an Abspaltung der Liste (über K behandelt) |
| VFC (yfinance) | 2019-05-23: Tiingo-Faktor 1.062 an Abspaltung der Liste (über K behandelt) |
| VNO (yfinance) | 2017-07-18: Tiingo-Faktor 1.237 an Abspaltung der Liste (über K behandelt) |
| FMC (yfinance) | 2019-03-04: Tiingo-Faktor 1.153 an Abspaltung der Liste (über K behandelt) |
| JEF (yfinance) | 2019-09-27: Tiingo-Faktor 1.068 an Abspaltung der Liste (über K behandelt); 2023-01-17: Tiingo-Faktor 1.046 an Abspaltung der Liste (über K behandelt) |
| FTI (yfinance) | 2021-02-16: Tiingo-Faktor 1.344 an Abspaltung der Liste (über K behandelt) |
| J (yfinance) | 2024-09-30: Tiingo-Faktor 1.197 an Abspaltung der Liste (über K behandelt) |
| EQT (yfinance) | 2018-11-13: Tiingo-Faktor 1.837 an Abspaltung der Liste (über K behandelt) |
| ECHO (yfinance) | 2019-09-11: Tiingo-Faktor 1.234 an Abspaltung der Liste (über K behandelt) |
| FLEX (yfinance) | 2024-01-03: Tiingo-Faktor 1.327 an Abspaltung der Liste (über K behandelt) |
| LH (yfinance) | 2023-07-03: Tiingo-Faktor 1.164 an Abspaltung der Liste (über K behandelt) |
| IP (yfinance) | 2021-10-01: Tiingo-Faktor 1.056 an Abspaltung der Liste (über K behandelt) |
| MRK (yfinance) | 2021-06-03: Tiingo-Faktor 1.048 an Abspaltung der Liste (über K behandelt) |
| EXC (yfinance) | 2022-02-02: Tiingo-Faktor 1.402 an Abspaltung der Liste (über K behandelt) |
| DOV (yfinance) | 2018-05-09: Tiingo-Faktor 1.238 an Abspaltung der Liste (über K behandelt) |
| DTE (yfinance) | 2021-07-01: Tiingo-Faktor 1.175 an Abspaltung der Liste (über K behandelt) |
| HON (yfinance) | 2018-10-01: Tiingo-Faktor 1.011 an Abspaltung der Liste (über K behandelt); 2018-10-29: Tiingo-Faktor 1.032 an Abspaltung der Liste (über K behandelt) |
| IBM (yfinance) | 2021-11-04: Tiingo-Faktor 1.046 an Abspaltung der Liste (über K behandelt) |
| GE (yfinance) | 2023-01-04: Tiingo-Faktor 1.281 an Abspaltung der Liste (über K behandelt); 2024-04-02: Tiingo-Faktor 1.253 an Abspaltung der Liste (über K behandelt) |
| T (yfinance) | 2022-04-11: Tiingo-Faktor 1.324 an Abspaltung der Liste (über K behandelt) |
| PFE (yfinance) | 2020-11-17: Tiingo-Faktor 1.054 an Abspaltung der Liste (über K behandelt) |
| BDX (yfinance) | 2022-04-01: Tiingo-Faktor 1.025 an Abspaltung der Liste (über K behandelt) |

## Verdeckter Faktor H ≠ 1 (Split nach der Tresorgrenze; Rohkurs nötig): 25 Reihen

Nur als Anzahl, ohne Namen und Faktor (Tresor, Jakob 16.11.2026); die Werte stehen in abnahme.csv (nicht in Git).

## Name bei Tiingo passt nicht zum Universum (5, nur Meldung)

| Symbol | Tiingo | Universum | Abnahme |
| --- | --- | --- | --- |
| VFC | VF Corp | V.F. Corporation | bestanden |
| CPAY | Fleetcor Technologies Inc | Corpay, Inc. | bestanden |
| LH | Laboratory Corp Of America Holdings | Labcorp Holdings Inc. | bestanden |
| GE | General Electric Company | GE Aerospace | bestanden |
| CVSA | Adtalem Global Education Inc | Covista Inc. | bestanden |

## Ausnahmen: erster Yahoo-Kurs nach der Tresorgrenze, ohne Vorgänger (6)

Regel Jakob 02.12.2026: keine Abnahme nötig, weil die Reihe im Backtest bis zur Grenze keinen Kurs hat; nur ohne Rohreihe bis zur Grenze und wenn keine andere Zeile des Universums eine CIK der Firma führt.

| Reihe | Grund |
| --- | --- |
| FDXF (yfinance) | erster Yahoo-Kurs 27.05.2026 nach der Tresorgrenze 31.12.2024; CIK 2082247 ohne Vorgänger im Universum |
| HONA (yfinance) | erster Yahoo-Kurs 15.06.2026 nach der Tresorgrenze 31.12.2024; CIK 2089271 ohne Vorgänger im Universum |
| Q (yfinance) | erster Yahoo-Kurs 27.10.2025 nach der Tresorgrenze 31.12.2024; CIK 2058873 ohne Vorgänger im Universum |
| SNDK (yfinance) | erster Yahoo-Kurs 13.02.2025 nach der Tresorgrenze 31.12.2024; CIK 2023554 ohne Vorgänger im Universum |
| SOLS (yfinance) | erster Yahoo-Kurs 20.10.2025 nach der Tresorgrenze 31.12.2024; CIK 2064953 ohne Vorgänger im Universum |
| VYLR (yfinance) | erster Yahoo-Kurs 01.10.2026 nach der Tresorgrenze 31.12.2024; CIK 2128626 ohne Vorgänger im Universum |

## Ausnahmen: Rückfall auf Teil b, entschieden von Jakob (1)

Ohne saubere Rohreihe; im Neulauf mit Teil b gerechnet und in den Rückfall-Listen gemeldet (config/fundamental.yaml, `rohkurse_rueckfall_teil_b`).

| Reihe | Grund |
| --- | --- |
| SKYD (yfinance) | CIK 813828 (CBS, ViacomCBS, Paramount Global): Tiingo führt unter skyd erst ab 2025; der alte Ticker para liefert bei Tiingo am 02.12.2026 eine andere Firma (Parabolic Technologies, Kurse ab 12.02.2021), Rohreihe daher nicht sauber |

## Für c3 noch offen (0)

keine
