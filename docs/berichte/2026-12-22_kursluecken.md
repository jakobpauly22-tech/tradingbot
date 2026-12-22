# Fehlende Schlusskurse: Umbau und Abnahme (22.12.2026)

Regeln in `docs/BETRIEB.md`, Abschnitt „Fehlende Schlusskurse“. Plan und Ergänzungen 1 bis 7 von Jakob am 22.12.2026
freigegeben.

## Befund

- Yahoo am 22.12. um 09:19: alle 12 Xetra-ETFs ohne Schluss für den 21.12.; der 18.12. fehlt in der neuen Antwort. Aktien
  aus den USA, ^SP500TR und EURUSD vollständig.
- Betriebs- und Entwicklungs-Cache enthielten kein NaN. Der 18.12. ist bei SPYI und allen 11 Technik-ETFs gültig
  gespeichert. Sicherung vor dem Umbau: `daten/betrieb/sicherung_kurscache_2026-12-22/` (SHA-256 gleich).
- Der alte Code hätte gültige Werte mit NaN überschrieben und in `buecher.realbuch` abgebrochen.

## Nachweise

| Prüfung | Ergebnis |
| --- | --- |
| Testsuite | 2252 bestanden, 4 Netztests ausgenommen; 24 neue Testfälle in `tests/betrieb/test_kursluecken.py` |
| Technik-Backtest gegen die Ablagen vom 16.11.2026 (5 Varianten und Buy & Hold) | je 3046 Tageswerte, Abweichung 0,00 €; alle Trades gleich |
| Regime-Backtest gegen die Ablagen vom 16.11.2026 (V1, D1 bis D4, Mischung) | keine Abweichung (Werte, Trades, Kriterien) |
| Neue Varianten | keine: beide `varianten.csv` und die Zahl der Ablagen unverändert |
| Betriebsdateien vor und nach den Proben | Journal, Risiko-Ablage und Kurs-Cache byteweise gleich |

Zum Regime-Vergleich: `tools/backtest_regime.py --vergleich-ablage` bricht vorab ab, weil sich seit der Festlegung d066bf6
vier Dateien geändert haben (`docs/REGIME.md`, `engines/regime/buch.py`, `kennzahlen/performance.py`, das Werkzeug
selbst). Diese Änderungen sind älter als dieser Umbau. Für den reinen Vergleich wurde nur diese Sperre in einem
Hilfsskript übergangen; das Werkzeug ist unverändert.

**Richtigstellung (22.12.2026):** Gültig ist die Festlegung 7g (6f4712c), nicht d066bf6. Gegen 6f4712c sind nur
`docs/REGIME.md` und `kennzahlen/performance.py` geändert. Je Datei in `docs/REGIME.md`, Abschnitt 7h.

## Probe für den Signaltag 22.12. (Kopie des Journals, Probe-Schicht, ohne Gateway, nichts gesendet)

Annahmen: Die Crossover-Käufe IUSA und EUNN sind am 21.12. zur Yahoo-Eröffnung ausgeführt; der Schluss vom 22.12. ist bei
den Xetra-ETFs gleich dem vom 18.12., bei US-Titeln und EURUSD gleich dem letzten Kurs. Echte Kurse können Signale oder
Stops auslösen, die Probe nicht.

| | mit Schluss 22.12. | ohne Schluss 22.12. |
| --- | --- | --- |
| Pausierte Bücher | keins | real, regime, crossover, momentum |
| Fundamental A und B | normal | normal |
| Lücken je Technik-ETF (von 20, erlaubt 2) | 1 | 2 |
| Stop IUSA, EUNN | vorläufig aus dem Ausführungskurs | ebenso, aber „Stop nicht geprüft“ |
| Stops der übrigen Titel | geprüft | „Stop nicht geprüft“, namentlich |
| VaR | alle Bücher | nur Fundamental A und B, sonst „nicht berechenbar“ (Telegram) |
| Sofortmeldung | Kurslücke 21.12. (12 Titel) | Kurslücke 21.12. und 22.12. |

Fehlt danach auch der 23.12., sind es 3 von 20. Die Technik-Bücher pausieren dann, bis Schlüsse nachgeliefert werden oder
aus dem Fenster von 20 Handelstagen fallen.

## Nebenwirkung

An Tagen ohne Bewertung wird bei den Fundamental-Büchern nur auf einen fehlenden Schluss geprüft, nicht auf einen Sprung
über 15 %. Sonst sperrte eine echte Kursbewegung den Buchwert.
