# SEC-Lücke A2: Abnahme C1 Reproduktion

Erstellt 09.12.2026 13:23 mit `tools/sec_ergaenzung_c1.py` (Umsetzungsplan Schritt 4, docs/BETRIEB.md). Nur lesend: companyfacts und submissions aus dem SEC-Cache des Betriebs, Instanzen nur in der Schicht `daten/betrieb/probe/sec_c1`. Kriterium: mindestens 20 Einreichungen der betroffenen CIKs, 100 % in beide Richtungen.

## Ergebnis: bestanden

- Versorger: 26 von 26 Einreichungen vollständig gleich; Zeilen gleich 1549 von 1549 (companyfacts) bzw. 1549 (Leser).
- Kontrolle (Abbott, Apple): 4 von 4 vollständig gleich; Zeilen gleich 286 von 286 bzw. 286.
- Mitgliedschaft im Betriebsuniversum heute: 13 von 13 Versorgern

## Je Einreichung

| Gruppe | Firma | Form | accn | filed | Periode | Mitglied | Zeilen cf / Leser / gleich | Abweichungen |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Versorger | DTE Energy | 10-K | [0000936340-26-000054](https://www.sec.gov/Archives/edgar/data/936340/000093634026000054/dte-20251231.htm) | 2026-02-17 | 2025-12-31 | ja | 64 / 64 / 64 | 0 |
| Versorger | DTE Energy | 10-Q | [0000936340-26-000081](https://www.sec.gov/Archives/edgar/data/936340/000093634026000081/dte-20260331.htm) | 2026-04-30 | 2026-03-31 | ja | 49 / 49 / 49 | 0 |
| Versorger | Southern Company | 10-K | [0000092122-26-000006](https://www.sec.gov/Archives/edgar/data/92122/000009212226000006/so-20251231.htm) | 2026-02-19 | 2025-12-31 | ja | 56 / 56 / 56 | 0 |
| Versorger | Southern Company | 10-Q | [0000092122-26-000034](https://www.sec.gov/Archives/edgar/data/92122/000009212226000034/so-20260331.htm) | 2026-04-30 | 2026-03-31 | ja | 41 / 41 / 41 | 0 |
| Versorger | Sempra | 10-K | [0001032208-26-000010](https://www.sec.gov/Archives/edgar/data/1032208/000103220826000010/sre-20251231.htm) | 2026-02-26 | 2025-12-31 | ja | 64 / 64 / 64 | 0 |
| Versorger | Sempra | 10-Q | [0001032208-26-000030](https://www.sec.gov/Archives/edgar/data/1032208/000103220826000030/sre-20260331.htm) | 2026-05-07 | 2026-03-31 | ja | 45 / 45 / 45 | 0 |
| Versorger | Consolidated Edison | 10-K | [0001047862-26-000031](https://www.sec.gov/Archives/edgar/data/1047862/000104786226000031/ed-20251231.htm) | 2026-02-19 | 2025-12-31 | ja | 67 / 67 / 67 | 0 |
| Versorger | Consolidated Edison | 10-Q | [0001047862-26-000091](https://www.sec.gov/Archives/edgar/data/1047862/000104786226000091/ed-20260331.htm) | 2026-05-07 | 2026-03-31 | ja | 50 / 50 / 50 | 0 |
| Versorger | PPL Corporation | 10-K | [0000922224-26-000008](https://www.sec.gov/Archives/edgar/data/922224/000092222426000008/ppl-20251231.htm) | 2026-02-20 | 2025-12-31 | ja | 66 / 66 / 66 | 0 |
| Versorger | PPL Corporation | 10-Q | [0000922224-26-000026](https://www.sec.gov/Archives/edgar/data/922224/000092222426000026/ppl-20260331.htm) | 2026-05-08 | 2026-03-31 | ja | 53 / 53 / 53 | 0 |
| Versorger | NextEra Energy | 10-K | [0000753308-26-000015](https://www.sec.gov/Archives/edgar/data/753308/000075330826000015/nee-20251231.htm) | 2026-02-13 | 2025-12-31 | ja | 64 / 64 / 64 | 0 |
| Versorger | NextEra Energy | 10-Q | [0000753308-26-000031](https://www.sec.gov/Archives/edgar/data/753308/000075330826000031/nee-20260331.htm) | 2026-04-23 | 2026-03-31 | ja | 53 / 53 / 53 | 0 |
| Versorger | PG&E Corporation | 10-K | [0001004980-26-000009](https://www.sec.gov/Archives/edgar/data/1004980/000100498026000009/pcg-20251231.htm) | 2026-02-12 | 2025-12-31 | ja | 61 / 61 / 61 | 0 |
| Versorger | PG&E Corporation | 10-Q | [0001004980-26-000033](https://www.sec.gov/Archives/edgar/data/1004980/000100498026000033/pcg-20260331.htm) | 2026-04-23 | 2026-03-31 | ja | 50 / 50 / 50 | 0 |
| Versorger | CenterPoint Energy | 10-K | [0001130310-26-000008](https://www.sec.gov/Archives/edgar/data/1130310/000113031026000008/cnp-20251231.htm) | 2026-02-19 | 2025-12-31 | ja | 73 / 73 / 73 | 0 |
| Versorger | CenterPoint Energy | 10-Q | [0001130310-26-000028](https://www.sec.gov/Archives/edgar/data/1130310/000113031026000028/cnp-20260331.htm) | 2026-04-23 | 2026-03-31 | ja | 52 / 52 / 52 | 0 |
| Versorger | American Electric Power | 10-K | [0000004904-26-000013](https://www.sec.gov/Archives/edgar/data/4904/000000490426000013/aep-20251231.htm) | 2026-02-12 | 2025-12-31 | ja | 75 / 75 / 75 | 0 |
| Versorger | American Electric Power | 10-Q | [0000004904-26-000034](https://www.sec.gov/Archives/edgar/data/4904/000000490426000034/aep-20260331.htm) | 2026-05-05 | 2026-03-31 | ja | 57 / 57 / 57 | 0 |
| Versorger | FirstEnergy | 10-K | [0001031296-26-000046](https://www.sec.gov/Archives/edgar/data/1031296/000103129626000046/fe-20251231.htm) | 2026-02-18 | 2025-12-31 | ja | 61 / 61 / 61 | 0 |
| Versorger | FirstEnergy | 10-Q | [0001031296-26-000085](https://www.sec.gov/Archives/edgar/data/1031296/000103129626000085/fe-20260331.htm) | 2026-04-28 | 2026-03-31 | ja | 49 / 49 / 49 | 0 |
| Versorger | Alliant Energy | 10-K | [0000352541-26-000007](https://www.sec.gov/Archives/edgar/data/352541/000035254126000007/lnt-20251231.htm) | 2026-02-20 | 2025-12-31 | ja | 71 / 71 / 71 | 0 |
| Versorger | Alliant Energy | 10-Q | [0000352541-26-000033](https://www.sec.gov/Archives/edgar/data/352541/000035254126000033/lnt-20260331.htm) | 2026-05-01 | 2026-03-31 | ja | 59 / 59 / 59 | 0 |
| Versorger | Dominion Energy | 10-K | [0001193125-26-063120](https://www.sec.gov/Archives/edgar/data/715957/000119312526063120/d-20251231.htm) | 2026-02-23 | 2025-12-31 | ja | 97 / 97 / 97 | 0 |
| Versorger | Dominion Energy | 10-Q | [0001193125-26-200275](https://www.sec.gov/Archives/edgar/data/715957/000119312526200275/d-20260331.htm) | 2026-05-01 | 2026-03-31 | ja | 53 / 53 / 53 | 0 |
| Versorger | Exelon | 10-K | [0001109357-26-000018](https://www.sec.gov/Archives/edgar/data/1109357/000110935726000018/exc-20251231.htm) | 2026-02-12 | 2025-12-31 | ja | 66 / 66 / 66 | 0 |
| Versorger | Exelon | 10-Q | [0001109357-26-000063](https://www.sec.gov/Archives/edgar/data/1109357/000110935726000063/exc-20260331.htm) | 2026-05-06 | 2026-03-31 | ja | 53 / 53 / 53 | 0 |
| Kontrolle | Abbott Laboratories | 10-K | [0001628280-26-010185](https://www.sec.gov/Archives/edgar/data/1800/000162828026010185/abt-20251231.htm) | 2026-02-20 | 2025-12-31 | ja | 67 / 67 / 67 | 0 |
| Kontrolle | Abbott Laboratories | 10-Q | [0001628280-26-028357](https://www.sec.gov/Archives/edgar/data/1800/000162828026028357/abt-20260331.htm) | 2026-04-29 | 2026-03-31 | ja | 53 / 53 / 53 | 0 |
| Kontrolle | Apple | 10-K | [0000320193-25-000079](https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm) | 2025-10-31 | 2025-09-27 | ja | 79 / 79 / 79 | 0 |
| Kontrolle | Apple | 10-Q | [0000320193-26-000013](https://www.sec.gov/Archives/edgar/data/320193/000032019326000013/aapl-20260328.htm) | 2026-05-01 | 2026-03-28 | ja | 87 / 87 / 87 | 0 |

## Für die Handrechnung (Werte des Lesers, Konzernkontext)

| Firma | Form | Begriff | Start | Ende | Wert | Einheit |
| --- | --- | --- | --- | --- | --- | --- |
| [DTE Energy](https://www.sec.gov/Archives/edgar/data/936340/000093634026000081/dte-20260331.htm) | 10-Q | us-gaap:NetIncomeLoss | 2025-01-01 | 2025-03-31 | 445.000.000 | USD |
| [DTE Energy](https://www.sec.gov/Archives/edgar/data/936340/000093634026000081/dte-20260331.htm) | 10-Q | us-gaap:NetIncomeLoss | 2026-01-01 | 2026-03-31 | 247.000.000 | USD |
| [DTE Energy](https://www.sec.gov/Archives/edgar/data/936340/000093634026000081/dte-20260331.htm) | 10-Q | us-gaap:Assets | – | 2025-12-31 | 54.066.000.000 | USD |
| [DTE Energy](https://www.sec.gov/Archives/edgar/data/936340/000093634026000081/dte-20260331.htm) | 10-Q | us-gaap:Assets | – | 2026-03-31 | 55.108.000.000 | USD |
| [DTE Energy](https://www.sec.gov/Archives/edgar/data/936340/000093634026000081/dte-20260331.htm) | 10-Q | dei:EntityCommonStockSharesOutstanding | – | 2026-03-31 | 208.028.313 | shares |
| [Southern Company](https://www.sec.gov/Archives/edgar/data/92122/000009212226000006/so-20251231.htm) | 10-K | us-gaap:NetIncomeLoss | 2023-01-01 | 2023-12-31 | 3.976.000.000 | USD |
| [Southern Company](https://www.sec.gov/Archives/edgar/data/92122/000009212226000006/so-20251231.htm) | 10-K | us-gaap:NetIncomeLoss | 2024-01-01 | 2024-12-31 | 4.401.000.000 | USD |
| [Southern Company](https://www.sec.gov/Archives/edgar/data/92122/000009212226000006/so-20251231.htm) | 10-K | us-gaap:NetIncomeLoss | 2025-01-01 | 2025-12-31 | 4.341.000.000 | USD |
| [Southern Company](https://www.sec.gov/Archives/edgar/data/92122/000009212226000006/so-20251231.htm) | 10-K | us-gaap:Assets | – | 2023-12-31 | 139.331.000.000 | USD |
| [Southern Company](https://www.sec.gov/Archives/edgar/data/92122/000009212226000006/so-20251231.htm) | 10-K | us-gaap:Assets | – | 2024-12-31 | 145.180.000.000 | USD |
| [Southern Company](https://www.sec.gov/Archives/edgar/data/92122/000009212226000006/so-20251231.htm) | 10-K | us-gaap:Assets | – | 2025-12-31 | 155.720.000.000 | USD |
| [Southern Company](https://www.sec.gov/Archives/edgar/data/92122/000009212226000006/so-20251231.htm) | 10-K | dei:EntityCommonStockSharesOutstanding | – | 2026-01-31 | 1.119.391.291 | shares |
