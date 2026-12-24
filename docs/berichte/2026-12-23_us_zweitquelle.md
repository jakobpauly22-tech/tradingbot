# Zweite Quelle für US-Schlusskurse im Betrieb: Befund und Plan (23.12.2026)

Auftrag Jakob 23.12.2026: zuerst nur Befund und Plan. **Danach freigegeben und gebaut, siehe „Umsetzung“ am Ende.** Betrifft die 34 gehaltenen US-Titel der Fundamental-Bücher.

## Befund

**Yahoo**
- Am 23.12. um 14:23 und 14:28 Uhr fehlt der Schluss vom 22.12. bei allen 34 Titeln. Eröffnung, Hoch und Tief sind da.
- Der Tageslauf vom 22.12. lief um 22:10 Uhr, also vor 22:15 (16:15 New York), und hat den 22.12. deshalb gar nicht erwartet. Ob
  Yahoo den Schluss am Abend kurz hatte, ist nicht bekannt.

**Tiingo, Tageskurse** (Zwischenstand: 19 von 34 Titeln, der Rest wartet an der Stundengrenze)

| Zählung | Ergebnis |
| --- | --- |
| Schluss vom 22.12. vorhanden | 19 von 19 |
| Letzte 60 Handelstage bis 21.12. (28.09. bis 21.12.), fehlende Tage bei Tiingo | 0 von 1.140 |
| Schluss weicht über 0,005 % von Yahoo ab | 2 von 1.140, größte Abweichung 0,010 % |
| Schluss weicht über 0,05 % ab | 0 |

**Tiingo, Sammelabruf (IEX)**
- Ein Abruf liefert alle 34 Titel. Bei den 19 geprüften Titeln ist der Wert am Folgetag gleich dem Schluss der Tageskurse.
- Offen: ob der Wert schon kurz nach Börsenschluss dem amtlichen Schluss entspricht oder zunächst nur der letzte Handel an der Börse IEX ist.

**Uhrzeit der Verfügbarkeit**
- Rückwirkend nicht messbar, weil keine Quelle den Zeitpunkt der Veröffentlichung mitliefert.
- Laut Tiingo sind die meisten Tageskurse ab 17:30 New York da (23:30 deutscher Zeit), Korrekturen kommen bis 20:00 (02:00).
- Eine einmalige Messung läuft am 23.12. von 22:02 bis 00:47 Uhr alle 15 Minuten (Yahoo, Sammelabruf, Tageskurs an einem Titel). Ein
  Abend ist nur ein Anhaltspunkt.

## Was am 04.01.2027 auf dem Spiel steht (aus dem Code gelesen)

- Die Umschichtung rechnet nur, solange der 04.01. der letzte abgeschlossene NYSE-Tag ist: am 04.01. ab 22:15 Uhr bis zum 05.01. um
  22:15 Uhr. Danach gilt der 05.01., und der ist kein Quartalsstichtag. Einen Nachholweg gibt es nicht.
- Fehlt dann ein Schluss bei einem gehaltenen oder vorgeschlagenen Titel, macht das ganze Buch keine Vorschläge
  (`tageslauf.pruefen`). Das schützt vor falschen Kursen. Bleibt es dabei, entfällt die Umschichtung bis zum 01.04.2027.
- Für alle übrigen Titel der Rangliste rechnet die Bewertung mit dem letzten vorhandenen Schluss und meldet das nur.

## Plan nach dem Muster von `betrieb/xetra_nachtrag.py`

1. **Umfang:** nur gehaltene und vorgeschlagene US-Titel, bei denen der Schluss eines NYSE-Handelstags ab `kurse.luecken_ab` fehlt.
   Nie über vorhandene Werte.
2. **Quelle:** Tageskurse von Tiingo, je fehlendem Titel ein Abruf. Bei 34 Titeln passt das in die Stundengrenze (50), wenn sonst
   nichts Tiingo nutzt. Der Sammelabruf dient höchstens als Gegenprobe, bis geklärt ist, ab wann er den amtlichen Schluss zeigt.
3. **Prüfungen:** wie bei Xetra: Kerze stimmig, nicht fortgeschrieben, Eröffnung, Hoch und Tief passen auf 0,5 % zu Yahoo. Zusätzlich:
   Splits und Dividenden, die Tiingo für den Tag nennt, werden angezeigt; mit Split wird nicht eingetragen.
4. **Freigabe:** nur Jakob, je Tag, durch Eintippen. Vorher entsteht eine Sicherung der Kursdatei.
5. **Vermerk:** Quelle in der Kursdatei, im Protokoll und jeden Abend als eine Zeile im Tagesbericht. Yahoo gilt, sobald es liefert.
6. **Zeitpunkt:** nur für abgeschlossene Tage, also ab dem Folgetag. Damit ist auch die Korrekturzeit von Tiingo vorbei.
7. **Code:** gemeinsamer Kern mit dem Xetra-Nachtrag statt einer Kopie, dazu Quelle Tiingo und ein eigenes Werkzeug. Betroffen ist
   `src/tradingbot/betrieb/`, deshalb erst nach der Arbeit von Fenster 2.

**Ablauf für den 04.01.:** siehe „Umsetzung“, Freigabe am 05.01.

**Grenzen**
- Tiingo erlaubt 500 verschiedene Titel im Monat. Nach dem Kursabruf für Prognose Version 2 sind rund 430 verbraucht. Die 34 gehaltenen
  sind darin enthalten, für neue Kandidaten bleiben rund 65. Die ganze Rangliste (rund 500 Titel) lässt sich so nicht nachtragen.
- Fehlt der Schluss vom 04.01. bei allen US-Titeln, steht die Rangliste deshalb weiter auf dem Schluss vom Vortag. Das wäre im Bericht zu
  kennzeichnen; ob dann umgeschichtet werden soll, entscheidet Jakob.

## Empfehlung

**Vor dem 04.01. bauen.** Der Nutzen ist groß (sonst kann ein ganzes Quartal entfallen), das Muster ist erprobt, und ohne Freigabe ändert
sich nichts. Reicht die Zeit nicht für Bau, Test und eine Probe, ist der einfache Ersatz: am 04.01. nach 22:15 Uhr laufen lassen und bei
fehlenden Schlüssen am 05.01. vor 22:15 Uhr erneut, in der Hoffnung, dass Yahoo nachgeliefert hat. Am 22.12. hätte das bis 14:28 Uhr des
Folgetags nicht geholfen.

## Umsetzung (23.12.2026, nach Jakobs Freigabe)

Gebaut: `betrieb/us_nachtrag.py`, `tools/us_nachtragen.py`, gemeinsamer Kern mit Xetra in `betrieb/schluss_nachtrag.py`. Bedienung in
`docs/BETRIEB.md`, „Zweite Quelle für US-Titel“. Abweichung vom Plan: Abgefragt werden Bestand und Top 40 von A und B, weil die Vorschläge
eines gesperrten Buchs nicht feststehen. Am 22.12. sind das 51 Titel.

**Probe mit der echten Lücke vom 22.12.** (Kopie des Journals, eigene Schicht, kein Gateway, nichts echt eingetragen), 17:05 Uhr, alle 51 Titel:

| | vorher | nachher |
| --- | --- | --- |
| Fehlende Schlüsse bei den 34 gehaltenen Titeln | 34 | 0 |
| Befunde Fundamental A / B | 20 / 19 | 0 / 0 |

- Eintragbar waren alle 34 gehaltenen Titel. Die 17 übrigen sind Kandidaten aus den Top 40; Yahoo wird für sie erst am Umschichtungstag abgefragt,
  vorher lehnt das Werkzeug sie ab.
- Bei einer Probe um 14:43 Uhr (19 Titel) wurde BF-B abgelehnt: Tageshoch 27,70 gegen 27,50 bei Yahoo, 0,73 % statt höchstens 0,5 %. An 2.040
  früheren Titel-Tagen (34 Titel, 60 Handelstage) weichen Eröffnung, Hoch und Tief höchstens 0,024 % ab. Die Grenze ist nicht zu eng und bleibt.
- **Folge:** Ein einziger abgelehnter Titel sperrt weiter sein ganzes Buch, wenn er gehalten oder vorgeschlagen ist.

**Simulierter Umschichtungstag** (22.12. gilt in der Probe als Quartalsstichtag, alle US-Schlüsse fehlen):
- Ohne Nachtrag: 22 und 20 Befunde, keine Vorschläge. Mit Nachtrag: keine Befunde, 3 Vorschläge für A und 2 für B.
- Der erste Lauf stellt die Top 40 neu auf, danach sind es 66 statt 51 Titel. Das sind zwei Stundenfenster bei Tiingo.
- Nötig waren die 34 gehaltenen und ein neuer Titel (TEL). Fehlt genau so ein neuer Titel, bleibt das Buch gesperrt, deshalb alle 66 nachtragen.
- Die übrige Rangliste rechnet mit dem Schluss vom Vortag; der Tagesbericht nennt das.

**Befund: Yahoo beschriftet Werte des laufenden Tages mit dem Vortag.**
- Fehlt der Schluss des Vortags, liefert ein Abruf „bis zum Vortag“ ab der nächsten Börseneröffnung Eröffnung, Hoch, Tief und Umsatz von **heute**,
  beschriftet mit **gestern**. Gezeigt am 23.12. um 17:03 Uhr: Die Zeile „22.12.“ war gleich der Zeile „23.12.“ aus einem Abruf bis heute.
- Ein falscher Schluss entsteht dadurch nicht, das Feld bleibt leer.
- Im US-Nachtrag behoben: Yahoo-Werte, die nach der nächsten US-Eröffnung geholt wurden, zählen nicht als Gegenprobe; die Anzeige sagt das.
  Ohne die Korrektur wurden um 17 Uhr 31 richtige Werte abgelehnt. **Den Nachtrag deshalb möglichst vor 15:30 Uhr machen und vorher keinen
  Tageslauf nach 15:30 Uhr starten**, dann greift die Gegenprobe.
- **Nicht behoben, offen für Jakob: Stop nach einem Kauf.** `kursluecken.eroeffnung` nimmt bei fehlendem Schluss die Eröffnung aus diesem Vermerk.
  Bei IUSA und EUNN (crossover, gekauft am 21.12.) ist der Vermerk „21.12.“ gleich der Zeile vom 22.12.

| Titel | verwendete Eröffnung | Vergleich für den 21.12. | Stop heute | Stop mit Vergleichswert |
| --- | --- | --- | --- | --- |
| IUSA | 68,20 € | 68,34 € (Eröffnung laut Alpha Vantage) | 66,03 € | 66,17 € |
| EUNN | 72,68 € | 72,70 € (Ausführungskurs) | 70,41 € | 70,43 € |

- Vorschlag dafür: Vermerke nur speichern, wenn der Abruf vor der nächsten Eröffnung der Börse lag; sonst gilt wie bei fehlender Eröffnung vorläufig
  der Ausführungskurs. Dieselbe Regel für den Xetra-Nachtrag. Das ändert Stops, deshalb erst nach Freigabe.

**Beginnt die Grenze von 500 Titeln am Monatsersten neu?** Nicht belegt. Für die Bandbreite nennt Tiingo den Monatsersten (Mitternacht New York),
für die 500 Titel steht nirgends ein Neubeginn. Sicher zeigt es nur die Nutzungsanzeige im Tiingo-Konto am 01.01. Der eigene Zähler rechnet
vorsichtig 31 Tage rückwärts und steht nach dem Abruf für Version 2 bei etwa 430 bis 450.

**Option „ganze Rangliste am 05.01.“** (nicht gebaut), nur falls die 500 neu beginnen:

| Umfang | Titel | Dauer bei 50 je Stunde |
| --- | --- | --- |
| Bestand und Top 40 | 51 bis 66 | gut 1 Stunde |
| Rangliste ohne Finanzwerte | rund 397 | rund 8 Stunden |
| ganzer S&P 500 | rund 503 | rund 10 Stunden, über der Monatsgrenze |

Bei Start um 08:00 Uhr wäre die Rangliste gegen 16:00 Uhr vollständig, also rechtzeitig für den Lauf um 21:50 Uhr. Das Kontingent für Januar wäre
damit weitgehend verbraucht. Ein Sammelabruf wäre viel schneller, ist aber ungeprüft: Offen ist, ob jeder Titel darin zählt und ob sein
Wert der amtliche Schluss ist.

**Wie wirkt eine Freigabe am 05.01. während des US-Handels?**

| Order | Freigabe vor 22:00 Uhr | Freigabe ab 22:05 Uhr |
| --- | --- | --- |
| Verkäufe (Market, Tagesorder) | noch am 05.01. ausgeführt | Eröffnung 06.01. |
| Tausch EUR→USD | sofort | sofort nach Annahme |
| Käufe (Limit-On-Open) | Eröffnung 06.01.; ob IBKR sie während der Sitzung annimmt, ist nicht belegt | Eröffnung 06.01. |
| Käufe von P (Tagesorder) | gesperrt bis zum US-Schluss | Eröffnung 06.01. |

Verkauf und Kauf fielen also auf zwei Tage. **Empfehlung:** Tageslauf am 05.01. zwischen 21:50 und 22:10 Uhr starten, aber erst ab 22:05 Uhr
freigeben. Die Vorschläge bleiben bis 24 Uhr freigebbar, solange kein weiterer Tageslauf startet.

## Nachtrag 23.12.2026 (Abend): bestätigt, abgelehnt, ungeprüft

Umgesetzt nach Jakobs Entscheidung: Der US-Nachtrag trennt „bestätigt“, „abgelehnt“ und „ungeprüft“ und trägt nur Bestätigtes ein
(`docs/BETRIEB.md`, „Zweite Quelle für US-Titel“). BF-B und alle 34 Titel der Probe von 17:05 Uhr wären damit nicht eintragbar.

**Folge für den 05.01.2027:** Eintragbar ist ein fehlender Schluss vom 04.01. nur, wenn der Tageslauf am 04.01. ab 22:15 Uhr
Eröffnung, Hoch und Tief von Yahoo bekommen hat. Fehlen sie, bleibt das Buch gesperrt, solange es keine zweite Bestätigung gibt.

### Vorschlag: zweite Bestätigung des Schlusses (nicht eingebaut)

Bestätigt wäre ein Schluss, wenn die zweite Quelle höchstens 0,05 % abweicht. Danach tippt Jakob je Titel „FREIGABE Tag Titel“.

| Quelle | Unabhängig von Tiingo | Kosten und Grenze | Stand |
| --- | --- | --- | --- |
| Alpha Vantage, Tageskurse | anderer Anbieter; woher die Daten stammen, ist nicht geklärt | kostenlos, 25 Abrufe am Tag für alles zusammen, ein Titel je Abruf | Zugang und Zähler vorhanden, für US-Titel nicht getestet |
| Yahoo, Kopfwert der Kursabfrage (letzter Schluss) | ja | kostenlos, keine genannte Grenze, ein Titel je Abruf | nicht getestet; offen ist, ob er stimmt, wenn der Tageskurs fehlt |
| Tiingo, Sammelabruf (Vortagesschluss) | nein, gleicher Anbieter | kostenlos, ein Abruf für alle Titel | am 23.12. bei 6 von 6 Titeln gleich dem Tagesschluss von Tiingo |

**Überholt durch die Entscheidung unten.** Damalige Empfehlung: Alpha Vantage mit **höchstens 10 Titeln am Tag**. Vom eigenen Kontingent (14 am Tag) braucht die Messung werktags 2, es bleiben 2 als
Reserve; die Analysten-Schätzungen behalten ihre 11. Samstags belegt der Wochenvergleich 12, dann ist kein Platz.

**Grenze der Empfehlung:** Das reicht für einzelne Titel. Fehlt der Schluss bei allen rund 34 gehaltenen Titeln und zugleich die Gegenprobe, dauert
es vier Tage. Dafür käme nur der Kopfwert von Yahoo in Frage. Er lässt sich an der Lücke vom 22.12. oder der nächsten Lücke mit wenigen Abrufen
testen, sobald der laufende Kursabruf fertig ist. Der Sammelabruf von Tiingo taugt nur als Hinweis, nicht als Bestätigung.

### Entscheidung Jakob 23.12.2026: Alpha Vantage nicht als zweite Bestätigung

Befund der Beratung (hier nicht nachgerechnet): Bei BF-B sind Eröffnung, Hoch, Tief, Schluss und Umsatz vom 14. bis 22.12.2026 bei Alpha
Vantage und Tiingo identisch, der Umsatz auf die Aktie genau. Das spricht für dieselbe Datenbasis, also keine unabhängige Quelle. Der Weg wird
nicht gebaut. Ziel bleibt eine unabhängige Bestätigung des Schlusses vor dem 04.01.2027 (höchstens 0,05 % Abweichung), danach Freigabe je Tag;
eine Freigabe je Titel nur, wenn Yahoo dem Titel ausdrücklich widerspricht.

### Prüfung a: IBKR Flex-Bericht

- Der heutige Bericht enthält Trades, Bargeldtransaktionen und Kapitalmaßnahmen, **keine offenen Positionen**. Der Abschnitt muss ergänzt werden.
- IBKR beschreibt „Mark Price“ dort als Schlusskurs der Position am Berichtstag, ohne die Börse oder Quelle zu nennen
  (https://ibkrguides.com/reportingreference/reportguide/open%20positionsfq.htm).
- Vorprobe mit dem Feld `closePrice` der vorhandenen Trades (ob es immer dem Mark Price entspricht, ist nicht belegt):

  | Notierung laut IBKR | Vergleichbare Tage | Höchstens 0,05 % Abweichung | Größte Abweichung |
  | --- | --- | --- | --- |
  | US (NYSE) | 1 | 1 | 0,00 % |
  | Xetra (SXR1) | 3 | 2 | 0,07 % |
  | Amsterdam (IUSA) | 3 | 2 | 0,22 % |

  Für US-Titel ist ein Treffer kein Beleg. Bei den ETFs führt IBKR viele unter Amsterdam: Für Xetra-Schlüsse taugt die Quelle dort nicht.
- Zeitpunkt: Der Bericht vom 23.12., 17:54 Uhr, reicht bis zum 22.12. Ab wann der Vortag nachts enthalten ist, wird gemessen.
- Gehaltene Titel sind abgedeckt, vorgeschlagene, nicht gehaltene nicht.

### Nachtrag 23.12.2026, 18:05 Uhr: Abschnitt „Open Positions“ ergänzt und gezählt

Jakob hat den Abschnitt in der vorhandenen Flex-Abfrage ergänzt (Summary, mit Mark Price). Er ersetzt die Aussage oben, dass er fehlt.

- **Ankunft:** 41 Positionen (34 in USD, 7 in EUR), Berichtstag 22.12.2026. Im normalen Bericht (30 Tage) steht nur der letzte Tag.
- **Bisherige Abschnitte:** dieselben 21 Trades, alle Werte gleich; es fehlen nur fünf Felder (`serialNumber`, `deliveryType`, `weight`,
  `fineness`, `commodityType`), die der Code nicht nutzt. Bargeld weiter 11 Einträge (nur die Anzahl verglichen), Kapitalmaßnahmen weiter 0.
- **Frühere Tage:** Mit den Datumsangaben `fd` und `td` in der Anfrage liefert IBKR einen einzelnen Tag, ohne Änderung der Abfrage.
- **Zählung gegen Yahoo (gespeicherte Kurse, nur gehaltene US-Titel):**

  | Tage | Vergleiche | Höchstens 0,05 % Abweichung | Auf den Cent gleich |
  | --- | --- | --- | --- |
  | 11., 14., 15., 16., 17., 18., 21.12.2026 | 238 (34 je Tag) | 238 | 238 |

- **22.12.2026:** Yahoo fehlt für alle 34, daher kein Vergleich mit Yahoo. Gegen die Tagesreihe von Tiingo stimmen 34 von 34 (höchstens
  0,05 %), auch BF-B (27,17 USD).
- **Einordnung:** Für gehaltene US-Titel ist Mark Price in dieser Stichprobe der amtliche Schluss. IBKR ist ein anderer Anbieter als Tiingo;
  woher IBKR den Schlusskurs bezieht, ist nicht dokumentiert. Offen: ab wann nachts der Vortag enthalten ist (Messung ab 22:50 Uhr) und
  Titel, die nicht gehalten werden.

## Nachtrag 24.12.2026, 01:15 Uhr: Messung, Kopfwert von Yahoo, Vorschlag

**Messung am 23.12. (alle 15 Minuten, 34 gehaltene US-Titel):**

| Quelle | Schluss vom 23.12. da |
| --- | --- |
| Yahoo, Tageskurs | 34 von 34 ab der ersten Messung um 22:02 Uhr |
| Tiingo, Tagesschluss (nur ABBV) | zwischen 22:31 und 22:46 Uhr |
| Tiingo, Sammelabruf | 1 um 23:01, 16 um 23:16, 18 um 23:31, alle 34 ab 23:47 Uhr |
| IBKR Flex-Bericht | zwischen 05:29 und 06:29 Uhr am 24.12. (stündlich geprüft; um 05:29 Uhr noch bis 22.12., um 06:29 Uhr bis 23.12.) |

- Beim Flex-Bericht wurde nur sein Enddatum geprüft, nicht ob die Mark Prices vom 23.12. vollständig darin stehen. Ein einzelner Tag; die offene
  Frage oben, ab wann der Vortag enthalten ist, ist damit für den 24.12. beantwortet.
- Geprüft wurde bei Yahoo nur, ob ein Wert da ist, nicht ob er um 22:02 Uhr schon endgültig war. Es ist ein einzelner Abend; am 22.12. fehlten die
  Schlüsse ganz.
- **Empfehlung für den 04.01.2027: Start um 22:20 Uhr.** 22:15 Uhr reichte an diesem Abend, die fünf Minuten sind Abstand zur Sperre „ZU FRÜH“.

**Prüfung b: Kopfwert der Kursabfrage bei Yahoo** (24.12., 01:13 Uhr, nach US-Schluss): bei 34 von 34 Titeln auf den Cent gleich dem Tageskurs,
Zeitstempel 16:00 bis 16:03 Uhr New York. Der Sammelabruf von Tiingo (00:47 Uhr) stimmt ebenfalls bei 34 von 34 auf den Cent.
**Nicht geprüft:** ob der Kopfwert stimmt, wenn der Tageskurs fehlt. An diesem Abend fehlte keiner, das geht erst bei der nächsten Lücke.
Nach der nächsten US-Eröffnung (15:30 Uhr) zeigt der Kopfwert den laufenden Kurs und taugt nicht mehr.

**Prüfung c: Vorschlag für den 04.01.2027 (nicht eingebaut)**

| Titel | Bestätigung des Tiingo-Schlusses (höchstens 0,05 %) | Bleibt offen |
| --- | --- | --- |
| gehalten | Yahoo-Kopfwert; sonst Mark Price aus dem Flex-Bericht | Flex kam am 24.12. erst zwischen 05:29 und 06:29 Uhr, also nicht am selben Abend |
| vorgeschlagen, nicht gehalten | nur Yahoo-Kopfwert | fehlt auch er, bleibt der Titel ungeprüft und wird nicht eingetragen |

- Der Kopfwert müsste zwischen US-Schluss und 15:30 Uhr des Folgetags mit Zeitstempel gespeichert werden, am einfachsten im Tageslauf, wenn der Tageskurs fehlt.
- Gültig nur mit Zeitstempel ab 16:00 Uhr New York am gesuchten Handelstag (an verkürzten Tagen ab 13:00 Uhr). Freigabe je Tag durch Jakob wie entschieden.
