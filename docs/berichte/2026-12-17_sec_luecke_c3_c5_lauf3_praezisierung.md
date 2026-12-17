# SEC-Lücke A2: Abnahme C3–C5

Erstellt 17.12.2026 11:09 mit `tools/sec_ergaenzung_c3_c5.py` (Umsetzungsplan Schritt 6, docs/BETRIEB.md, mit Nachtrag 17.12.2026). Ergänzung nur in der Schicht `daten/betrieb/probe/sec_c3_c5`; Netz nur SEC-Archiv.

## Ergebnis je Kriterium

- **C3 Bewertung:** bestanden – 29 Firmen mit Ergänzung, davon 22 mit geänderter Bewertung; alle übrigen identisch
- **C4 Trennung:** bestanden – 29776 Dateien (SHA-256) in sec, sec_erstmeldungen, sec_aktienfakten, sec_aktienfakten_quartale, universum/sic_historie.parquet unter `daten/cache` und `daten/betrieb/cache`, 0 geändert/neu/fehlend
- **C5 Erkennung:** NICHT bestanden – 25 A2-Fälle festgelegt, 24 davon erkannt; 0 Kandidaten in eigenen companyfacts; 40 weitere Funde einzeln erklärt
- **Zusatz PG&E-10-Q Juli über companyfacts:** vollständig – companyfacts 70 Zeilen, Leser 70, gleich 70, Abweichungen 0; Erstmeldungstabelle des Betriebs: 152 Zeilen der accn (companyfacts abgerufen 13.12.2026)

## C5 Erkennung

515 CIKs des Samstagslaufs, 64 Kandidaten; 2 vor der Untergrenze nur gezählt, 0 in der Wartefrist; ohne submissions im Cache: keine; fehlende Zusatzseiten: keine.

### A2-Fälle (13 Versorger × Juli/Oktober, ohne PG&E Juli)

| Firma | Periode | accn | erkannt | ergänzt |
| --- | --- | --- | --- | --- |
| American Electric Power | 2026-06-30 | 0000004904-26-000059 | ja | ja |
| American Electric Power | 2026-09-30 | 0000004904-26-000072 | ja | ja |
| Southern Company | 2026-06-30 | 0000092122-26-000054 | ja | ja |
| Southern Company | 2026-09-30 | 0000092122-26-000069 | ja | ja |
| Alliant Energy | 2026-06-30 | 0000352541-26-000043 | ja | ja |
| Alliant Energy | 2026-09-30 | 0000352541-26-000047 | ja | ja |
| Dominion Energy | 2026-06-30 | 0001193125-26-327487 | ja | ja |
| Dominion Energy | 2026-09-30 | 0001193125-26-440697 | ja | ja |
| NextEra Energy | 2026-06-30 | 0000753308-26-000060 | ja | ja |
| NextEra Energy | 2026-09-30 | 0000753308-26-000081 | ja | ja |
| PPL Corporation | 2026-06-30 | 0000922224-26-000044 | ja | ja |
| PPL Corporation | 2026-09-30 | 0000922224-26-000052 | ja | ja |
| DTE Energy | 2026-06-30 | 0000936340-26-000146 | ja | ja |
| DTE Energy | 2026-09-30 | 0000936340-26-000169 | ja | ja |
| PG&E Corporation | 2026-09-30 | 0001004980-26-000055 | ja | ja |
| FirstEnergy | 2026-06-30 | 0001031296-26-000123 | ja | ja |
| FirstEnergy | 2026-09-30 | 0001031296-26-000144 | ja | ja |
| Sempra | 2026-06-30 | 0001032208-26-000045 | ja | ja |
| Sempra | 2026-09-30 | 0001032208-26-000054 | ja | ja |
| Consolidated Edison | 2026-06-30 | 0001047862-26-000142 | ja | ja |
| Consolidated Edison | 2026-09-30 | 0001047862-26-000155 | NEIN | nein |
| Exelon | 2026-06-30 | 0001109357-26-000080 | ja | ja |
| Exelon | 2026-09-30 | 0001109357-26-000095 | ja | ja |
| CenterPoint Energy | 2026-06-30 | 0001130310-26-000041 | ja | ja |
| CenterPoint Energy | 2026-09-30 | 0001130310-26-000048 | ja | ja |

### Weitere Funde (A8, einzeln)

| CIK | Name laut Gruppe | Form | filed | accn | Erklärung | ergänzt |
| --- | --- | --- | --- | --- | --- | --- |
| 64040 |  | 10-K | 2025-02-11 | 0000064040-25-000052 | Einzellücke ohne Mitanmelder, Ursache unbekannt | ja |
| 91142 |  | 10-K | 2025-02-11 | 0000091142-25-000036 | Einzellücke ohne Mitanmelder, Ursache unbekannt | nein |
| 47111 |  | 10-Q/A | 2025-05-20 | 0000047111-25-000055 | Berichtigung | nein |
| 47111 |  | 10-Q/A | 2025-07-03 | 0000047111-25-000061 | Berichtigung | nein |
| 2041610 |  | 10-K/A | 2026-04-24 | 0001140361-26-016758 | Berichtigung | nein |
| 721371 |  | 10-Q | 2026-04-30 | 0000721371-26-000018 | Einzellücke ohne Mitanmelder, Ursache unbekannt | ja |
| 831001 |  | 10-Q | 2026-05-07 | 0000831001-26-000019 | Einzellücke ohne Mitanmelder, Ursache unbekannt; Finanzwert (SIC 6021), nicht in der Bewertung | ja |
| 1067701 |  | 10-Q | 2026-07-22 | 0001067701-26-000026 | Einzellücke ohne Mitanmelder, Ursache unbekannt | ja |
| 1751788 |  | 10-Q | 2026-07-24 | 0001751788-26-000147 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 29915 | ja |
| 1045609 |  | 10-Q | 2026-07-29 | 0001193125-26-323746 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 1045610; Finanzwert (SIC 6798), nicht in der Bewertung | ja |
| 827052 |  | 10-Q | 2026-07-30 | 0000827052-26-000059 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 92103 | ja |
| 912595 | Mid-America Apartment Communities | 10-Q | 2026-07-30 | 0001193125-26-326153 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 1581776; Finanzwert (SIC 6798), nicht in der Bewertung | ja |
| 34903 | Federal Realty Investment Trust | 10-Q | 2026-07-31 | 0000034903-26-000042 | Einzellücke ohne Mitanmelder, Ursache unbekannt; Finanzwert (SIC 6798), nicht in der Bewertung | ja |
| 65984 |  | 10-Q | 2026-07-31 | 0000065984-26-000283 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 1348952, 1427437, 202584, 66901, 71508, 7323 | ja |
| 1297996 |  | 10-Q | 2026-07-31 | 0001104659-26-089296 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 1494877; Finanzwert (SIC 6798), nicht in der Bewertung | ja |
| 910606 | Regency Centers | 10-Q | 2026-08-03 | 0001193125-26-330021 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 1066247; Finanzwert (SIC 6798), nicht in der Bewertung | ja |
| 1326160 |  | 10-Q | 2026-08-04 | 0001326160-26-000040 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 1094093, 17797, 20290, 30371, 37637, 78460, 81020 | ja |
| 831001 |  | 10-Q | 2026-08-06 | 0000831001-26-000045 | Einzellücke ohne Mitanmelder, Ursache unbekannt; Finanzwert (SIC 6021), nicht in der Bewertung | ja |
| 1711269 |  | 10-Q | 2026-08-06 | 0001711269-26-000100 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 54476, 54507 | ja |
| 21076 |  | 10-K | 2026-08-07 | 0000021076-26-000034 | Einzellücke ohne Mitanmelder, Ursache unbekannt | ja |
| 811156 |  | 10-Q | 2026-10-27 | 0000811156-26-000032 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 201533 | ja |
| 920522 | Essex Property Trust | 10-Q | 2026-10-28 | 0000920522-26-000030 | Einzellücke ohne Mitanmelder, Ursache unbekannt; Finanzwert (SIC 6798), nicht in der Bewertung | ja |
| 1045609 |  | 10-Q | 2026-10-28 | 0001193125-26-436160 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 1045610; Finanzwert (SIC 6798), nicht in der Bewertung | ja |
| 879101 | Kimco Realty | 10-Q | 2026-10-29 | 0001193125-26-437341 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 1959472; Finanzwert (SIC 6798), nicht in der Bewertung | ja |
| 912595 | Mid-America Apartment Communities | 10-Q | 2026-10-29 | 0001193125-26-437813 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 1581776; Finanzwert (SIC 6798), nicht in der Bewertung | ja |
| 34903 | Federal Realty Investment Trust | 10-Q | 2026-10-30 | 0000034903-26-000056 | Einzellücke ohne Mitanmelder, Ursache unbekannt; Finanzwert (SIC 6798), nicht in der Bewertung | ja |
| 1297996 |  | 10-Q | 2026-10-30 | 0001104659-26-120710 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 1494877; Finanzwert (SIC 6798), nicht in der Bewertung | ja |
| 65984 |  | 10-Q | 2026-11-02 | 0000065984-26-000325 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 1348952, 1427437, 202584, 66901, 71508, 7323 | ja |
| 107263 |  | 10-Q | 2026-11-02 | 0000107263-26-000036 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 110019, 99250 | ja |
| 788784 |  | 10-Q | 2026-11-02 | 0001193125-26-443789 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 788784 | ja |
| 831001 |  | 10-Q | 2026-11-05 | 0000831001-26-000056 | Einzellücke ohne Mitanmelder, Ursache unbekannt; Finanzwert (SIC 6021), nicht in der Bewertung | ja |
| 1326160 |  | 10-Q | 2026-11-05 | 0001326160-26-000051 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 1094093, 17797, 20290, 30371, 37637, 78460, 81020 | ja |
| 1711269 |  | 10-Q | 2026-11-05 | 0001711269-26-000117 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 54476, 54507 | ja |
| 72741 |  | 10-Q | 2026-11-06 | 0001628280-26-071541 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 13372, 23426, 315256 | ja |
| 910606 | Regency Centers | 10-Q | 2026-11-06 | 0001193125-26-451423 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 1066247; Finanzwert (SIC 6798), nicht in der Bewertung | ja |
| 1002910 |  | 10-Q | 2026-11-06 | 0001002910-26-000032 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 100826, 18654 | ja |
| 1037540 |  | 10-Q | 2026-11-06 | 0001037540-26-000043 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 1043121; Finanzwert (SIC 6798), nicht in der Bewertung | ja |
| 906107 |  | 10-Q | 2026-11-09 | 0001193125-26-453735 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 931182; Finanzwert (SIC 6798), nicht in der Bewertung | ja |
| 1868275 |  | 10-Q | 2026-11-09 | 0001868275-26-000119 | gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: 1168165 | ja |
| 745732 |  | 10-Q | 2026-12-07 | 0000745732-26-000050 | Einzellücke ohne Mitanmelder, Ursache unbekannt | ja |

## Ergänzung je CIK (Probe-Schicht)

| CIK | Ergebnis | ergänzt | Text |
| --- | --- | --- | --- |
| 4904 | übernommen | 2 | 2 Einreichungen ergänzt (0000004904-26-000059, 0000004904-26-000072); P2: 72 neue Erstmeldungen, davon 72 aus 2 nachgelieferten Einreichungen |
| 21076 | übernommen | 1 | 1 Einreichungen ergänzt (0000021076-26-000034); P2: 13 neue Erstmeldungen, davon 13 aus 1 nachgelieferten Einreichungen |
| 34903 | übernommen | 2 | 2 Einreichungen ergänzt (0000034903-26-000042, 0000034903-26-000056); P2: 58 neue Erstmeldungen, davon 58 aus 2 nachgelieferten Einreichungen |
| 47111 | unverändert | 0 | 2 offene Kandidaten, keine Ergänzung |
| 64040 | übernommen | 1 | 1 Einreichungen ergänzt (0000064040-25-000052); P2: 2 neue Erstmeldungen, davon 2 aus 1 nachgelieferten Einreichungen |
| 65984 | übernommen | 2 | 2 Einreichungen ergänzt (0000065984-26-000283, 0000065984-26-000325); P2: 70 neue Erstmeldungen, davon 70 aus 2 nachgelieferten Einreichungen |
| 72741 | übernommen | 1 | 1 Einreichungen ergänzt (0001628280-26-071541); P2: 33 neue Erstmeldungen, davon 33 aus 1 nachgelieferten Einreichungen |
| 91142 | unverändert | 0 | 1 offene Kandidaten, keine Ergänzung |
| 92122 | übernommen | 2 | 2 Einreichungen ergänzt (0000092122-26-000054, 0000092122-26-000069); P2: 54 neue Erstmeldungen, davon 54 aus 2 nachgelieferten Einreichungen |
| 107263 | übernommen | 1 | 1 Einreichungen ergänzt (0000107263-26-000036); P2: 38 neue Erstmeldungen, davon 38 aus 1 nachgelieferten Einreichungen |
| 352541 | übernommen | 2 | 2 Einreichungen ergänzt (0000352541-26-000043, 0000352541-26-000047); P2: 82 neue Erstmeldungen, davon 82 aus 2 nachgelieferten Einreichungen |
| 715957 | übernommen | 2 | 2 Einreichungen ergänzt (0001193125-26-327487, 0001193125-26-440697); P2: 70 neue Erstmeldungen, davon 70 aus 2 nachgelieferten Einreichungen |
| 721371 | übernommen | 1 | 1 Einreichungen ergänzt (0000721371-26-000018); P2: 39 neue Erstmeldungen, davon 39 aus 1 nachgelieferten Einreichungen |
| 745732 | übernommen | 1 | 1 Einreichungen ergänzt (0000745732-26-000050); P2: 33 neue Erstmeldungen, davon 33 aus 1 nachgelieferten Einreichungen |
| 753308 | übernommen | 2 | 2 Einreichungen ergänzt (0000753308-26-000060, 0000753308-26-000081); P2: 64 neue Erstmeldungen, davon 64 aus 2 nachgelieferten Einreichungen |
| 788784 | übernommen | 1 | 1 Einreichungen ergänzt (0001193125-26-443789); P2: 30 neue Erstmeldungen, davon 30 aus 1 nachgelieferten Einreichungen |
| 811156 | übernommen | 1 | 1 Einreichungen ergänzt (0000811156-26-000032); P2: 36 neue Erstmeldungen, davon 36 aus 1 nachgelieferten Einreichungen |
| 827052 | übernommen | 1 | 1 Einreichungen ergänzt (0000827052-26-000059); P2: 36 neue Erstmeldungen, davon 36 aus 1 nachgelieferten Einreichungen |
| 831001 | übernommen | 3 | 3 Einreichungen ergänzt (0000831001-26-000019, 0000831001-26-000045, 0000831001-26-000056); P2: 71 neue Erstmeldungen, davon 71 aus 3 nachgelieferten Einreichun |
| 879101 | übernommen | 1 | 1 Einreichungen ergänzt (0001193125-26-437341); P2: 33 neue Erstmeldungen, davon 33 aus 1 nachgelieferten Einreichungen |
| 906107 | übernommen | 1 | 1 Einreichungen ergänzt (0001193125-26-453735); P2: 41 neue Erstmeldungen, davon 41 aus 1 nachgelieferten Einreichungen |
| 910606 | übernommen | 2 | 2 Einreichungen ergänzt (0001193125-26-330021, 0001193125-26-451423); P2: 54 neue Erstmeldungen, davon 54 aus 2 nachgelieferten Einreichungen |
| 912595 | übernommen | 2 | 2 Einreichungen ergänzt (0001193125-26-326153, 0001193125-26-437813); P2: 60 neue Erstmeldungen, davon 60 aus 2 nachgelieferten Einreichungen |
| 920522 | übernommen | 1 | 1 Einreichungen ergänzt (0000920522-26-000030); P2: 33 neue Erstmeldungen, davon 33 aus 1 nachgelieferten Einreichungen |
| 922224 | übernommen | 2 | 2 Einreichungen ergänzt (0000922224-26-000044, 0000922224-26-000052); P2: 68 neue Erstmeldungen, davon 68 aus 2 nachgelieferten Einreichungen |
| 936340 | übernommen | 2 | 2 Einreichungen ergänzt (0000936340-26-000146, 0000936340-26-000169); P2: 62 neue Erstmeldungen, davon 62 aus 2 nachgelieferten Einreichungen |
| 1002910 | übernommen | 1 | 1 Einreichungen ergänzt (0001002910-26-000032); P2: 35 neue Erstmeldungen, davon 35 aus 1 nachgelieferten Einreichungen |
| 1004980 | übernommen | 1 | 1 Einreichungen ergänzt (0001004980-26-000055); P2: 31 neue Erstmeldungen, davon 31 aus 1 nachgelieferten Einreichungen |
| 1031296 | übernommen | 2 | 2 Einreichungen ergänzt (0001031296-26-000123, 0001031296-26-000144); P2: 64 neue Erstmeldungen, davon 64 aus 2 nachgelieferten Einreichungen |
| 1032208 | übernommen | 2 | 2 Einreichungen ergänzt (0001032208-26-000045, 0001032208-26-000054); P2: 64 neue Erstmeldungen, davon 64 aus 2 nachgelieferten Einreichungen |
| 1037540 | übernommen | 1 | 1 Einreichungen ergänzt (0001037540-26-000043); P2: 32 neue Erstmeldungen, davon 32 aus 1 nachgelieferten Einreichungen |
| 1045609 | übernommen | 2 | 2 Einreichungen ergänzt (0001193125-26-323746, 0001193125-26-436160); P2: 65 neue Erstmeldungen, davon 65 aus 2 nachgelieferten Einreichungen |
| 1047862 | übernommen | 1 | 1 Einreichungen ergänzt (0001047862-26-000142); P2: 31 neue Erstmeldungen, davon 31 aus 1 nachgelieferten Einreichungen |
| 1067701 | übernommen | 1 | 1 Einreichungen ergänzt (0001067701-26-000026); P2: 35 neue Erstmeldungen, davon 35 aus 1 nachgelieferten Einreichungen |
| 1109357 | übernommen | 2 | 2 Einreichungen ergänzt (0001109357-26-000080, 0001109357-26-000095); P2: 64 neue Erstmeldungen, davon 64 aus 2 nachgelieferten Einreichungen |
| 1130310 | übernommen | 2 | 2 Einreichungen ergänzt (0001130310-26-000041, 0001130310-26-000048); P2: 70 neue Erstmeldungen, davon 70 aus 2 nachgelieferten Einreichungen |
| 1297996 | übernommen | 2 | 2 Einreichungen ergänzt (0001104659-26-089296, 0001104659-26-120710); P2: 60 neue Erstmeldungen, davon 60 aus 2 nachgelieferten Einreichungen |
| 1326160 | übernommen | 2 | 2 Einreichungen ergänzt (0001326160-26-000040, 0001326160-26-000051); P2: 66 neue Erstmeldungen, davon 66 aus 2 nachgelieferten Einreichungen |
| 1711269 | übernommen | 2 | 2 Einreichungen ergänzt (0001711269-26-000100, 0001711269-26-000117); P2: 68 neue Erstmeldungen, davon 68 aus 2 nachgelieferten Einreichungen |
| 1751788 | übernommen | 1 | 1 Einreichungen ergänzt (0001751788-26-000147); P2: 37 neue Erstmeldungen, davon 37 aus 1 nachgelieferten Einreichungen |
| 1868275 | übernommen | 1 | 1 Einreichungen ergänzt (0001868275-26-000119); P2: 37 neue Erstmeldungen, davon 37 aus 1 nachgelieferten Einreichungen |
| 2041610 | unverändert | 0 | 1 offene Kandidaten, keine Ergänzung |

Meldungen der Ergänzung:

- 47111: 0000047111-25-000055: keine Fakten der genutzten Begriffe – keine Ergänzung
- 47111: 0000047111-25-000061: keine Fakten der genutzten Begriffe – keine Ergänzung
- 91142: 0000091142-25-000036: keine neuen Fakten (68 schon in den companyfacts) – keine Ergänzung
- 2041610: 0001140361-26-016758: keine Fakten der genutzten Begriffe – keine Ergänzung

## C3 Bewertung (Stichtag der Referenz, versiegelt)

| Firma | Symbol | ergänzte accn | Art | geänderte Spalten |
| --- | --- | --- | --- | --- |
| 1002910 | AEE | 0001002910-26-000032 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 1004980 | PCG | 0001004980-26-000055 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 1031296 | FE | 0001031296-26-000123, 0001031296-26-000144 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 1032208 | SRE | 0001032208-26-000045, 0001032208-26-000054 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 1047862 | ED | 0001047862-26-000142 | unverändert | – |
| 1067701 | URI | 0001067701-26-000026 | unverändert | – |
| 107263 | WMB | 0000107263-26-000036 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 1109357 | EXC | 0001109357-26-000080, 0001109357-26-000095 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 1130310 | CNP | 0001130310-26-000041, 0001130310-26-000048 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 1326160 | DUK | 0001326160-26-000040, 0001326160-26-000051 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 1711269 | EVRG | 0001711269-26-000100, 0001711269-26-000117 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 1751788 | DOW | 0001751788-26-000147 | unverändert | – |
| 1868275 | CEG | 0001868275-26-000119 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 21076 | CLX | 0000021076-26-000034 | neu |  |
| 352541 | LNT | 0000352541-26-000043, 0000352541-26-000047 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 4904 | AEP | 0000004904-26-000059, 0000004904-26-000072 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 64040 | SPGI | 0000064040-25-000052 | unverändert | – |
| 65984 | ETR | 0000065984-26-000283, 0000065984-26-000325 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 715957 | D | 0001193125-26-327487, 0001193125-26-440697 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 721371 | CAH | 0000721371-26-000018 | unverändert | – |
| 72741 | ES | 0001628280-26-071541 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 745732 | ROST | 0000745732-26-000050 | unverändert | – |
| 753308 | NEE | 0000753308-26-000060, 0000753308-26-000081 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 788784 | PEG | 0001193125-26-443789 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 811156 | CMS | 0000811156-26-000032 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 827052 | EIX | 0000827052-26-000059 | unverändert | – |
| 92122 | SO | 0000092122-26-000054, 0000092122-26-000069 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 922224 | PPL | 0000922224-26-000044, 0000922224-26-000052 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |
| 936340 | DTE | 0000936340-26-000146, 0000936340-26-000169 | geändert | ep, ebit_ev, marktwert_usd, marktwert_alt_usd, marktwert_neu_usd |

### Handrechnung DTE (ohne → mit Ergänzung)

| Größe | ohne | mit |
| --- | --- | --- |
| schluss_usd | 136.86 | 136.86 |
| marktwert_usd | 28.470.755.044 | 28.489.199.393 |
| ep | 0.0513509 | 0.0513177 |
| ebit_ev | 0.043599 | 0.0435843 |
| marktwert_quelle | Deckblatt | Deckblatt |
| geschaeftsjahr_ende | 2025-12-31 | 2025-12-31 |
| Aktienzahl = Marktwert / Kurs | 208.028.313 | 208.163.081 |
| Gewinn = E/P × Marktwert | 1.462.000.000 | 1.462.000.000 |

## Vollständigkeit der Bewertung (Nicht-Finanzfirmen)

- Ohne Ergänzung: 49 Firmen unvollständig
  - ABNB (1559720): ohne Wert: ep, ebit_ev, marktwert_usd
  - AMZN (1018724): ohne Wert: ebit_ev, piotroski_filter
  - BALL (9389): ohne Wert: ebit_ev
  - BDX (10795): ohne Wert: ep, ebit_ev, marktwert_usd
  - BKR (1701605): ohne Wert: ebit_ev
  - CASY (726958): ohne Wert: ebit_ev
  - CLX (21076): nicht in der Bewertung
  - COHR (820318): ohne Wert: ebit_ev
  - COP (1163165): ohne Wert: ebit_ev
  - CVNA (1690820): ohne Wert: ep, ebit_ev, marktwert_usd
  - CVX (93410): ohne Wert: ebit_ev
  - DASH (1792789): ohne Wert: ep, ebit_ev, marktwert_usd
  - DD (1666700): ohne Wert: ebit_ev
  - DDOG (1561550): ohne Wert: ep, ebit_ev, marktwert_usd
  - DHI (882184): ohne Wert: ebit_ev
  - DOW (1751788): ohne Wert: ebit_ev
  - DVN (1090012): ohne Wert: ebit_ev
  - EL (1001250): ohne Wert: ep, ebit_ev, marktwert_usd
  - EMR (32604): ohne Wert: ebit_ev
  - FDXF (2082247): ohne Wert: piotroski_filter
  - FERG (2011641): nicht in der Bewertung
  - FOX (1754301): ohne Wert: ep, ebit_ev, marktwert_usd
  - GE (40545): ohne Wert: ebit_ev
  - HON (773840): ohne Wert: ep, ebit_ev, marktwert_usd
  - HONA (2089271): nicht in der Bewertung
  - HRL (48465): ohne Wert: ep, ebit_ev, marktwert_usd
  - LEN (920760): ohne Wert: ep, ebit_ev, marktwert_usd
  - META (1326801): ohne Wert: ep, ebit_ev, marktwert_usd
  - MKC (63754): ohne Wert: ep, ebit_ev, marktwert_usd
  - NEM (1164727): ohne Wert: ebit_ev
  - NKE (320187): ohne Wert: ebit_ev
  - NVR (906163): ohne Wert: ebit_ev
  - NWSA (1564708): ohne Wert: ebit_ev
  - OKTA (1660134): ohne Wert: ep, ebit_ev, marktwert_usd
  - OXY (797468): ohne Wert: ebit_ev
  - PCAR (75362): ohne Wert: ebit_ev
  - PHM (822416): ohne Wert: ebit_ev
  - PSX (1534701): ohne Wert: ebit_ev
  - Q (2058873): ohne Wert: ebit_ev, piotroski_filter
  - RDDT (1713445): ohne Wert: ep, ebit_ev, marktwert_usd
  - RL (1037038): ohne Wert: ep, ebit_ev, marktwert_usd
  - SKYD (2041610): nicht in der Bewertung
  - STZ (16918): ohne Wert: ep, ebit_ev, marktwert_usd
  - TKO (1973266): ohne Wert: ep, ebit_ev, marktwert_usd
  - TSN (100493): ohne Wert: ep, ebit_ev, marktwert_usd
  - TXT (217346): ohne Wert: ebit_ev
  - UHS (352915): ohne Wert: ep, ebit_ev, marktwert_usd
  - VYLR (2128626): nicht in der Bewertung
  - XYZ (1512673): ohne Wert: ep, ebit_ev, marktwert_usd
- Mit Ergänzung: 48 Firmen unvollständig
  - ABNB (1559720): ohne Wert: ep, ebit_ev, marktwert_usd
  - AMZN (1018724): ohne Wert: ebit_ev, piotroski_filter
  - BALL (9389): ohne Wert: ebit_ev
  - BDX (10795): ohne Wert: ep, ebit_ev, marktwert_usd
  - BKR (1701605): ohne Wert: ebit_ev
  - CASY (726958): ohne Wert: ebit_ev
  - COHR (820318): ohne Wert: ebit_ev
  - COP (1163165): ohne Wert: ebit_ev
  - CVNA (1690820): ohne Wert: ep, ebit_ev, marktwert_usd
  - CVX (93410): ohne Wert: ebit_ev
  - DASH (1792789): ohne Wert: ep, ebit_ev, marktwert_usd
  - DD (1666700): ohne Wert: ebit_ev
  - DDOG (1561550): ohne Wert: ep, ebit_ev, marktwert_usd
  - DHI (882184): ohne Wert: ebit_ev
  - DOW (1751788): ohne Wert: ebit_ev
  - DVN (1090012): ohne Wert: ebit_ev
  - EL (1001250): ohne Wert: ep, ebit_ev, marktwert_usd
  - EMR (32604): ohne Wert: ebit_ev
  - FDXF (2082247): ohne Wert: piotroski_filter
  - FERG (2011641): nicht in der Bewertung
  - FOX (1754301): ohne Wert: ep, ebit_ev, marktwert_usd
  - GE (40545): ohne Wert: ebit_ev
  - HON (773840): ohne Wert: ep, ebit_ev, marktwert_usd
  - HONA (2089271): nicht in der Bewertung
  - HRL (48465): ohne Wert: ep, ebit_ev, marktwert_usd
  - LEN (920760): ohne Wert: ep, ebit_ev, marktwert_usd
  - META (1326801): ohne Wert: ep, ebit_ev, marktwert_usd
  - MKC (63754): ohne Wert: ep, ebit_ev, marktwert_usd
  - NEM (1164727): ohne Wert: ebit_ev
  - NKE (320187): ohne Wert: ebit_ev
  - NVR (906163): ohne Wert: ebit_ev
  - NWSA (1564708): ohne Wert: ebit_ev
  - OKTA (1660134): ohne Wert: ep, ebit_ev, marktwert_usd
  - OXY (797468): ohne Wert: ebit_ev
  - PCAR (75362): ohne Wert: ebit_ev
  - PHM (822416): ohne Wert: ebit_ev
  - PSX (1534701): ohne Wert: ebit_ev
  - Q (2058873): ohne Wert: ebit_ev, piotroski_filter
  - RDDT (1713445): ohne Wert: ep, ebit_ev, marktwert_usd
  - RL (1037038): ohne Wert: ep, ebit_ev, marktwert_usd
  - SKYD (2041610): nicht in der Bewertung
  - STZ (16918): ohne Wert: ep, ebit_ev, marktwert_usd
  - TKO (1973266): ohne Wert: ep, ebit_ev, marktwert_usd
  - TSN (100493): ohne Wert: ep, ebit_ev, marktwert_usd
  - TXT (217346): ohne Wert: ebit_ev
  - UHS (352915): ohne Wert: ep, ebit_ev, marktwert_usd
  - VYLR (2128626): nicht in der Bewertung
  - XYZ (1512673): ohne Wert: ep, ebit_ev, marktwert_usd
- **Clorox (21076) mit Ergänzung:** in der Bewertung; Geschäftsjahresende 2026-06-30, E/P 0.045769, Gewinn = E/P × Marktwert 601.000.000 USD, EBIT/EV 0.0510047, Piotroski 4 (9 Signale), ausgeschlossen: False []; vollständig: ja

## C4 Trennung

- keine Änderung

Zusatz: Dateien unter `daten/` außerhalb von `daten/betrieb/probe` mit anderer Größe oder Änderungszeit: 1
- geändert: betrieb/betriebsfreigaben.log

## Zusatz: PG&E-10-Q Juli über companyfacts

accn 0001004980-26-000048, filed 2026-07-23; Vorprüfung der Instanz: bestanden.

## Nachtrag 17.12.2026

- **Dritter Lauf, nach Umsetzung der Präzisierung P2 (Freigabe Jakob 17.12.2026, immer angewendet).** Sonst wurde
  nichts geändert. Die Kriterien C3 bis C5 sind dieselben wie zuvor.
- **C3 bestanden.**
  - Die 25 Firmen mit Ergänzung aus dem zweiten Lauf haben unveränderte Zeilen in der Vergleichstabelle. Für sie hat die
    Präzisierung nichts geändert.
  - Neu ergänzt sind Consolidated Edison, Clorox, S&P Global und Edison; davon ändert sich nur die Bewertung von Clorox
    (bisher fehlend).
  - Keine Einreichung steht mehr auf „alter Stand“. A. O. Smith hat keine neuen Fakten und bleibt deshalb unergänzt.
- **C5:** Das Werkzeug urteilt weiter nach der alten Regel (25 Fälle). Es gilt die Entscheidung vom 17.12.2026:
  bestanden mit Vermerk, 24 von 24.
- **Clorox ist vollständig bewertet** (GJ 30.06.2026). Für den Jahresüberschuss greift `ProfitLoss` mit 601 Mio. USD,
  wie vorgesehen ohne Sonderregel. Piotroski 4 (9 Signale), Clorox ist nicht ausgeschlossen.
- **Vollständigkeit: nicht jede Nicht-Finanzfirma ist vollständig bewertet.** Nach der vorab festgelegten Definition
  (`ep`, `ebit_ev`, `marktwert_usd`, `piotroski_filter` mit Wert) bleiben mit Ergänzung 48 Firmen unvollständig.
  Ohne Ergänzung sind es 49: dieselben Firmen plus Clorox. Die Lücken haben also nichts mit der SEC-Lücke A2 zu tun.
  Ihre Ursachen sind nicht untersucht; Jakob entscheidet, ob und wann.
