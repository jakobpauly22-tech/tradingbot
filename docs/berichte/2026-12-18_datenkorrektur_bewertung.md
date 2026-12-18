# Datenkorrektur Bewertung: Umsetzung, c3-Neulauf und Auswahlprobe zum 04.01.2027

Erstellt am 18.12.2026. Der Plan wurde von Jakob am 18.12.2026 freigegeben, mit einer Änderung zu Punkt 1. Grundlage ist
`docs/berichte/2026-12-17_diagnose_vollstaendigkeit.md`.

- **Code:** Commits 83a1e4d und 8acdea4 (Näherung nur dort gekennzeichnet, wo sie ins EBIT eingeht; die Werte sind
  unverändert).
- **Regeln:** `docs/FUNDAMENTAL.md`, Abschnitt „Datenkorrektur Bewertung“; Parameter in `config/fundamental.yaml`,
  Abschnitt `bewertung_korrektur`.
- **Rahmen:**
  - Kein Gateway, Tresor geschlossen.
  - Die Proben liefen nur in Probe-Schichten, mit protokollierter Betriebsfreigabe.
  - Das Journal wurde nur lesend geöffnet.
  - Kriterien unverändert, nichts nachjustiert.
  - Der c3-Lauf vom 02.12.2026 und sein Bericht bleiben bestehen.

## Ergebnis in Kürze

- **c3 mit korrigierter Bewertung:**
  - Kriterium (a) ist jetzt **bestanden**: 13,15 % gegen 13,01 % (c3: 12,29 % gegen 13,05 %).
  - (b1) Sharpe und (b2) Drawdown bleiben **verfehlt**. Der Drawdown wird schlechter (−44,66 % statt −42,93 %).
  - Das Gesamturteil bleibt verfehlt. Der kombinierte Score geht weiter nicht als Stockpicker ins Paper Trading
    (Entscheidung 02.11.2026).
- **Auswahl zum 04.01.2027 (Probe am 07.12.2026):**
  - fundamental_a tauscht 1 Titel: DVA wird verkauft, DIS wird gehalten statt verkauft.
  - fundamental_b tauscht 4 Titel: BBY, DVA, LVS und WMB werden verkauft; APTV, FIX, SBUX und TKO werden gekauft.
  - Ursache ist meist das Piotroski-Signal ΔLEVER. Die erfundene 0 bei den Schulden machte bisher „Verschuldung nicht
    gestiegen“; jetzt wird mit den echten Schulden gerechnet.
- **Schulden der 104 Firmen** (Stichtag 18.11.2026, Regel mit Jakobs Änderung):
  - 75 haben einen Wert, darunter OKTA mit gemeldeter 0.
  - 13 bekommen 0, weil sie keinen Schuldenbegriff melden.
  - 16 gelten als „fehlt“.
  - **Von den 19 nahezu schuldenfreien bekommen 12 wieder 0**, 7 bleiben „fehlt“.
- **Befund außerhalb des Auftrags (Betrieb, dringend vor dem 04.01.2027):**
  - Der Betriebsstand des Universums vom 17.12.2026 lässt sich dem Kursstatus nicht zuordnen (MOS doppelt, JCP).
  - Bleibt das so, sperrt der Tageslauf am 04.01.2027 die Fundamental-Bewertung, und es gibt kein Rebalancing
    (Abschnitt 5).

## 1. Umsetzung

| Teil | Regel | Kennzeichnung |
| --- | --- | --- |
| 1 Schulden | Rangfolge `LongTermDebtNoncurrent`, `LongTermDebt`, `LongTermDebtAndCapitalLeaseObligations`, `LongTermNotesPayable`, `ConvertibleLongTermNotesPayable`, `ConvertibleDebtNoncurrent`, `SeniorLongTermNotes`. Ohne Wert gilt 0 nur, wenn die Firma im Jahr keinen Begriff aus `meldet_schulden` (37 Begriffe: Rangfolge, kurzfristige Schulden, Gesamtschulden, Anleihen, Kreditlinien, Finance-Leasing) mit Wert ≠ 0 meldet; sonst „fehlt“ | 0 erscheint in `abgeleitet` |
| 2 Zinsaufwand | zusätzlich `InterestAndDebtExpense`, `InterestExpenseDebt`, `InterestExpenseOperating` (in dieser Reihenfolge) | – |
| 3 Zinssaldo | ohne Zinsaufwand: EBIT = Ergebnis vor Steuern − Saldo | `ebit_naeherung = ebit_zinssaldo` |
| 4 Ergebnis vor Steuern | fehlt es: Jahresüberschuss + `IncomeTaxExpenseBenefit` | `ergebnis_vor_steuern_aus_jahresueberschuss`, nur wenn es ins EBIT eingeht |
| 5 Jahreswerte | 12-Monats-Werte nur aus 10-K, 10-KT, 20-F, 40-F (auch „/A“) oder mit `fp = FY` | – |

**Abgrenzung von „meldet Schulden“:** Ein Begriff mit gemeldetem Wert 0 zählt nicht als gemeldete Schuld (z. B.
`ConvertibleNotesPayableCurrent = 0`). Ausgewertet wird nur, was am Stichtag bekannt war.

**Wo die Korrektur wirkt:**
- **Betrieb:** ab 04.01.2027 (`bewertung_korrektur.ab`), zusammen mit EQ_OFFER und Marktwert. Sie gilt für die Auswahl
  A/B und für das Fundamental-Veto. Die neuen Spalten `bewertung_korrektur_aktiv` und `ebit_naeherung` erscheinen erst ab
  dann; der versiegelte Bewertungsvergleich bleibt bis dahin gleich.
- **Backtest:** nur mit `tools/auswertung_scores.py --bewertung-korrektur` (Cache `…_bewertung`).
- **Nicht betroffen:** Index-Nachbau, Gegenprobe und Benchmark nutzen keine Kennzahlen.

**Tests:**
- `tests/engines/test_bewertung_korrektur.py` mit 27 Tests: Rangfolge, „fehlt“ und 0, point-in-time, COP-Reihenfolge,
  Vorzeichen des Saldos, NVR-Probe, MCD-Muster, AMZN-Muster, 8-K mit FY, Formularmaske, Schalter, unveränderte Listen.
- Volle Suite grün: 2062 passed.

## 2. Handrechnung (Betrieb, Geschäftsjahr t, Marktwert 18.11.2026)

**Abgenommen von Jakob am 18.12.2026:** Schulden, Zahlungsmittel, Jahresüberschuss und operatives Ergebnis von KO, VZ, XOM
und AMZN gegen Alpha Vantage bestätigt. Die Datenkorrektur ist freigegeben, der Schalter ab 04.01.2027 bleibt.

| Firma | Begriff (10-K vom) | Schulden langfr. vorher → nachher (Mio. USD) | EV vorher → nachher | EBIT/EV vorher → nachher |
| --- | --- | --- | --- | --- |
| KO | `LongTermDebtAndCapitalLeaseObligations` (20.02.2026) | 0 → 42.119 | 413,2 → 455,3 Mrd. | 3,33 % → 3,02 % |
| VZ | dto. (17.02.2026) | 0 → 139.532 | 190,8 → 330,3 Mrd. | 15,34 % → 8,86 % |
| XOM | dto. (18.02.2026) | 0 → 34.241 | 653,7 → 687,9 Mrd. | 6,41 % → 6,09 % |

**AMZN:**
- Vorher war t der 30.09.2026, gebildet aus den 12-Monats-Werten des 10-Q (Jahresüberschuss 134.779, operativer Cashflow
  168.300). Es gab kein EBIT und keinen Piotroski.
- Nachher ist t der 31.12.2025 aus dem 10-K: `OperatingIncomeLoss` 79.975, langfristige Schulden 65.648, kurzfristige
  3.203, Zahlungsmittel 86.810.
- EV = 2.895,1 Mrd. Marktwert + 65,6 + 3,2 − 86,8 Mrd. = 2.877,2 Mrd. EBIT/EV damit **2,78 %**.
- In der Probe vom 07.12.2026 (Marktwert-Korrektur aktiv): EBIT/EV 2,92 %, Piotroski 6.

## 3. Schulden: die 104 Firmen und die 19 nahezu schuldenfreien

Stand 18.11.2026 (Betriebs-Cache, gleiche Basis wie die Diagnose):

| Ergebnis | Firmen | Zahl |
| --- | --- | ---: |
| Wert aus der Rangfolge | `LongTermDebtAndCapitalLeaseObligations` 65, `ConvertibleLongTermNotesPayable` 5 (AKAM, DASH, DDOG, DXCM, SMCI), `LongTermNotesPayable` 2 (ILMN, ORCL), `ConvertibleDebtNoncurrent` 2 (PANW, OKTA = 0 gemeldet), `SeniorLongTermNotes` 1 (VRSN) | 75 |
| 0, keine Schulden gemeldet | ALGN, ANET, DECK, FFIV, GRMN, ISRG, LULU, MNST, MPWR, PLTR, VEEV, WSM, RDDT | 13 |
| fehlt, Schulden nur außerhalb der Rangfolge | AES, APD, DE, F, GM (Jakobs Fälle); CPRT, EME, INCY, P (nur Finance-Leasing); EXPD, TER (nur kurzfristig); ULTA (Kreditlinie, kurzfristig); DHI (`NotesPayable`), NVR, PCAR, TXT (Leasing) | 16 |

**Die 19 nahezu schuldenfreien:**
- 12 bekommen wieder 0: alle aus der Zeile „0“ außer RDDT, das schon vorher kein EBIT/EV hatte.
- 7 bleiben „fehlt“: CPRT, EME, INCY und P melden Finance-Leasing; EXPD, TER und ULTA melden kurzfristige Schulden oder
  eine Kreditlinie.

**Zu GM:**
- GM meldet als Begriff nur `LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities` (Gesamtschulden).
- Das zählt als „meldet Schulden“, deshalb „fehlt“ und keine 0. So war es gewollt.

## 4. c3-Neulauf mit korrigierter Bewertung

**Lauf:**
- Git 8acdea4, Scores `scores_eq_offer_marktwert_roh_bewertung` (gleiche Schalter wie c3, zusätzlich
  `--bewertung-korrektur`).
- Backtest `daten/backtests/20261218T093006_fundamental_schatten_c3_bewertung/`, Kopie
  `daten/fundamental/backtest_bericht_c3_bewertung.md`.
- Eintrag in `varianten.csv` als Datenkorrektur, keine neue Variante.
- Ausnahmen wie in c3: 6 Reihen nach der Tresorgrenze, SKYD und GOOGL mit Rückfall Teil b.

**Scores, Wirkung je Kennzahl** (13.085 Firma-Stichtage, 33 Stichtage):

| Kennzahl | vorher mit Wert | nachher mit Wert | nur vorher | nur nachher | beide, anderer Wert |
| --- | ---: | ---: | ---: | ---: | ---: |
| EBIT/EV | 12.072 | 12.259 | 336 | 523 | 2.225 |
| Piotroski | 8.955 | 8.723 | 259 | 27 | 722 |
| Altman | 11.907 | 12.415 | 1 | 509 | 0 |
| Beneish | 7.133 | 6.992 | 143 | 2 | 1.194 |
| E/P | 12.767 | 12.767 | 1 | 1 | 27 |

**Erklärung der Tabelle:**
- „Nur vorher“ bei EBIT/EV, Piotroski und Beneish: Schulden „fehlt“ statt 0. Dann gibt es keinen EV, kein ΔLEVER und
  keinen Beneish-LVGI.
- „Nur nachher“ bei Altman und EBIT/EV: Das neue EBIT macht X3 (EBIT/Bilanzsumme) berechenbar.
- Ausgeschlossen werden 1.469 statt 1.383 Firma-Stichtage (93 neu heraus, 7 neu herein).
  - Neu heraus kommen sie über Altman in der Industrie, weil X3 jetzt rechenbar ist (wie DD und DOW in der Probe), und
    über den Piotroski ohne ΔLEVER.
- Näherungen: 208 Firma-Stichtage mit Zinssaldo, 87 mit Ergebnis vor Steuern aus dem Jahresüberschuss.
- Jahr t verschoben:
  - AMZN an 25 Stichtagen (jetzt das echte Geschäftsjahr).
  - EMR einmal (12-Monats-Wert aus 10-Q, 31.12.2022 → 30.09.2022).
  - CIK 1596783 einmal (10-Q vor dem 10-K).
  - Fortive ist am 02.01.2017 nicht mehr bewertbar: die Werte für 2015 kamen nur aus einem 10-Q nach der Abspaltung,
    das erste 10-K kam im Februar 2017.
  - Kraft Heinz war vorher und nachher veraltet.
- Die Auswahl unterscheidet sich im Mittel in 4,1 von 20 Titeln je Stichtag (höchstens 6).

**Backtest A gegen c3 vom 02.12.2026:**

| Kennzahl | c3 (02.12.) | c3 + Bewertung | Differenz |
| --- | --- | --- | --- |
| Rendite p. a. nach Kosten, vor Steuern | 12,29 % | 13,15 % | +0,86 Pp. |
| Sharpe | 0,53 | 0,56 | +0,03 |
| maximaler Drawdown | −42,93 % | −44,66 % | −1,73 Pp. |
| nach laufenden Steuern (gewertet) | 9,10 % | 10,01 % | +0,91 Pp. |
| Endwert je 100 | 260,10 | 276,80 | +16,70 |
| Trades / Kosten | 362 / 736 € | 371 / 760 € | +9 / +24 € |
| Kontrollportfolio | 13,05 % | 13,01 % | −0,04 Pp. |

| Kriterium | c3 + Bewertung | Grenze | Ergebnis |
| --- | --- | --- | --- |
| (a) Rendite ≥ Kontrollportfolio | 13,15 % gegen 13,01 % | – | **bestanden** (in c3 verfehlt) |
| (b1) Sharpe ≥ S&P 500 ohne Finanzwerte (EUR) | 0,56 gegen 0,80 | – | **verfehlt** |
| (b2) Drawdown höchstens 5 Pp. schlechter | −44,66 % | −36,57 % | **verfehlt** |

**Rendite je Jahr** (nach Kosten, vor Steuern), c3 → c3 + Bewertung:

| Jahr | Rendite | Änderung |
| --- | --- | --- |
| 2016 | 15,34 → 16,72 % | |
| 2017 | 10,54 → 10,16 % | |
| 2018 | −4,24 → −6,19 % | |
| 2019 | 35,99 → 35,69 % | |
| 2020 | −2,75 → −2,62 % | |
| 2021 | 39,43 → 38,15 % | |
| 2022 | −8,77 → −6,20 % | +2,57 Pp. |
| 2023 | 7,00 → 8,43 % | |
| 2024 | 18,34 → 23,61 % | +5,27 Pp. |

Der Vorsprung kommt vor allem aus 2024 und 2022.

**Einordnung:**
- Kriterium (a) ist jetzt knapp bestanden (+0,14 Pp.). Wegen dieser Datenkorrektur wird nichts nachjustiert, und sie
  wurde unabhängig vom Ergebnis beschlossen.
- Das Gesamturteil bleibt verfehlt, weil (b) verfehlt ist.
- **Entscheidung Jakob 18.12.2026:** (a) knapp bestanden, Gesamturteil weiter verfehlt. Die Entscheidung vom
  02.12. bleibt: Die Fundamental-Engine geht als Merkmal in die Kombination ein, nicht als Stockpicker.

## 5. Probe: Auswahl der Fundamental-Bücher zum 04.01.2027

**Aufbau:**
- Werkzeug `tools/probe_bewertung_korrektur.py`, Schicht `daten/betrieb/probe/bewertung_korrektur`.
- Stichtag 07.12.2026 (letzter Tag mit vollständigen Kursen im Betriebs-Cache, kein Kursabruf).
- Die Bewertung wurde zweimal gerechnet, beide Male mit EQ_OFFER und Marktwert-Korrektur wie am 04.01.2027: einmal ohne,
  einmal mit dieser Datenkorrektur.
- Dann wurde die Auswahlregel mit dem heutigen Bestand angewendet (Journal nur lesend; A 20 Titel, B 19 Titel).
- Verglichen werden nur die Titel. Stückzahlen und Kasse sind nicht Teil der Probe; die Gewichte sind genähert.

**Universum der Probe:**
- Der Betriebsstand vom 17.12.2026 lässt sich nicht zuordnen (Abschnitt 6).
- Die Probe nutzt deshalb den Universumsstand des Vergleichslaufs vom 17.12.2026 (Wikipedia 23.11.2026), mit dem die
  Bewertung zuletzt lief.
- SN und RKT (aufgenommen am 02. und 04.12.2026) fehlen damit. Beide Rechnungen nutzen denselben Stand.

**fundamental_a:**

| Titel | ohne Korrektur | mit Korrektur | Ursache |
| --- | --- | --- | --- |
| DVA | halten (Rang 8) | **verkaufen** (Rang 39) | Schulden jetzt im EV: EBIT/EV 21,8 % → 10,5 %; ΔLEVER: Piotroski 8 → 7 |
| DIS | verkaufen (Rang 33) | **halten** (Rang 25) | eigene Werte gleich, steigt durch die Verschiebung der anderen |

Unverändert bleiben die Käufe TEL, CCL, FICO und TPR und die Verkäufe BF-B, HCA und HSIC.

**fundamental_b** (nur Qualität: Piotroski und Accruals):

| Titel | ohne Korrektur | mit Korrektur | Ursache |
| --- | --- | --- | --- |
| BBY | halten (11) | **verkaufen** (42) | ΔLEVER: Piotroski 8 → 7 |
| WMB | halten (13) | **verkaufen** (37) | ΔLEVER: 8 → 7 |
| DVA | halten (21) | **verkaufen** (74) | ΔLEVER: 8 → 7 |
| LVS | halten (22) | **verkaufen** (36) | ΔLEVER: 9 → 8 |
| SBUX, FIX, APTV, TKO | – | **kaufen** (Ränge 5, 12, 15, 16) | eigene Werte gleich, rücken nach |

Unverändert bleiben die Käufe CASY und TEL und der Verkauf von J.

**Weitere Wirkung am 07.12.2026:**
- Neu ausgeschlossen werden AES (Piotroski 4 → 3, ΔLEVER fehlt), DD (Altman Z 0,68, jetzt mit EBIT rechenbar) und DOW
  (Piotroski 3 und Altman Z 1,48). Keiner von ihnen wird gehalten.
- EBIT/EV ist bei 373 statt 367 Firmen vorhanden, Beneish bei 174 statt 179.
- Gekennzeichnete Näherungen (Lauf auf 8acdea4):
  - 6-mal Zinssaldo: BKR, EMR, NEM, NKE, NWSA, TXT.
  - 3-mal Ergebnis vor Steuern aus dem Jahresüberschuss: CASY, PHM, PSX.
  - NVR bleibt ohne EBIT, weil kein Zinsaufwand vorliegt.
- NEM bekommt EBIT/EV 10,1 % (Zinssaldo), CASY 3,6 % (Ergebnis vor Steuern abgeleitet), EMR 3,8 %.

**Vorbehalt:**
- Am 04.01.2027 können andere Kurse und neue Einreichungen weitere Änderungen bringen.
- Die Probe zeigt nur, was diese Korrektur allein ändert.

## 6. Befund außerhalb des Auftrags: Betriebsuniversum nicht zuordenbar

- **Fehler:** `kursstatus_betrieb` bricht mit dem Betriebsstand vom 17.12.2026 (Wikipedia 17.12.2026 21:22 UTC) ab.
  - **MOS doppelt:** Es gibt eine Zeile „heutige Liste“ ohne Datum und eine Zeile 23.09.2011 bis 21.12.2026 (angekündigter
    Abgang; mit ARE gehen MOS und ARE, LNG und ROIV kommen am 21.12.2026 hinzu).
  - **JCP:** Wikipedia schreibt jetzt „JCP“ statt „JCP |“, die Statuszeile findet keine Mitgliedschaft.
- **Bisheriges Verhalten:** Der Tageslauf meldet seit 16.12.2026 „S&P-500-Liste nicht aktualisiert (UniversumVerschoben …)
  – Stand unverändert“. An normalen Tagen hat das keine Folgen, weil die Bewertung nur am Quartalsstichtag oder beim
  Nachkauf läuft.
- **Folge am 04.01.2027:**
  - Die Bewertung läuft mit diesem Stand in `UniversumVerschoben`.
  - Der Tageslauf sperrt dann die Fundamental-Bewertung (Sperre vom 17.11.2026).
  - Fundamental A und B hätten am 04.01.2027 kein Rebalancing.
- **Möglicher Verlauf:** MOS löst sich nach dem 21.12. vermutlich von selbst, wenn MOS aus der heutigen Liste fällt. JCP
  löst sich nicht von selbst.
- Nichts geändert; Ursache und Behebung sind ein eigener Plan (Befund 19, `betrieb/universum_betrieb.py`). **Entscheidung
  Jakob, vor dem 04.01.2027.**

## 7. Entscheidungen Jakob (18.12.2026) und Offenes

1. Datenkorrektur freigegeben, Schalter ab 04.01.2027; Handrechnung abgenommen (Abschnitt 2).
2. c3 mit Korrektur: (a) knapp bestanden, Gesamturteil verfehlt, Entscheidung vom 02.12. bleibt (Abschnitt 4).
3. Die Prognose-Engine lernt auf den korrigierten Scores (`docs/PROGNOSE.md`, Nachtrag 18.12.2026).
4. Befund Abschnitt 6 (Universum des Betriebs, MOS doppelt, JCP-Format): erster Punkt am Montag, 21.12.2026.
   - **Nachtrag 18.12.2026, behoben:**
     - **Ursache MOS:** Die heutige Liste führt MOS bis zum Wechsel weiter, die Änderungstabelle schließt die
       Mitgliedschaft schon zum 21.12. Daraus wurden zwei Zeilen. ARE war genauso doppelt.
     - **Behebung MOS:** Ein Abgang, den die heutige Liste noch nicht nachvollzogen hat, beendet jetzt die heutige
       Mitgliedschaft. Bedingungen: angekündigt oder höchstens 7 Tage alt, gleicher Ticker, ähnlicher Name, kein späterer
       Zugang (`daten.universum.offene_abgaenge`). Ältere Fälle bleiben laut.
     - **Ursache und Behebung JCP:** Die Statuszeile „JCP |“ wird über den bereinigten Ticker und die CIK übernommen
       (`ticker_bereinigen`).
     - **Formatänderungen:** Eine Zeile mit Ticker ohne lesbares Datum, ein verschobener Kopf oder eine fehlende Spalte
       führt zu `TabelleUnerwartet` und wird nicht mehr still verworfen.
     - **Probe (Kopie, ohne Fenster, Abruf 17.12.2026):** Die Liste aktualisiert sich wieder. Am 18.12., 20.12., 21.12. und
       04.01. sind es je 503 Mitglieder. MOS und ARE gehören bis 20.12. dazu, ab 21.12. LNG und ROIV. SN und RKT sind
       enthalten, der Wächter hat keinen Befund.
5. Kontrolle am 04.01.2027: Wirkt die Korrektur zusammen mit Marktwert und EQ_OFFER im ersten echten Lauf?
