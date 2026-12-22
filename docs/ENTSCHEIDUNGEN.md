# Entscheidungsprotokoll

Wichtige Entscheidungen, so festgehalten, dass man später prüfen kann, ob die Erwartung eingetroffen ist.

## Regel

- Eingetragen wird nur, was Regeln, Geld, Methode oder Zeitplan des Bots spürbar ändert, keine Umsetzungsdetails.
- Einträge werden nach dem Anlegen nicht umgeschrieben. Die Auswertung kommt als eigener, datierter Zusatz unter
  „Auswertung“ dazu; in der Übersicht ändert sich nur die Spalte „Ergebnis“.
- Neue Einträge nur mit Erwartung und Prüftermin.
- Ergebnis: offen / eingetroffen / nicht eingetroffen / nicht prüfbar.
- Vetos von Jakob („hätte mit Echtgeld abgelehnt“) gehören nicht hierher. Sie stehen im Veto-Protokoll der Roadmap
  (Claude-Doc; Ablauf im Skill `freigabe-pruefen`). Die Kopie `docs/ROADMAP.md` enthält das Protokoll nicht.

Die Einträge 1 bis 10 wurden am 22.12.2026 rückwirkend aus `docs/` und `git log` angelegt. „Damals nicht festgehalten“
heißt: In diesen Quellen steht dazu nichts. Erwartungen und Prüftermine, die Jakob später festgelegt hat, sind mit
„festgelegt am … (Jakob)“ gekennzeichnet; „damals nicht festgehalten“ bleibt daneben stehen. War bei der Entscheidung
oder beim Anlegen schon ein Teil des Ergebnisses bekannt, steht es beim Eintrag.

## Übersicht

| Nr. | Datum | Entscheidung | prüfen am | Ergebnis |
| --- | --- | --- | --- | --- |
| 1 | 02.11.2026 | Fundamental-Score geht nicht als Stockpicker ins Paper Trading; A und B laufen als Schatten | 2028-01-05 (vorläufig) | offen |
| 2 | 02.11.2026 | Technik ist kein Renditebaustein; echtes Geld bleibt im Core | 2028-01-05 (vorläufig) | offen |
| 3 | 03.11.2026 | Phase 2 mit dokumentierter Ausnahme abgeschlossen, Grenze unverändert | – | nicht prüfbar |
| 4 | 15.11.2026 | Regime V1 nicht bestanden, nicht nachjustiert; läuft als Schattenbuch | 2028-01-05 (vorläufig) | offen |
| 5 | 25.11.2026 / 01.12.2026 | SEC-Lücke aus den XBRL-Instanzen ergänzen, scharf ab 16.01.2027 | 2027-01-08, danach 2027-01-16 | offen |
| 6 | 03.12.2026 | US-Käufe von P als Tagesorder statt Limit-On-Open | 2027-01-05 | offen |
| 7 | 18.12.2026 | Datenkorrektur Bewertung, wirksam ab 04.01.2027 | 2027-01-04 | offen |
| 8 | 21.12.2026 | Prognose V1 nicht nachgebessert; 2012–2016 für Version 2 reserviert | 2030-01-31 (vorläufig) | offen |
| 9 | 21.12.2026 | Abspaltungen erst ab etwa 5 Pp. am Ex-Tag korrigieren | vor dem Test von Prognose Version 2 | offen |
| 10 | 22.12.2026 | Whipsaw, Fehlausbruch und Limits nur messen | 2027-07-02 (vorläufig) | offen |

## 1. Fundamental-Score kein Stockpicker (02.11.2026)

- **Optionen:** den kombinierten Score handeln; Gewichte oder Score anpassen; eine Variante „nur Qualität“ auf 2016–2024
  testen (verworfen, Rückschaufehler); vorwärts als Schatten messen.
- **Wahl:** Score und Gewichte bleiben, kein Stockpicker. Zwei Schattenportfolios laufen mit: A (Originalscore), B (nur
  Qualitätshälfte).
- **Begründung:** Erster Lauf verfehlt beide Erfolgskriterien; keine Anpassung nach Ergebnis.
- **Erwartung:** damals nicht festgehalten. Festgehalten ist nur: Erst die Vorwärtsdaten entscheiden über eine Rückkehr
  der Engine als Stockpicker.
- **Erwartung, nachträglich festgelegt am 22.12.2026 (Jakob):** Buch A schlägt nach Kosten die Gleichgewichtung des
  Universums nicht.
- **Prüfung:** Wertentwicklung A und B gegen die Benchmarks im Quartals-Review. Termin und Maß für die Entscheidung:
  damals nicht festgehalten.
- **Prüftermin, nachträglich festgelegt am 22.12.2026 (Jakob):** Review Q4/2027 (vorläufig 2028-01-05).
- **Rechenregel, festgelegt am 22.12.2026 (Jakob):** Quartalsrenditen Q1 bis Q4/2027 multiplikativ verkettet. Buch A
  nach Kosten, Gleichgewichtung ohne Kosten; das ist für Buch A etwas streng.
- **Bei der Entscheidung bekannt:** das Backtest-Ergebnis. Nachtrag aus `docs/berichte/2026-12-18_datenkorrektur_bewertung.md`:
  Mit korrigierter Bewertung besteht (a), das Gesamturteil bleibt verfehlt.
- **Quelle:** `docs/FUNDAMENTAL.md` („Entscheidungen nach dem ersten Lauf“), Commit c6343ad.
- **Auswertung:** –

## 2. Technik kein Renditebaustein (02.11.2026)

- **Optionen:** vor dem Neulauf als Entscheidungsbaum festgelegt: a) kein Renditebaustein, b) Mindestkapital des
  Satellite aus dem Kostenbudget ableiten und einmal neu rechnen.
- **Wahl:** Zweig a). Echtes Geld bleibt im Core; Crossover und Momentum laufen im Paper Trading als Schatten. RSI(2) und
  Price Channel sind für den Satellite raus.
- **Begründung:** Ohne Kosten erreicht weder Crossover noch Momentum den Sharpe von Buy & Hold in beiden Hälften. Beide
  senken den maximalen Drawdown und bleiben mögliche Risikosignale.
- **Erwartung:** damals nicht festgehalten (keine Prognose für die Schattenbücher).
- **Erwartung, nachträglich festgelegt am 22.12.2026 (Jakob):** crossover und momentum haben einen kleineren maximalen
  Drawdown als ihr Buy-and-Hold-Zwilling, aber eine geringere Rendite.
- **Prüfung:** Bücher crossover und momentum gegen den Buy-and-Hold-Zwilling im Quartals-Review. Termin: damals nicht
  festgehalten.
- **Prüftermin, nachträglich festgelegt am 22.12.2026 (Jakob):** Review Q4/2027 (vorläufig 2028-01-05).
- **Bei der Entscheidung bekannt:** das Backtest-Ergebnis.
- **Quelle:** `docs/TECHNIK.md`, Commit a65e50e.
- **Auswertung:** –

## 3. Phase 2 mit Ausnahme abgeschlossen (03.11.2026)

- **Optionen:** Grenze nachträglich ändern (verworfen); Phase mit dokumentierter Ausnahme abschließen. Weitere Optionen:
  damals nicht festgehalten.
- **Wahl:** abgeschlossen; Kriterium 2 bleibt „verfehlt“ (−0,51 Pp. bei Grenze 0,5). Künftig wird Technik am Zwilling,
  Strategie am Index gemessen.
- **Begründung:** Der Zwilling ohne Risk-Manager und Limit weicht genauso ab (−0,52 Pp.); Ursache ist die Restkasse bei
  Anteilspreisen von 93–235 € vor dem 25:1-Split.
- **Erwartung:** damals nicht festgehalten.
- **Prüfung:** Termin und Maß damals nicht festgehalten.
- **Bei der Entscheidung bekannt:** das Backtest-Ergebnis.
- **Quelle:** `docs/PHASE2.md`, Commit 06f40db.
- **Auswertung:**
  - 22.12.2026 (Jakob): nicht prüfbar (abgeschlossene Phase).

## 4. Regime V1 nicht nachjustiert (15.11.2026)

- **Optionen:** Signale oder Schwellen anpassen und neu testen (verworfen); US-Langtest jetzt rechnen (nur noch Diagnose
  im Backlog); als Schattenbuch vorwärts mitlaufen.
- **Wahl:** V1 nicht bestanden, keine Anpassung. Schattenbuch „regime“ (10.000 €) ohne Einfluss auf echte Trades.
- **Begründung:** Die Kriterien mussten in beiden Hälften gelten; Hälfte 1 verfehlt a, b, c, Hälfte 2 verfehlt a. Der
  Langtest hätte das Urteil nicht ändern können.
- **Erwartung:** damals nicht festgehalten.
- **Erwartung, nachträglich festgelegt am 22.12.2026 (Jakob):** Das Schattenbuch erreicht keine höhere Sharpe Ratio als
  SPYI Kaufen und Halten.
- **Prüfung:** Buch regime gegen SPYI.DE im Quartals-Review. Termin und Maß: damals nicht festgehalten.
- **Prüftermin, nachträglich festgelegt am 22.12.2026 (Jakob):** Review Q4/2027 (vorläufig 2028-01-05).
- **Rechenregel, festgelegt am 22.12.2026 (Jakob):** Sharpe Ratio aus Tagesrenditen in EUR, vom Messbeginn des
  Schattenbuchs bis 31.12.2027, dieselben Tage für Buch und SPYI, risikofreier Zins ECBDFR, mit Wurzel 252 annualisiert.
- **Bei der Entscheidung bekannt:** das Backtest-Ergebnis.
- **Quelle:** `docs/REGIME.md`, Abschnitt 7e, Commit f783269.
- **Auswertung:** –

## 5. SEC-Lücke ergänzen, scharf ab 16.01.2027 (25.11.2026, Zeitpunkt 01.12.2026)

- **Optionen:** (a) FSDS-Datensätze; (b) XBRL-Instanz je Einreichung; (c) Lücke hinnehmen; companyfacts der
  Mitanmelder (verworfen, Zuordnung unzuverlässig).
- **Wahl:** (b), mit (a) als Gegenprobe; nur im Betrieb. Scharf nach dem Quartalswechsel vom 04.01.2027, erster echter
  Lauf am 16.01.2027, bis dahin Schatten.
- **Begründung:** (c) hätte ab April 2027 eine stille Sektorverzerrung in den Schattenportfolios und eine Abweichung vom
  Backtest ergeben.
- **Erwartung:** Die ergänzten Werte stimmen mit den FSDS überein (C2 Teil 2 mit 2026q4 = 100 %); Firmen ohne Ergänzung
  bleiben in der Bewertung identisch.
- **Prüfung** (Reihenfolge berichtigt am 22.12.2026, Jakob): zuerst C2 Teil 2 um den 08.01.2027, danach scharf ab
  16.01.2027 (Protokoll des SEC-Laufs).
- **Beim Anlegen bekannt:** C2 Teil 1 bestanden mit Vermerk, Probelauf ohne Netz ohne Verletzung oder Fehler. Der
  scharfe Lauf und C2 Teil 2 stehen aus.
- **Quelle:** `docs/BETRIEB.md` (Abschnitt „SEC-Lücke bei gemeinsamen Einreichungen“ und Umsetzungsplan), Commits
  d4f3d9f, b5cd258, 53e5e10.
- **Auswertung:** –

## 6. P als Tagesorder statt Limit-On-Open (03.12.2026)

- **Optionen:** bei OPG bleiben; Tagesorder mit gleichem Limit für einzelne Titel. Weitere Optionen: damals nicht
  festgehalten.
- **Wahl:** Tagesorder für P (BF-B nicht, solange OPG geht); gesendet erst nach US-Schluss.
- **Begründung:** OPG-Käufe von P verfielen an 8 von 13 Tagen, obwohl die Eröffnung unter dem Limit lag. Ursache
  vermutet (Paper-Simulator), nicht belegt.
- **Erwartung:** Liegt die Eröffnung unter dem Limit, wird kurz nach der Eröffnung ausgeführt. Bekannter Preis: Liegt sie
  darüber, kann später am Tag zum Limit gekauft werden, was der Backtest nicht kennt.
- **Prüfung:** Ausführungen mit `tagesorder = 1` im Journal; Abweichung zur Eröffnung nach Gültigkeit im Quartals-Review
  (ab 05.01.2027). Ob P zurück auf OPG kann, „nach einigen Wochen“.
- **Quelle:** `docs/BETRIEB.md` („Diagnose 03.12.2026“), Commit 5b92701.
- **Auswertung:** –

## 7. Datenkorrektur Bewertung ab 04.01.2027 (18.12.2026)

- **Optionen:** Plan freigeben, mit oder ohne Änderung an Punkt 1 (Schulden). Weitere Optionen: damals nicht
  festgehalten.
- **Wahl:** freigegeben mit der Änderung (0 Schulden nur ohne jeden gemeldeten Schuldenbegriff, sonst „fehlt“); wirksam
  im Betrieb ab 04.01.2027; unabhängig vom Ergebnis übernommen.
- **Begründung:** Datenfehler behoben (erfundene 0 bei Schulden, 12-Monats-Werte aus 10-Q); keine neue Variante.
- **Erwartung:** Auswahl zum 04.01.2027 laut Probe (Daten vom 07.12.2026): fundamental_a tauscht 1 Titel (DVA raus, DIS
  bleibt), fundamental_b 4 Titel (BBY, DVA, LVS, WMB raus; APTV, FIX, SBUX, TKO rein). Mit neueren Daten kann die
  Auswahl abweichen.
- **Prüfung:** Rebalancing am 04.01.2027: Schalter wirkt, Unterschiede zur Probe einzeln erklärbar.
- **Bei der Entscheidung bekannt:** c3 mit Korrektur: (a) bestanden, (b) verfehlt, Gesamturteil unverändert.
- **Quelle:** `docs/FUNDAMENTAL.md` („Datenkorrektur Bewertung“), `docs/berichte/2026-12-18_datenkorrektur_bewertung.md`,
  Commit 989a132.
- **Auswertung:** –

## 8. Prognose V1 nicht nachgebessert, 2012–2016 reserviert (21.12.2026)

- **Optionen:** Umbau auf denselben Daten (vorab ausgeschlossen); nur Bericht. Vorab festgelegt war: bestanden →
  Schattenbuch, nicht bestanden → nur Bericht.
- **Wahl:** kein Schattenbuch, nichts nachjustiert. Vorwärtsprotokoll ab 04.01.2027 mit eingefrorenem Modell; Stichtage
  vor dem 01.10.2016 bleiben für den Test einer Version 2 unberechnet.
- **Begründung:** Alle drei Erfolgskriterien verfehlt (Rang-IC −0,044).
- **Erwartung:** damals nicht festgehalten (keine Prognose für das Vorwärtsprotokoll). Prüfbar ist die Zusage: 2012–2016
  bleibt bis zum Test von Version 2 unangesehen, und vor 12 Quartals-Stichtagen mit Label gibt es nur Zählungen.
- **Prüfung:** eine Auswertung des Vorwärtsprotokolls frühestens im Januar 2030.
- **Bei der Entscheidung bekannt:** das Walk-forward-Ergebnis.
- **Quelle:** `docs/PROGNOSE.md` (2.8, Urteil und Nachtrag 2 vom 21.12.2026), Commits 569e9a2, 9d01114.
- **Auswertung:** –

## 9. Abspaltungen erst ab etwa 5 Pp. korrigieren (21.12.2026)

- **Optionen:** jeden belegten Fall korrigieren; erst ab einer Schwelle, darunter nur vermerken.
- **Wahl:** Richtwert 5 Pp. Differenz der Ex-Tag-Rendite. Korrigiert: RTX, DD, BIIB, K. FBHS (+3,4 Pp.) nur vermerkt.
- **Begründung:** Auch bei richtigem Faktor entstehen Differenzen (WYN −2,0 Pp., T +1,5 Pp.).
- **Erwartung:** damals nicht festgehalten.
- **Erwartung, nachträglich festgelegt am 22.12.2026 (Jakob):** Die nicht korrigierten Fälle unter 5 Pp. ändern den
  Index-Nachbau zusammen um weniger als 0,05 Pp. p. a.
- **Prüfung:** Termin und Maß damals nicht festgehalten.
- **Prüftermin, nachträglich festgelegt am 22.12.2026 (Jakob):** vor dem Test von Prognose Version 2.
- **Bei der Entscheidung bekannt:** Die Korrektur der vier Fälle ändert den Index-Nachbau um +0,0067 Pp. p. a.; Urteile
  unverändert.
- **Quelle:** `docs/ABSPALTUNGEN.md`, Abschnitt 7, Commits 6d29135, d9bd82c.
- **Auswertung:** –

## 10. Whipsaw, Fehlausbruch und Limits nur messen (22.12.2026)

- **Optionen:** Regeln (Aufschlag, Limit, Haltedauer) ändern; nur messen.
- **Wahl:** reine Messung ohne Ampel oder Schwelle; Definitionen (20 Handelstage) vor der ersten Auswertung festgelegt.
- **Begründung:** Regeln werden frühestens nach dem Review Q2/2027 und nur mit eigenem Plan besprochen; ein statistischer
  Test frühestens nach vier Quartalen.
- **Erwartung:** damals nicht festgehalten. Vergleichswert ist die Häufigkeit in den Referenz-Backtests.
- **Prüfung:** Quartals-Review ab 05.01.2027, Abschnitt „Ausführung und Whipsaw“; bei weniger als 10 Fällen „zu wenige
  Fälle“.
- **Erwartung, festgelegt am 22.12.2026 (Jakob):** Seit Messbeginn sind bei crossover höchstens 40 % der Ausstiege
  Whipsaws, bei momentum höchstens 60 % (Stand 18.12.2026: 50 % und 67 %; Backtest: 26 % und 46 %).
- **Prüftermin, festgelegt am 22.12.2026 (Jakob):** Review Q2/2027 (vorläufig 2027-07-02). Unter 10 Ausstiegen je Buch
  bleibt der Eintrag offen und wird ein Quartal später geprüft.
- **Quelle:** `docs/BETRIEB.md` (Nachtrag 22.12.2026), Commit 09d29ce.
- **Auswertung:** –

## Offener Vorschlag: Abschnitt im Quartals-Review (nicht umgesetzt, Stand 22.12.2026)

- Am Ende des Reviews ein Abschnitt „Entscheidungen zur Prüfung“: offene Einträge, deren Prüftermin bis zum Stichtag
  erreicht ist (Nummer, Titel, Erwartung, Fundstelle), dazu eine Zählung der offenen Einträge ohne festes Datum.
- Der Bot listet nur. Er bewertet nichts und ändert diese Datei nicht; Ergebnis und datierten Zusatz trägt Jakob ein.
- Umsetzung erst nach eigenem Plan und Jakobs Okay.
