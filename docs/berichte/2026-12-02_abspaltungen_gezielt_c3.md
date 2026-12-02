# c3 Schritt 8 b): gezielte Prüfung der neuen Fälle (Zusatzregel c1)

> Lauf mit `tools/pruefe_abspaltungen_gezielt.py` (Funktionen und Methode unverändert), aufgerufen über einen kleinen
> Wrapper, der nur die Fälle übergibt, die in der Obergrenze am Bestand des Neulaufs
> (`docs/berichte/2026-12-02_abspaltungen_obergrenze_c3.md`) neu sind gegenüber der Prüfung vom 15.11.2026
> (`docs/berichte/2026-11-15_abspaltungen_gezielt.md`, 128 Fälle): 8 Kandidatentage in Backtest A (CTXS 02.–08.02.2018,
> RTN 30.07.–23.08.2019), im Index-Nachbau keiner (126 statt 127 Ereignisse, XEC 03.–23.03.2020 fällt weg).

## Einschätzung je Fall (Claude, 02.12.2026) – zur Prüfung durch Jakob, nichts korrigiert

**Ergebnis: In keinem der drei neuen Fälle belegt ein Hauptdokument eines 8-K oder eine Pressemitteilung eine Abspaltung
des Titels selbst.**

| Fall | Fundstelle | Einschätzung |
| --- | --- | --- |
| CTXS 05.–08.02.2018 | 3 8-K im Fenster, kein Suchwort | Marktkorrektur Anfang Februar 2018 (S&P 500 TR im Fenster −6,5 %, Titel −8,3 %). Die einzige Abspaltung von Citrix (GoTo an LogMeIn, 31.01.2017) liegt ein Jahr früher. Keine Abspaltung. |
| RTN 31.07.–01.08.2019 und 23.08.2019 | EX-99.1 zum 8-K vom 25.07.2019 (Quartalszahlen) | Risikohinweis zu den Abspaltungen von Otis und Carrier durch **UTC**, nicht durch Raytheon (wie in c1 b) für 2020). Rückgänge mit dem Markt (−2,0 % bzw. −2,6 % im Fenster). Keine Abspaltung. |

Damit bleibt das Ergebnis von c1 b): außer CSC 2015 (korrigiert, vor den Messzeiträumen) keine Abspaltung mit fehlendem
Wert. Die Obergrenze verfehlt die Schwelle wie am 15.11.2026 aus denselben Gründen (Marktwellen 2020 und 2018 als
Scheinverlust gezählt).

## Ausgabe des Werkzeugs


Erstellt 02.12.2026 11:04 mit `tools/pruefe_abspaltungen_gezielt.py`. Methode vor der Rechnung festgehalten (docs/FUNDAMENTAL.md, „Teil c1: Methodenwechsel nach dem dritten Lauf“, Jakob 15.11.2026). Nichts wurde korrigiert.

Fälle: 3 Ereignisse (3 mit Bestand in Backtest A, 0 im Index-Nachbau ≤ −15 %). Mit Suchwort im Hauptdokument eines 8-K oder in einer Pressemitteilung (EX-99): 2; ohne: 1.

## Übersicht

| Ticker (CIK) | Ereignis | Liste | A | Index | Titel im Fenster | S&P 500 TR im Fenster | 8-K im Fenster | Suchwort in Hauptdokument/Pressemitteilung |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CTXS (877890) | 2018-02-05 bis 2018-02-08 | treffer | ja |  | -8.3% | -6.5% | 3 | keins |
| RTN (1047122) | 2019-07-31 bis 2019-08-01 | treffer | ja |  | -3.5% | -2.0% | 1 | 1 |
| RTN (1047122) | 2019-08-23 | treffer | ja |  | -3.4% | -2.6% | 1 | 1 |

## Fundstellen im Hauptdokument oder in Pressemitteilungen

### RTN (1047122) 2019-07-31 bis 2019-08-01

- 8-K 2019-07-25 (0001047122-19-000171, Items 2.02,9.01), EX-99.1, „spin-off“: „…llenges in the development, production, delivery, support, performance and realization of the anticipated benefits (including our expected returns under customer contracts) of advanced technologies and new products and services; (3) the scope, nature, impact or timing of the proposed merger and the spin-offs by UTC of its Otis and Carrier businesses into separate companies (the separation transactions) and other merger, acquisition and divestiture 6 activity, including among other things the integration of or with other businesses and realization of synergies and opportunities for growth and innovatio…“

### RTN (1047122) 2019-08-23

- 8-K 2019-07-25 (0001047122-19-000171, Items 2.02,9.01), EX-99.1, „spin-off“: „…llenges in the development, production, delivery, support, performance and realization of the anticipated benefits (including our expected returns under customer contracts) of advanced technologies and new products and services; (3) the scope, nature, impact or timing of the proposed merger and the spin-offs by UTC of its Otis and Carrier businesses into separate companies (the separation transactions) and other merger, acquisition and divestiture 6 activity, including among other things the integration of or with other businesses and realization of synergies and opportunities for growth and innovatio…“

## Abruffehler (0)

