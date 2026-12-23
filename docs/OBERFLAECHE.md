# Neue Oberfläche und Protokoll je Lauf

Auftrag und Entwürfe: `docs/oberflaeche_entwurf/`. Keine Live-Kurse. Freigabe, Senden und Risk-Manager bleiben unverändert.

## Teil 1: Protokoll je Lauf (Plan Jakob 23.12.2026)

| Schritt | Inhalt | Stand |
| --- | --- | --- |
| 1 | Protokolldatei je Lauf, Kopierknopf in der jetzigen Oberfläche (`docs/BETRIEB.md`, „Protokolldatei je Lauf“) | umgesetzt 23.12.2026 |
| 2 | Zusammenfassung, geänderte Einstellungen, Bücher mit Änderung seit dem letzten Lauf, Datenstand | umgesetzt 23.12.2026 |
| 3 | Freigabe und Ausführungen: Ergebnis jeder Prüfung vor dem Senden, Preis gegen Eröffnung und Limit, Gebühr gegen Modell | erst nach dem Pflichtlauf am 30.12.2026 |
| 4 | Vorschläge: Eingangswerte, begrenzende Größe, Whipsaw-Hinweis, Einspruch; ohne Vorschlag der Grund und die knappsten Fälle. Der Risk-Manager wird dafür nicht umgebaut (angenommen) | erst nach dem Pflichtlauf am 30.12.2026 |

## Teil 2: Neue Oberfläche (Plan freigegeben, Jakob 23.12.2026)

| Schritt | Inhalt | Wann |
| --- | --- | --- |
| 1 | Seitendaten und Buchtexte | sofort |
| 2 | Server, Sicherheit, Bücher- und Buchseite | sofort |
| 3 | Vorschläge, Freigeben, Protokoll, Vorschau | sofort |
| 4 | Einbau in `tools/tageslauf.py`, nur für die Probe | nach dem 30.12.2026, nur nach eigener Freigabe |
| 5 | Umstellung von `Tageslauf_neu.bat` | nach der Umschichtung am 04./05.01.2027, nur nach eigener Freigabe |

Bis Schritt 5 bleiben `Tageslauf_neu.bat` und die jetzige Oberfläche unverändert.

### Technik

- Lokale Webseite im eigenen Edge-Fenster, keine neuen Pakete, Schrift Segoe UI. Code in `src/tradingbot/oberflaeche/`.
- Journal und Gateway bleiben im Hauptprogramm (ein Thread). Der Server liest nur fertige Daten und reicht Aufträge weiter.
- Rückfall: Meldet sich die neue Seite nicht, öffnet sich die jetzige mit demselben Lauf, ohne neu zu rechnen. Nach Beginn des
  Sendens gibt es keinen Wechsel mehr.

### Sperren

- Der Sendeknopf ist gesperrt bei: keine Verbindung, Read-Only an, gestoppter Lauf, außerhalb des Freigabefensters (mit Uhrzeit).
- Gelbe Hinweise sperren nicht: fehlende Kurse, Uhrzeit für US-Orders, einzelnes gestopptes Buch. Dieses Buch selbst bleibt gesperrt.
- Die Entscheidung trifft immer der Bot, die Seite zeigt sie nur. Unmittelbar vor dem Senden prüft er noch einmal.
- Die Seite ist nie strenger als die bisherige Oberfläche (Jakob 23.12.2026). Schließt eine Börse nach dem Lauf, gibt es nur einen
  gelben Hinweis mit dem Tag des verwendeten Schlusskurses. Gesperrt ist: Frist abgelaufen, neuer Kalendertag, Vorschlag ersetzt oder
  im Journal nicht mehr freigebbar.
- Würde ein neuer Lauf eine noch freigebbare Umschichtung nicht mehr rechnen, warnt die Seite: „Nicht neu starten, sonst gehen diese
  Vorschläge verloren.“ Zum Neustart rät sie dann nie.

### Auswahl

- Nichts ist vorausgewählt. Übungsbücher werden als Ganzes gewählt, das Realbuch je Order.
- Die Rückfrage zeigt alle Orders und den Gesamtbetrag.

### Sicherheit

- Nur 127.0.0.1. Einmal-Schlüssel nur für den ersten Aufruf, danach Sitzung. Host-Kopf und Herkunft jeder Anfrage werden geprüft.
- Senden nur per POST, jede Sendung nur einmal. Zweites Fenster wird abgewiesen.
- Strenge Content-Security-Policy, nichts aus dem Internet, alle Texte maskiert.
- Edge mit eigenem, leerem Profil, ohne Erweiterungen, Übersetzung und Anmeldung.
- Einmal-Schlüssel, vollständige Kontonummer und Pfade stehen nie in Seite, Protokoll, Verlauf oder Fehlertexten.

### Fenster und Abbruch

- F5 sendet nichts erneut. Ruhezustand, Minimieren und gedrosselte Zeitgeber gelten nicht als „geschlossen“.
- Warnung vor dem Schließen, solange Vorschläge nicht freigegeben sind, mit Buch und Frist.
- Nach Schließen oder Absturz bleibt der Lauf 2 Stunden erhalten, längstens bis Mitternacht. Ein erneuter Doppelklick auf dieselbe
  Startdatei öffnet die Seite mit denselben Vorschlägen wieder, ohne neue Rechnung. Ohne offene Vorschläge endet der Lauf gleich.
- Der Browser zeigt beim Schließen nur seinen festen Text. Buch und Frist stehen deshalb dauerhaft in der Leiste oben.
- Schließen während des Sendens: Senden läuft zu Ende, Protokoll wird geschrieben, die Ergebnisseite öffnet sich wieder.
- Unklares Ergebnis heißt „unklar, bitte in IBKR prüfen“, nie „gesendet“.

### Bestätigte Abweichungen vom Entwurf

1. Crossover: „kleinere Rückschläge“ nur mit Maß und Quelle.
2. Fundamental A: nicht „ähnlich gut“, sondern Auswahl und Vergleich ohne Kosten, dazu die Rendite nach Kosten.
3. Regime: Haltepflicht von zwei Monaten ergänzt.
4. Momentum: Das Jahresplus wird monatlich geprüft, verfallene Käufe werden nachgeholt.
5. Vergleichslinie ist der Welt-ETF ab dem Start des jeweiligen Buchs, nicht das echte Depot.
6. Übungsbücher nur als Ganzes wählbar.
7. Termine kommen aus dem Handelskalender.

### Vorschau

- `Oberflaeche_Vorschau.bat` (Doppelklick) zeigt die Daten der letzten Probe und erfundene Vorschläge. Oben im Band lässt sich der
  Zustand wählen. Kein Gateway, kein Sendeweg, Journal nur als Kopie der Probe-Kopie.
- Bilder ohne Fenster: `.venv\Scripts\python tools\oberflaeche_vorschau.py --bilder` (`--nur gesendet` für einen Zustand), Ablage
  in `daten/betrieb/probe/oberflaeche/`.

### Für Schritt 4 offen

- In `tools/tageslauf.py` verdrahten: Laufsperre samt Wiederöffnen, Fortschritt beim Senden, letzter Stand aus dem Laufprotokoll
  (kleine Lesefunktion in `betrieb/laufprotokoll.py`), Bilanz der Einsprüche.
- Prüfergebnisse und Eingangswerte je Vorschlag erscheinen, sobald die Protokollschritte 3 und 4 sie liefern.

## Teil 3: Free Cash Flow und DCF als Anzeige (Plan freigegeben, Jakob 23.12.2026)

Reine Anzeige bei Vorschlägen und gehaltenen Firmen der Fundamental-Bücher, nur in der neuen Oberfläche und der Vorschau. Tageslauf,
bisherige Oberfläche, Score, Filter, Auswahl, Risk-Manager und Orders bleiben unverändert. Keine Ranglisten nach DCF.

| Schritt | Inhalt | Stand |
| --- | --- | --- |
| 1 | Free Cash Flow, FCF Margin, FCF Yield, ROIC, Gross Profitability mit Industry Median; einheitliche Zahlen | umgesetzt 23.12.2026 |
| 2 | DCF-Spanne und Implied Growth | umgesetzt 23.12.2026 |

### Kennzahlen (Schritt 1)

- **Definition:** genau `docs/PROGNOSE.md`, Abschnitt E3, in `engines/fundamental/cashflow.py`. Prognose Version 2 nutzt dieselben Funktionen.
  Getrennt gemeldete Software zählt als Investition (Entscheidung Jakob 23.12.2026). Begriffe: `config/cashflow.yaml`
  (wird mit Version 2 eingefroren), Grenzen der Anzeige: `config/cashflow_anzeige.yaml`.
- **Auslegung:** Ist ein verwendeter Investitionsbetrag negativ gemeldet, fehlt der Free Cash Flow ganz. Es wird nicht auf die nächste Stufe
  ausgewichen.
- **Name:** `free_cash_flow_nach_zinsen`, weil `free_cash_flow` in `tests/musterloesungen/referenz.py` die Lehrbuchformel vor Zinsen ist.
- **Marktwert und Branchengruppe** wie bei der P/E Ratio (`bewertung_am`, Rangliste). Industry Median nur ab 5 Werten je Gruppe.
- **Vorab gerechnet:** `.venv\Scripts\python tools\cashflow_anzeige.py` schreibt `daten/betrieb/anzeige/cashflow.json` (rund 100 Sekunden, ohne Abruf von Firmenkursen). Stichtag ist
  der letzte Tag, für den 95 % der Firmen einen Kurs haben. Fehlt Datei oder Wert, steht dort ein Satz.
- **Hinweise:** ab 20 % Aktienvergütung am Free Cash Flow. ROIC über 100 % steht als „über 100 %“.
- **Zahlenformat:** `oberflaeche/daten.einheitlich` schreibt Texte des Bots mit Komma, Leerzeichen vor % und echtem Minus, nur hier.
- **Abgleich mit drei Geschäftsberichten** (`tests/engines/test_cashflow.py`): Free Cash Flow bei Republic Services, McKesson und Henry Schein
  auf die Million gleich.
- **Befund Umsatz:** Bei RSG und HAS enthält der SEC-Begriff `Revenues` konzerninterne Umsätze (RSG 19.027 statt 16.591 Mio. $). Das
  betrifft den bestehenden Umsatzbegriff des Bots und damit auch Piotroski und Beneish. Hier steht nur ein Hinweis, geändert ist nichts.
- **Offen:** Wer die Vorabrechnung regelmäßig startet, klärt Schritt 4 aus Teil 2.

### DCF und Implied Growth (Schritt 2)

Regeln vor der ersten Rechnung festgelegt (Jakob 23.12.2026), danach nicht anpassen, auch wenn viele Firmen teuer aussehen. Rechnung in
`engines/fundamental/dcf.py`, Zahlen in `config/cashflow_anzeige.yaml` (`dcf`) und unverändert in `config/fundamental.yaml` (`dcf`).

- **Eigenkapitalwert:** Der Free Cash Flow ist nach Zinsen. Deshalb Eigenkapitalkosten statt WACC, Schulden nicht abziehen, Kasse nicht addieren.
  Annahme: gleichbleibende Schulden.
- **Startwert:** letzter Umsatz mal Durchschnitt der FCF Margin aus drei Jahren.
- **Wachstum:** Jahre 1–5 Umsatzwachstum p. a. über bis zu 5 Jahre, zwischen −5 % und 10 %. Jahre 6–10 gleichmäßig auf 2 %, danach ewig 2 %.
- **Diskontsatz:** 10-jährige US-Rendite plus Beta mal 5 %. Beta aus 60 Monaten gegen SPY (mindestens 36), zu zwei Dritteln, plus ein Drittel.
  Gespeichert wird nur das Beta.
- **Spanne:** vorsichtig 3 Punkte weniger Wachstum und 1 Punkt mehr Diskontsatz, optimistisch umgekehrt. Der Deckel von 10 % gilt immer.
- **Implied Growth:** Wachstum der Jahre 1–5 bei demselben Verlauf, das genau den Kurs ergibt. Außerhalb nur „über 30 %“ oder „unter −10 %“.
- **Keine DCF, nur ein Satz:** Free Cash Flow fehlt oder ist in einem von drei Jahren nicht positiv; höchste FCF Margin über dem Dreifachen der niedrigsten;
  Umsatz oder Marktwert fehlt; unter 36 Monate Kurse; Diskontsatz im optimistischen Fall weniger als 3 Punkte über 2 %.
- **Abrufe:** höchstens einmal am Tag DGS10 (FRED) und SPY (Yahoo), eigener Cache in `daten/betrieb/anzeige/cache`.

Erste Rechnung (Stichtag 07.12.2026, 396 Firmen): 272 mit DCF. Ohne DCF 124: Free Cash Flow nicht positiv 57, schwankt stark 37, Marktwert fehlt 14,
Free Cash Flow fehlt 13, Umsatz fehlt 2, zu wenige Kurse 1.

## Teil 4: Nachrichten und offizielle Meldungen zur Firma (Entscheidungen Jakob 23.12.2026)

Reine Anzeige bei Vorschlägen und auf der Buchseite, nur in der neuen Oberfläche und der Vorschau. Tageslauf, bisherige Oberfläche, Score,
Filter, Auswahl, Risk-Manager und Orders bleiben unverändert.

### Nachrichten aus dem Briefing-Archiv

- **Quelle:** `daten/briefings`, nur gültige Dateien und nur, was zum Zeitpunkt der Anzeige bekannt war (`erstellt_um`). Code in
  `oberflaeche/nachrichten.py`, Grenzen in `config/nachrichten_anzeige.yaml`.
- **Umfang:** höchstens 5 Meldungen aus 30 Tagen mit Datum, Text, Richtung, Stärke und Name des Newsletters. Kein Link, weil viele Links
  Tracking-Zusätze enthalten und die vom 28. bis 30.10.2026 teils falsch sind.
- **Firmen:** Das Kürzel muss stimmen, und der Name im Feld `anlage` muss zum Firmennamen passen. Im Titel wird nicht gesucht („Williams“ ist
  meist der Fed-Präsident).
- **ETFs:** nur wörtliche Treffer aus einer festen Liste.
- **Texte von außen:** Steuerzeichen entfernt, gekürzt, nur als Textknoten gezeigt, nie ausgewertet.

Zählung vom 23.12.2026 (49 Dateien, 1.471 Meldungen): 507 mit Ticker, davon 279 zu Firmen im S&P 500 und 12 zu 9 der 34 gehaltenen Firmen. Falsche Firma
beim Kürzel: EL (EssilorLuxottica, 2), DTE (Deutsche Telekom), MRK (Merck KGaA). Mehrdeutig: „Halbleiter“ als NVDA, „Amazon und Alphabet“ als AMZN.
Diese 6 werden nicht gezeigt.

### Offizielle Meldungen (SEC 8-K)

- **Inhalt:** 8-K und 8-K/A der letzten 60 Tage mit Datum, Punkt und kurzer deutscher Bezeichnung nach dem amtlichen Formular 8-K
  (`config/nachrichten_anzeige.yaml`). Ein unbekannter Punkt steht nur mit seiner Nummer da. Keine Bewertung, getrennt von den Nachrichten.
- **Abruf:** `.venv\Scripts\python tools\firmenmeldungen_anzeige.py` schreibt `daten/betrieb/anzeige/meldungen_8k.json`. Firmen sind die gehaltenen Titel
  und die Top 40 der Ranglisten A und B aus dem letzten Tageslauf (`abspaltung/ziele.json`), am 23.12.2026 51 Firmen. **Lücke:** In dieser Liste fehlt zurzeit die Rangliste A, weil der Tageslauf bei einer
  Bewertung nur für Buch B die Liste von A nicht behält. Neue Vorschläge für A können deshalb „keine Meldungen abgerufen“ zeigen. Die Ursache liegt im Tageslauf. Je Firma höchstens eine Anfrage am Tag mit
  2 Sekunden Abstand, weil auch der Betrieb und Fenster 1 bei der SEC abrufen. Das dauert rund 100 Sekunden.
- **Getrennt vom Betrieb:** eigener Cache unter `daten/betrieb/anzeige/cache/sec`; der wöchentlich erneuerte SEC-Cache des Betriebs bleibt unberührt.
- **Datenstand:** steht mit Datum und Uhrzeit dabei. Fällt eine Firma aus, bleibt ihr alter Stand. Bei einer Sperre der SEC bleibt die ganze alte Datei.
- **Offen:** Wer den Abruf regelmäßig startet, klärt wie bei der Cashflow-Anzeige Schritt 4 aus Teil 2.
