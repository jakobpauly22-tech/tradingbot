# IP / DS Smith: Handrechnung und Belege (S8-Rest, 22.12.2026)

**Zur Einordnung durch Jakob. Nichts eingetragen, kein `geprueft: true`.** IP ist durch den Filter ausgeschlossen und in keinem Buch.

## Belege

| Angabe | Wert | Beleg |
| --- | --- | --- |
| Verhältnis | 0,36 DS-Smith-ADS je IP-Aktie (1 ADS = 5 Stammaktien) | 8-K vom 23.11.2026, Accession 0001628280-26-075360 |
| Stichtag, Verteilung | 03.12.2026 (17:00 New York), 07.12.2026 (00:01 New York) | dieselbe 8-K |
| Vollzug | rund 80,1 % der DS-Smith-Aktien verteilt | 8-K vom 11.12.2026, Accession 0001628280-26-078650 |
| Handel bis zur Verteilung | IP mit Anspruch („due bills“) „from and after the record date through the distribution date“, kein Handel ex und kein Handel der Tochter per Erscheinen | 8-K vom 25.11.2026, Accession 0001628280-26-075971 |

Unbereinigte Kurse in USD, Yahoo und Tiingo `close` stimmen überein. Der IP-Schluss vom 04.12. stand im Betriebs-Cache schon
am 07.12. genauso, vor dem Yahoo-Ereignis; er ist also nicht nachträglich bereinigt.

| Tag | IP Eröffnung | IP Schluss | SMDS Eröffnung | SMDS Schluss | SPY Schluss |
| --- | --- | --- | --- | --- | --- |
| 04.12.2026 | 32,57 | 32,73 | – | – | 728,08 |
| 07.12.2026 | 31,98 | 32,05 | 9,62 | 8,74 | 721,14 |
| 08.12.2026 | 32,00 | 30,75 | 9,09 | 9,25 | 724,36 |

## Rechnung

- **Kursfaktor nach unserer Methode (Schluss am Ex-Tag):** (32,05 + 0,36 × 8,74) / 32,05 = 35,1964 / 32,05 = **1,0982**.
- **Yahoo-Faktor 1,118:** 32,73 / (32,73 − 0,36 × 9,62) = 32,73 / 29,2668 = 1,1183. Yahoo rechnet also mit dem Vortagesschluss
  und der ersten Eröffnung der Tochter. Unser Faktor liegt 1,8 % darunter, innerhalb der 3 % aus S6.
- **Verhältnis und Tochterkurs sind damit belegt.**

## Was nicht passt

Der Rückgang der Mutter passt nicht zum abgegebenen Wert:

- Abgegeben: 0,36 × 8,74 = 3,15 USD, also 9,6 % des Vortagesschlusses. Markt (SPY) −0,95 %.
- Erwarteter IP-Schluss: 32,73 × (1 − 0,0095) − 3,15 = **29,27 USD**. Tatsächlich 32,05 USD.
- Mutter plus Tochter stiegen zusammen um 7,5 %, gegen den Markt um **+8,5 Prozentpunkte**. IP verlor für sich nur 2,1 %.
- Mit dem 08.12. als Ex-Tag passt es auch nicht: erwartet 32,05 × 1,0045 − 0,36 × 9,25 = 28,86, tatsächlich 30,75.
- Eine Zeitungsmeldung vom 07.12. (financial-news.co.uk) nennt −10,04 % auf 30,135 USD im Handelsverlauf. Das ergäbe einen
  Vortagesschluss von 33,50, den weder Yahoo noch Tiingo zeigt.

**Mögliche Erklärungen, keine belegt:** echter Kurssprung der Mutter am ersten Tag; Handel mit Anspruch noch am 07.12. (Wortlaut der
8-K vom 25.11.); falscher Schlusskurs in beiden Quellen.

## Vorschlag

Das Ereignis (Tochter, Verhältnis, Tag) ist belegt, der Kursfaktor noch nicht. Deshalb IP vorerst **nicht** als geprüft eintragen,
sondern vermerken. Nötig wäre ein Beleg für den IP-Schluss vom 04. und 07.12. und für den Ex-Tag aus einer dritten Quelle (NYSE oder IBKR).
