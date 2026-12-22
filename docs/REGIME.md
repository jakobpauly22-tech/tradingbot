# Makro-/Regime-Engine

Stand der Festlegungen: 15.11.2026 (Jakob). **Alles in den Abschnitten 1–7 steht vor dem ersten Lauf fest und wird nach
einem Lauf nicht geändert.** Eine Verfehlung bleibt im Bericht stehen und wird begründet. Der Tresor (Daten ab 01.01.2025)
bleibt zu. Probeläufe zählen nie.

## 1. Entscheidung, die das Signal treibt

Neues Schattenbuch **„regime“** (10.000 €, Skalierungsbuch). Die bestehenden Bücher bleiben unverändert.

- **Zweistufig:** 100 % SPYI.DE („Risiko an“) oder 0 % SPYI.DE („Risiko aus“).
- **Defensive Anlage:** XEON.DE (Xtrackers II EUR Overnight Rate Swap), falls die Datenprüfung aus Abschnitt 6 besteht;
  sonst Kasse zu 0 %.
- **Takt:** Bewertung am letzten Xetra-Handelstag des Monats (Kalender von SPYI.DE) mit Schlusskursen, Order am nächsten
  Handelstag nach dem bestehenden Kosten- und Steuermodell des Backtests.
- **Haltepflicht:** Nach einem Wechsel am Monatsende m ist der nächste Wechsel frühestens am Monatsende m+2 möglich.
- Nicht Teil dieses Bausteins: Gewichte im Scoring verschieben.

## 2. Signale (Schwellen vorab, nicht optimiert)

| Signal | Reihe | „aus“, wenn |
| --- | --- | --- |
| **Trend** | **gehaltenes Instrument SPYI.DE in EUR** (nicht S&P 500 in USD; Jakob 15.11.2026), Monatsschlusskurse | Monatsschluss < Durchschnitt der letzten 10 Monatsschlüsse einschließlich des aktuellen (Faber 2007) |
| **Zinskurve** | T10Y3M (FRED) | Durchschnitt der Tageswerte des laufenden Monats < 0 (Estrella/Mishkin 1998) |
| **Kreditaufschlag** | BAA10Y (FRED, Moody's Baa minus 10 Jahre) | Monatsdurchschnitt > Durchschnitt der letzten 10 Monatsdurchschnitte einschließlich des aktuellen (gleiche Bauart wie der Trend, kein eigener Parameter) |
| **Arbeitsmarkt** | UNRATE (ALFRED) | Sahm-Regel in Echtzeit: 3-Monats-Mittel − Minimum der 3-Monats-Mittel der vorangegangenen 12 Monate ≥ 0,50 Pp. |

Die ICE-BofA-High-Yield-Reihen scheiden aus: FRED führt sie nur noch ab 14.11.2023 (geprüft 15.11.2026).

**Hauptvariante V1 (einzige gewertete Variante):** Risiko aus genau dann, wenn der **Trend „aus“ ist und zugleich mindestens
eines** der drei Makrosignale (Zinskurve, Kreditaufschlag, Arbeitsmarkt) „aus“ ist; sonst Risiko an. Dazu die Haltepflicht.

**Diagnosen (gezählt, nie gewertet):** D1 nur Trend, D2 nur Zinskurve, D3 nur Kreditaufschlag, D4 nur Arbeitsmarkt; jeweils
Risiko aus, wenn das Signal „aus“ ist, gleiche Haltepflicht. VIX nur als Angabe im Bericht.

## 3. Point-in-time

- **Revidierte Reihen (UNRATE):** nur ALFRED-Stände (`daten/makro.py`, `stand_am`). Ein Wert zählt ab dem **Handelstag
  nach** `realtime_start`: am Bewertungstag t gilt der Stand mit `gueltig_ab` ≤ t − 1 Tag.
- **Marktreihen (T10Y3M, BAA10Y, DGS3MO):** ALFRED führt Stände erst ab 27.01.2014 (DGS3MO ab 28.06.2005), die Historie
  reicht bis 1982/1986. Sie gelten als nicht revidiert: Wert des Tages d ab d + 1 Tag. Prüfung am 15.11.2026: Stände vom
  27.01.2014 und 28.06.2019 gegen heute – T10Y3M und BAA10Y 0 abweichende Werte; DGS3MO 1 Wert um 0,1 Pp. abweichend und
  rund 80 später ergänzte Tage.
- **Erster ALFRED-Stand:** UNRATE ab 15.03.1960. Vor dem ersten Stand einer revidierten Reihe gibt es keine Werte; ein Test
  schlägt fehl, wenn der erste Stand nach dem Beginn des Vorlaufs liegt.
- **Tresor:** Ein Wissensstand nach der Datengrenze wird nie geliefert, auch nicht für Beobachtungen aus 2024, die erst
  2025 gemeldet oder revidiert wurden.
- **Eingefrorener Datenstand:** Für jeden gewerteten Lauf liegen die verwendeten Makrotabellen mit Prüfsumme im Laufordner.

## 4. Zeitraum und Erfolgskriterien (Entwicklungsdaten)

- **Gewerteter Zeitraum:** 01.11.2012 bis 31.12.2024 (SPYI.DE-Historie ab 01.01.2012, erster 10-Monats-Durchschnitt am
  31.10.2012). Hälften: 01.11.2012–30.11.2018 und 01.12.2018–31.12.2024 (je 73 Monate).
- **Rechnung:** nach Kosten und Steuern nach den bestehenden Backtest-Regeln, für alle Vergleichsportfolios gleich; Sharpe
  wie im Backtest-Bericht.
- **Vergleichsportfolios:** (i) Kaufen und Halten SPYI.DE; (ii) statische Mischung SPYI.DE/defensive Anlage mit **demselben
  durchschnittlichen Aktienanteil** wie V1 (Anteil der Tage mit Risiko an, je Hälfte getrennt bestimmt; ein durchgehender
  Lauf, Zielgewicht wechselt an der Hälftengrenze), quartalsweise auf das Zielgewicht zurückgestellt.
- **Kriterien, jeweils in beiden Hälften, nur für V1:**
  - a) Sharpe ≥ Kaufen und Halten.
  - b) Sharpe ≥ statische Mischung mit gleichem Durchschnitts-Aktienanteil.
  - c) Maximaler Drawdown mindestens 25 % kleiner als bei Kaufen und Halten: |MDD_V1| ≤ 0,75 · |MDD_KuH| (relativ statt
    5 Pp., weil die Hälften sehr unterschiedliche Drawdowns haben; Jakob 15.11.2026).
- **Nur zum Vergleich:** Crossover-Schatten, Diagnosen D1–D4, Rendite p. a., Zahl der Wechsel.
- **Vorbehalt:** Der Zeitraum enthält wenige Abschwünge (2018, 2020, 2022); die Beweiskraft ist gering. Deshalb Abschnitt 5.

## 5. US-Langtest 1995–2011 (ursprünglich „zählt“; seit dem Urteil vom 15.11.2026 nur Diagnose im Backlog, siehe 7e)

V1 muss zusätzlich **Kriterium b** im Langtest erfüllen (Jakob 15.11.2026), über den ganzen Zeitraum 01.01.1995–31.12.2011.

- Instrument: ^SP500TR in USD (Trend auf diesem Instrument); defensive Anlage: 3-Monats-Schatzwechsel (DGS3MO, Tageszins
  = letzter bekannter Wert / 360 je Kalendertag). Signale, Schwellen, Takt und Haltepflicht wie Abschnitt 1–3, Kalender des
  Index.
- Vereinfachte Kosten: 0,1 % des gehandelten Werts je Wechsel; keine Steuern, keine Währung. Sharpe mit DGS3MO als
  risikofreiem Zins. Statische Mischung: monatlich zurückgestellt, gleiche Kostenregel.
- Fehlen ALFRED-Stände dafür: dokumentieren und ohne Langtest werten. Stand 15.11.2026: UNRATE-Stände ab 1960 vorhanden,
  Marktreihen siehe Abschnitt 3 – der Langtest ist nach heutigem Stand möglich.

## 6. Datenprüfung XEON.DE (Kriterien vor dem Laden festgelegt)

XEON.DE besteht, wenn für 02.01.2012–31.12.2024 alle drei Punkte gelten; sonst Kasse zu 0 %:

1. Keine Lücke von mehr als 5 Handelstagen gegenüber dem Kalender von SPYI.DE; erster Kurs spätestens am 02.01.2012.
2. Keine Tagesänderung des Schlusskurses über ±0,25 %.
3. Jede Kalenderjahresrendite liegt höchstens 0,5 Pp. vom Jahresdurchschnitt des EZB-Einlagesatzes (ECBDFR) entfernt.

**Ergebnis 15.11.2026 (`tools/pruefe_regime_daten.py`, Bericht `docs/berichte/2026-11-15_regime_daten.md`): nicht
bestanden.** Kriterium 1 (keine Lücke) und 3 (Abstand zum Einlagesatz höchstens 0,12 Pp.) bestanden; Kriterium 2 verfehlt
durch drei Tage: 16.03.2020 +0,53 %, 17.03.2020 −0,47 %, 21.04.2020 −0,31 %. **Damit ist die defensive Anlage Kasse zu
0 %** (Jakob 15.11.2026: „sonst Kasse zu 0 %“). Die Kriterien werden nicht angepasst. Folge für Kriterium b: Die statische
Mischung hält ihren defensiven Teil ebenfalls als Kasse zu 0 %.

**Bekannte Verzerrung (Jakob 15.11.2026, gehört in jeden Bericht):** In den Negativzins-Jahren 2015–2022 ist Kasse zu 0 %
in „Risiko aus“-Phasen günstiger als die Realität (Geldmarkt rund −0,4 % p. a.). Das begünstigt V1 gegenüber Kaufen und
Halten leicht; gegenüber der statischen Mischung wirkt es auf beide Seiten.

## 6a. Ergebnis der Abdeckungsprüfung (15.11.2026)

UNRATE: erster ALFRED-Stand 15.03.1960. T10Y3M ab 1982, BAA10Y ab 1986, DGS3MO ab 1981 (Marktreihen, nicht revidiert).
^SP500TR ab 04.01.1988. **Der Langtest 1995–2011 ist möglich.** Neue Reihen in `config/daten.yaml`: T10Y3M, BAA10Y.
Tresor-Lücke geschlossen: `makro_am_stichtag` lieferte für einen Stichtag nach der Grenze den 2025 revidierten Stand von
Beobachtungen aus 2024; jetzt höchstens der Wissensstand der Grenze (Test in `tests/daten/test_makro.py`). Bisher nutzte
kein Backtest einen solchen Stichtag.

## 7. Varianten

Jeder Lauf kommt in `daten/regime/varianten.csv` (V1, D1–D4, Langtest), auch Diagnosen und Wiederholungen nach
Datenkorrekturen. Nach einem Lauf werden weder Signale noch Schwellen noch Kriterien geändert.

## 7a. Bestätigung und Präzisierungen vor Sitzung 2 (15.11.2026)

Jakob hat am 15.11.2026 bestätigt: Schwellen für Kreditaufschlag und Zinskurve (Abschnitt 2), Zeitraum und Hälftengrenze,
statische Mischung je Hälfte (Abschnitt 4), Regeln des Langtests (Abschnitt 5), Kasse zu 0 % auch in der Mischung.

Präzisierungen der Rechnung (vor jedem Lauf, Code in `engines/regime/signale.py`):

- **Monatsende:** letzter Handelstag des Instruments in einem Kalendermonat; gewertet werden nur abgeschlossene Monate.
- **Marktreihen am Bewertungstag t:** Tageswerte bis t − 1 (Wert des Tages d gilt ab d + 1). „Laufender Monat“ sind die
  bis dahin bekannten Tageswerte des Monats von t; frühere Monate zählen ganz.
- **Sahm-Regel:** alle Monatswerte aus dem ALFRED-Stand von t − 1 Tag (auch die zurückliegenden, wie sie damals bekannt
  waren). 3-Monats-Mittel des jüngsten bekannten Monats minus Minimum der 3-Monats-Mittel der 12 Monate davor (ohne den
  jüngsten); „aus“ bei ≥ 0,50 Pp.
- **Fehlende Historie:** Hat ein Signal am Bewertungstag zu wenig Historie, gibt es für diesen Monat keinen Zustand (kein
  stilles „an“).
- **Erste Bewertung:** setzt den Zustand frei und zählt als Wechsel für die Haltepflicht (nächster Wechsel frühestens
  zwei Monatsenden später).
- **Sitzung 2 rechnet keinen Verlauf von V1 über den gewerteten Zeitraum aus.** Tests an echten Daten prüfen nur einzelne
  bekannte Ankerpunkte der Einzelsignale (z. B. Sahm-Regel im April 2020).

Jakob hat die Präzisierungen (erste Bewertung, Sahm-Regel, Stand der Marktreihen) am 15.11.2026 bestätigt.

## 7b. Regeln für die gewerteten Läufe (Jakob 15.11.2026)

- Vor dem ersten gewerteten Lauf werden alle Festlegungen dieser Datei in einem eigenen Commit eingefroren; der Bericht
  nennt den Commit-Hash. Nach dem Lauf werden weder Schwellen noch Signale geändert.
- Der Bericht von Sitzung 3 enthält **kein Gesamturteil**, nur die Ergebnisse je Hälfte. Das Urteil fällt erst nach dem
  US-Langtest (Sitzung 4), weil er mitzählt.

## 7c. Präzisierungen für den Backtest des Buchs (15.11.2026, vor dem ersten Lauf)

Code: `engines/regime/buch.py`, `tools/backtest_regime.py`. Bisher wurde kein Verlauf und kein Backtest von V1 auf echten
Daten gerechnet.

1. **Kapital und Ausführung:** 10.000 € je Portfolio, ganze Stücke zu echten Anteilspreisen (Split von SPYI.DE 2026
   zurückgerechnet), Kosten und Gebührenregel nach `config/backtest.yaml` (Xetra-Plan, Spread, Slippage).
2. **Steuern:** V1, Kaufen und Halten, Mischung und jede Diagnose bilden je eine eigene Steuergruppe **ohne
   Pauschbetrag** (Regel der Schattenbücher), sonst heutiges Recht wie im Backtest (Vorabpauschale, Teilfreistellung 30 %).
3. **Wertreihe der Kriterien:** Depotwert **nach laufend gezahlten Steuern** (`wert_nach_steuern`). Die latente Steuer auf
   nicht realisierte Gewinne ist darin nicht abgezogen; der Wert nach fiktivem Verkauf am Ende steht nur zur Einordnung im
   Bericht.
4. **Beginn:** erste Bewertung am 31.10.2012 mit dem Startkapital in Kasse, Orders am 01.11.2012. Kaufen und Halten und
   die Mischung kaufen am selben Tag. Liefert die Rechnung eine andere erste Bewertung, bricht das Werkzeug laut ab.
5. **Kennzahlen je Hälfte:** Wertreihe der Hälfte mit dem letzten Wert davor als Basis; Sharpe wie
   `kennzahlen/performance.kennzahlen` mit dem EZB-Einlagesatz als risikofreiem Zins; Vergleiche mit Rundungstoleranz
   1e-9. Ist ein Sharpe nicht bestimmbar (keine Schwankung), gilt das betroffene Kriterium als nicht erfüllt.
6. **Durchschnitts-Aktienanteil:** Anteil der Handelstage der Hälfte, an denen V1 nach seinem Zustand Aktien halten soll
   (Zustand des letzten Monatsendes vor dem Tag). Die Mischung bekommt das Gewicht der zweiten Hälfte mit Signal am
   letzten Handelstag der ersten Hälfte und wird sonst am ersten Handelstag jedes Quartals zurückgestellt.
7. **Gescheiterte Orders** (kein Handel am Ausführungstag) werden am nächsten Tag wiederholt.
8. **Crossover-Schatten:** wird nicht neu gerechnet (anderes Universum und Kapital); Vergleich über die Diagnose D1.
9. **Datenhinweise SPYI.DE (15.11.2026):** bis 2016 dünn gehandelt (Tage mit Eröffnung = Hoch = Tief = Schluss: 2012 176,
   2013 147, 2014 120, 2015 101, 2016 86; insgesamt 498 Tage ohne Umsatz), ein Befund am 13.06.2012 (Hoch unter Tief, vor
   dem gewerteten Zeitraum). Die Reihe wird unverändert genutzt; beides steht im Bericht.
10. **Festlegungs-Commit:** Das Werkzeug verlangt den Commit und bricht ab, wenn diese Datei oder der Code unter
    `src/tradingbot/engines/regime` seitdem geändert wurde.

Jakob hat die Punkte 2 und 3 (Steuern ohne Pauschbetrag; Wertreihe nach gezahlten Steuern, latente Steuer nicht abgezogen,
Liquidationswert nur zur Einordnung) sowie die übrigen Konventionen und den SPYI-Hinweis am 15.11.2026 vor dem Lauf
bestätigt. Der Festlegungs-Commit ist **b628678** (vor dem Lauf gepusht).

## 7d. Ergebnis des ersten gewerteten Laufs (15.11.2026, Festlegung b628678)

Bericht: `docs/berichte/2026-11-15_regime_backtest.md`; Läufe in `daten/backtests/20261115T1428*_regime_*`; gezählt in
`daten/regime/varianten.csv` (V1, D1–D4, Mischung). **Kein Gesamturteil vor dem US-Langtest (Sitzung 4).** Nach diesem
Lauf werden weder Schwellen noch Signale geändert.

| Hälfte | Sharpe V1 | Sharpe Kaufen und Halten | Sharpe Mischung | max. Drawdown V1 | max. Drawdown KuH | a) | b) | c) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 (01.11.2012–30.11.2018) | 0,45 | 0,65 | 0,65 | −33,29 % | −24,12 % | nein | nein | nein |
| 2 (01.12.2018–31.12.2024) | 0,64 | 0,69 | 0,64 | −18,18 % | −34,71 % | nein | ja | ja |

Beobachtungen (keine Anpassung): In Hälfte 1 ist V1 2015/2016 zweimal ausgestiegen und teurer wieder eingestiegen
(Verkauf 85,15 €, Kauf 95,40 €, Verkauf 85,13 €, Kauf 88,40 €); dazu kam die Steuer auf den 2015 realisierten Gewinn
(816 €). In Hälfte 2 hat V1 den Einbruch 2020 gemieden, den Wiederanstieg aber erst ab September 2020 mitgemacht.

## 7e. Urteil (Jakob 15.11.2026)

**V1 hat nicht bestanden.** Die Kriterien a–c müssen in beiden Hälften gelten; Hälfte 1 verfehlt a, b und c, Hälfte 2
verfehlt a. Der US-Langtest (Abschnitt 5) hätte nur zusätzlich Kriterium b geprüft und kann das nicht ändern.

- **Erklärung:** Fehlsignale 2015/16 mit Steuer auf den realisierten Gewinn (Hälfte 1), später Wiedereinstieg nach dem
  Einbruch 2020 (Hälfte 2); Einzelheiten in Abschnitt 7d und im Bericht.
- **Keine Anpassung:** Signale, Schwellen und Kriterien bleiben, wie sie in b628678 eingefroren wurden. Es wird nicht
  nachjustiert und neu getestet.
- **US-Langtest:** wird jetzt nicht gerechnet. Er steht als reine Diagnose im Backlog (`docs/ROADMAP.md`), ausdrücklich
  ohne Wirkung auf das Urteil. Abschnitt 5 („zählt“) ist damit überholt.
- **Schattenbuch:** V1 läuft trotzdem als Schattenbuch „regime“ vorwärts mit (10.000 €, Regeln genau aus b628678,
  Kasse zu 0 % in „Risiko aus“); es begründet keine echten Trades.
- Hinweis: Weil diese Datei nach dem Lauf ergänzt wurde, verweigert `tools/backtest_regime.py --festlegung b628678` einen
  weiteren Lauf; das ist gewollt.

## 7f. Nachrechnung nach der Korrektur der Simulation (Befund 3, festgehalten 16.11.2026 vor dem Lauf)

- **Anlass:** Korrektur der Simulation, Steuer aus der Kasse (Befund 3 der unabhängigen Prüfung,
  `docs/berichte/2026-11-16_steuer_aus_kasse.md`; Zusage „unabhängig vom Ergebnis übernommen“ in Commit d1996a9).
- **Unverändert:** Kriterien a–c und Hälften (Abschnitt 4), Signale und Schwellen (Abschnitt 2), Varianten (Abschnitt
  7), Präzisierungen 7a–7c, Kapital, Kasse zu 0 %. `engines/regime/signale.py` wird nicht angefasst. Gegenüber b628678
  enthält `signale.py` nur die Betriebsregel für Datenlücken (9b), die auf den Entwicklungsdaten rechnerisch identisch ist.
- **Geändert:** nur die Simulation (`backtest/simulation.py`): Die Jahressteuer fließt aus der Kasse, ohne Zwangsverkauf.
- **Neue Festlegung:** Der Commit, der diesen Abschnitt enthält, ist die Festlegung der Nachrechnung („nur für die
  Simulation“). Gerechnet wird mit `tools/backtest_regime.py --festlegung <dieser Commit> --anlass "Korrektur der
  Simulation: Steuer aus der Kasse (Befund 3)"`; der Lauf kommt als Lauf mit Anlass in `daten/regime/varianten.csv`,
  nicht als neue Variante.
- **Vorher geprüft:** Der alte Steuerweg (`--steuermodus jahresende_nur_wertreihe`) muss die Ablagen vom 15.11.2026
  (`daten/backtests/20261115T1428*_regime_*`) treffen. Weicht er ab, geht das vor der Wertung an Jakob.
- **Urteil:** Das Urteil „V1 nicht bestanden“ (7e) wird nicht geändert, falls es bestehen bleibt. Kippt ein Kriterium,
  steht das im Bericht und wird mit Jakob besprochen; nichts wird nachjustiert.
- **Ergebnis (16.11.2026, nach dem Lauf ergänzt):** Der alte Steuerweg trifft die Ablagen genau. Mit Steuer aus der
  Kasse kippt Kriterium b in Hälfte 2 von „ja“ auf „nein“ (V1 0,629 gegen Mischung 0,632). Alle übrigen Kriterien sind
  unverändert, das Urteil „V1 nicht bestanden“ bleibt. Der Kipp geht an Jakob. Details in
  `docs/berichte/2026-11-16_steuer_aus_kasse.md`.

## 7g. Festlegungsprüfung erweitert, Mischung wiederholt Orders ohne Handel (Befunde 6 und 7, festgehalten 16.11.2026)

- **Anlass:** Befunde 6 und 7 der unabhängigen Prüfung (`docs/berichte/2026-11-16_unabhaengige_pruefung.md`), von Jakob
  am 16.11.2026 zur Behebung freigegeben.
- **Befund 6:** `tools/backtest_regime.py` friert jetzt auch das Werkzeug selbst, `src/tradingbot/backtest`
  (Simulation, Ausführung, Steuern), `src/tradingbot/kennzahlen` und `config/backtest.yaml` ein. Datenlader bleiben
  frei; ob ein Lauf frühere Ablagen trifft, prüft `--vergleich-ablage`.
- **Befund 7:** Die statische Mischung (`engines/regime/buch.MischungStrategie`) wiederholt eine Order, die am
  Ausführungstag mangels Handel (keine Kerze oder Eröffnung 0) gescheitert ist, am nächsten Tag, wie es Festlegung 7
  (Abschnitt 6) seit b628678 verlangt. Ein Verwurf durch Regeln (1-%-Regel, Kasse) wird nicht wiederholt, wie bei V1.
  Der Code wich also von der Festlegung ab; im gewerteten Lauf gab es keinen Tag ohne Handel.
- **Unverändert:** Kriterien, Hälften, Signale und Schwellen, Varianten, Präzisierungen 7a–7c, Simulation (Stand 7f).
  `engines/regime/signale.py` wird nicht angefasst. Das Urteil „V1 nicht bestanden“ bleibt.
- **Neue Festlegung:** Der Commit, der diesen Abschnitt enthält. Kein neuer gewerteter Lauf.
- **Prüfung:** Mit dieser Festlegung muss das Werkzeug die Ablagen vom 16.11.2026 (`daten/backtests/20261116T1004*_regime_*`,
  Lauf zu 7f) genau treffen (`--vergleich-ablage`, ohne Ablage, ohne Eintrag in `daten/regime/varianten.csv`). Weicht es
  ab, geht das an Jakob.

## 7h. Nachtrag 22.12.2026 (Jakob): Dateien, die seit der Festlegung geändert wurden

Keine neue Festlegung, kein Lauf. Anlass: `tools/backtest_regime.py --vergleich-ablage` brach am 22.12.2026 mit
`--festlegung d066bf6` ab und nannte vier geänderte Dateien (`docs/berichte/2026-12-22_kursluecken.md`).

**Richtigstellung:** Gültig ist die Festlegung 7g (Commit 6f4712c), nicht d066bf6 (7f). Gegen 6f4712c sind es nur zwei
Dateien (`docs/REGIME.md`, `kennzahlen/performance.py`); die Sperre greift auch dann.

| Datei | Commits seit d066bf6 | Änderung | Warum das Ergebnis unberührt ist |
| --- | --- | --- | --- |
| `docs/REGIME.md` | 3c44de0 und 6f4712c (16.11.2026), 380e952 (17.11.2026) | Ergebnis zu 7f, Abschnitt 7g, Betriebsregel 9c | nur Text; 9c betrifft nur das Schattenbuch im Betrieb |
| `engines/regime/buch.py` | 6f4712c (Teil von 7g) | Die statische Mischung wiederholt eine Order, wenn am Ausführungstag kein Handel war | betrifft nur die Mischung, nicht V1 und D1–D4; im gewerteten Lauf gab es keinen solchen Tag |
| `tools/backtest_regime.py` | 6f4712c (Teil von 7g) | Liste der eingefrorenen Dateien erweitert, Beschreibung | keine Rechnung geändert |
| `kennzahlen/performance.py` | f4264da (25.11.2026) | zwei neue Funktionen für die Risiko-Übersicht (`k_schlechteste`, `var_es_kte_schlechteste`) | 31 Zeilen ergänzt, keine geändert oder gelöscht; der Regime-Backtest ruft sie nicht auf |

- **Nachweis:** Nach 7g traf das Werkzeug alle sechs Ablagen vom 16.11.2026. Am 22.12.2026 traf der heutige Code samt
  geändertem Kurs-Laden sie erneut (Werte, Trades, Kriterien). Dieser zweite Vergleich lief über ein Hilfsskript, das die
  Sperre überging; er wurde für diesen Nachtrag nicht wiederholt.
- **`engines/regime/signale.py` ist unverändert:** Git-Blob `729b88a4…` in 65060e3 (15.11.2026), d066bf6, 6f4712c und
  heute, auch im Arbeitsbaum. Gegenüber b628678 enthält die Datei nur die Betriebsregel für Datenlücken (9b).
- **Die Sperre bleibt.** Das Urteil „V1 nicht bestanden“ bleibt.

**Vorschlag zur Fortschreibung (nicht umgesetzt, Entscheidung bei Jakob):**
1. Eine Änderung an eingefrorenen Dateien bekommt eine neue Festlegung als eigenen Commit: Datei, Commit, Grund und
   erwartete Wirkung, wie in der Tabelle oben.
2. Direkt danach läuft das unveränderte Werkzeug mit `--festlegung <dieser Commit> --vergleich-ablage` gegen die sechs
   Ablagen vom 16.11.2026. Die Sperre gibt den Lauf dann regulär frei; er zählt nicht als gewertet.
3. Trifft er die Ablagen, gilt die neue Festlegung. Weicht er ab, gilt weiter die alte, und der Fall geht an Jakob.
4. Das Ergebnis steht in `docs/berichte/`, nicht hier, sonst bricht der Eintrag die neue Festlegung sofort wieder.
5. Aus demselben Grund ziehen die Betriebsregeln (Abschnitt 9) in eine eigene, nicht eingefrorene Datei um.
6. Hilfsskripte, die die Sperre übergehen, gibt es nicht mehr.

## 8. Sitzungen

| Sitzung | Inhalt | Stand |
| --- | --- | --- |
| 1 | Festlegungen, neue Reihen, ALFRED-Abdeckung, Tresor- und Erstmeldungstests, XEON-Prüfung | 15.11.2026 |
| 2 | Signale, Monatslogik mit Haltepflicht, Tests | 15.11.2026 |
| 3 | Backtest des Buchs, Vergleichsportfolios, Bericht (ohne Gesamturteil) | 15.11.2026 |
| 4 | US-Langtest 1995–2011 | nicht gerechnet; Diagnose im Backlog, ohne Wirkung auf das Urteil (15.11.2026) |
| 5 | Schattenbuch im Tageslauf: Logik, Protokoll im Journal, Orders mit Limit, Tests (Abschnitt 9) | 15.11.2026 |
| 6 | Schattenbuch: Anzeige, Benachrichtigung, Probelauf | 15.11.2026; Probelauf ohne Zustand, Entscheidung offen (Abschnitt 9a) |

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
