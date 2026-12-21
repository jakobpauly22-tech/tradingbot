# Abspaltungen S8b: Belege, Handrechnungen, Korrekturschicht (21.12.2026)

Entscheidung Jakob 21.12.2026:
- RTX, DD, BIIB und K werden korrigiert, nach Beleg aus SEC-Unterlagen und Handrechnung je Fall.
- Die Korrektur steht in einer versionierten Korrekturschicht, der Kurscache wird nicht überschrieben.
- Danach folgt ein Vergleichslauf des Nachbaus gegen die c3-Basis, ohne neue Variante.
- JCI, XRX, VAR und TGNA werden nur vorgemerkt.
- Die Grenzfälle WYN, T und FBHS werden nachgerechnet, wo Tochterkurse frei verfügbar sind.

Vorbericht: `docs/berichte/2026-12-21_abspaltungen_s8a_gegenprobe.md`. Vergleichslauf:
`docs/berichte/2026-12-21_abspaltungen_s8b_vergleich.md`.

## Rechenweg

Gesamtrendite am Ex-Tag t aus unbereinigten Schlusskursen, Tochter zum Schlusskurs des Ex-Tags:

R_soll = (C_Mutter(t) · s + Σ r · C_Tochter(t)) / C_Mutter(t−1) − 1

Darin sind s der Reverse-Split am selben Tag (neue Aktien je alte) und r die Tochteraktien je Mutteraktie laut SEC.
R_reihe ist die Rendite der Kursreihe, wie der Nachbau sie liest: (P(t) + D(t)) / P(t−1) − 1.

Quellen der Kurse:
- Mutter: c3-Rohreihe (Yahoo, `rohkurse_marktwert.rohreihe`) bzw. Tiingo-Rohdaten (`close`).
- Töchter: CARR, OTIS und CTVA aus der Yahoo-Rohreihe; WBD aus dem Tiingo-Cache; BIVV, KLG, WH und MBC am 21.12.2026
  frisch von Tiingo geladen, getrennt vom Kurscache in `daten/abspaltungen/tochterkurse` (nur bis 31.12.2024 gelesen).

## Belege (SEC 8-K) und Handrechnung je korrigiertem Fall

| Fall | Beleg | Verhältnis | C_Mutter(t−1) | C_Mutter(t) · s | Tochter | R_soll | R_reihe | Fehler |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **RTX (UTC) 03.04.2020** | 8-K 08.04.2020, 0001140361-20-008397: „one share of Carrier … and one-half share of Otis … for each share“ | 1 CARR + ½ OTIS | 86,01 | 49,93 | CARR 16,92; OTIS 47,32 × ½ = 23,66 | (49,93 + 16,92 + 23,66) / 86,01 − 1 = **+5,23 %** | 49,93 / 54,128 − 1 = −7,76 % | −12,99 Pp. |
| **DD 03.06.2019** | 8-K 03.06.2019, 0001193125-19-163322: „one share of Corteva … for every three shares“, danach „one-for-three reverse stock split“ | ⅓ CTVA, s = ⅓ | 30,52 | 76,10 × ⅓ = 25,37 | CTVA 24,81 × ⅓ = 8,27 | 33,64 / 30,52 − 1 = **+10,21 %** | 95,523 / 81,079 − 1 = +17,82 % | +7,61 Pp. |
| **BIIB 02.02.2017** | 8-K 02.02.2017, 0000875045-17-000007: „one share of Bioverativ … for every two shares of Biogen“ | ½ BIVV | 281,69 | 264,23 | BIVV 44,98 × ½ = 22,49 | 286,72 / 281,69 − 1 = **+1,79 %** | 264,23 / 281,69 − 1 = −6,20 % | −7,98 Pp. |
| **K 02.10.2023** | 8-K 02.10.2023, 0001193125-23-249062: „one share of WK Kellogg … for every four shares of Kellanova“ | ¼ KLG | 59,51 | 52,50 | KLG 13,35 × ¼ = 3,34 | 55,84 / 59,51 − 1 = **−6,17 %** | (52,50 + 3,67) / 55,878 − 1 = +0,52 % | +6,69 Pp. |

**Ursachen:**
- **RTX:** Yahoo-Faktor 1,589; aus den Schlusskursen am Ex-Tag folgt 90,51 / 49,93 = 1,813.
- **DD:** Yahoo-Faktor 0,4725; richtig wäre ⅓ · (76,10 + 24,81) / 76,10 = 0,4420.
- **BIIB:** In der Reihe fehlt das Ereignis.
- **K:** Tiingo führt die Abspaltung als splitFactor 1,065, den `normalisieren` als Split anwendet, und zusätzlich als
  divCash 3,67. Die Tochter zählt dadurch doppelt.

## Korrekturschicht (Version 1)

- `config/kurskorrekturen.yaml`, Version 1 mit genau diesen vier Einträgen (Beleg, Rohkurse, Werte der Reihe am Vortag
  und Ex-Tag). Code: `src/tradingbot/daten/kurskorrekturen.py`.
- Gebucht wird am Ex-Tag eine zusätzliche Ausschüttung ΔD = (R_soll − R_reihe) · P(t−1); sie ist bei DD und K negativ.
  Schlusskurse und Marktwerte bleiben unverändert, wie bei `buche_abspaltungen` (c1).
- Die Korrektur wirkt nur auf ausdrückliche Anforderung (`lade_firmendaten(..., kurskorrektur=1)`). Ohne Angabe ändert
  sich nichts; c3, Backtest A und Prognose V1 rufen sie nicht auf.
- **Schutz:** Zeigt die Reihe am Vortag oder am Ex-Tag andere Werte als im Eintrag (z. B. nach einer Erneuerung des
  Caches), bricht das Laden mit `DatenkorrekturPasstNicht` ab.
- Eine veröffentlichte Version bleibt unverändert; das prüft der Prüfsummen-Test `tests/test_kurskorrekturen.py`
  (SHA-256 7343af24…).
- **Reproduzierbarkeit:** Der Nachbau ohne Korrektur ist identisch mit dem c3-Lauf (größte Abweichung 0). Der
  Prüfsummen-Test der Prognose V1 bleibt grün; der eingefrorene Code ist nicht berührt.

## Vergleichslauf Nachbau (Kurzfassung, Einzelheiten im Vergleichsbericht)

| | c3 | mit Korrektur 1 |
| --- | --- | --- |
| Annualisierte Rendite Nachbau 01.10.2016–31.12.2024 | 15,0438 % | 15,0505 % (+0,0067 Pp. p.a.) |
| Abweichung annualisiert gegen S&P 500 TR | +0,141 Pp. | +0,148 Pp. |
| Korrelation / größte Jahresabweichung | 0,99975 / 0,41 Pp. | 0,99975 / 0,41 Pp. |
| Gegenprobe | bestanden | bestanden (nur Information) |

Wirkung je Indextag (Gewicht × Renditeänderung):

| Fall | Gewicht | Wirkung |
| --- | --- | --- |
| RTX | 0,357 % | +0,046 Pp. |
| DD | 0,308 % | −0,023 Pp. |
| BIIB | 0,345 % | +0,028 Pp. |
| K | 0,046 % | −0,003 Pp. |

## Grenzfälle (nachgerechnet, nicht korrigiert)

| Fall | Beleg | Verhältnis | Handrechnung R_soll | R_reihe | Differenz | Faktor Yahoo / aus Ex-Schluss | Einordnung |
| --- | --- | --- | --- | --- | --- | --- | --- |
| WYN 01.06.2018 | 8-K 04.06.2018, 0001104659-18-037818 | 1 WH | (48,71 + 61,40) / 108,44 − 1 = +1,54 % | −0,50 % | −2,04 Pp. | 2,215 / 2,261 (−2,0 %) | im Rahmen der Methode, kein Befund |
| T 11.04.2022 | 8-K 11.04.2022, 0001193125-22-101751: 0,241917 WBD je Spinco-Aktie, eine Spinco-Aktie je AT&T-Aktie | 0,241917 WBD | (19,63 + 0,241917 · 24,78) / 24,14 − 1 = +6,15 % | +7,66 % | +1,51 Pp. | 1,324 / 1,305 (+1,4 %) | im Rahmen der Methode, kein Befund |
| FBHS 15.12.2022 | 8-K 22.11.2022, 0000950170-22-025618 | 1 MBC | (57,62 + 7,70) / 61,90 − 1 = +5,53 % | +8,91 % | +3,39 Pp. | 1,170 / 1,134 (+3,2 %) | **knapp über der S6-Toleranz (3 %)**; Kandidat für Version 2 der Korrekturschicht, Entscheidung Jakob |

Bei T ist die Spinco-Stufe (eine Spinco-Aktie je AT&T-Aktie) aus dem Ablauf der Transaktion übernommen. Im Beleg steht
nur das Umtauschverhältnis Spinco → WBD.

## Nur vorgemerkt (Entscheidung Jakob)

- **Als Dividende gebucht:** JCI 31.10.2016 (Yahoo); XRX 03.01.2017, VAR 30.01.2017 und TGNA 01.06.2017 (Tiingo).
  Die Gesamtrendite stimmt, nur der Schlusskurs ist falsch. Version 2 der Prognose rechnet Kursmerkmale aus einer selbst
  bereinigten Reihe statt aus dem Rohschlusskurs (PROGNOSE.md, Nachtrag (4)).
- Die bestätigten Fälle kommen erst nach Jakobs Prüfung in `config/prognose_vorwaerts.yaml`. Sie betreffen ohnehin nur
  Labels ab 2027.
