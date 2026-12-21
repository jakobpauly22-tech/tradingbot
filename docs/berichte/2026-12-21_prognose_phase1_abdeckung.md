# Prognose-Engine Phase 1: Merkmale, Zieltabelle, Abdeckung (21.12.2026)

Auftrag Jakob 21.12.2026 (Teil 2): Kursmerkmale nach 2.4, Look-ahead-Tests aller sechs Merkmale, Lauf über die 33 Stichtage mit Ablage, Abdeckung, Delisting-Grenzfälle, Handrechnung. **Kein Modell, keine Wertung;** Phase 2 ist nicht gestartet. Tresor zu (Daten bis 31.12.2024).

## Lauf

- Ablage: `daten/prognose/20261221T095357_phase1` (manifest.json mit SHA-256 je Datei)
- Git: ed4542f; Konfiguration prognose: a6b9123f92c8
- Score-Cache: `fundamental/scores_eq_offer_marktwert_roh_bewertung` (SHA-256 1a53167a9a541201…)
- Kurse: USD, 496 Reihen ab 2015-04-02, Delistings 44
- Engine-Versionen: `fundamental v1 git ed4542f cfg 691a3cc50c29`; `technik v1 git ed4542f cfg ddcfd2266ec1`; `markt v1 git ed4542f cfg ddcfd2266ec1`

## Stichtage (Signal- und Ausführungstag wie Buch A)

| Stichtag | Signaltag | Ausführung | Titel | mit Label | ohne Eröffnung | Delisting | Grundrate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 03.10.2016 | 03.10.2016 | 04.10.2016 | 334 | 334 | 0 | 0 | 0,500 |
| 02.01.2017 | 02.01.2017 | 03.01.2017 | 332 | 332 | 0 | 1 | 0,500 |
| 03.04.2017 | 03.04.2017 | 04.04.2017 | 346 | 346 | 0 | 1 | 0,500 |
| 03.07.2017 | 04.07.2017 | 05.07.2017 | 343 | 343 | 0 | 4 | 0,499 |
| 02.10.2017 | 02.10.2017 | 03.10.2017 | 338 | 338 | 0 | 2 | 0,500 |
| 01.01.2018 | 02.01.2018 | 03.01.2018 | 339 | 338 | 1 | 1 | 0,500 |
| 02.04.2018 | 02.04.2018 | 03.04.2018 | 348 | 348 | 0 | 1 | 0,500 |
| 02.07.2018 | 02.07.2018 | 03.07.2018 | 353 | 353 | 0 | 1 | 0,499 |
| 01.10.2018 | 01.10.2018 | 02.10.2018 | 355 | 355 | 0 | 4 | 0,499 |
| 01.01.2019 | 02.01.2019 | 03.01.2019 | 356 | 355 | 1 | 1 | 0,499 |
| 01.04.2019 | 01.04.2019 | 02.04.2019 | 361 | 361 | 0 | 0 | 0,499 |
| 01.07.2019 | 01.07.2019 | 02.07.2019 | 362 | 362 | 0 | 1 | 0,500 |
| 01.10.2019 | 01.10.2019 | 02.10.2019 | 364 | 364 | 0 | 2 | 0,500 |
| 01.01.2020 | 02.01.2020 | 03.01.2020 | 365 | 365 | 0 | 0 | 0,499 |
| 01.04.2020 | 01.04.2020 | 02.04.2020 | 342 | 342 | 0 | 1 | 0,500 |
| 01.07.2020 | 01.07.2020 | 02.07.2020 | 343 | 343 | 0 | 0 | 0,499 |
| 01.10.2020 | 01.10.2020 | 02.10.2020 | 349 | 349 | 0 | 0 | 0,499 |
| 01.01.2021 | 04.01.2021 | 05.01.2021 | 347 | 347 | 0 | 1 | 0,499 |
| 01.04.2021 | 01.04.2021 | 05.04.2021 | 334 | 334 | 0 | 2 | 0,500 |
| 01.07.2021 | 01.07.2021 | 02.07.2021 | 333 | 333 | 0 | 2 | 0,498 |
| 01.10.2021 | 01.10.2021 | 04.10.2021 | 335 | 335 | 0 | 1 | 0,499 |
| 03.01.2022 | 03.01.2022 | 04.01.2022 | 337 | 337 | 0 | 1 | 0,499 |
| 01.04.2022 | 01.04.2022 | 04.04.2022 | 366 | 366 | 0 | 0 | 0,500 |
| 01.07.2022 | 04.07.2022 | 05.07.2022 | 362 | 362 | 0 | 0 | 0,500 |
| 03.10.2022 | 03.10.2022 | 04.10.2022 | 358 | 358 | 0 | 2 | 0,500 |
| 02.01.2023 | 02.01.2023 | 03.01.2023 | 357 | 357 | 0 | 0 | 0,499 |
| 03.04.2023 | 03.04.2023 | 04.04.2023 | 351 | 351 | 0 | 0 | 0,499 |
| 03.07.2023 | 04.07.2023 | 05.07.2023 | 349 | 349 | 0 | 0 | 0,499 |
| 02.10.2023 | 02.10.2023 | 03.10.2023 | 344 | 344 | 0 | 1 | 0,500 |
| 01.01.2024 | 02.01.2024 | 03.01.2024 | 349 | 349 | 0 | 0 | 0,499 |
| 01.04.2024 | 01.04.2024 | 02.04.2024 | 361 | 361 | 0 | 1 | 0,499 |
| 01.07.2024 | 01.07.2024 | 02.07.2024 | 363 | 363 | 0 | 0 | 0,499 |
| 01.10.2024 | 01.10.2024 | 02.10.2024 | 365 | 365 | 0 | 1 | 0,499 |

## Abdeckung: Anteil fehlender Werte je Merkmal und Stichtag (fehlend → Rang 0,5)

| Stichtag | bewertung | crossover_abstand | groesse | momentum_12_1 | qualitaet | volatilitaet |
| --- | --- | --- | --- | --- | --- | --- |
| 03.10.2016 | 0,0 % | 0,0 % | 2,1 % | 0,0 % | 0,0 % | 0,0 % |
| 02.01.2017 | 0,0 % | 0,0 % | 2,7 % | 0,0 % | 0,0 % | 0,0 % |
| 03.04.2017 | 0,0 % | 0,3 % | 1,7 % | 0,3 % | 0,0 % | 0,3 % |
| 03.07.2017 | 0,0 % | 0,0 % | 1,5 % | 0,3 % | 0,0 % | 0,0 % |
| 02.10.2017 | 0,0 % | 0,0 % | 1,2 % | 0,0 % | 0,0 % | 0,0 % |
| 01.01.2018 | 0,0 % | 0,0 % | 1,5 % | 0,0 % | 0,0 % | 0,0 % |
| 02.04.2018 | 0,0 % | 0,0 % | 1,7 % | 0,0 % | 0,0 % | 0,0 % |
| 02.07.2018 | 0,0 % | 0,0 % | 1,4 % | 0,0 % | 0,0 % | 0,0 % |
| 01.10.2018 | 0,0 % | 0,0 % | 2,0 % | 0,0 % | 0,0 % | 0,0 % |
| 01.01.2019 | 0,0 % | 0,0 % | 2,0 % | 0,0 % | 0,0 % | 0,0 % |
| 01.04.2019 | 0,0 % | 0,0 % | 1,7 % | 0,0 % | 0,0 % | 0,0 % |
| 01.07.2019 | 0,0 % | 0,0 % | 1,9 % | 0,0 % | 0,0 % | 0,0 % |
| 01.10.2019 | 0,0 % | 0,5 % | 2,5 % | 0,5 % | 0,0 % | 0,5 % |
| 01.01.2020 | 0,0 % | 0,0 % | 2,7 % | 0,5 % | 0,0 % | 0,3 % |
| 01.04.2020 | 0,0 % | 0,0 % | 2,3 % | 0,3 % | 0,0 % | 0,0 % |
| 01.07.2020 | 0,0 % | 0,0 % | 2,6 % | 0,0 % | 0,0 % | 0,0 % |
| 01.10.2020 | 0,0 % | 0,0 % | 2,6 % | 0,0 % | 0,0 % | 0,0 % |
| 01.01.2021 | 0,0 % | 0,0 % | 2,6 % | 0,0 % | 0,0 % | 0,0 % |
| 01.04.2021 | 0,0 % | 0,0 % | 1,8 % | 0,0 % | 0,0 % | 0,0 % |
| 01.07.2021 | 0,0 % | 0,0 % | 1,8 % | 0,0 % | 0,0 % | 0,0 % |
| 01.10.2021 | 0,0 % | 0,0 % | 2,1 % | 0,0 % | 0,0 % | 0,0 % |
| 03.01.2022 | 0,0 % | 0,0 % | 1,8 % | 0,0 % | 0,0 % | 0,0 % |
| 01.04.2022 | 0,0 % | 0,0 % | 2,2 % | 0,0 % | 0,0 % | 0,0 % |
| 01.07.2022 | 0,0 % | 0,0 % | 1,9 % | 0,0 % | 0,0 % | 0,0 % |
| 03.10.2022 | 0,0 % | 0,0 % | 2,0 % | 0,0 % | 0,0 % | 0,0 % |
| 02.01.2023 | 0,0 % | 0,0 % | 2,0 % | 0,0 % | 0,0 % | 0,0 % |
| 03.04.2023 | 0,0 % | 0,0 % | 1,4 % | 0,0 % | 0,0 % | 0,0 % |
| 03.07.2023 | 0,0 % | 0,0 % | 1,4 % | 0,0 % | 0,0 % | 0,0 % |
| 02.10.2023 | 0,0 % | 0,0 % | 1,2 % | 0,0 % | 0,0 % | 0,0 % |
| 01.01.2024 | 0,0 % | 0,0 % | 1,4 % | 0,0 % | 0,0 % | 0,0 % |
| 01.04.2024 | 0,0 % | 0,3 % | 1,4 % | 0,6 % | 0,0 % | 0,3 % |
| 01.07.2024 | 0,0 % | 0,3 % | 1,7 % | 0,3 % | 0,0 % | 0,3 % |
| 01.10.2024 | 0,0 % | 0,0 % | 1,4 % | 0,3 % | 0,0 % | 0,0 % |

| Merkmal | Zeilen | fehlend | Anteil | höchster Anteil an einem Stichtag |
| --- | --- | --- | --- | --- |
| bewertung | 11541 | 0 | 0,0 % | 0,0 % |
| crossover_abstand | 11541 | 5 | 0,0 % | 0,5 % |
| groesse | 11541 | 217 | 1,9 % | 2,7 % |
| momentum_12_1 | 11541 | 11 | 0,1 % | 0,6 % |
| qualitaet | 11541 | 0 | 0,0 % | 0,0 % |
| volatilitaet | 11541 | 6 | 0,1 % | 0,5 % |

Warnschwelle 10 % fehlend an einem Stichtag: nirgends überschritten.

## Zieltabelle

- Labels: 11539 von 11541 Zeilen; ohne Eröffnungskurs am Ausführungstag: 2; Handelsaussetzung an e' (Schluss V): 1.
- Grundrate je Stichtag 0,498 bis 0,500.
- Delisting-Labels: 32 (Gründe: uebernahme 32).
- **Delisting-Grenzfälle** (letzter Kurstag = letzter US-Handelstag vor e'; Label rechnet die Delisting-Rendite ein, das Kontrollportfolio nicht): **0**.

## Look-ahead-Prüfungen

- Schnittstelle: alle 69246 Zeilen mit verfuegbar_ab ≤ Signaltag (`pruefe_tabelle`), bestanden.
- Kursmerkmale auf echten Daten (Kurse nach dem Signaltag verfälscht, Wert muss gleich bleiben):
  - momentum_12_1: 11530 Werte, **0 Abweichungen**
  - crossover_abstand: 11536 Werte, **0 Abweichungen**
  - volatilitaet: 11535 Werte, **0 Abweichungen**
- Fundamental (11541 Paare, Vorgänger-CIKs eingeschlossen): Abschluss `ende_t` am Stichtag nicht als Erstmeldung bekannt: **0**; Aktienzahl des Marktwerts nicht vor dem Stichtag gemeldet: **0**.
- Synthetische Tests: `tests/prognose/test_prognose_lookahead.py` (alle sechs Merkmale).

## Handrechnung (Dateien unter `handrechnung/` im Lauf-Ordner, Semikolon, Dezimalkomma)

- AAPL 01.10.2020 (CIK 320193): Label eroeffnung_naechste, Faktor 1,1437, y = 1; fehlend: keins
- CELG 01.10.2019 (CIK 816284): Label delisting, Faktor 1,0937, y = 1; fehlend: keins
- CTVA 01.10.2019: **nicht im Modell-Universum** (CIK 1755672: Score veraltet, kein Geschäftsjahr bekannt); Ersatz unten.
- XOM 01.04.2020 (CIK 2115436): Label eroeffnung_naechste, Faktor 1,1745, y = 0; fehlend: keins
- DOW 01.10.2019 (CIK 1751788): Label eroeffnung_naechste, Faktor 1,2043, y = 1; fehlend: momentum_12_1, crossover_abstand, volatilitaet
- CTVA 01.04.2020 (CIK 1755672): Label eroeffnung_naechste, Faktor 1,2049, y = 0; fehlend: momentum_12_1
- Median am 01.10.2018: `median_2018-10-01.csv` (alle Faktoren sortiert).

## Hinweise

- **CTVA 01.10.2019** ist nicht im Modell-Universum: Abspaltung von DowDuPont im Juni 2019, bis zum Stichtag noch kein
  Geschäftsjahr gemeldet, deshalb ist der Score „veraltet“. Ersatz für den Fall „kurze Historie“: **DOW 01.10.2019**
  (gleicher Stichtag, Momentum, Crossover und Volatilität fehlen) und **CTVA 01.04.2020** (erster Stichtag im Universum,
  nur Momentum fehlt).
- **XOM** läuft unter der neuen CIK 2115436; Erstmeldungen und Scores davor stammen von der Vorgänger-CIK 34088 (Teil 1,
  Abweichung 1).
- **Delistings im Label:** alle 32 Übernahmen (Delisting-Rendite 0 %). Pleiten mit −30 % kommen im gefilterten
  Universum der 33 Stichtage nicht vor. Grenzfälle (Abweichung 3 aus Teil 1): 0. Label und Kontrollportfolio rechnen
  hier also gleich.
- **Kalender:** Signal- und Ausführungstag wie Buch A. Liegt der Stichtag vor einem US-Feiertag (03.07.2017, 01.07.2022,
  03.07.2023), ist der Signaltag der Xetra-Tag 4. Juli und die Ausführung am 5. Juli. Die Meldung „IVE veraltet“ betrifft
  nur die Zusatzbenchmark im Kalender; ihre Tage sind US-Tage und schon über die Titel enthalten.
- **Prüfpunkte für Jakob:** Werte und Kurse je Fall in `handrechnung/<Ticker>_<Stichtag>_werte.csv` und `_kurse.csv`
  (Kurse in USD, splitbereinigt, mit TRI). Label-Faktor:
  F = TRI(V)/TRI(e) · C(e)/O(e) · O(e')/C(V), beim Delisting TRI(L)/TRI(e) · C(e)/O(e) · (1 + r).

## Abnahme (Jakob 21.12.2026)

Phase 1 ist abgenommen. Jakob und Claude haben die Handrechnung für AAPL 01.10.2020, XOM 01.04.2020, CELG 01.10.2019
und den Label-Median am 01.10.2018 sowie die Momentum-Rohwerte nachgerechnet: alles stimmt. DOW 01.10.2019 und CTVA
01.04.2020 zeigen die fehlenden Kursmerkmale korrekt (Rang 0,5).
