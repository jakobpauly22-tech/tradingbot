# Nachholweg für termingebundene Aktionen: Bestandsaufnahme und Plan (23.12.2026)

Auftrag Jakob 23.12.2026: nur Plan, nichts eingebaut. Grundlage ist der Code vom 23.12.2026. Uhrzeiten sind deutsche Zeit.

## 1. Was heute bei einem Ausfall passiert

| Aktion | Zeitfenster | Bei Ausfall heute | Nachgeholt? |
| --- | --- | --- | --- |
| **Umschichtung Fundamental A und B** | Lauf vom Stichtag 22:15 Uhr bis zum nächsten Handelstag 22:15 Uhr (04.01. bis 05.01.2027) | entfällt ohne eigene Meldung; der alte Bestand bleibt bis zum 01.04.2027 | **nein** |
| Monatsprüfung momentum | erster Xetra-Handelstag des Monats | Der nächste Lauf prüft mit seinem Schlusskurs; fehlt ein Monatsschluss, wird der Titel ausgesetzt und gemeldet | ja |
| Bewertung regime | letzter Xetra-Handelstag des Monats | Der nächste Lauf rechnet mit dem Wissensstand des Stichtags und protokolliert „nachgeholt“ | ja |
| Prognose-Schnappschuss | NYSE-Schluss am ersten Handelstag des Monats bis zum nächsten NYSE-Schluss | Sofortmeldung „entfallen“ | nein, gewollt: Ein nachgebauter Schnappschuss wäre kein echter Vorwärtstest |
| Quartals-Review | erster echter Lauf an einem späteren Tag als der Rebalancing-Lauf (05.01.2027) | Der nächste echte Lauf erstellt es | ja |

Nur die Umschichtung hat also eine echte Lücke. Dort gibt es **vier** Wege, sie zu verlieren:

1. **Zu früh:** Lauf am 04.01. vor 22:15 Uhr. Der 04.01. gilt noch nicht als abgeschlossen, es passiert nichts, und es gibt keinen Hinweis. Auch die
   Erinnerung um 22:25 Uhr bleibt dann aus, weil ein Lauf da war. Der Lauf vom 22.12. startete um 22:10 Uhr, wäre also genau dieser Fall gewesen.
2. **Zu spät oder gar nicht:** kein Lauf bis zum 05.01. um 22:15 Uhr.
3. **Fehlender Schluss:** Fehlt er bei einem einzigen gehaltenen oder vorgeschlagenen Titel, macht das ganze Buch keine Vorschläge.
4. **Gerechnet, aber nicht freigegeben (neu gefunden):** Nicht freigegebene Vorschläge laufen um 24 Uhr ab. Der Nachkauf erfasst nur Käufe, die
   IBKR abgelehnt hat oder die verfallen sind, nicht abgelaufene. **Verkäufe werden nie nachgeholt**, auch nicht nach einer Ablehnung durch IBKR.
   Dasselbe geschieht, wenn nach 22:15 Uhr am 05.01. noch ein Lauf startet: Er ersetzt die offenen Vorschläge, ohne neue zu machen.

## 2. Vorschlag

**Vorgang je Buch und Quartal.** Das Journal führt für jeden Stichtag einen Vorgang „Umschichtung“ mit Zustand `offen`, `läuft`, `erledigt` oder
`verfallen`. Er entsteht am Stichtag, auch wenn an dem Tag kein Lauf kam: Der nächste Lauf erkennt am Kalender, dass er fehlt.

**Höchstfrist: 5 Handelstage nach dem Stichtag.** Für den 04.01.2027 ist der letzte Schluss der vom 11.01.2027, Freigabe am selben Abend bis 24 Uhr.
Danach gilt der Vorgang als `verfallen`, mit Sofortmeldung und Eintrag im Quartals-Review. Der nächste Termin ist dann der 01.04.2027.

**Rangliste mit dem Wissensstand des Stichtags.**
- Bewertung mit Kursen bis zum Stichtag, SEC-Werten nur nach der bestehenden Regel (Handelstag nach `filed`) und Index-Mitgliedern des Stichtags.
- Sie wird **einmal** berechnet und im Vorgang gespeichert: Zielgewichte, Verkaufsliste, Ränge. Spätere Läufe lesen sie nur noch.
- Fehlt ein Schluss des Stichtags bei einem gehaltenen oder ausgewählten Titel, bleibt der Vorgang `offen`. Es wird nichts geschätzt.

**Ordergröße mit aktuellen Kursen.** Stückzahl = Zielgewicht × heutiger Buchwert ÷ heutiges Limit (letzter Schluss + 2 %). 1-%-Regel, Veto und Kasse
werden mit dem Stand des Nachholtags neu geprüft. Seit dem Stichtag gemeldete Übernahmen oder Handelsaussetzungen sperren den Kauf.

**Nie doppelt umschichten.** Ein Vorschlag trägt heute den Signaltag in seiner Kennung; an einem anderen Tag wäre es eine neue Order. Deshalb:
- Je Vorgang, Titel und Richtung wird das Soll einmal in Stück festgelegt, sobald die erste Order an IBKR geht.
- Nachgeholt wird nur: Soll minus ausgeführt minus unterwegs. Bei einer Teilausführung also nur der Rest, nie das volle Soll.
- Solange für einen Titel eine Order unterwegs oder unbestätigt ist, gibt es für ihn keinen neuen Vorschlag.
- Verkäufe zuerst. Käufe nur aus freier Kasse.
- Eine bewusste Ablehnung ist vom bloßen Ablaufen zu trennen: „für dieses Quartal verwerfen“ beendet den Titel, Ablaufen nicht.
- Der heutige Nachkauf bleibt für die Zeit nach der Frist unverändert, gilt aber nicht zusätzlich, solange der Vorgang läuft.

**Meldungen.** Im Protokoll und oben in der Zusammenfassung, jeden Abend bis zum Abschluss, zum Beispiel:
- „Umschichtung Fundamental A und B zum 04.01.2027 steht aus (Grund: kein Lauf nach 22:15 Uhr). Letzte Frist: 11.01.2027, 24 Uhr.“
- „Umschichtung Fundamental A läuft: 9 von 14 Orders ausgeführt, 2 unterwegs, 3 offen. Letzte Frist: 11.01.2027, 24 Uhr.“
- Lauf am Stichtag vor 22:15 Uhr, ganz oben: „**Zu früh: Heute ist Umschichtungstag. Dieser Lauf rechnet sie nicht. Bitte ab 22:15 Uhr neu
  starten und bis 24 Uhr freigeben (empfohlen bis 22:50 Uhr).**“

## 3. Abweichung vom Backtest

- Der Backtest rechnet mit dem Schluss des Stichtags und handelt zur Eröffnung des nächsten Handelstags. Beim Nachholen liegt der Handel 1 bis 5
  Handelstage später, mit der alten Rangliste und neuen Kursen.
- Bis dahin läuft der alte Bestand weiter. Die Ergebnisse von A und B sind in diesem Quartal nicht genau mit dem Backtest vergleichbar.
- Jede nachgeholte Umschichtung bekommt deshalb einen Vermerk mit der Zahl der Tage Verzug, im Journal und im Quartals-Review.
- Regeln, Score und Gewichte ändern sich nicht. Es ist eine Betriebsregel wie beim Schattenbuch regime.

## 4. Umsetzung nach Freigabe

| Schritt | Inhalt | Berührt |
| --- | --- | --- |
| 1 | Nur Meldungen: Hinweis „zu früh“, „steht aus“ mit Frist, „gerechnet, aber nicht freigegeben“ | Tageslauf, Zusammenfassung |
| 2 | Vorgang im Journal, gespeicherte Rangliste, Frist, Nachholen einer ganz ausgefallenen Umschichtung | Journal, Tageslauf, Fundamental-Bücher |
| 3 | Rest nach Teilausführung, Ablehnung und Ablauf, Verkäufe eingeschlossen | Journal, Fundamental-Bücher |

- **Tests:** kein Lauf, zu früher Lauf, zwei Läufe am selben Abend, Teilausführung, Ablehnung, Ablauf, Frist vorbei, Kapitalmaßnahme zwischen
  Stichtag und Nachholtag, fehlender Schluss. Dazu eine Probe auf der Kopie des Journals mit simuliertem Stichtag.
- **Fenster 2:** Schritt 1 betrifft Zusammenfassung und Protokoll. Vorher abstimmen.

**Empfehlung:** Schritt 1 vor dem 04.01. einbauen; er ändert keine Order. Schritte 2 und 3 greifen in Journal und Orderbildung ein und sollten nicht
unter Zeitdruck entstehen. Für den 04.01. reicht dann der Ablauf von Hand unten, das Nachholen ist zum 01.04.2027 fertig. Der Preis: Geht am 04.
und 05.01. trotzdem etwas schief, muss der Nachholweg kurzfristig fertig werden oder das Quartal entfällt.

## 5. Ablauf von Hand für den 04.01.2027 (gilt schon heute)

1. **04.01.** Tageslauf **ab 22:15 Uhr**, Freigabe bis 22:50 Uhr oder nach 23:15 Uhr, spätestens 24 Uhr.
2. Fehlen US-Schlüsse: **05.01. ab 02:00 Uhr**, praktisch am Vormittag, Nachtrag aus Tiingo mit Freigabe (`docs/BETRIEB.md`, „Zweite Quelle für US-Titel“). Eintragbar sind nur Titel, für die der Lauf vom 04.01. Eröffnung, Hoch und Tief von Yahoo geholt hat.
3. **05.01.** zweiter Tageslauf zwischen etwa 21:50 und 22:10 Uhr, **Freigabe ab 22:05 Uhr**. Alle Orders gelten dann für die Eröffnung am 06.01.
4. Nach diesem Lauf **bis zur Freigabe keinen weiteren Tageslauf starten**: Nach 22:15 Uhr würde er die Vorschläge verwerfen.

## Entscheidungen Jakob 23.12.2026

1. Schritt 1 ist freigegeben und umgesetzt (`betrieb/umschichtung.py`, `docs/BETRIEB.md`, „Umschichtung: Meldungen und Frist“). Er ändert keine Vorschläge und keine Orders.
2. Höchstfrist: 5 NYSE-Handelstage nach dem Stichtag, 24 Uhr.
3. Abgelaufene Vorschläge der Umschichtung erscheinen bis zur Frist wieder, bis Jakob sie verwirft. Für alle anderen Bücher bleibt `ohne_freigabe: verfaellt`.
4. Punkt 3 wirkt auf Vorschläge und gehört deshalb zu Schritt 3. Schritte 2 und 3 kommen erst nach dem 05.01.2027 und nach eigener Freigabe (vorgemerkt in `docs/ROADMAP.md`).

**Folge für den ersten Stichtag:** Am 04. und 05.01.2027 gibt es noch kein Nachholen. Entscheidend bleibt ein Lauf mit Freigabe bis zum 05.01., 22:15 Uhr.
