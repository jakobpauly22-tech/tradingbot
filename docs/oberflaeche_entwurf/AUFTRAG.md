# Auftrag: neue Oberfläche für den Tageslauf nach Entwurf A

Stand 23.12.2026, Entscheidungen von Jakob. Vorlagen in diesem Ordner: `1_buecher.html`, `2_vorschlaege.html`,
`3_freigeben.html`, `4_buch_im_detail.html`, `5_protokoll.html`. Sie zeigen Gestaltung, Aufbau und Texte. Sie brauchen
`support.js` und laufen hier nicht. Alle Zahlen darin sind Beispiele.

## Rahmen
- Nur die Darstellung ist neu. `ansicht.py`, Freigabe, Prüfungen, `freigeben_und_senden`, Sperren und Read-Only-Logik bleiben
  die einzige Quelle. Keine zweite Rechnung in der Oberfläche.
- Start weiter über `Tageslauf_neu.bat`. Die jetzige Oberfläche bleibt als Rückfall per Schalter und automatisch, wenn die neue
  nicht startet.
- Technik vergleichen: lokale Webseite im eigenen Edge-Fenster gegen eingebettetes Fenster (z. B. pywebview). Python 3.15,
  möglichst keine neuen Abhängigkeiten. Schriften lokal, nichts aus dem Internet laden.
- Keine Live-Kurse.

## Sicherheit, falls lokale Webseite
- Nur 127.0.0.1, zufälliger Einmal-Schlüssel je Start, Prüfung der Herkunft jeder Anfrage, Senden nur per POST.
- Schutz vor Doppelklick und zweitem Fenster, Ende mit dem Fenster. Klären: Was passiert, wenn das Fenster mitten im Senden
  geschlossen wird?
- Keine vollständige Kontonummer, keine Schlüssel oder Pfade in der Seite.
- Kein Vorschlag ist vorausgewählt. Der Sendeknopf bleibt gesperrt, bis der Bot selbst alle Prüfungen bestätigt. Unmittelbar vor
  dem Senden prüft der Bot noch einmal.

## Bestätigte Inhalte
1. Bücherseite: Verlauf, Tabelle, Unterschied zum Welt-ETF über denselben Zeitraum (vorhandene TWR-Werte).
2. „Seit dem letzten Lauf“: Käufe, Verkäufe, Dividenden, Datenlücken.
3. „Am nächsten am Stop“ und „Als Nächstes“ (Termine).
4. Seite je Buch: Ziel, Regeln, was aus den Tests bekannt ist, Bestände mit Wert, Anteil, Gewinn und Luft bis zum Stop. Texte
   gegen `docs/` prüfen und Abweichungen vom Entwurf nennen.
5. „Warum heute nichts?“, wenn es keine Vorschläge gibt.
6. Hinweis bei Käufen: „Das Buch hat diesen Titel erst vor X Tagen zu Y verkauft, der Rückkauf ist Z % teurer/günstiger“,
   Grenze 20 Handelstage wie bei der Whipsaw-Messung, nur Information.
7. Kurze Erklärungen zu Fachbegriffen.
8. Bilanz der Einsprüche, ab 10 Fällen je Gruppe wie im Quartals-Review.
9. Deutliches Band bei Probe.
10. Protokollseite mit Kopierknopf und Filter „nur Hinweise und Fehler“. Derselbe Text wie in der Datei je Lauf.

## Bisherige Funktionen bleiben alle erhalten
Liste aus `oberflaeche_neu.py` erstellen und abhaken: Risiko-Übersicht (aufklappbar), Protokoll, Stopps und Quittungen,
Kapitalmaßnahmen bestätigen, Form 8937, Einspruch, Status prüfen, offene Orders.

## Plan
Schritte, Tests (auch: neue und jetzige Oberfläche geben dieselben Orders weiter), Aufwand und Reihenfolge. Höchstens zwei
Bildschirmseiten, dann auf Freigabe warten. Kein Gateway, kein sichtbares Fenster.
