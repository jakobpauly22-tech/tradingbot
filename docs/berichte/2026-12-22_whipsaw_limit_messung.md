# Messung Whipsaw, Fehlausbruch und Limits im Quartals-Review (22.12.2026)

Plan und Entscheidungen (c) N = 20 Handelstage und (d) beide Arten getrennt, freigegeben von Jakob am 22.12.2026.
Festlegungen vor der ersten Auswertung: `docs/BETRIEB.md`, Quartals-Review, **Nachtrag 22.12.2026** (W1–W3, L1, L2).
Nur Messung: keine Regeländerung, keine Ampel, keine Schwelle, kein Kriterium.

## Umsetzung

- `betrieb/ausfuehrung_messung.py`: Orders aus dem Journal (Teilausführungen zusammengefasst) und aus `trades.csv` der
  Referenzläufe; Fälle Whipsaw (Ausstieg → Wiedereinstieg) und Fehlausbruch (Einstieg → Ausstieg), je ≤ 20 Handelstage;
  Kosten Gebühren + implizit (Ausführung gegen Eröffnung) + verpasste bzw. − realisierte Rendite (zur Eröffnung);
  Limit-Käufe (Ausführungsquote, Abstand zum Limit, genutzter Puffer, Eröffnung über Limit, Tief/Schluss bei Verfall);
  Abweichung gegen Eröffnung nach Gültigkeit (DAY/OPG).
- `betrieb/quartalsreview.py`: Abschnitt „Ausführung und Whipsaw (nur Information)“ mit Kennzahlen je Buch (Zeitraum
  und seit Messbeginn), Liste aller Fälle und der verfallenen Käufe; Zeilen in `kennzahlen.csv`. Whipsaw und Fehlausbruch
  nur für crossover und momentum, Limits und Gültigkeit für alle Bücher. Bestehende Abschnitte Q2–Q5 unverändert.
- Quellen: Journal, Betriebs-Kurscache, Referenzläufe aus Q4. Kein Flex-Abruf, kein Gateway, kein Netz.

## Festlegungen aus der Umsetzung (bitte prüfen)

1. Eine Runde kann **zugleich** Fehlausbruch und Teil eines Whipsaw sein (IUSA crossover: Einstieg 04.11., Ausstieg 25.11.
   = Fehlausbruch; Wiedereinstieg 02.12. = Whipsaw). Beide Arten werden getrennt gezählt, die Kosten also nicht addiert.
2. Kosten in bp beziehen sich auf den Kurswert des Wiedereinstiegs (Whipsaw) bzw. der Käufe der Runde (Fehlausbruch).
3. Gesendete Käufe = ausgeführt, verfallen, abgelehnt; Veto-Vorschläge zählen nur in „Käufe mit Limit“.
4. Gültigkeitstag eines verfallenen Kaufs = erster Handelstag nach dem Signaltag an der Heimatbörse (Xetra bzw. NYSE).
5. Der Vermerk „zu wenige Fälle“ steht bei allen Backtest-Zeilen, solange seit Messbeginn weniger als 10 Fälle vorliegen.

## Tests

`tests/betrieb/test_ausfuehrung_messung.py` (13 Tests): Handelstage über Weihnachten, Grenze 20/21 Handelstage,
Teilverkauf und anderes Buch zählen nicht, Kosten-Handrechnungen (Whipsaw 56 € = 666,67 bp; ohne Eröffnung;
Fehlausbruch mit Aufstockung 104 €), offene Beobachtungen, Teilausführungen, Backtest-Trades, Limit-Käufe und
Gültigkeit, Review mit künstlichem Journal (Handrechnung IUSA 25.11./02.12.), Abschnitt und CSV, Buch ohne Whipsaw.

## Probe (Kopie des Journals, Quartalsende simuliert am 18.12.2026, Probe-Schicht, ohne Gateway)

Betriebsdateien vor und nach der Probe byteweise gleich (SHA-256). Review 2,0 s.

| Buch | Whipsaw (je Ausstieg) | Kosten Whipsaw | Fehlausbruch (je Einstieg) | Kosten Fehlausbruch | Backtest Whipsaw / Fehlausbruch |
| --- | --- | --- | --- | --- | --- |
| crossover | 4 von 8 (50 %) | 172,13 € (Gebühren 26,25, implizit 40,02, verpasst 105,85), Ø 419 bp | 8 von 11 (73 %) | 441,98 €, Ø 405 bp | 26 % / 50 % je Ausstieg bzw. Einstieg |
| momentum | 4 von 6 (67 %) | 170,91 € (27,00 / 16,66 / 127,25), Ø 300 bp | 6 von 9 (67 %) | 544,51 €, Ø 490 bp | 46 % / 44 % |

Perzentil der Fallzahl unter 48 Rumpf-Fenstern des Referenzlaufs: crossover 100 % (Whipsaw und Fehlausbruch),
momentum 98 % bzw. 100 %; mit dem Vermerk „zu wenige Fälle“ (4 bzw. 6–8 Fälle seit Messbeginn). Der Referenzlauf
rechnet mit 1.250 €; Gebühren in bp sind nur bedingt vergleichbar.

Die von Jakob genannten Fälle: IUSA 25.11./02.12. (crossover 5 Handelstage, 99,28 €, davon verpasst 74,95 €; momentum
ebenso, 99,13 €). IUSA/EUNN 16.12./18.12.: Kauf am 18.12. gesendet, beim simulierten Stichtag noch nicht ausgeführt
(„offen“); er wird im Review Q4/2026 mit der Ausführung gezählt.

| Buch | Käufe mit Limit | gesendet | Ausführungsquote | Abstand Limit ↔ Ausführung | genutzter Puffer | Eröffnung über Limit | verfallen |
| --- | --- | --- | --- | --- | --- | --- | --- |
| real | 1 | 1 | 100 % | 227 bp | −31 bp | 0 | 0 |
| fundamental_a | 11 | 11 | 82 % | 151 bp | 48 bp | 0 | 1 |
| fundamental_b | 19 | 19 | 32 % | 102 bp | 98 bp | 4 | 13 |
| crossover | 15 | 12 | 92 % | 170 bp | 30 bp | 0 | 0 (2 unterwegs) |
| momentum | 15 | 11 | 82 % | 118 bp | 81 bp | 3 | 2 (Tief Ø +122 bp über Limit) |
| regime | 1 | 1 | 100 % | 268 bp | −74 bp | 0 | 0 |

Auffällig (nur Information): fundamental_b mit 13 verfallenen Käufen; dort lag das Tagestief im Mittel 558 bp unter dem
Limit, das Limit wäre im Tagesverlauf also erreichbar gewesen. Geprüft im Journal (22.12.2026): Alle 13 sind Käufe von P,
alle als Eröffnungsorder (OPG), Signaltage 11.11. bis 02.12.2026, also vor der Umstellung auf Tagesorder am 03.12.
(Diagnose P, `docs/BETRIEB.md`). Die erste Tagesorder für P (Signaltag 07.12.) wurde ausgeführt. Nicht mitgezählt sind
sechs verfallene Käufe mit Signaltag 06.11. (P, WST, BBY, WMB, J, JBHT), weil sie vor dem Messbeginn 09.11. liegen. Keine
Regeländerung; Besprechung frühestens nach dem Review Q2/2027.
