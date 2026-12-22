# Risiko-Übersicht Schritt 5: Schwellen, Oberfläche, Telegram (22.12.2026)

Plan und Entscheidungen (a) und (b) freigegeben von Jakob am 22.12.2026. Festlegungen: `docs/RISIKO_UEBERSICHT.md`,
Abschnitt 8 (unverändert, Umsetzung dort ergänzt).

## Umsetzung

- `risiko/schwellen.py`: Auswertung der sieben Schwellen je Buch und Block, Ablage `schwelle:<name>` in
  `uebersicht.parquet`, Telegram-Zeilen beim Wechsel unter → über, Anzeige-Zeilen für die Oberfläche.
- Grenzen in `config/risiko_uebersicht.yaml` (`schwellen`, `drift`). Telegram von Anfang an nur für
  „VaR nicht berechenbar“ und „Ersatzanteil > 25 %“ (Entscheidung (a): Abschnitt 8 gilt wie festgelegt); alle übrigen
  Schwellen nur Anzeige bis zur Entscheidung am 29.12.2026.
- Tageslauf: Schwellen nach der Berechnung; die Telegram-Zeilen stehen in der Kurzfassung (nur im echten Lauf versandt,
  ohne Eurobeträge). Fällt die ganze Übersicht aus, steht `uebersicht_fehler` in der Ablage, und „VaR nicht berechenbar“
  wird einmal gemeldet.
- Oberfläche: je Buchkarte Zeilen Risiko, Klumpen, Stress, VaR-Kontrolle und Hinweise; Karte „Risiko gesamt“ mit den
  Blöcken real und Skalierung, getrennt.
- Ohne Wirkung auf Vorschläge, Urteile, Freigaben, Orders oder Journal.

## Festlegungen aus der Umsetzung (bitte prüfen)

1. Gleichheit mit der Grenze gilt als „unter“ (VaR 15,0 % ist kein Hinweis, 15,01 % schon).
2. Blöcke haben keine Rolle: dort nur „VaR nicht berechenbar“, Ersatzanteil und Stress; Telegram nur für Bücher.
3. Stress: schlechtester maximaler Drawdown über alle Szenarien außer „nicht aussagekräftig“/„nicht berechenbar“.
   2008 („eingeschränkt“, USD-Sicht, überzeichnet für Euro-Anleger) zählt deshalb mit.
4. Wechsel gegenüber dem letzten abgelegten Stand; ein früherer Lauf am selben Tag zählt (kein doppeltes Telegram).
   Für die Tage 01.–21.12. (ohne `schwelle:*`) wird der Stand aus `var_status`/`var_ersatz_anteil` gelesen.

## Tests

`tests/risiko/test_risiko_schwellen.py` (12 Tests): Grenzen gleich/knapp darüber für alle Schwellen und Rollen, ETF ohne
Drift-Schwelle, Rolle unbekannt und Blöcke ohne Rollenschwelle, VaR nicht berechenbar, Wechsel über vier Tage
(1, 0, 0, 1 Meldungen), nur aktive Schwellen und nur Bücher, zweiter Lauf am selben Tag, Stand vor Schritt 5,
Fehler der ganzen Übersicht (einmal gemeldet, Vermerk in der Ablage), Anzeige und Bericht aus einer echten Berechnung,
Ansicht, Kurzfassung. Volle Suite grün (2215 Tests vor dem Commit).

## Probe (Kopie des Journals, Signaltag 18.12.2026, ohne Gateway, Probe-Schicht, ohne Fenster)

Betriebsdateien (`journal.sqlite`, `risiko/uebersicht.parquet`, `risiko/stress.parquet`) vor und nach der Probe
byteweise gleich (SHA-256). Risiko-Übersicht 2,8 s. Kein Telegram (kein Buch mit VaR nicht berechenbar oder Ersatz > 25 %).

| Buch | VaR 10 T 99 % in % des Buchwerts | Grenze | größte Einzelaktie | schlechtester Stress (max. DD) | Hinweis |
| --- | --- | --- | --- | --- | --- |
| real | 10,5 % | 15 % | – | 2008 −53,9 % (2020 −33,8 %) | Stress |
| fundamental_a | 10,3 % | 15 % | CMCSA 5,5 % | 2008 −48,4 % (2020 −33,0 %) | Stress |
| fundamental_b | 8,0 % | 15 % | P 5,0 % | 2008 −41,8 % (2020 −24,6 %) | Stress |
| crossover | 3,7 % | 10 % | – | 2020 −11,3 % | – |
| momentum | 5,5 % | 10 % | – | 2020 −15,5 % | – |
| regime | 10,5 % | 15 % | – | 2008 −53,8 % (2020 −33,7 %) | Stress |

VaR-Kontrolle seit 01.12.2026: keine Überschreitung in einem Buch (real 8 gezählte Tage, 3 ausgeschlossen).

**Hinweis für den 29.12.:** Die Stress-Schwelle 20 % ist bei allen Core-Büchern dauerhaft überschritten, auch ohne
2008 (2020 −24,6 % bis −33,8 %). Als Telegram-Schwelle würde sie höchstens einmal melden (Wechsel unter → über) und danach schweigen; für
Bücher, die bei der Aktivierung schon über der Schwelle liegen, käme gar keine Meldung.

## Befund am Rande (nicht Teil dieses Schritts)

Ein Probelauf heute früh mit Signaltag 21.12. brach in `buecher.realbuch` ab (`ValueError: cannot convert float NaN`):
Yahoo liefert für SPYI.DE am 21.12. Eröffnung, Hoch und Tief, aber Schlusskurs NaN. Gesehen nur in der Probe-Schicht; der
Betriebs-Cache endet am 18.12. Wiederholt sich das im echten Lauf, bricht der Tageslauf ab. Nichts geändert; Plan nur
nach Entscheidung von Jakob.
