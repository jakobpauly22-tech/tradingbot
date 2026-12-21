# Prognose-Engine: gewerteter Walk-forward-Lauf (21.12.2026)

Variante: Prognose V1: Logit auf sechs Rängen, wachsendes Fenster (Festlegungen 15.12. und 21.12.2026). Ablage `daten/prognose/20261221T102210_walkforward`, Git 6db9873, Phase-1-Eingang `daten/prognose/20261221T095357_phase1`. Ein Lauf, nichts nachjustiert; Tresor zu (Daten bis 31.12.2024).

## Urteil (Kriterien 2.8, eingefroren)

| Kriterium | Wert | Vergleich | Ergebnis |
| --- | --- | --- | --- |
| (a) Log-Loss < Grundrate | 0,6960 | 0,6931 | **verfehlt** |
| (a) Log-Loss < kalibrierte Kombination k | 0,6960 | 0,6938 | **verfehlt** |
| (a) Kalibrierung: größte Abweichung ≤ 5 Pp. | 8,21 Pp. | 5 Pp. | **verfehlt** |
| (b) Hälfte 1: Top 20 nach p > Vergleichsportfolio (p.a.) | 4,40 % | 12,42 % | **verfehlt** |
| (b) Hälfte 2: Top 20 nach p > Vergleichsportfolio (p.a.) | 2,40 % | 14,51 % | **verfehlt** |
| (c) Top 20 nach p ≥ S&P 500 ohne Finanzwerte (EUR, p.a.) | 3,36 % | 16,43 % | **verfehlt** |

**Gesamt: (a) **verfehlt**, (b) **verfehlt**, (c) **verfehlt** → nicht bestanden: nur Bericht, kein Schattenbuch, kein Umbau auf denselben Daten (2.8).**

## Prüfmaße (außerhalb der Stichprobe)

| Teil | Prognose | n | Log-Loss | Brier | IC Mittel | IC t | IC > 0 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| gesamt | p_modell | 8807 | 0,6960 | 0,2514 | -0,0441 | -1,13 | 40,00 % |
| gesamt | p_grundrate | 8807 | 0,6931 | 0,2500 | nan | nan | 0,00 % |
| gesamt | p_kombination | 8807 | 0,6938 | 0,2503 | -0,0045 | -0,16 | 60,00 % |
| gesamt | p_qualitaet | 8807 | 0,6934 | 0,2501 | 0,0105 | 0,71 | 44,00 % |
| gesamt | p_bewertung | 8807 | 0,6933 | 0,2501 | 0,0058 | 0,26 | 48,00 % |
| gesamt | p_gesamtscore_a | 8807 | 0,6934 | 0,2501 | -0,0002 | -0,01 | 60,00 % |
| gesamt | p_momentum_12_1 | 8807 | 0,6937 | 0,2503 | -0,0488 | -1,33 | 28,00 % |
| gesamt | p_crossover_abstand | 8807 | 0,6935 | 0,2502 | 0,0112 | 0,32 | 60,00 % |
| haelfte_1 | p_modell | 4210 | 0,6973 | 0,2521 | -0,0705 | -0,91 | 41,67 % |
| haelfte_1 | p_grundrate | 4210 | 0,6931 | 0,2500 | nan | nan | 0,00 % |
| haelfte_1 | p_kombination | 4210 | 0,6945 | 0,2507 | -0,0366 | -0,89 | 58,33 % |
| haelfte_1 | p_qualitaet | 4210 | 0,6936 | 0,2502 | -0,0001 | -0,01 | 41,67 % |
| haelfte_1 | p_bewertung | 4210 | 0,6933 | 0,2501 | 0,0042 | 0,11 | 50,00 % |
| haelfte_1 | p_gesamtscore_a | 4210 | 0,6936 | 0,2502 | -0,0201 | -0,58 | 58,33 % |
| haelfte_1 | p_momentum_12_1 | 4210 | 0,6937 | 0,2503 | -0,0699 | -1,17 | 33,33 % |
| haelfte_1 | p_crossover_abstand | 4210 | 0,6942 | 0,2505 | -0,0190 | -0,34 | 58,33 % |
| haelfte_2 | p_modell | 4597 | 0,6948 | 0,2508 | -0,0197 | -0,75 | 38,46 % |
| haelfte_2 | p_grundrate | 4597 | 0,6931 | 0,2500 | nan | nan | 0,00 % |
| haelfte_2 | p_kombination | 4597 | 0,6930 | 0,2500 | 0,0251 | 0,63 | 61,54 % |
| haelfte_2 | p_qualitaet | 4597 | 0,6932 | 0,2500 | 0,0203 | 0,95 | 46,15 % |
| haelfte_2 | p_bewertung | 4597 | 0,6932 | 0,2500 | 0,0073 | 0,29 | 46,15 % |
| haelfte_2 | p_gesamtscore_a | 4597 | 0,6933 | 0,2501 | 0,0182 | 0,84 | 61,54 % |
| haelfte_2 | p_momentum_12_1 | 4597 | 0,6937 | 0,2503 | -0,0294 | -0,65 | 23,08 % |
| haelfte_2 | p_crossover_abstand | 4597 | 0,6929 | 0,2499 | 0,0390 | 0,88 | 61,54 % |

## Kalibrierung (10 Klassen gleicher Besetzung)

| Klasse | n | p Modell | y beobachtet | Abweichung Pp. | p k | y (k) | Abw. k |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 881 | 0,4556 | 0,5165 | 6,09 | 0,4825 | 0,5051 | 2,26 |
| 2 | 881 | 0,4755 | 0,5165 | 4,10 | 0,4949 | 0,4824 | -1,25 |
| 3 | 881 | 0,4842 | 0,5301 | 4,59 | 0,4974 | 0,4972 | -0,02 |
| 4 | 881 | 0,4905 | 0,4790 | -1,15 | 0,4985 | 0,5301 | 3,15 |
| 5 | 881 | 0,4963 | 0,5210 | 2,47 | 0,4991 | 0,5085 | 0,94 |
| 6 | 881 | 0,5022 | 0,5096 | 0,74 | 0,4994 | 0,5085 | 0,91 |
| 7 | 881 | 0,5079 | 0,5289 | 2,10 | 0,5001 | 0,4994 | -0,07 |
| 8 | 880 | 0,5149 | 0,4568 | -5,81 | 0,5014 | 0,4932 | -0,82 |
| 9 | 880 | 0,5240 | 0,4716 | -5,24 | 0,5038 | 0,4966 | -0,73 |
| 10 | 880 | 0,5423 | 0,4602 | -8,21 | 0,5163 | 0,4693 | -4,70 |

## Portfolios (10.000 €, Regeln von Buch A)

| Reihe | p.a. ganz | p.a. Hälfte 1 | p.a. Hälfte 2 |
| --- | --- | --- | --- |
| Top 20 nach p, nach Kosten, vor Steuern | 3,36 % | 4,40 % | 2,40 % |
| Vergleichsportfolio (Top 20 nach k), nach Kosten, vor Steuern | 13,50 % | 12,42 % | 14,51 % |
| Top 20 nach p, nach laufenden Steuern (Information) | 2,92 % | 4,03 % | 1,89 % |
| Vergleichsportfolio, nach laufenden Steuern (Information) | 11,18 % | 12,39 % | 10,07 % |
| S&P 500 ohne Finanzwerte (EUR) | 16,43 % | 16,55 % | 16,32 % |
| Kontrollportfolio Buch A (Information, ohne Kosten) | 12,78 % | 14,73 % | 11,00 % |
| MSCI ACWI IMI (SPYI.DE, Information) | 10,86 % | 11,09 % | 10,64 % |

Hälftengrenze: Schluss des Ausführungstags 04.10.2021 (Stichtag 01.10.2021). Trades: Top 20 596, Vergleich 458.

## Diagnosen (ohne Erfolgskriterium, gezählt in varianten.csv)

- Top-minus-Flop-Quintil Modell p: vor Kosten verkettet -53,73 %, nach Kosten -53,71 %, Mittel je Quartal -2,50 %.
- Top-minus-Flop-Quintil Kombination k: vor Kosten verkettet -3,48 %, nach Kosten -3,72 %, Mittel je Quartal 0,04 %.
- Tilt p: gesamt 85,13 % gegen Gleichgewichtung 90,59 % (Hälfte 1 48,97 % / 52,43 %, Hälfte 2 24,27 % / 25,03 %); aktiver Anteil im Mittel 12,54 %.
- Tilt k: gesamt 91,93 % gegen Gleichgewichtung 90,59 % (Hälfte 1 50,21 % / 52,43 %, Hälfte 2 27,77 % / 25,03 %); aktiver Anteil im Mittel 12,54 %.
- Tilt p − Tilt k gesamt: -3,55 % (relativ).
- Rang-IC des Modells bei Regime risiko_aus = False: Mittel -0,0317 über 18 Stichtage.
- Rang-IC des Modells bei Regime risiko_aus = True: Mittel -0,0759 über 7 Stichtage.

## Schätzungen

Modell je Prüf-Stichtag: Datei `schaetzungen.parquet`. Vorwärtsmodell (alle Labels bis 31.12.2024, 33 Stichtage): β = konstante -0,1671, qualitaet 0,0673, bewertung 0,0491, momentum_12_1 -0,2620, crossover_abstand 0,2919, groesse 0,0936, volatilitaet 0,0877.

Determinismus: Walk-forward zweimal gerechnet, Prüfsummen gleich.

Letzte Walk-forward-Schätzung (01.10.2024): konstante -0,1967 (SE 0,0887), qualitaet 0,0558 (SE 0,0670), bewertung 0,0433 (SE 0,0691), momentum_12_1 -0,2526 (SE 0,1008), crossover_abstand 0,2723 (SE 0,0996), groesse 0,1357 (SE 0,0725), volatilitaet 0,1325 (SE 0,0704).

## Einordnung (Claude, 21.12.2026; nach dem Lauf, ohne Änderung an Modell, Daten oder Kriterien)

- **Ablauf nach Jakobs Regel:** Vorhersagen und Schätzungen wurden vor dem Lauf mit den eingefrorenen Funktionen
  gerechnet und abgelegt (`daten/prognose/20261221T102132_walkforward_vorab`, Inhalt-SHA-256 der Vorhersagen
  f2b455933b3eb4be…, der Schätzungen 525bb20223a32bc0…). Der gewertete Lauf (`--gewertet`, Git 6db9873, unverändertes
  Werkzeug) liefert inhaltlich identische Tabellen. Bericht und Ablage liefen fehlerfrei; es war keine Reparatur und
  kein Nachtrag nötig.
- **Urteil nach 2.8:** (a), (b) und (c) sind verfehlt, jeweils deutlich und in beiden Hälften. Damit gibt es nur diesen
  Bericht: kein Schattenbuch „prognose“, kein Umbau auf denselben Daten. Phase 1b (Vorwärtsprotokoll ab 04.01.2027)
  läuft nach 2.8 trotzdem, mit dem eingefrorenen Vorwärtsmodell (`vorwaertsmodell.json` in der Ablage, SHA-256 im
  Manifest).
- **Warum das Modell schlechter ist als die Grundrate** (Plausibilitätsprüfung, nur lesend; Prüfung auf Vorzeichenfehler
  ohne Befund):
  - Die Ränge von Momentum und Crossover korrelieren je Stichtag im Mittel mit 0,74. Das Modell setzt in 24 von
    25 Schätzungen Momentum negativ und Crossover positiv. Es wettet also auf die Differenz „Crossover minus Momentum“,
    dazu leicht auf hohe Volatilität und Größe. Im Training passte das, außerhalb der Stichprobe nicht: Der Rang-IC des
    Modells liegt bei −0,044 (t = −1,13).
  - Einzeln liegt jeder Rang außerhalb der Stichprobe nahe null, mit einem Rang-IC zwischen −0,013 und +0,012.
    Kein Merkmal trägt allein ein verwertbares Signal. Das Modell verstärkt vor allem Rauschen.
  - Die Top 20 nach p erzielen im Mittel 1,54 % je Quartal (brutto, gleich gewichtet, ohne Puffer), das ganze Universum
    3,20 %. Das passt zum Portfolio (3,36 % p.a. gegen 16,43 % beim Index) und zum Top-minus-Flop-Quintil
    (−2,50 % je Quartal).
  - Top-minus-Flop für p ist nach Kosten minimal besser als vor Kosten (−53,71 % gegen −53,73 %). Das ist kein
    Fehler: Abgezogen werden die Kosten beider Beine, und das Flop-Quintil schichtet mehr um.
- **Zur Information, ohne Wertung:** Das Vergleichsportfolio nach k (13,50 % p.a.) liegt über dem Kontrollportfolio von
  Buch A (12,78 %) und unter dem S&P 500 ohne Finanzwerte (16,43 %). k war keine gewertete Variante; daraus folgt auf
  diesen Daten nichts (2.8: kein Umbau auf denselben Daten). Der Tilt nach k liegt über der Gleichgewichtung (91,93 %
  gegen 90,59 % verkettet), der Tilt nach p darunter (85,13 %), beide bei rund 12,5 % aktivem Anteil wie erwartet.
- **Tresor:** bleibt zu. Daten nur bis 31.12.2024.

## Nachtrag 21.12.2026: Gleichgewichtung des Modell-Universums (nur Information)

Festgelegt in `docs/PROGNOSE.md`, Nachtrag 21.12.2026 (2), V3. Kennzahlen, Kriterien und Urteil oben bleiben
unverändert. Rechenweg `prognose/gleichgewicht.py`: je Stichtag das Mittel der Label-Faktoren aller Titel mit Label
(Eröffnung bis Eröffnung, Dividenden reinvestiert, USD, vor Kosten), verkettet; 8.807 Beobachtungen auf 25 Stichtagen aus
`vorhersagen.parquet` des Laufs.

| Teil | Zeitraum | verkettet | p.a. |
| --- | --- | --- | --- |
| ganz | 02.10.2018–31.12.2024 | 90,59 % | 10,87 % |
| Hälfte 1 | 02.10.2018–04.10.2021 | 52,43 % | 15,05 % |
| Hälfte 2 | 04.10.2021–31.12.2024 | 25,03 % | 7,13 % |

Die verketteten Werte stimmen mit der Gleichgewichtung der Tilt-Diagnose oben überein (90,59 %, 52,43 %, 25,03 %).
Anders als die Portfolios (EUR, nach Kosten, Regeln von Buch A) ist das eine USD-Rechnung vor Kosten; die Zahlen sind
deshalb nicht direkt mit den Zeilen der Portfolio-Tabelle vergleichbar.
