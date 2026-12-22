# Alpha Vantage: erster Vergleich mit Yahoo (22.12.2026)

Probe-Schicht, 12 Abrufe, kein Gateway, nichts eingetragen. Aufruf `tools/alphavantage_gegenprobe.py --woche --probe`.

- **Vergleich:** 12 Titel, 1188 gemeinsame Schlusskurse. **2 weichen ab** (Grenze 0,05 %): IUSA am 18.12. (66,53 gegen 67,976, −2,13 %)
  und 4GLD am 18.12. (110,40 gegen 109,80, +0,55 %).
- **Regel „fortgeschrieben“:** Sie erkennt beide. Insgesamt schlägt sie bei 6 Kerzen an; die übrigen 4 stimmen mit Yahoo überein. Ein
  Verdacht heißt also nicht, dass der Kurs falsch ist, sperrt aber den Nachtrag.
- **21.12.2026:** Alpha Vantage hat den Tag für alle 12 Titel, bei Yahoo fehlt er. Alle 12 wären eintragbar. Yahoo hat für den Tag im
  Betriebs-Cache keine Eröffnung, kein Hoch und kein Tief vermerkt, die Spanne ließ sich deshalb nicht gegenprüfen.

| Titel | Schluss 21.12. | gegen Yahoo 18.12. |
| --- | --- | --- |
| SPYI | 11,674 | +0,26 % |
| IUSA | 68,236 | +0,38 % |
| EUNK | 105,68 | +0,61 % |
| EUNN | 72,34 | +0,10 % |
| SXR1 | 210,85 | +0,52 % |
| EUNM | 52,338 | +0,08 % |
| EUNH | 107,17 | −0,11 % |
| EUN5 | 117,725 | −0,09 % |
| IBCI | 233,90 | +0,03 % |
| IUSM | 153,915 | −0,36 % |
| IUSP | 40,609 | +0,23 % |
| 4GLD | 108,96 | −0,77 % |

**Offen:** ob der Schluss abends vorliegt (die tägliche Messung zeigt es), Nutzungsbedingungen, Unabhängigkeit von Yahoo.
