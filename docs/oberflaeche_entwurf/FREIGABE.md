# Freigabe der neuen Oberfläche (Jakob 23.12.2026)

Vollständiger Wortlaut der Vorgaben zum freigegebenen Plan (`docs/OBERFLAECHE.md`), zusätzlich zu `AUFTRAG.md`. Freigegeben sind
nur die Schritte 1 bis 3, je ein Commit mit voller Suite und push. Schritt 4 erst nach dem 30.12., Schritt 5 erst nach der
Umschichtung am 04./05.01., beide nur nach eigener Freigabe. Bis dahin bleibt `Tageslauf_neu.bat` unverändert.

Fenster 1 arbeitet in `src/tradingbot/betrieb/` und am Kursabruf: dessen Dateien nicht anfassen, Hintergrundprozesse nicht beenden.
Arbeitsspeicher ist knapp: volle Suite nur einmal je Schritt, nie parallel. Eigene Dateien einzeln stagen. Die Hinweiszeile
„Umschichtung steht aus, letzte Frist …“ nutzt `betrieb/umschichtung.py`.

## 1. Sperren
- Sendeknopf gesperrt bei: keine Verbindung, Read-Only an, gestoppter Lauf, außerhalb des Freigabefensters (mit Uhrzeit, ab wann es
  geht). Gelbe Hinweise sperren nicht: fehlende Kurse, Uhrzeit für US-Orders, einzelnes gestopptes Buch. Dieses Buch bleibt gesperrt.
- Überschrift passend, z. B. „Du kannst freigeben, 2 Hinweise“. Die Entscheidung trifft immer der Bot, die Seite zeigt sie nur.

## 2. Auswahl
- Nichts ist vorausgewählt. Übungsbücher als Ganzes, klar benannt: „Buch Crossover auswählen, 2 Orders“. Die Rückfrage vor dem
  Senden zeigt alle Orders und den Gesamtbetrag.

## 3. Sicherheit
- Nur 127.0.0.1, Einmal-Schlüssel nur für den ersten Aufruf, danach Sitzung. Herkunft und Host-Kopf jeder Anfrage prüfen, Senden nur
  per POST, jede Sendung nur einmal. Zweites Fenster abweisen.
- Strenge Content-Security-Policy, keine fremden Skripte, nichts aus dem Internet.
- Alle Texte maskieren (Firmennamen, Meldungen, eigene Eingaben). Test mit einem Namen, der HTML enthält.
- Edge mit eigenem, leerem Profil, ohne Erweiterungen, Übersetzung und Anmeldung.
- Einmal-Schlüssel, vollständige Kontonummer und Pfade nie in Seite, Protokoll, Verlauf oder Fehlertexten.

## 4. Fenster und Abbruch
- F5 muss funktionieren und darf nichts erneut senden. Ruhezustand, minimiertes Fenster und gedrosselte Zeitgeber gelten nicht als
  „geschlossen“.
- Vor dem Schließen warnen, solange berechnete Vorschläge nicht freigegeben sind, mit Buch und Frist.
- Wird das Fenster trotzdem geschlossen oder stürzt Edge ab, bleibt der Lauf im Hauptprogramm eine begrenzte Zeit erhalten. Die Seite
  lässt sich mit denselben Vorschlägen wieder öffnen, ohne neu zu rechnen. Dauer und Weg zum Wiederöffnen vorschlagen.
- Vor dem Senden prüft der Bot Alter der Vorschläge, Freigabefenster und Signaltag erneut. Nie zwei Läufe gleichzeitig.
- Schließen während des Sendens: Senden läuft zu Ende, Protokoll wird geschrieben, Ergebnisseite öffnet sich wieder.
- Lange Vorgänge zeigen einen Fortschritt. Bei unklarem Ergebnis steht „unklar, bitte in IBKR prüfen“, nie „gesendet“.

## 5. Inhalte
- Alle zehn Punkte aus `AUFTRAG.md` und alle bisherigen Funktionen aus der Tabelle des Plans. Beides am Ende als Liste abhaken.
- Fundamental A fair vergleichen: Auswahl ohne Kosten gegen gleich gewichtetes Universum ohne Kosten, dazu getrennt die Rendite nach
  Kosten.
- Crossover: für −26,1 % nach Kosten Quelle, Startkapital und Vergleichswert nach gleichem Maß nennen. Ohne belegte Quelle weglassen.
- Jede Zahl in den Buchtexten bekommt im Code einen Verweis auf ihre Quelle. Einfache Sprache, kurze Sätze.
- Prüfergebnisse und Eingangswerte je Vorschlag (Protokollschritte 3 und 4) als optionale Blöcke, die später erscheinen.

## 6. Vorschau
- `tools/oberflaeche_vorschau.py` mit einer .bat zum Doppelklicken. Daten der letzten Probe und erfundene Vorschläge, dazu die
  Zustände: keine Vorschläge, gesperrt, freigabebereit, gesendet, gestoppter Lauf, Umschichtung steht aus.
- Kein Zugriff auf Gateway und Sendeweg, Journal nur als Kopie. Groß „Vorschau, sendet nie“.
- Claude Code öffnet kein sichtbares Fenster, Jakob startet die Vorschau selbst.
- Bilder aller Seiten und Zustände nach `daten/betrieb/probe/oberflaeche/`, auch für 1280 × 720 und 150 % Windows-Skalierung. Selbst
  ansehen und mit den Entwürfen vergleichen, bevor fertig gemeldet wird.

## Bericht nach Schritt 3
Abgehakte Listen, Testzahlen, Abweichungen vom Entwurf, offene Punkte, Start der Vorschau. Dann auf Freigabe warten.
