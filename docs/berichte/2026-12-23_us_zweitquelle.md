# Zweite Quelle für US-Schlusskurse im Betrieb: Befund und Plan (23.12.2026)

Auftrag Jakob 23.12.2026: nur Befund und Plan, nichts eingebaut. Betrifft die 34 gehaltenen US-Titel der Fundamental-Bücher.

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

**Ablauf für den 04.01.:** Tageslauf am 04.01. nach 22:15 Uhr. Fehlen Schlüsse, am 05.01. tagsüber Nachtrag mit Freigabe und danach ein
zweiter Tageslauf vor 22:15 Uhr. Die Freigabe ist ab 18 Uhr möglich. Vor dem Bau zu prüfen: ob das Senden während des laufenden US-Handels
(bis 22:00 Uhr) wie gewünscht wirkt; die Orders würden dann noch am 05.01. gelten oder erst am 06.01.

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
