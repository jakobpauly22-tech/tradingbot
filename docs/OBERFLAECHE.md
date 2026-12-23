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
