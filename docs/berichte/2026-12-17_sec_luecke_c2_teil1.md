# SEC-Lücke A2: Abnahme C2 Teil 1, FSDS-Gegenprobe 2026q3

Erstellt 17.12.2026 09:29 mit `tools/sec_ergaenzung_c2.py` (Umsetzungsplan Schritt 5, docs/BETRIEB.md). Nur lesend aus dem SEC-Cache des Betriebs; Instanzen und FSDS-Auszug nur in der Schicht `daten/betrieb/probe/sec_c2`. Kriterium: 100 % der in FSDS gefundenen Fakten gleich (Instanzwert auf 4 Nachkommastellen gerundet).

## Ergebnis: NICHT bestanden

- Einreichungen: 12 von 13 Versorgern geprüft, 12 in sub.txt unter der Mutter-CIK.
- Fakten der genutzten us-gaap-Begriffe: 756 gleich von 756 in FSDS gefundenen (100.0 %); abweichend 0; fehlt in FSDS 100; nicht eindeutig 0.
- dei-Begriffe (Deckblatt-Aktienzahl, A7): 12 Fakten, davon 0 in FSDS; Prüfung über die Handrechnung aus C1/C3 statt C2.
- Fixpunkt DTE, Jahresüberschuss 1. Halbjahr 2026: bestätigt: Leser 529.000.000 USD, FSDS 529000000.0000 (ddate 20260630, qtrs 2), Ergebnis gleich; erwartet 529.000.000.
- FSDS-Datei: https://www.sec.gov/files/dera/data/financial-statement-data-sets/2026q3.zip . SHA-256 `b6ebdc56b78526a6423f5b99f6e355afcb0510e7264324300ee5f0d3bd1bad21`. 65.148.008 Bytes (Zip nach dem Auszug gelöscht. A6).
- Nicht geprüft: PG&E Corporation (1004980): 0 Kandidaten nach der Regel (erwartet 1)

## Je Einreichung

| Firma | Form | accn | filed | sub.txt | gleich | abweichend | fehlt | nicht eindeutig | dei (A7) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| DTE Energy | 10-Q | [0000936340-26-000146](https://www.sec.gov/Archives/edgar/data/936340/000093634026000146/dte-20260630.htm) | 2026-07-28 | unter Mutter-CIK 936340; Mitanmelder (aciks): 28385 | 60 | 0 | 8 | 0 | 1 |
| Southern Company | 10-Q | [0000092122-26-000054](https://www.sec.gov/Archives/edgar/data/92122/000009212226000054/so-20260630.htm) | 2026-07-30 | unter Mutter-CIK 92122; Mitanmelder (aciks): 3153 41091 1160661 1004155 66904 | 56 | 0 | 4 | 0 | 1 |
| Sempra | 10-Q | [0001032208-26-000045](https://www.sec.gov/Archives/edgar/data/1032208/000103220826000045/sre-20260630.htm) | 2026-08-06 | unter Mutter-CIK 1032208; Mitanmelder (aciks): 86521 92108 | 58 | 0 | 8 | 0 | 1 |
| Consolidated Edison | 10-Q | [0001047862-26-000142](https://www.sec.gov/Archives/edgar/data/1047862/000104786226000142/ed-20260630.htm) | 2026-08-06 | unter Mutter-CIK 1047862; Mitanmelder (aciks): 23632 | 68 | 0 | 5 | 0 | 1 |
| PPL Corporation | 10-Q | [0000922224-26-000044](https://www.sec.gov/Archives/edgar/data/922224/000092222426000044/ppl-20260630.htm) | 2026-08-07 | unter Mutter-CIK 922224; Mitanmelder (aciks): 60549 317187 55387 | 66 | 0 | 6 | 0 | 1 |
| NextEra Energy | 10-Q | [0000753308-26-000060](https://www.sec.gov/Archives/edgar/data/753308/000075330826000060/nee-20260630.htm) | 2026-07-24 | unter Mutter-CIK 753308; Mitanmelder (aciks): 37634 | 56 | 0 | 12 | 0 | 1 |
| CenterPoint Energy | 10-Q | [0001130310-26-000041](https://www.sec.gov/Archives/edgar/data/1130310/000113031026000041/cnp-20260630.htm) | 2026-07-28 | unter Mutter-CIK 1130310; Mitanmelder (aciks): 1042773 48732 | 63 | 0 | 8 | 0 | 1 |
| American Electric Power | 10-Q | [0000004904-26-000059](https://www.sec.gov/Archives/edgar/data/4904/000000490426000059/aep-20260630.htm) | 2026-07-30 | unter Mutter-CIK 4904; Mitanmelder (aciks): 81027 73986 92487 1702494 50172 6879 | 70 | 0 | 8 | 0 | 1 |
| FirstEnergy | 10-Q | [0001031296-26-000123](https://www.sec.gov/Archives/edgar/data/1031296/000103129626000123/fe-20260630.htm) | 2026-07-28 | unter Mutter-CIK 1031296; Mitanmelder (aciks): 53456 | 66 | 0 | 4 | 0 | 1 |
| Alliant Energy | 10-Q | [0000352541-26-000043](https://www.sec.gov/Archives/edgar/data/352541/000035254126000043/lnt-20260630.htm) | 2026-07-31 | unter Mutter-CIK 352541; Mitanmelder (aciks): 52485 107832 | 65 | 0 | 19 | 0 | 1 |
| Dominion Energy | 10-Q | [0001193125-26-327487](https://www.sec.gov/Archives/edgar/data/715957/000119312526327487/d-20260630.htm) | 2026-07-31 | unter Mutter-CIK 715957; Mitanmelder (aciks): 103682 | 58 | 0 | 16 | 0 | 1 |
| Exelon | 10-Q | [0001109357-26-000080](https://www.sec.gov/Archives/edgar/data/1109357/000110935726000080/exc-20260630.htm) | 2026-07-30 | unter Mutter-CIK 1109357; Mitanmelder (aciks): 8192 1135971 78100 79732 27879 9466 22606 | 70 | 0 | 2 | 0 | 1 |

## Fehlt in FSDS, ohne dei (einzeln)

| Firma | Begriff | Start | Ende | Einheit | ddate | qtrs | Leser | FSDS | Hinweis |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| DTE Energy | us-gaap:InterestExpense | 2025-01-01 | 2025-06-30 | USD | 20250630 | 2 | 506.000.000 | – |  |
| DTE Energy | us-gaap:InterestExpense | 2025-04-01 | 2025-06-30 | USD | 20250630 | 1 | 256.000.000 | – |  |
| DTE Energy | us-gaap:InterestExpense | 2026-01-01 | 2026-06-30 | USD | 20260630 | 2 | 594.000.000 | – |  |
| DTE Energy | us-gaap:InterestExpense | 2026-04-01 | 2026-06-30 | USD | 20260630 | 1 | 301.000.000 | – |  |
| DTE Energy | us-gaap:NetIncomeLossAvailableToCommonStockholdersBasic | 2025-01-01 | 2025-06-30 | USD | 20250630 | 2 | 672.000.000 | – |  |
| DTE Energy | us-gaap:NetIncomeLossAvailableToCommonStockholdersBasic | 2025-04-01 | 2025-06-30 | USD | 20250630 | 1 | 228.000.000 | – |  |
| DTE Energy | us-gaap:NetIncomeLossAvailableToCommonStockholdersBasic | 2026-01-01 | 2026-06-30 | USD | 20260630 | 2 | 527.000.000 | – |  |
| DTE Energy | us-gaap:NetIncomeLossAvailableToCommonStockholdersBasic | 2026-04-01 | 2026-06-30 | USD | 20260630 | 1 | 280.000.000 | – |  |
| Southern Company | us-gaap:RevenueFromContractWithCustomerIncludingAssessedTax | 2025-01-01 | 2025-06-30 | USD | 20250630 | 2 | 14.328.000.000 | – |  |
| Southern Company | us-gaap:RevenueFromContractWithCustomerIncludingAssessedTax | 2025-04-01 | 2025-06-30 | USD | 20250630 | 1 | 6.734.000.000 | – |  |
| Southern Company | us-gaap:RevenueFromContractWithCustomerIncludingAssessedTax | 2026-01-01 | 2026-06-30 | USD | 20260630 | 2 | 14.765.000.000 | – |  |
| Southern Company | us-gaap:RevenueFromContractWithCustomerIncludingAssessedTax | 2026-04-01 | 2026-06-30 | USD | 20260630 | 1 | 6.722.000.000 | – |  |
| Sempra | us-gaap:IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest | 2025-01-01 | 2025-06-30 | USD | 20250630 | 2 | 1.259.000.000 | – |  |
| Sempra | us-gaap:IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest | 2025-04-01 | 2025-06-30 | USD | 20250630 | 1 | 467.000.000 | – |  |
| Sempra | us-gaap:IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest | 2026-01-01 | 2026-06-30 | USD | 20260630 | 2 | 1.670.000.000 | – |  |
| Sempra | us-gaap:IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest | 2026-04-01 | 2026-06-30 | USD | 20260630 | 1 | 674.000.000 | – |  |
| Sempra | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2025-01-01 | 2025-06-30 | USD | 20250630 | 2 | 6.381.000.000 | – |  |
| Sempra | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2025-04-01 | 2025-06-30 | USD | 20250630 | 1 | 2.700.000.000 | – |  |
| Sempra | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2026-01-01 | 2026-06-30 | USD | 20260630 | 2 | 6.227.000.000 | – |  |
| Sempra | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2026-04-01 | 2026-06-30 | USD | 20260630 | 1 | 2.799.000.000 | – |  |
| Consolidated Edison | us-gaap:CommercialPaper | – | 2026-06-30 | USD | 20260630 | 0 | 721.000.000 | – |  |
| Consolidated Edison | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2025-01-01 | 2025-06-30 | USD | 20250630 | 2 | 8.517.000.000 | – |  |
| Consolidated Edison | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2025-04-01 | 2025-06-30 | USD | 20250630 | 1 | 3.629.000.000 | – |  |
| Consolidated Edison | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2026-01-01 | 2026-06-30 | USD | 20260630 | 2 | 9.399.000.000 | – |  |
| Consolidated Edison | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2026-04-01 | 2026-06-30 | USD | 20260630 | 1 | 4.167.000.000 | – |  |
| PPL Corporation | us-gaap:NetIncomeLossAvailableToCommonStockholdersBasic | 2025-01-01 | 2025-06-30 | USD | 20250630 | 2 | 596.000.000 | – |  |
| PPL Corporation | us-gaap:NetIncomeLossAvailableToCommonStockholdersBasic | 2026-01-01 | 2026-06-30 | USD | 20260630 | 2 | 681.000.000 | – |  |
| PPL Corporation | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2025-01-01 | 2025-06-30 | USD | 20250630 | 2 | 4.586.000.000 | – |  |
| PPL Corporation | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2025-04-01 | 2025-06-30 | USD | 20250630 | 1 | 2.040.000.000 | – |  |
| PPL Corporation | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2026-01-01 | 2026-06-30 | USD | 20260630 | 2 | 4.922.000.000 | – |  |
| PPL Corporation | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2026-04-01 | 2026-06-30 | USD | 20260630 | 1 | 2.138.000.000 | – |  |
| NextEra Energy | us-gaap:RevenueFromContractWithCustomerIncludingAssessedTax | 2025-01-01 | 2025-06-30 | USD | 20250630 | 2 | 12.300.000.000 | – |  |
| NextEra Energy | us-gaap:RevenueFromContractWithCustomerIncludingAssessedTax | 2025-04-01 | 2025-06-30 | USD | 20250630 | 1 | 6.400.000.000 | – |  |
| NextEra Energy | us-gaap:RevenueFromContractWithCustomerIncludingAssessedTax | 2026-01-01 | 2026-06-30 | USD | 20260630 | 2 | 12.800.000.000 | – |  |
| NextEra Energy | us-gaap:RevenueFromContractWithCustomerIncludingAssessedTax | 2026-04-01 | 2026-06-30 | USD | 20260630 | 1 | 6.700.000.000 | – |  |
| NextEra Energy | us-gaap:WeightedAverageNumberOfDilutedSharesOutstanding | 2025-01-01 | 2025-06-30 | shares | 20250630 | 2 | 2.061.000.000 | – |  |
| NextEra Energy | us-gaap:WeightedAverageNumberOfDilutedSharesOutstanding | 2025-04-01 | 2025-06-30 | shares | 20250630 | 1 | 2.061.300.000 | – |  |
| NextEra Energy | us-gaap:WeightedAverageNumberOfDilutedSharesOutstanding | 2026-01-01 | 2026-06-30 | shares | 20260630 | 2 | 2.092.900.000 | – |  |
| NextEra Energy | us-gaap:WeightedAverageNumberOfDilutedSharesOutstanding | 2026-04-01 | 2026-06-30 | shares | 20260630 | 1 | 2.093.400.000 | – |  |
| NextEra Energy | us-gaap:WeightedAverageNumberOfSharesOutstandingBasic | 2025-01-01 | 2025-06-30 | shares | 20250630 | 2 | 2.056.100.000 | – |  |
| NextEra Energy | us-gaap:WeightedAverageNumberOfSharesOutstandingBasic | 2025-04-01 | 2025-06-30 | shares | 20250630 | 1 | 2.056.700.000 | – |  |
| NextEra Energy | us-gaap:WeightedAverageNumberOfSharesOutstandingBasic | 2026-01-01 | 2026-06-30 | shares | 20260630 | 2 | 2.083.000.000 | – |  |
| NextEra Energy | us-gaap:WeightedAverageNumberOfSharesOutstandingBasic | 2026-04-01 | 2026-06-30 | shares | 20260630 | 1 | 2.083.500.000 | – |  |
| CenterPoint Energy | us-gaap:InterestExpenseNonoperating | 2025-01-01 | 2025-06-30 | USD | 20250630 | 2 | 433.000.000 | – |  |
| CenterPoint Energy | us-gaap:InterestExpenseNonoperating | 2025-04-01 | 2025-06-30 | USD | 20250630 | 1 | 195.000.000 | – |  |
| CenterPoint Energy | us-gaap:InterestExpenseNonoperating | 2026-01-01 | 2026-06-30 | USD | 20260630 | 2 | 540.000.000 | – |  |
| CenterPoint Energy | us-gaap:InterestExpenseNonoperating | 2026-04-01 | 2026-06-30 | USD | 20260630 | 1 | 261.000.000 | – |  |
| CenterPoint Energy | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2025-01-01 | 2025-06-30 | USD | 20250630 | 2 | 4.909.000.000 | – |  |
| CenterPoint Energy | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2025-04-01 | 2025-06-30 | USD | 20250630 | 1 | 1.953.000.000 | – |  |
| CenterPoint Energy | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2026-01-01 | 2026-06-30 | USD | 20260630 | 2 | 5.134.000.000 | – |  |
| CenterPoint Energy | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2026-04-01 | 2026-06-30 | USD | 20260630 | 1 | 2.159.000.000 | – |  |
| American Electric Power | us-gaap:CommercialPaper | – | 2025-12-31 | USD | 20251231 | 0 | 605.000.000 | – |  |
| American Electric Power | us-gaap:CommercialPaper | – | 2026-06-30 | USD | 20260630 | 0 | 1.125.000.000 | – |  |
| American Electric Power | us-gaap:LongTermDebt | – | 2025-12-31 | USD | 20251231 | 0 | 47.322.000.000 | – |  |
| American Electric Power | us-gaap:LongTermDebt | – | 2026-06-30 | USD | 20260630 | 0 | 50.808.000.000 | – |  |
| American Electric Power | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2025-01-01 | 2025-06-30 | USD | 20250630 | 2 | 10.470.000.000 | – |  |
| American Electric Power | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2025-04-01 | 2025-06-30 | USD | 20250630 | 1 | 5.055.000.000 | – |  |
| American Electric Power | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2026-01-01 | 2026-06-30 | USD | 20260630 | 2 | 11.382.000.000 | – |  |
| American Electric Power | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2026-04-01 | 2026-06-30 | USD | 20260630 | 1 | 5.461.000.000 | – |  |
| FirstEnergy | us-gaap:InterestExpenseNonoperating | 2025-01-01 | 2025-06-30 | USD | 20250630 | 2 | 587.000.000 | – |  |
| FirstEnergy | us-gaap:InterestExpenseNonoperating | 2025-04-01 | 2025-06-30 | USD | 20250630 | 1 | 299.000.000 | – |  |
| FirstEnergy | us-gaap:InterestExpenseNonoperating | 2026-01-01 | 2026-06-30 | USD | 20260630 | 2 | 663.000.000 | – |  |
| FirstEnergy | us-gaap:InterestExpenseNonoperating | 2026-04-01 | 2026-06-30 | USD | 20260630 | 1 | 337.000.000 | – |  |
| Alliant Energy | us-gaap:InterestExpense | 2025-01-01 | 2025-06-30 | USD | 20250630 | 2 | 243.000.000 | – |  |
| Alliant Energy | us-gaap:InterestExpense | 2025-04-01 | 2025-06-30 | USD | 20250630 | 1 | 124.000.000 | – |  |
| Alliant Energy | us-gaap:InterestExpense | 2026-01-01 | 2026-06-30 | USD | 20260630 | 2 | 285.000.000 | – |  |
| Alliant Energy | us-gaap:InterestExpense | 2026-04-01 | 2026-06-30 | USD | 20260630 | 1 | 143.000.000 | – |  |
| Alliant Energy | us-gaap:ProfitLoss | 2025-01-01 | 2025-06-30 | USD | 20250630 | 2 | 387.000.000 | – |  |
| Alliant Energy | us-gaap:ProfitLoss | 2025-04-01 | 2025-06-30 | USD | 20250630 | 1 | 174.000.000 | – |  |
| Alliant Energy | us-gaap:ProfitLoss | 2026-01-01 | 2026-06-30 | USD | 20260630 | 2 | 394.000.000 | – |  |
| Alliant Energy | us-gaap:ProfitLoss | 2026-04-01 | 2026-06-30 | USD | 20260630 | 1 | 170.000.000 | – |  |
| Alliant Energy | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2025-01-01 | 2025-06-30 | USD | 20250630 | 2 | 2.088.000.000 | – |  |
| Alliant Energy | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2025-04-01 | 2025-06-30 | USD | 20250630 | 1 | 961.000.000 | – |  |
| Alliant Energy | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2026-01-01 | 2026-06-30 | USD | 20260630 | 2 | 2.155.000.000 | – |  |
| Alliant Energy | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2026-04-01 | 2026-06-30 | USD | 20260630 | 1 | 971.000.000 | – |  |
| Alliant Energy | us-gaap:ShortTermBorrowings | – | 2026-06-30 | USD | 20260630 | 0 | 708.000.000 | – |  |
| Alliant Energy | us-gaap:StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest | – | 2024-12-31 | USD | 20241231 | 0 | 7.004.000.000 | – |  |
| Alliant Energy | us-gaap:StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest | – | 2025-03-31 | USD | 20250331 | 0 | 7.093.000.000 | – |  |
| Alliant Energy | us-gaap:StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest | – | 2025-06-30 | USD | 20250630 | 0 | 7.145.000.000 | – |  |
| Alliant Energy | us-gaap:StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest | – | 2025-12-31 | USD | 20251231 | 0 | 7.334.000.000 | – |  |
| Alliant Energy | us-gaap:StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest | – | 2026-03-31 | USD | 20260331 | 0 | 7.422.000.000 | – |  |
| Alliant Energy | us-gaap:StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest | – | 2026-06-30 | USD | 20260630 | 0 | 7.529.000.000 | – |  |
| Dominion Energy | us-gaap:NetIncomeLossAvailableToCommonStockholdersBasic | 2025-01-01 | 2025-06-30 | USD | 20250630 | 2 | 1.403.000.000 | – |  |
| Dominion Energy | us-gaap:NetIncomeLossAvailableToCommonStockholdersBasic | 2025-04-01 | 2025-06-30 | USD | 20250630 | 1 | 748.000.000 | – |  |
| Dominion Energy | us-gaap:NetIncomeLossAvailableToCommonStockholdersBasic | 2026-01-01 | 2026-06-30 | USD | 20260630 | 2 | 941.000.000 | – |  |
| Dominion Energy | us-gaap:NetIncomeLossAvailableToCommonStockholdersBasic | 2026-04-01 | 2026-06-30 | USD | 20260630 | 1 | 330.000.000 | – |  |
| Dominion Energy | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2025-01-01 | 2025-06-30 | USD | 20250630 | 2 | 7.803.000.000 | – |  |
| Dominion Energy | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2025-04-01 | 2025-06-30 | USD | 20250630 | 1 | 3.718.000.000 | – |  |
| Dominion Energy | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2026-01-01 | 2026-06-30 | USD | 20260630 | 2 | 9.547.000.000 | – |  |
| Dominion Energy | us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax | 2026-04-01 | 2026-06-30 | USD | 20260630 | 1 | 4.456.000.000 | – |  |
| Dominion Energy | us-gaap:WeightedAverageNumberOfDilutedSharesOutstanding | 2025-01-01 | 2025-06-30 | shares | 20250630 | 2 | 852.700.000 | – |  |
| Dominion Energy | us-gaap:WeightedAverageNumberOfDilutedSharesOutstanding | 2025-04-01 | 2025-06-30 | shares | 20250630 | 1 | 853.200.000 | – |  |
| Dominion Energy | us-gaap:WeightedAverageNumberOfDilutedSharesOutstanding | 2026-01-01 | 2026-06-30 | shares | 20260630 | 2 | 881.100.000 | – |  |
| Dominion Energy | us-gaap:WeightedAverageNumberOfDilutedSharesOutstanding | 2026-04-01 | 2026-06-30 | shares | 20260630 | 1 | 882.100.000 | – |  |
| Dominion Energy | us-gaap:WeightedAverageNumberOfSharesOutstandingBasic | 2025-01-01 | 2025-06-30 | shares | 20250630 | 2 | 852.500.000 | – |  |
| Dominion Energy | us-gaap:WeightedAverageNumberOfSharesOutstandingBasic | 2025-04-01 | 2025-06-30 | shares | 20250630 | 1 | 852.900.000 | – |  |
| Dominion Energy | us-gaap:WeightedAverageNumberOfSharesOutstandingBasic | 2026-01-01 | 2026-06-30 | shares | 20260630 | 2 | 879.200.000 | – |  |
| Dominion Energy | us-gaap:WeightedAverageNumberOfSharesOutstandingBasic | 2026-04-01 | 2026-06-30 | shares | 20260630 | 1 | 879.500.000 | – |  |
| Exelon | us-gaap:Depreciation | 2025-01-01 | 2025-06-30 | USD | 20250630 | 2 | 1.506.000.000 | – |  |
| Exelon | us-gaap:Depreciation | 2026-01-01 | 2026-06-30 | USD | 20260630 | 2 | 1.605.000.000 | – |  |

## Nachtrag 17.12.2026: Diagnose, ohne Änderung an Regel oder Ergebnis

Das Urteil oben folgt der Regel, die im Werkzeug vor dem Lauf festgelegt war (Soll 13 Einreichungen). Sie wird nach dem
Lauf nicht geändert. Ob C2 Teil 1 als erfüllt gilt, entscheidet Jakob.

1. **Keine Abweichung.** Alle 756 Fakten der genutzten us-gaap-Begriffe, die FSDS führt, sind gleich, ebenso der
   Fixpunkt DTE (529 Mio. USD). Alle 12 Einreichungen stehen in `sub.txt` unter der Mutter-CIK, die Mitanmelder in `aciks`.
2. **PG&E (1004980) ist kein Kandidat mehr.** Das 10-Q Juli 2026 (`0001004980-26-000048`, `filed` 23.07.2026) steht
   heute vollständig in den eigenen companyfacts von PG&E (310 Fakten, Abruf im Samstagslauf 13.12.2026). Am 01.12.2026
   stand es noch unter der Tochter PG&E Co (75488, Diagnose der Kandidatenliste). Die SEC hat es also nachgeliefert. Nach
   der Regel wird es nicht ergänzt, es gibt deshalb nichts gegen FSDS zu prüfen. Nach dem Wortlaut des Plans („die
   ergänzten 10-Qs vom Juli 2026“) wären 12 von 12 geprüft und 100 % gleich. Das 10-Q Oktober von PG&E
   (`0001004980-26-000055`) fehlt weiterhin und ist Kandidat für Teil 2. Für C5 (Schritt 6) heißt das: Die Liste
   enthält heute 25 statt 26 A2-Fälle.
3. **„Fehlt in FSDS“ (100 Fakten, 28 Paare aus Einreichung und Begriff) sind Anhangangaben.** Laut Readme enthält FSDS
   nur „numeric data on the primary financial statements“ (Bilanz, GuV, Kapitalfluss, Eigenkapital, Gesamtergebnis).
   Für alle 28 Paare steht der Begriff in `pre.txt` der Einreichung in keinem Abschluss und in `num.txt` in keiner Zeile,
   auch nicht mit Segment oder Mitanmelder (geprüft am Zip 2026q3, SHA oben). Beispiele: Zinsaufwand von DTE und
   Alliant, Umsatz nach ASC 606 bei acht Versorgern, gewichtete Aktienzahl bei NextEra und Dominion. Diese Werte lassen
   sich über FSDS grundsätzlich nicht prüfen. Für sie bleibt C1 (Reproduktion der companyfacts) der Beleg des Lesers.
4. **dei (A7):** Die Deckblatt-Aktienzahl steht in keiner der 12 Einreichungen in FSDS. Wie in A7 festgelegt, tritt
   dafür die Handrechnung aus C1/C3 an die Stelle von C2.

## Entscheidung Jakob 17.12.2026

1. **C2 Teil 1 gilt als bestanden, mit Vermerk.** Das Soll von 13 beruhte auf dem Stand vom 01.12.2026. PG&E fiel durch
   die Nachlieferung der SEC (bis 13.12.2026, eigene CIK) unabhängig vom Test aus der Lücke. Alle 12 ergänzten 10-Qs sind
   ohne Abweichung. Die Regel des Werkzeugs und das Urteil oben bleiben unverändert. Für C5 (Schritt 6) gelten 25 Fälle.
   Zusätzlich wird in Schritt 6 geprüft, ob das PG&E-10-Q vom Juli vollständig über den normalen companyfacts-Weg ankommt.
2. **Anhangangaben:** Die 100 Werte, die in FSDS fehlen, sind bauartbedingt nicht dort, weil FSDS nur die
   Hauptabschlüsse enthält. Für sie gilt C1 als Beleg.
3. **Handrechnung C1:** Jakob hat sie abgenommen und am 09.12.2026 gegen die SEC-Originaldokumente geprüft. DTE 10-Q
   Q1 2026: Jahresüberschuss 247 Mio. USD, Bilanzsumme 55.108 Mio. USD, 208.028.313 Aktien. Southern 10-K 2025:
   1.119.391.291 Aktien auf dem Deckblatt. Diese Handrechnung tritt für die Deckblatt-Aktienzahl an die Stelle von C2 (A7).
