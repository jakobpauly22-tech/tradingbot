# Makro-/Regime-Engine: Betriebsregeln des Schattenbuchs

Abschnitte 9 bis 9c, am 22.12.2026 wörtlich aus `docs/REGIME.md` hierher verschoben (Jakob, Festlegung 7i). Diese Datei ist
**nicht** eingefroren: Betriebsregeln werden hier mit Datum ergänzt. Signale, Schwellen und Kriterien stehen eingefroren in
`docs/REGIME.md`; `engines/regime/signale.py` bleibt durch den Prüfsummen-Test geschützt. Verweise auf Abschnitte 1 bis 8
meinen `docs/REGIME.md`.

## 9. Schattenbuch „regime“ im Betrieb (Jakob 15.11.2026)

Plan von Jakob freigegeben am 15.11.2026, mit einer Änderung (Verkauf mit Limit) und drei Entscheidungen. Code:
`betrieb/regimebuch.py`, Einbindung in `betrieb/tageslauf.py`, Konfiguration `config/betrieb.yaml` (`buecher.regime`).

- **Regeln:** V1 genau aus dem Festlegungs-Commit b628678, seit dem 15.11.2026 ergänzt um die Betriebsregel für
  Datenlücken (Abschnitt 9b). Ein Test prüft die Git-Prüfsumme von `engines/regime/signale.py`. In der Konfiguration
  stehen keine Signal-Parameter.
- **Buch:** 10.000 €, Art Skalierung, Rolle Core, Sammelfreigabe, höchstens 2 Orders je Tag, 100 % SPYI.DE oder Kasse zu
  0 %. Das Senden war zum Start gesperrt; Jakob hat es am 15.11.2026 nach dem zweiten Probelauf freigeschaltet
  (`senden_freigeschaltet: true`).
- **Bewertung:** am letzten Xetra-Handelstag des Monats nach Börsenschluss; die Order gilt für den nächsten Handelstag.
  Ein verpasster Abend wird im nächsten Lauf nachgeholt, mit dem Wissensstand des Monatsendes (ALFRED); seit dem
  17.11.2026 ohne den Vortageswert der Tagesreihen (Abschnitt 9c).
- **Start (Entscheidung 1):** Der erste Lauf protokolliert die Vorgeschichte ab Oktober 2012 (Kurse ab 2012, wie im
  Backtest) und nimmt die Position sofort nach dem aktuellen Zustand ein.
- **Protokoll (Entscheidung 3):** Jede Monatsbewertung steht mit den vier Signalen, dem Rohzustand und dem Zustand mit
  Haltepflicht im Buchzustand des Journals. Für protokollierte Monate gilt das Protokoll. Weicht eine Neuberechnung ab
  (zum Beispiel geänderte Yahoo-Kurse), wird das einmal laut gemeldet, nichts wird übernommen, das Buch läuft weiter.
- **Protokoll und Tresor (Jakob 15.11.2026):** Das Betriebsprotokoll enthält Zustände aus dem Tresorzeitraum (ab 2025).
  Aus dem Protokoll wird keine Wertentwicklung für diesen Zeitraum ausgewertet; es dient nur dem Zustand des Buchs.
- **Makrodaten:** FRED/ALFRED wird nur geladen, wenn eine Bewertung ansteht, und dann immer neu. Die Tabellen liegen im
  Betriebsbereich (`daten/betrieb/cache/makro`), getrennt vom Backtest-Cache. Ist FRED nicht erreichbar oder fehlt ein
  Signal, gibt es keinen neuen Zustand: Die Position bleibt, das Buch meldet es, der nächste Lauf holt nach.
- **Orders (Änderung von Jakob):**
  - Kauf in ganzen Stücken, Limit = Vortagesschluss + 2 % (abgerundet), wie in den anderen Büchern.
  - Verkauf des ganzen Bestands, Limit = Vortagesschluss − 2 % (aufgerundet), nicht als Market-Order. Grund: Wechsel
    auf „Risiko aus“ fallen oft auf unruhige Tage, die Eröffnungsauktion kann dann stark abweichen.
  - Verfällt ein Limit, kommt der Vorschlag am nächsten Abend wieder. Gehandelt wird nur, wenn der Bestand nicht zum
    Zustand passt und keine Order unterwegs ist (wie `RegimeStrategie` im Backtest).
  - Das Verkaufslimit ist eine Einstellung des Buchs (`buecher.regime.verkauf`). Risk-Manager und Senderiegel erlauben
    es nur dort und verlangen es dort; in allen anderen Büchern bleiben Verkäufe ohne Limit (Entscheidung 02.11.2026).
- **Bekannte Abweichungen vom Backtest:**
  - Der Backtest handelt zur Eröffnung ohne Limit. Im Betrieb kann ein verfallenes Limit Einstieg oder Ausstieg um
    einen Tag oder mehr verschieben.
  - FRED stellt den Wert eines Tages erst am Folgetag gegen 22 Uhr deutscher Zeit ein. Läuft der Tageslauf davor, fehlt
    im Monatsdurchschnitt von Zinskurve und Kreditaufschlag der Vortag. Der Backtest hat ihn mitgezählt.
  - Nach einer Teilausführung kauft das Buch nicht nach (der Backtest kennt keine Teilausführungen).
  - Der Trend nutzt die splitbereinigte Yahoo-Reihe (Split 25:1 am 23.02.2026). Das Signal ist ein Verhältnis und
    ändert sich dadurch nicht.
- **Zwei Bücher mit SPYI.DE:** Realbuch und „regime“ halten denselben Titel. Der Abgleich mit IBKR summiert je Titel;
  eine Abweichung stoppt beide Bücher, nicht den ganzen Lauf. Die Doppel-Order-Regel gilt je Buch.
- **Zweck:** V1 hat den Backtest nicht bestanden. Das Buch beobachtet nur und begründet nie echte Trades.

## 9a. Probelauf vom 15.11.2026 (Kopie des echten Journals, nichts gesendet)

- **Ergebnis:** Das Buch hat keinen Zustand und bleibt in Kasse (10.000 €), keine Vorschläge. Abgleich und alle anderen
  Bücher liefen normal.
- **Ursache:** Die US-Arbeitslosenquote für Oktober 2025 wurde nie veröffentlicht (ALFRED führt den Monat seit dem
  16.12.2025 ohne Wert). Die eingefrorene Sahm-Regel verlangt 15 lückenlose Monate bis zum jüngsten Monat. Sie ist
  deshalb seit der Bewertung vom 30.12.2025 nicht bestimmbar, und V1 hat ohne alle vier Signale keinen Zustand.
- **Dauer nach der eingefrorenen Regel:** bis der jüngste Monat Januar 2027 ist (Veröffentlichung Anfang Februar 2027),
  also voraussichtlich erste Bewertung am 26.02.2027.
- **Einordnung:** Trend, Zinskurve und Kreditaufschlag waren von Dezember 2025 bis Oktober 2026 bestimmbar; der Trend
  war durchgehend „an“. Im Backtest-Zeitraum bis 2024 gab es keine solche Lücke.
- **Entscheidung:** Jakob hat am 15.11.2026 die Betriebsregel für Datenlücken festgelegt (Abschnitt 9b).
- **Anzeige und Benachrichtigung:** Buchkarte mit Zustand, letzter und nächster Bewertung, Haltepflicht und den vier
  Signalen mit Wert und Schwelle; Zeile in der Kurzfassung am Bewertungstag, beim Start und bei einem Problem;
  Sofortmeldung bei Wechsel, Ausfall und Abweichung vom Protokoll.


## 9b. Betriebsregel für Datenlücken (festgelegt am 15.11.2026, nicht Teil von b628678)

Von Jakob am 15.11.2026 festgelegt, nach dem Probelauf (Abschnitt 9a). Die Regel gehört nicht zur Festlegung b628678
und hat ausdrücklich keine Wirkung auf das Urteil „V1 nicht bestanden“ (Abschnitt 7e).

- **Ursache der Lücke:** US-Shutdown im Herbst 2025. Die Arbeitslosenquote für Oktober 2025 wurde nie erhoben; ALFRED
  führt den Monat ohne Wert.
- **Regel:** Die Sahm-Regel rechnet über die vorhandenen Monate und überspringt die Lücke. Kein Wert wird geschätzt.
  - Fenster wie bisher: die 15 Kalendermonate bis zum jüngsten veröffentlichten Monat m.
  - Ū3 eines vorhandenen Monats = Mittel der letzten drei veröffentlichten Werte im Fenster bis zu diesem Monat (über
    die Lücke hinweg, also aus höchstens vier Kalendermonaten).
  - S = Ū3_m − min(Ū3 der vorhandenen Monate unter m−12 … m−1). Der fehlende Monat hat kein Mittel.
  - Schwelle unverändert: „aus“ ab 0,50 Prozentpunkten.
- **Grenzen:** Fehlt im Fenster mehr als ein Monat, gibt es keinen Zustand und die Meldung wie bisher. Eine zu kurze
  Historie ist keine Lücke.
- **Code:** eigene Funktion `sahm_wert_bei_datenluecke` in `engines/regime/signale.py`. `sahm_wert` ist unverändert;
  `arbeitsmarkt_aus` nutzt die neue Funktion nur, wenn `sahm_wert` nicht bestimmbar ist. So bleibt sichtbar, was sich
  gegenüber b628678 geändert hat. Die Prüfsumme im Test zeigt auf den neuen Stand (Commit 65060e3).
- **Identität auf lückenlosen Daten:**
  - Test: Auf lückenlosen Reihen liefert die Lückenregel exakt den Wert von `sahm_wert`, und alle Verläufe (V1, D1–D4)
    sind gleich wie mit dem Code aus b628678.
  - Lauf über den gesamten Backtest-Zeitraum (`tools/pruefe_regime_datenluecke.py`, Bericht
    `docs/berichte/2026-11-15_regime_datenluecke.md`): 156 Monatsenden 2012–2024, Signale, Rohzustand und Zustand für
    V1 und D1–D4 identisch, Sahm-Wert an allen 156 Monatsenden gleich. Das war kein Backtest und zählt nicht als Lauf.
- **Anzeige:** Buchkarte und Monatsmeldung weisen aus, wenn der Arbeitsmarkt mit dieser Regel gerechnet wurde.
- **Zweiter Probelauf (15.11.2026, Kopie des echten Journals, nichts gesendet):** Das Buch hat einen Zustand.
  - Start mit Vorgeschichte Oktober 2012 bis Oktober 2026 (169 Monate). Die Wechsel bis Ende 2023 stimmen mit dem
    Backtest überein; danach: März 2025 auf „Risiko aus“, Juli 2025 zurück auf „Risiko an“.
  - Bewertung vom 30.10.2026: Risiko an. Trend an (11,63 gegen 10,95), Zinskurve an (0,91 Pp.), Kreditaufschlag an
    (1,46 gegen 1,62 Pp.), Arbeitsmarkt an (Sahm-Wert 0,00 Pp., mit der Betriebsregel für Datenlücken gerechnet).
  - Vorschlag: Kauf 838 × SPYI.DE, Limit 11,92 € (Kurs 11,69 €), vom Risk-Manager frei; das Buch ist zum Senden
    gesperrt. Nächste Bewertung 30.11.2026.

## 9c. Datenstand der Makroreihen im Betrieb (Befund 4, Jakob 16.11.2026; ergänzt am 17.11.2026)

Datierte Ergänzung der Betriebsregel aus Abschnitt 9, Plan von Jakob am 16.11.2026 freigegeben. Sie betrifft nur das
Schattenbuch im Betrieb und hat keine Wirkung auf das Urteil „V1 nicht bestanden“. `engines/regime/signale.py` bleibt
unverändert (Prüfsummen-Test); begrenzt wird nur die Makrofunktion, die die Signale im Betrieb bekommen
(`betrieb/regimebuch.py`, `makro_mit_datenstand`). Diese Änderung an `docs/REGIME.md` bricht den Freeze der
Festlegungsprüfung (7g); vor einem neuen Regime-Lauf ist eine neue Festlegung nötig. Das ist gewollt.

- **Anlass (Befund 4 der unabhängigen Prüfung):** Die Signale zählen bei Zinskurve und Kreditaufschlag den Wert vom Vortag
  des Monatsendes mit. FRED hat ihn am Bewertungsabend meist noch nicht (Abschnitt 9, bekannte Abweichungen). Eine
  spätere Neuberechnung enthält ihn; liegt ein Signal nahe der Schwelle, meldete das Buch fälschlich „geänderte
  Kurshistorie?“. Eine nachgeholte Bewertung sah aus demselben Grund einen Tag mehr als eine pünktliche.
- **Datenstand im Protokoll:** Jeder neue Protokolleintrag hält je Makroreihe das Datum der letzten verwendeten
  Beobachtung fest (`datenstand`). Die Neuberechnung bekommt für protokollierte Monate genau diesen Stand.
- **Alte Einträge ohne Datenstand:** Weicht die Neuberechnung ab und verschwindet die Abweichung, wenn der Vortageswert
  weggelassen wird, nennt die Meldung „Ursache: Datenstand“ statt „geänderte Kurshistorie?“. Das Protokoll gilt
  weiter, jede Abweichung wird einmal gemeldet.
- **Nachgeholte Bewertung (Entscheidung Jakob 16.11.2026):** Sie zählt bei den Tagesreihen (T10Y3M, BAA10Y) die
  Beobachtung vom Vortag des Monatsendes nicht mit und sieht damit dasselbe wie eine pünktliche. Die Arbeitslosenquote
  (Monatsreihe) bleibt unverändert. Damit ändert sich die Regel „Wissensstand des Monatsendes“ aus Abschnitt 9 für
  nachgeholte Bewertungen.
- **Grenzfall:** Hat FRED den Vortageswert am Abend einer pünktlichen Bewertung ausnahmsweise schon (Lauf nach etwa
  22 Uhr), zählt die pünktliche Bewertung ihn mit. Das Protokoll hält diesen Stand fest; eine spätere Neuberechnung
  meldet deshalb keine Abweichung.
- **Tests:** `tests/betrieb/test_regime_datenstand.py` (pünktlich ohne Vortageswert, spätere Neuberechnung, alter
  Eintrag, echte Abweichung, nachgeholte Bewertung).
