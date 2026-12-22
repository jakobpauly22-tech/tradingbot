# Stand für die Beratung (Trading-Bot)

**Stand:** 22.12.2026 (Systemdatum) · **Git-Basis:** `aed91f9` (main, Arbeitsbaum sauber) · Zweck: Ein Berater (Claude im Chat) kennt den Bot, ohne den Code zu lesen. Quellen: `docs/`, `config/`, Code. Nichts darin ist erfunden; was nicht belegt ist, steht unter „offen“. Keine Geheimnisse (Schlüssel, Tokens, Healthchecks-URLs, Kontonummer stehen nur in `.env`). Bei Widerspruch gilt die neueste Entscheidung von Jakob; die Quelldatei steht jeweils dabei.

**Kurzbild:** Regelbasierter Bot für ein kleines Privatdepot (Start 500 €), nur long, ohne Hebel, Core 70 % / Satellite 30 %. Der Bot schlägt vor, Jakob gibt frei (Human in the loop). Reihenfolge Backtest → Paper Trading (IB Gateway, Port 4002) → echtes Geld erst nach den Go-Live-Kriterien. **Live ist gesperrt**; heute läuft nur das Paper-Konto (Konto-ID beginnt mit „DU“).

---

## 1. Architektur

### 1.1 Datenfluss
Daten → Engines (Fundamental, Technik, Regime; News und Smart Money noch nicht gebaut) → Risk-Manager (Veto) → Freigabe durch Jakob → Senden an IBKR → Journal (SQLite). Einheitliche Engine-Schnittstelle `score(stichtag, universum)`; eine Engine darf nur Daten nutzen, die zum Stichtag öffentlich waren.

### 1.2 Tageslauf (`betrieb/tageslauf.py`, Start `Tageslauf_neu.bat`, abends)
Freigabefenster 18:00–24:00; empfohlen 22:05–22:50 (US-Käufe/FX-Tausch: nicht vor 22:00, nicht 22:55–23:15). Senden sofort nach Freigabe, Orders gelten für den nächsten Handelstag. Abschnitte in der Reihenfolge der Zeitmessung:

| Nr. | Abschnitt | Inhalt |
| --- | --- | --- |
| 1 | Vorbereitung und Devisenkurs | Konfiguration, Journal, EURUSD, SEC-Stand (nur Meldung), Briefing-Stand (nur Meldung) |
| 2 | Gateway und Abgleich | Ausführungen einlesen, verpasste Abende klären (Flex), Kassenabgleich, Dividenden, Zinsen, Kapitalmaßnahmen (A1–A4), vorläufiger Anspruch aus Abspaltungen (G1, s. 5), Bestandsabgleich je Buch |
| 3 | Realbuch | ganze SPYI-Stücke aus der Kasse |
| 4 | Regime | Schattenbuch (Monatsbewertung) |
| 5 | Technik-Bücher | crossover, momentum |
| 6 | Fundamental-Bücher | zunächst ohne Bewertung (Bestände, Nachkauf) |
| 7 | S&P-500-Liste | Wikipedia-Stand des Betriebs, wöchentlich neu, am Quartalsstichtag zwingend |
| 8 | Fundamental-Bewertung | nur wenn ein Buch sie braucht (Quartalsstichtag, erster Aufbau) |
| 9 | Fundamental-Bücher | Auswahl A/B |
| 10 | Risk-Manager, Kontrakte, Speichern | Veto je Vorschlag, Kontraktzuordnung, FX-Tausch-Vorschläge |
| 11 | Sicherung | Journal-Kopie in `JOURNAL_BACKUP_DIR` |
| 12 | Quartals-Review | nur am Auslöser (s. 1.6), nur lesend |
| 13 | Risiko-Übersicht | VaR/ES, Klumpen, Stress; reine Auswertung |
| (S) | Prognose-Schnappschuss | monatlich am ersten NYSE-Handelstag ab 04.01.2027 (läuft auch bei gestopptem Abgleich) |
| (V) | Prognose-Vorwärtsprotokoll | direkt nach (S): Prognosen und fällige Labels, nur Diagnose, fehlertolerant (s. 3.5) |

Nach der Freigabe: Vor dem Senden Neuverbindung, erneuter Abgleich, Prüfung Schreibzugriff (Read-Only im Gateway aus), Prüfung gegenläufiger Orders im selben Titel aus verschiedenen Büchern, Sendeschleife, danach Abgleich offener Orders. Sicherungen: Laufsperre (kein zweiter Tageslauf), Not-Aus-Datei `STOP`, „unterwegs“-Orders reservieren Kasse und sperren den Titel im Buch, Senden nur bei Konto „DU…“, Port 4002, `TRADING_MODE=paper`.

### 1.3 SEC-Lauf (`tools/sec_aktualisieren.py`)
Eigener SEC-Cache des Betriebs unter `daten/betrieb/cache/`; der Tageslauf lädt keine SEC-Daten. Der Lauf lädt companyfacts (≈ 550 CIKs, Betriebsuniversum plus Vorgänger), baut Erstmeldungen, Aktienfakten, SIC-Historie neu, höchstens 8 Anfragen/s (SEC-Grenze 10/s), User-Agent aus `.env`. Prüfregel je CIK: bisherige Erstmeldungen dürfen sich nie ändern, nur Zeilen kommen hinzu; Verletzung → alter Stand bleibt, Telegram (quittierte Fälle nur Protokoll). Schreibt `STAND.json` (`letzter_erfolg`). Zusätzlich: Ergänzung gemeinsamer Einreichungen aus der XBRL-Instanz (Befund A2, s. 5/6) und Vorwarnung Abspaltung (8-K, Form 10-12B/G; seit 21.12. auch Verhältnis und Tochtersymbol, Ziele: Bestand aller Bücher und Top 40 von A und B).
Zeitplan: Windows-Aufgabe täglich 10:00 und bei Anmeldung, Option `--wenn-faellig` (Lauf nur, wenn `letzter_erfolg` ≥ 6 Tage alt), praktisch wöchentlich; eigener Healthchecks-Check (Fehlschlag → `/fail`, nicht fällige Starts pingen nie). Meldungen im Tageslauf (nur Meldung, nie Stopp): Sofortmeldung, wenn `letzter_erfolg` > 9 Tage alt oder `STAND.json` fehlt; Liste Firmen mit neuester 10-K/10-Q-Erstmeldung > 120 Tage; Zahl der wegen „veraltet“ ausfallenden Firmen. `bekannt`-Liste (19 CIKs) gruppiert die A2-Fälle.

### 1.4 Briefing-Übernahme (`tools/briefing_uebernehmen.py`)
Eine geplante Claude-Aufgabe legt täglich 21:41 (Wochenende nur 10:00) den Bot-Anhang als `JJJJ-MM-TT.json` (Schema 1.1, `docs/BOT_ANHANG.md`) in Google Drive ab. Die Windows-Aufgabe „TradingBot Briefing-Übernahme“ kopiert täglich 22:00 nach `daten/briefings/` (Quelle nur gelesen), prüft Schema, macht doppelte `item_key` in der Kopie eindeutig (`-d1`, Original in `item_key_original`), meldet Lücken. Quittierte ungültige Dateien in `config/briefing.yaml` (heute `2026-11-19.json`). Tageslauf-Zeile nur, wenn neuestes Briefing > 2 Kalendertage alt, Ordner leer oder ungültige nicht quittierte Datei. Die News-Engine selbst existiert noch nicht (Briefings werden nur gesammelt).

### 1.5 Geplante Aufgaben und Wächter
| Aufgabe | Zeit | Zweck |
| --- | --- | --- |
| Tageslauf | abends von Hand (Freigabe nötig) | s. 1.2 |
| TradingBot Wächter (`tools/waechter.py`) | Mo–Fr 22:25 | Erinnerung, wenn an einem Xetra-Handelstag kein Tageslauf lief; extern Healthchecks.io-Lebenszeichen nach jedem Lauf (Fehler → `/fail`) |
| SEC-Aktualisierung | täglich 10:00 + Anmeldung, `--wenn-faellig` | s. 1.3 |
| Briefing-Übernahme | täglich 22:00 | s. 1.4 |
Benachrichtigung: Telegram (nur Senden, liest nie), Kurzfassung nach jedem echten Lauf, Sofortmeldung bei Stopp/Fehler, `eurobetraege: true` (im Echtbetrieb false). Zeitlimit 20 s, keine Wiederholung. Probe und Kopie melden nie.

### 1.6 Proben-Modus
`Tageslauf_Probe_neu.bat`: Rechnung auf einer **Kopie des echten Journals**, Gateway nur lesend, sendet nie, kein Messbeginn. Konsole: `tools/tageslauf.py --probe` (eigenes Probe-Journal) bzw. `--kopie --ohne-fenster`, Zusätze `--schnappschuss-simulieren`, `--quartalsende-simulieren JJJJ-MM-TT`. Eine Probe schreibt keine Betriebs- oder Entwicklungsdaten: Lesen/Schreiben über die Schicht `daten/betrieb/probe/cache` (`daten/schicht.py`; Gegenprobe 0 von 16.834 Dateien geändert). Neue Cache-Stellen müssen `lesepfad`/`schreibpfad` nutzen. Tests dürfen nichts unter `daten/betrieb/` schreiben (`tests/_betriebssperre.py`).

**Quartals-Review** (Q1–Q7 in `docs/BETRIEB.md`, eingefroren 15.12., Nachtrag 16.12.): erster echter Lauf an einem späteren Kalendertag als der Rebalancing-Lauf; erstes Review Q4/2026 am 05.01.2027. Urteilt nicht (keine Ampeln). Kennzahlen je Buch vor Steuern: TWR r_t = (V_t + A_t − E_t)/V_{t−1} − 1, Differenz zum Benchmark, Kosten, Umschlag (min(Käufe, Verkäufe)/mittlerer Buchwert), Orders/Verfallquote, max. Drawdown, Volatilität, VaR-Kontrolle, Klumpen, Limits; Abweichungen zum Backtest werden nur gezählt; Einordnung als Perzentil gegen Referenzläufe. Ablage `daten/betrieb/review/<JJJJqN>/`.

---

## 2. Bücher (`config/betrieb.yaml`, `buecher`)

Alle Bücher handeln im Paper-Konto, eigenes Budget, eigenes Journal, Orders tragen das Buch als `orderRef`. Senden ist für alle sechs freigeschaltet (real/crossover 03.11., fundamental_a/_b/momentum 04.11., regime 15.11.2026). Skalierungsbücher messen Signalqualität; ihre Ergebnisse begründen **nie** echte Trades mit kleinerem Kapital.

| Buch | Art / Rolle | Budget | Strategie und Universum | Einstieg / Ausstieg | Größe | Orders pro Tag |
| --- | --- | --- | --- | --- | --- | --- |
| **real** | real / Core | 500 € | 100 % SPYI.DE (SPDR MSCI ACWI IMI) | Kasse in ganzen Stücken anlegen, Rest bleibt Kasse | Core-Regeln | 5, Einzelfreigabe |
| **fundamental_a** | Skalierung / Core | 10.000 € | S&P 500 ohne Finanzwerte, Originalscore (Qualität + Bewertung 50/50), 20 Titel | Aufbau sofort, danach am ersten NYSE-Handelstag jedes Quartals; Puffer-Rang 30; ausgeschlossene/ausgeschiedene Titel am nächsten Stichtag verkauft | gleich gewichtet (Ziel 5 %), Drift-Band 2,5–7,5 %, max. 25 % je 2-stelliger SIC | 25, Sammelfreigabe |
| **fundamental_b** | wie A | 10.000 € | nur Qualitätshälfte | wie A | wie A | 25 |
| **crossover** | Skalierung / Satellite | 10.000 € | 11 ETFs/ETC (`config/technik.yaml`), SMA50 > SMA200 | Einstieg bei Signal, Vergabe nach Stärke (SMA50/SMA200 − 1); Stop 2 × ATR(20) fest ab Einstieg (Schluss geprüft, Ausführung Folgetag); Zeit-Stop 63 Handelstage nur, wenn Signal nicht mehr gilt; Wiedereinstieg, sobald Schluss > SMA50 und SMA50 > SMA200 | 1 % Risiko je Trade (vom Schluss bis Stop), max. 25 % je ETF | 25 |
| **momentum** | wie crossover | 10.000 € | Zeitreihen-Momentum 12−1, Prüfung monatlich (erster Xetra-Handelstag) | investiert, wenn 12−1 > 0; Stop wie oben; Zeit-Stop 63 Tage nur wenn Signal weg; nach Stop zur nächsten Monatsprüfung | wie crossover | 25 |
| **regime** | Skalierung / Core | 10.000 € | Schatten der Regime-Engine V1: 100 % SPYI.DE oder Kasse zu 0 % | Bewertung am letzten Xetra-Handelstag des Monats, 2 Monate Haltepflicht | ganze Stücke | 2 |

**Ordertypen (`orders`):** Käufe Limit = Vortagesschluss + 2 % (auf gültige Kursstufe abgerundet), gesendet in die Eröffnungsauktion; US-Käufe Limit-On-Open (tif OPG), Ausnahme `kauf_tagesorder_statt_opg: [P]` als Tagesorder (DAY, nur nach US-Schluss; Entscheidung 03.12.). Verkäufe Market ohne Limit, **Ausnahme regime**: Limit = Vortagesschluss − 2 %, nur dort erlaubt und verlangt; verfällt ein Limit, kommt der Vorschlag am nächsten Abend wieder. Routing über SMART (Xetra IBIS2 als Primärbörse), Ausführungsplatz im Journal. USD-Käufe: je Buch Tausch EUR→USD vor den Käufen (Puffer 2 %), Market IDEALPRO, keine Währung negativ. Nachkauf abgelehnter/verfallener Käufe: Fundamental bis zum nächsten Stichtag, Technik höchstens 45 Tage und nur für Einstiege, die die Strategie selbst erzeugt hat.

**Benchmarks:** Core Hauptmaßstab MSCI ACWI IMI (SPYI.DE); Vergleich MSCI ACWI (IUSQ.DE), FTSE All-World GDP-Adjusted (WGDP.DE, erst ab 05/2026), MSCI World ex USA (EXUS.DE, ab 03/2024), MSCI World (EUNL.DE); ACWI IMI Value Weighted fehlt (kein ETF). Fundamental-Schatten: SPYI.DE, S&P 500 in EUR (Backtest SXR8.DE, Betrieb IUSA.DE), S&P 500 ohne Finanzwerte (nur Backtest), Zusatz IVE. Technik: Buy-and-Hold-Zwilling der 11 ETFs (gleich gewichtet, quartalsweise). Regime: SPYI.DE Kaufen und Halten. Mischbenchmark für Multi-Asset: **offen**.

**Feste Regeln (CLAUDE.md, nur mit Jakobs Zustimmung änderbar):** Core: Haltedauer Monate bis Jahre, Rebalancing quartalsweise, max. 5 % je Einzelaktie (breite ETFs ausgenommen), Notbremse = Review, wenn 12 Monate > 10 Pp. hinter ACWI IMI. Satellite: Tage bis ca. 3 Monate, kein Intraday, 1 % Risiko je Trade, max. 25 % je ETF, 10 % je Einzelaktie, Monatslimit −10 % (Pause), −20 % vom Höchststand (Stopp; in Skalierungsbüchern nur protokolliert „hätte gesperrt am …“). Käufe nur, wenn Gebühr ≤ 1 % des Orderwerts (IBKR-Minimum 1,25 € → ab 125 €); Ausstiege immer erlaubt. Echte Satellite-Trades erst ab 1.250 € Satellite-Kapital; bis dahin fließen die echten 150 € in den Core, Satellite läuft als Schatten mit virtuellen 1.250 €. Bruchteilsaktien gibt es über die API nicht.

**Risk-Manager** (`risiko/manager.py`, 10 Regeln): Not-Aus `STOP`; nur bekannte Bücher; nur long (Verkauf ≤ Bestand, Kauf aus Kasse des Buchs); Gebührenregel; Positionsgrenzen; Fundamental-Veto für Einzelaktien (Piotroski ≤ 3, Z'' mit zweitem Signal, Altman Z Industrie; Beneish nur Hinweis; ruht bei ETFs); Satellite-Limits; Plausibilität (Orderwert ≤ Budget, Orders/Tag, Kauflimit ≤ 2 % über letztem Kurs); Doppel-Orders (ein Vorschlag nur einmal; im selben Buch nicht zwei offene Orders je Ticker und Richtung); Kasse je Währung.

---

## 3. Engines und Kennzahlen

### 3.1 Fundamental (`engines/fundamental/`, `config/fundamental.yaml`)
**Point-in-time:** SEC-Werte ab Handelstag nach `filed`; je Periode gilt die Erstmeldung (Restatements ignoriert); Gleichstand bei gleichem `filed` per Regel (`gleichstand_ordnen`, 24.11.); Vollmachtsformulare (Schedule 14A/14C, K1, seit 07.12.) gehen nicht in Jahreswerte; letztes Geschäftsjahr höchstens 15 Monate alt, sonst „veraltet“.
**Universum:** S&P 500 historisch je Stichtag (Backtest: eingefrorener Wikipedia-Stand, Revision 29.10.2026, SHA-geprüft), Betrieb: eigener Stand `lade_universum(stand="betrieb")` (Reparatur 18.12.: angekündigte Indexwechsel gelten ab ihrem Datum, Ticker bereinigt, Formatänderungen der Wikipedia-Tabellen werden laut gemeldet). Finanzwerte (SIC 6000–6999, inkl. REITs, SIC point-in-time) ausgeschlossen. Gefiltertes Universum = Mitglied, kein Finanzwert, gültige Kursreihe, aktueller Abschluss, von keinem Filter ausgeschlossen.
**Qualität** (50 %): Rang Piotroski + Rang −Accruals je Vergleichsgruppe.
- **Piotroski F-Score** (9 Signale): ROA = JÜ_t/BS_{t−1} > 0; CFO = CF_t/BS_{t−1} > 0; ΔROA > 0; ACCRUAL: CFO > ROA; ΔLEVER = LFS_t/Ø(BS_t,BS_{t−1}) − LFS_{t−1}/Ø(BS_{t−1},BS_{t−2}) ≤ 0 (schuldenfrei zählt 1); ΔLIQUID (UV/kfr. Verb.) gestiegen; EQ_OFFER: gewichtete Aktien t ≤ t−1; ΔMARGIN; ΔTURN = Umsatz_t/BS_{t−1} gestiegen. 7–8 verfügbare Signale: auf 9 hochgerechnet (gerundet, markiert), weniger: Filter übersprungen. Filter: F ≤ 3 → raus.
- **Accruals-Quote** = (Jahresüberschuss − operativer Cashflow)/Bilanzsumme; niedriger ist besser.
- **Altman:** SIC 2000–3999 Z (1968) = 1,2·X1 + 1,4·X2 + 3,3·X3 + 0,6·X4 + 1,0·X5, Gefahr < 1,81 (harter Ausschluss, X4 mit Marktwert point-in-time); Versorger SIC 4900–4999 kein Altman; übrige Z'' = 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4, Gefahr < 1,10, Ausschluss nur zusammen mit Piotroski ≤ 3 oder operativem Cashflow < 0. **Beneish** M (8 Variablen) > −1,78 = Manipulationsverdacht: im Backtest-Filter Ausschluss (`beneish_max`), im Risk-Manager nur Warnhinweis; nicht berechenbar → übersprungen und markiert.
**Bewertung** (50 %): Rang E/P + Rang EBIT/EV je Vergleichsgruppe (2-stellige SIC, mindestens 5 Firmen, sonst SIC-Division; Kappung 1./99. Perzentil über das Universum; höherer Rang = günstiger).
- **E/P** = Jahresüberschuss_t / Marktwert EK. **EBIT/EV**; EV = Marktwert EK + kurz- und langfristige Finanzschulden − Zahlungsmittel (Jahr t); negativer EV → EBIT/EV fehlt (Median, markiert).
- **Marktwert EK** = letzter Schluss bis Stichtag × ausstehende Aktien (SEC-Deckblatt, bekannt bis Stichtag, splitbereinigt); Plausibilität: Streubesitz muss 30–130 % des Marktwerts sein, ohne Streubesitz 0,5 Mrd.–10 Bio. USD, sonst kein Marktwert.
- **EBIT** (Grundregel) = Ergebnis vor Steuern + Zinsaufwand (oder `OperatingIncomeLoss`, wo gemeldet). Fehlender Score zählt neutral (Median der Gruppe), markiert. DCF ist zurückgestellt.
**Datenkorrektur Bewertung vom 18.12.2026** (`bewertung_korrektur`, wirkt im Betrieb ab **04.01.2027**; Auswahl A/B und Veto): (1) Langfristige Finanzschulden, feste Rangfolge `LongTermDebtNoncurrent`, `LongTermDebt`, `LongTermDebtAndCapitalLeaseObligations`, `LongTermNotesPayable`, `ConvertibleLongTermNotesPayable`, `ConvertibleDebtNoncurrent`, `SeniorLongTermNotes`; ohne Wert gilt **0 nur, wenn die Firma im Geschäftsjahr keinen Begriff aus `meldet_schulden` (≈ 35 Begriffe, auch kurzfristig, Wandel-/Senior-Notes, Kreditlinien, Finance-Leasing) mit Wert ≠ 0 meldet**, sonst „fehlt“ (kein EV, kein EBIT/EV, kein ΔLEVER, Beneish-LVGI fehlt). (2) Zinsaufwand zusätzlich `InterestAndDebtExpense`, `InterestExpenseDebt`, `InterestExpenseOperating`. (3) Ohne Zinsaufwand: EBIT = Ergebnis vor Steuern − Zinssaldo (`InterestIncomeExpenseNet`/`…NonoperatingNet`), Näherung, Kennzeichen `ebit_zinssaldo`. (4) Fehlt Ergebnis vor Steuern: Jahresüberschuss + `IncomeTaxExpenseBenefit`, Näherung, nur gekennzeichnet, wo sie ins EBIT eingeht. (5) Jahreswerte (Dauer 350–380 Tage) nur aus 10-K, 10-KT, 20-F, 40-F (auch „/A“) oder `fp = FY`; 12-Monats-Werte aus 10-Q zählen weder als Wert noch als Geschäftsjahr (AMZN, EMR).
**Weitere Korrekturen mit Termin 04.01.2027:** `piotroski_eq_offer` (Aktienzahl t−1 aus derselben Einreichung wie t, Rückfall Split-Faktoren) und `marktwert_korrektur` (Yahoo-Abspaltungen nicht als Split in der Aktienzahl, Ersatz-Aktienzahl wenn Deckblatt > 15 Monate alt).
**Schattenportfolio-Regeln:** 20 Titel, gleich gewichtet, quartalsweise, Branchenobergrenze 25 % (5 von 20), Puffer-Rang 30, Austritt aus S&P 500 unter dem Quartal: halten bis Stichtag (außer Delisting). Delisting-Rückfall: Übernahme/Fusion letzter Kurs, Pleite/Performance/unbekannt letzter Kurs − 30 % (Shumway 1997), markiert.
**Backtest-Ergebnis:** erster Lauf (02.11.2026) beide Kriterien verfehlt; c3-Neulauf (02.12.) a/b verfehlt, Gegenprobe Index-Nachbau bestanden (Korrelation 0,9997); nach Datenkorrektur Bewertung (18.12.): (a) Rendite 13,15 % gegen Kontrollportfolio 13,01 % bestanden, (b1) Sharpe 0,56 gegen 0,80 und (b2) Drawdown −44,66 % verfehlt, Gesamturteil verfehlt. Entscheidung: kein Stockpicker; Fundamental-Engine als Merkmal für die Kombination (Prognose-Engine); A und B laufen als Schatten. Seit 21.12. weist der Backtest zusätzlich die Gleichgewichtung des investierbaren Universums aus (nur Information, in keinem Kriterium).

### 3.2 Technik (`engines/technik/`, `config/technik.yaml`)
Startparameter vor dem Backtest festgelegt (nicht optimieren): Crossover SMA 50/200; Momentum 12−1 (C(Ende M−2)/C(Ende M−13) − 1, Zeitreihe, monatlich); Price Channel Einstieg 55-Tage-Hoch, Ausstieg 20-Tage-Tief; RSI(2) < 10 über SMA200, Ausstieg Schluss über SMA5; ADX(14) als Regime (> 25 Trend/Ausbruch, < 20 nur RSI(2)); Tageskerzen. **Aktiv im Satellite nur Crossover und Momentum** (RSI(2) und Price Channel raus, Handelsfrequenz bei Mindestgebühr). Universum: 11 Xetra-ETFs/ETC (je Anlageklasse der größte physisch replizierende UCITS-ETF mit Xetra-Notierung seit spätestens 2012): IUSA.DE, EUNK.DE, EUNN.DE, SXR1.DE, EUNM.DE, EUNH.DE, EUN5.DE, IBCI.DE, IUSM.DE, IUSP.DE, 4GLD.DE (Ersatz SXR8→IUSA wegen Stückpreis, SXRM→IUSM am 04.11.). Stop = Einstieg − 2 × ATR(20). Kriterien je Variante (nach Kosten, 1.250 €): Sharpe ≥ Buy & Hold und Max-Drawdown ≥ −20 %, beides in beiden Hälften. **Ergebnis 02.11.:** Zweig a), Technik ist kein Renditebaustein; sie senkt aber den Drawdown (Crossover −12,4 % gegen −17,1 %), bleibt als Risikosignal; im Paper Trading laufen Crossover und Momentum als Schatten.

### 3.3 Regime (`engines/regime/signale.py`, `docs/REGIME.md`; Code eingefroren, Prüfsummen-Test, Commit b628678)
Monatlich, Schlusskurs-/Durchschnittsbasis. „Aus“-Signale: **Trend** SPYI.DE (EUR) Monatsschluss < Durchschnitt der letzten 10 Monatsschlüsse (Faber); **Zinskurve** Monatsdurchschnitt T10Y3M < 0; **Kreditaufschlag** BAA10Y-Monatsdurchschnitt > Durchschnitt der letzten 10 Monatsdurchschnitte; **Arbeitsmarkt** Sahm-Regel (3-Monats-Mittel UNRATE − Minimum der 3-Monats-Mittel der 12 Vormonate ≥ 0,50 Pp.). **V1: Risiko aus, wenn Trend „aus“ und mindestens ein Makrosignal „aus“**; zwei Monate Haltepflicht; defensive Anlage Kasse zu 0 %. UNRATE point-in-time über ALFRED, Marktreihen ab Tag + 1. **Backtest-Urteil 15.11.2026: V1 nicht bestanden** (Kriterien a Sharpe ≥ Kaufen und Halten, b Sharpe ≥ statische Mischung, c |MDD| ≤ 0,75 · |MDD KuH|, je Hälfte; Hälfte 1 verfehlt alle, Hälfte 2 verfehlt a). Nicht nachjustiert; Schattenbuch läuft nur zur Beobachtung. Betriebsregel für Datenlücken (15.11.): Sahm-Regel überspringt einen fehlenden Monat (Oktober 2025, US-Shutdown), nichts wird geschätzt; ohne alle vier Signale kein Zustand.

### 3.4 Risiko-Übersicht (`risiko/uebersicht.py`, `docs/RISIKO_UEBERSICHT.md`; reine Auswertung ohne Wirkung)
Je Buch und in zwei Blöcken („real“, „Skalierungsbücher zusammen“, nie addiert). **VaR/ES** historische Simulation mit voller Neubewertung, 500 Xetra-Tagesrenditen (Gesamtrendite-Index), Haltedauer 1 und 10 Tage, 95/99 %, k = ⌈n·(1−α)⌉ ohne Interpolation, ES = Mittel der k schlechtesten (99 % wird als „unsicher“ markiert); laufende VaR-Kontrolle (Überschreitungen). **Klumpen:** Anteile je Titel/Region/Sektor/Anlageklasse/Währung, HHI und effektive Titelzahl; ETFs nur nach Indexregion (Näherung). **Stresstests:** 2008 (07.10.2007–09.03.2009, USD-Sicht), 2020 (19.02.–23.03.), 2022 (Kalenderjahr); Lücken werden ausgewiesen, nie mit 0 % gerechnet; > 25 % Lücke am Buchwert oder > 50 % an den Positionen → „nicht aussagekräftig“. Schwellen nur Anzeige (VaR 10 T/99 % > 10 % Satellite, > 15 % Core; Einzelaktie > 7,5 % Core, > 12,5 % Satellite; Stress > 20 %); Telegram nur bei „VaR nicht berechenbar“ und Ersatzanteil > 25 %. Abgleich mit Buchwert: Meldung ab 0,05 €, nie still angleichen. Ablage `daten/betrieb/risiko/uebersicht.parquet`, `stress.parquet`. Erster echter Lauf 01.12.2026, Anzeigephase bis 29.12.2026, danach entscheidet Jakob über Meldungen. **Stand:** Schritte 0–4 in main; Schritt 5 (Anzeige in Kurzfassung/Telegram) offen.

### 3.5 Prognose-Engine (Version 1 nicht bestanden, `docs/PROGNOSE.md`)
Ziel: Engine-Scores zu **einer kalibrierten Wahrscheinlichkeit** p = P(Titel schlägt den Median des Modell-Universums über drei Monate) zusammenführen (Grundrate ≈ 0,5, Log-Loss ln 2, Brier 0,25). Universum wie Buch A (≈ 350 Titel). Sechs Merkmale als Rang je Stichtag: Qualität, Bewertung (aus Fundamental, c3 mit Datenkorrektur Bewertung), Momentum 12−1, Crossover-Abstand SMA50/SMA200 − 1, Größe (Marktwert), Volatilität (252 Tage). Modell: logistische Regression ohne Regularisierung (7 Parameter), Walk-forward expandierend, 33 Stichtage 10/2016–10/2024, 25 außerhalb der Stichprobe.
**Walk-forward 21.12.2026: nicht bestanden** (ein Lauf, nichts nachjustiert; `docs/berichte/2026-12-21_prognose_walkforward.md`): (a) Log-Loss 0,6960 gegen Grundrate 0,6931 und Kombination k 0,6938, Kalibrierung 8,21 statt ≤ 5 Pp.; (b) Top 20 nach p 4,40 % / 2,40 % p. a. gegen 12,42 % / 14,51 % je Hälfte; (c) 3,36 % gegen 16,43 % (S&P 500 ohne Finanzwerte). Rang-IC −0,044 (t = −1,13). Folge: kein Schattenbuch „prognose“, kein Umbau auf denselben Daten. Tresor bleibt zu.
**Phase 1b, Vorwärtsprotokoll ab 04.01.2027** (nur Diagnose, kein Handel; `config/prognose_vorwaerts.yaml`): aus jedem Monats-Schnappschuss Merkmale, p (eingefrorenes Vorwärtsmodell), k, p_k und Ränge; Labels wie im Training (Horizont drei Monate, inklusive ausgeschiedener Titel); Ablage `daten/betrieb/prognose/vorwaerts/`, unveränderlich. Auswertung erst ab 12 Quartals-Labels (frühestens Januar 2030), vorher nur Zählung. Bei bestätigter oder laut Flex gebuchter Abspaltung im Horizont wird das Label um den Tochterwert ergänzt (roh bleibt zur Kontrolle; s. 5).
**Version 2:** Prognose-Daten vor dem 01.10.2016 (2012–2016) sind reserviert, nicht berechnet und nicht angesehen. Vorgemerkt: Kursmerkmale aus selbst bereinigter Reihe (Abspaltungen, die als Dividende gebucht sind: JCI, XRX, VAR, TGNA).

---

## 4. Datenquellen, Point-in-time, Tresor

| Wert | Maßgebliche Quelle | Hinweis |
| --- | --- | --- |
| Kurse Betrieb (Xetra, NYSE, EURUSD) | Yahoo (yfinance), eigener Betriebs-Cache | kein Xetra-Marktdaten-Abo bei IBKR; Werte werden plausibilisiert (max. Tagessprung 15 % ohne Kapitalmaßnahme meldet/sperrt Bücher) |
| Kurse delisteter Titel (Backtest) | Tiingo (50 Anfragen/h), Rohkurse für Marktwert | Rückfall nach Delisting-Regel |
| Fundamentaldaten | SEC EDGAR (companyfacts, submissions, Einreichungsköpfe); Lücke gemeinsamer Einreichungen aus der XBRL-Instanz; Gegenprobe FSDS | nie von selbst nachladen, nur über `sec_aktualisieren.py` |
| Aktienzahl | SEC-Deckblatt (`dei:EntityCommonStockSharesOutstanding`), splitbereinigt | Streubesitz `dei:EntityPublicFloat` nur für Plausibilität |
| Makro (Regime, Zins) | FRED; revidierte Reihen (UNRATE, CPI, GDP) über ALFRED point-in-time | Marktreihen ab Tag + 1; ECBDFR als risikofreier Zins |
| S&P-500-Zusammensetzung | Wikipedia (Backtest: eingefrorene Revision; Betrieb: eigener, wöchentlich erneuerter Stand) | Verschiebung des Universums wird per Schlüssel (Ticker, von, bis) abgefangen |
| Ausführungen, Dividenden, Kapitalmaßnahmen, Zinsen, Gebühren | IBKR Flex-Abfrage (Belege) und API (Positionen, Kasse, Ausführungen des laufenden Tages) | gebucht wird nur mit Flex-Beleg |
| Gebühren (Modell) | `config/backtest.yaml`: EUR 0,05 % (Min. 1,25 €, Max. 29 €), USD 0,005/Stück (Min. 1 USD, Max. 1 %), Spread ETF 0,05 %, Aktie 0,10 %, Slippage 0,05 %, FX 0,002 % | Paper-Konto rechnet Festpreis (Xetra 3 € je Order); Journal bucht die echte IBKR-Gebühr, daneben die Modellgebühr |
| Briefings | Google Drive → `daten/briefings/` | erst ab `erstellt_um` verwenden |
| Index-/Benchmark-Reihen | Xetra-ETFs als Stellvertreter (Tracking Difference ist Teil des Maßstabs), Historie ab 01.01.2012 | SPYI.DE-Kurse 2011 fehlerhaft; SPYI-Split 25:1 am 23.02.2026 in `config/daten.yaml` hinterlegt |
| Kurskorrekturen Abspaltungen (Backtest) | `config/kurskorrekturen.yaml`, Version 1 (RTX 2020, DD 2019, BIIB 2017, K 2023; je SEC-8-K und Handrechnung) | wirkt nur mit `lade_firmendaten(kurskorrektur=1)`; Kurscache, c3 und Prognose V1 unverändert; korrigiert wird erst ab ≈ 5 Pp. am Ex-Tag (FBHS +3,4 Pp. nur vermerkt); Vergleichslauf Index-Nachbau +0,0067 Pp. p. a. |

**Tresor:** Daten ab **01.01.2025** sind für Backtests gesperrt (`backtest/tresor.py`, Protokoll `docs/TRESOR_PROTOKOLL.md`); **bisher nie geöffnet**; Öffnung nur auf ausdrückliche Anweisung, einmal pro Phase. Betriebsdaten ab 2025 liegen im eigenen Bereich `daten/betrieb/`, den Backtest-/Auswertungswerkzeuge nicht lesen. Was über 2025+ anderweitig bekannt ist, führt `docs/TRESOR_BEKANNT.md`. Das Regime-Protokoll im Betrieb enthält Zustände aus dem Tresorzeitraum, daraus wird keine Wertentwicklung ausgewertet. Gewerteter Fundamental-Backtest 01.10.2016–31.12.2024 (2-%-Regel der nicht kaufbaren Gewichte), Technik ab dem Tag mit 12 Monaten Historie für alle ETFs, Regime 01.11.2012–31.12.2024. Steuern im Backtest: Abgeltungsteuer 25 % + Soli, keine Kirchensteuer, Pauschbetrag 1.000 € (nur echtes Depot; Schatten 0), Teilfreistellung (Aktienfonds 30 %), Vorabpauschale, FIFO, Steuer am letzten Handelstag aus der Kasse.

---

## 5. Abgleich und Buchung

| Bereich | Regel |
| --- | --- |
| **Bestand** | Täglich je Buch und Titel gegen IBKR (Summe über Bücher); Abweichung → Stopp für das betroffene Buch (hält ein Buch den Titel nicht und passt keine Maßnahme: Stopp für alles) |
| **Kasse** | Summe der Buchkassen je Währung gegen IBKR-Kontokasse, bezogen auf einmalig festgehaltene Kassenbasis; Toleranz 0,05; Buchung ohne Buchbezug bis 10 € → Kassenbasis, als „vermutet“ protokolliert; über 10 € → Stopp |
| **Buchwert** | Σ Positionen zum Tageskurs + EUR-Kasse + Σ Fremdwährungskasse / Laufkurs (`kasse_bewertet`, 25.11.2026); Meldung ab 0,05 € Unterschied, nie still angleichen |
| **Gebühren** | Journal bucht echte IBKR-Gebühr; „angenommene“ Gebühren (Nachtrag) werden mit Flex abgeglichen, Abweichung → Stopp |
| **Bardividenden / Quellensteuer (A0)** | nur mit Flex-Beleg (Dividends, Payment In Lieu, Withholding Tax), je `transactionID` und Buch einmal, Aufteilung nach Bestand vor dem Ex-Tag, Originalwährung, Hinweis „zu prüfen“ (§ 20 Abs. 1 Nr. 1, § 32d Abs. 5 EStG). Zahltag: Flex reicht nur bis zum Vortag. Ein bereits gebuchter Beleg erklärt keine „vermutet“-Übernahme mehr (21.12.). Flex-Ausfälle werden je Xetra-Handelstag gezählt; ab 2 Tagen Sofortmeldung mit den Fristenden der Vormerkungen |
| **Erwartete Dividende (17.12.2026)** | Kassenerhöhung > 10 €, die zu einer Teilmenge erwarteter Dividenden passt (Ex-Tag in 45 Tagen, Stück vor Ex-Tag × Yahoo-Satz, ein Quellensteuersatz 0/15/30 % je Teilmenge, Toleranz max(0,05; 0,01 × Titel)) → Vormerkung „Flex-Beleg folgt“ statt Stopp; ohne Bestätigung nach 3 Xetra-Handelstagen Stopp. Schalter `dividenden.erwartet_vormerkung`. `vormerkung` für AccruedDividend ist **aus**, `accrued_dividend_ausweis: unbekannt` (erst nach Prüfung am ersten echten Fall) |
| **Zinsen** | Bücher erhalten keine Zinsen. Zinsgutschrift am Monatsanfang wird an der Abnahme von AccruedCash erkannt und vorgemerkt; belegt, wenn Zinsbilanz (Gutschrift + aktueller − letzter Zinsstand) zwischen −0,05 € und Zinsrate × (Kalendertage + 2 Nachholtage) + 1 € liegt (Rate = Median der letzten 5 Zuwächse); Flex-Typ „Broker Interest Received“ bestätigt, sonst Stopp nach 3 Handelstagen |
| **Kapitalmaßnahmen** | A1 erkennt (Flex „Corporate Actions“: FS/FI Split, RS Reverse-Split, IC Tickerwechsel, TC Merger, SO Spin-off, DW Delisting wertlos) und stoppt betroffene Bücher; Aufhebung automatisch, wenn alle Belege gebucht und Abgleich sauber, sonst Quittierung durch Jakob. A2 bucht Split/Reverse-Split/Tickerwechsel automatisch nur bei exakt passender Probe (Einstand bleibt in Summe, Spitzen nach größtem Rest, Barausgleich). A3 (Übernahme, Delisting) und A4 (Abspaltung) buchen erst nach Bestätigung durch Jakob in der Oberfläche. Abspaltung: Einstand nach Schlusskursen am Ex-Tag, Tochter wird in Fundamental-Büchern bis zum nächsten Stichtag gehalten. Vorwarnung (S5/S6): Ziele (Bestand, Top 40 A/B) + SEC-8-K; 3 Xetra-Handelstage nach Ex-Tag ohne Flex-Beleg SO → Stopp der haltenden Bücher; Yahoo-Faktor der Mutter gegen erwartet > 3 % → nur Meldung. Quittiert = gesehen; nur `abspaltung_abgesagt` beendet Vorwarnung, Stoppregel und Anspruch |
| **Vorläufiger Anspruch (G1, 21.12.)** | Ab Ex-Tag zählt Bestand × Verhältnis (8-K) × Tochterschluss im Buchwert (weder Bestand noch Kasse, keine Orders), bis zur Flex-Buchung; fehlen Angaben (z. B. zwei Töchter), nur Meldung |
| **Abspaltungen für Prognose-Labels** | Laut Flex gebuchte Abspaltungen erfasst der Tageslauf als „ungeprüft“ in `daten/betrieb/prognose/abspaltungen_ungeprueft.jsonl` (nicht in Git, Prüfsummenkette); bestätigt werden sie durch Übernahme in `config/prognose_vorwaerts.yaml`; das Quartals-Review listet die offenen |
| **Stopp-Regeln** | Gestopptes Buch: keine Vorschläge, nicht freigebbar, rote Lampe, Sofortmeldung, übrige Bücher laufen. Stop-Loss im gestoppten Technik-Buch nur Sofortmeldung. Tageslauf stoppt komplett bei: Kassenabweichung > 10 € ohne Erklärung, Ausführung außerhalb des API-Zeitfensters ohne Beleg, Gebührenabgleich, Dividenden-/Zinsfrist, nicht buchbarem Dividendenbeleg |
| **Verpasste Abende** | Ausführungen außerhalb des API-Zeitfensters: Flex, sonst Position mit Einstand (nur Käufe, Gebühr „angenommen“); ohne Beleg Stopp. Verpasste Technik-Ausstiege werden nur nachgeholt, wenn die Bedingung noch gilt (sonst Ereignis `ausstieg_verpasst`) |

Steuer: Journal führt den Einstand als gleitenden Durchschnitt; **vor Echtgeld Pflicht:** FIFO-Auswertung nach § 20 Abs. 4 Satz 7 EStG aus Einzelausführungen. Währungsergebnis der USD-Tranchen (§ 23 EStG) wird erst mit dem Steuerbericht ausgewertet, **steuerlich zu prüfen**.

---

## 6. Schalter und Termine (`config/`)

| Schalter / Datum | Wert | Wirkung |
| --- | --- | --- |
| `fundamental.bewertung_korrektur.ab` | **2027-01-04** | Datenkorrektur Bewertung (Auswahl A/B und Veto); Spalten `bewertung_korrektur_aktiv`, `ebit_naeherung` erst dann |
| `fundamental.piotroski_eq_offer.splitbereinigt_ab` | **2027-01-04** | Piotroski EQ_OFFER auf Split-Basis |
| `fundamental.marktwert_korrektur.ab` | **2027-01-04** (`aktien_max_alter_monate: 15`) | Marktwert-Datenkorrektur |
| `betrieb.prognose_schnappschuss.ab` | **2027-01-04** (24 Monate Kursfenster) | erster monatlicher Schnappschuss (NYSE-Handelstag, Fenster bis NYSE-Schluss des nächsten Tages) |
| `betrieb.sec_ergaenzung.scharf_ab` | **2027-01-16** (verschiebbar) | erster SEC-Lauf an/nach diesem Tag schreibt `SCHARF.json` und öffnet die gemischte Sicht; davor Schatten (Ergänzung wird gerechnet und abgelegt) |
| `betrieb.sec_meldungen.stand_max_tage` / `meldung_max_alter_tage` | 9 / 120 | Meldeschwellen SEC-Stand |
| `betrieb.dividenden.*` | `vormerkung: false`, `erwartet_vormerkung: true`, `erwartet_fenster_tage: 45`, `vormerkung_frist_handelstage: 3`, `quellensteuersaetze: [0, 0.15, 0.30]` | s. 5 |
| `betrieb.ibkr` | `port_paper 4002`, `port_live 4001` gesperrt, `senden_freigeschaltet: true` (global; je Buch zusätzlich) | Live-Verbindung wird vom Code verweigert |
| `betrieb.orders.kauf_tagesorder_statt_opg` | `[P]` | s. 2 |
| `betrieb.abspaltung_kursreihe_toleranz` | 0,03 | Meldung „unplausibel“ |
| `betrieb.abspaltung_vorwarnung_quittiert` / `abspaltung_abgesagt` | beide leer | quittiert = gesehen; abgesagt beendet Vorwarnung, Stoppregel und Anspruch |
| `prognose_vorwaerts.yaml` | Horizont 3 Monate, Auswertung ab 12 Quartals-Labels, `abspaltungen: []` | Vorwärtsprotokoll, s. 3.5 |
| `betrieb.bewertung_vergleich_quittiert` | CLX (K1), HON (S1-Einordnung) | erwartete Abweichungen des versiegelten Vergleichs |
| `risiko_uebersicht.buchwert_meldung_ab_eur` / `luecke_schwelle` | 0,05 / 0,25 | s. 3.4 |
| `backtest.tresor.gesperrt_ab` | 2025-01-01 | Tresor |
| `benachrichtigung` | `telegram`, `healthchecks`, `eurobetraege` an | Echtbetrieb: `eurobetraege: false` |
| `briefing.export_uhrzeit` / `meldung_max_alter_tage` | 21:41 / 2 | s. 1.4 |
Weitere feste Termine: Risiko-Anzeigephase bis 29.12.2026; erstes Quartals-Review 05.01.2027; C2 Teil 2 der SEC-Ergänzung (FSDS 2026q4, ≈ 08.01.2027); Regime-Sahm-Regel frühestens ≈ 26.02.2027 wieder lückenlos nach der eingefrorenen Regel (Lücke bleibt durch Betriebsregel überbrückt); erste 10-K der Versorger ab ≈ 10.02.2027; Abspaltungen S8 (laut `docs/ABSPALTUNGEN.md` 28.–30.12.); erste Prognose-Labels 02.04.2027 (Frist für die S5-Erweiterung); erste Prognose-Auswertung frühestens Januar 2030.

---

## 7. Bekannte Abweichungen vom Backtest und offene Punkte

### 7.1 Abweichungen (Betrieb gegen Backtest, `docs/BETRIEB.md`, Tabelle oben)
- **Routing SMART statt Eröffnungsauktion** (03.11.): Ausführung nicht zwingend in der Xetra-Eröffnungsauktion; Platz im Journal.
- **US-Käufe Limit-On-Open / P als Tagesorder** (04.11., 03.12.): Tagesorder kann nach Eröffnung über dem Limit noch zum Limit kaufen, was der Backtest nicht kennt (Journal: `tagesorder_ueber_limit`, „KAUF OHNE BACKTEST-ENTSPRECHUNG“).
- **Nachkauf abgelehnter/verfallener Käufe** (04.11., seit 30.11. nur für selbst erzeugte Einstiege); Backtest kennt keine Ablehnungen.
- **1-%-Regel vom Schluss gemessen** (seit 02.12.); Worst Case bei Ausführung am Limit ≈ 1,4 % des Buchwerts.
- **Verpasste Ausstiege** nur bei weiter erfüllter Bedingung nachgeholt (23.11.).
- **Zustandsverlust bei leerem Buch** (Wiedereinstieg am Folgetag; momentum-Käufe vom 25.11.) – behoben 30.11.2026, betraf SXR1/EUNN/EUNK bis zur Monatsprüfung 01.12.
- **Tochter einer Abspaltung wird gehalten** statt (wie im Backtest über den Yahoo-Faktor) in die Mutter reinvestiert (07.12.).
- **Abspaltung zwischen Ex-Tag und Flex-Buchung:** Der Buchwert enthält nur den vorläufigen Anspruch (G1); ohne Verhältnis, Tochtersymbol oder Kurs zeigt er bis zur Buchung einen Scheinverlust.
- **Regime:** Verkauf mit Limit −2 % statt Eröffnung ohne Limit; FRED-Tageswert erst am Folgetag ~22 Uhr → im Monatsdurchschnitt fehlt ggf. der Vortag; keine Nachkäufe nach Teilausführung.
- **Gebühren:** Paper-Konto Festpreis 3 € (Xetra), Modell Tiered 1,25 €; Buchwert wird zweimal ausgewiesen.
- **Kapital:** Technikbücher mit 10.000 € statt 1.250 € im Backtest (Mindestgebühr wirkt nicht), Kostenquote nur bedingt vergleichbar.
- **Universum Betrieb** weicht vom eingefrorenen Backtest-Stand ab (eigener Wikipedia-Stand, Übernahme Ticker + CIK, Betriebskorrektur CDAY).
- **Keine Referenz** für fundamental_b (Variante „nur Qualität“ wurde nicht gerechnet).

### 7.2 Offene Punkte
- **Abspaltungen S8, Rest** (geplant 23.12., Jakob 22.12.; im Plan in `docs/ABSPALTUNGEN.md` 28.–30.12.): S5 einmal scharf, ungeklärte Ereignisse der Top 40 von A und B vor dem 04.01.2027 einordnen (inkl. CTVA-Faktor und IP). Gegenprobe der Ex-Tage (S8a), Korrekturschicht (S8b) und vorläufiger Anspruch (G1) sind erledigt. Offen bis zum ersten echten Beleg: wie IBKR eine Abspaltung ohne ganze Tochteraktie im Flex zeigt.
- **S5-Universum-Erweiterung** (Plan geplant 23.12.; Frist 02.04.2027): Vorwarnung auf das gesamte Prognose-Universum, damit auch Abspaltungen nicht gehaltener Titel in die Labels eingehen (`docs/ABSPALTUNGEN.md` 9, `docs/ROADMAP.md`). Erst Plan, dann Freigabe.
- **Prognose Phase 1b:** erster Schnappschuss und erstes Vorwärtsprotokoll am 04.01.2027 prüfen.
- **48 unvollständige Nicht-Finanzfirmen** (Diagnose 17.12.): Teil durch die Korrekturen vom 04.01.2027 gelöst; Rest: 2 Streubesitz-Anker falsch (DDOG, TKO), 2 ohne Aktienzahl (STZ, TSN), 4 ohne Bewertungszeile (FERG, SKYD, HONA, VYLR), FDXF Piotroski.
- **Probe 04.01.2027:** Auswahl A tauscht DVA → DIS, B tauscht BBY, DVA, LVS, WMB → APTV, FIX, SBUX, TKO (meist ΔLEVER).
- **SEC-Lücke A2:** C2 Teil 2 (FSDS 2026q4); Protokoll des ersten scharfen Laufs nach 16.01.2027 prüfen.
- **Brutto/Netto von AccruedDividend** am ersten echten Fall prüfen, dann `accrued_dividend_ausweis` eintragen.
- **Risiko-Übersicht:** Entscheidung über Telegram-Schwellen nach 29.12.2026; Schritt 5.
- **Mischbenchmark** Multi-Asset-Teil.
- **Vor Echtgeld:** FIFO-Steuerauswertung, § 23 EStG beim Rücktausch (Fremdwährungskasse), Schwelle für Go-Live-Kriterium 5 („starke Abweichung“, vor Review Q2/2027), Backlog Ausstiege nicht betroffener Titel im gestoppten Buch.
- **Go-Live-Kriterien** (`docs/ROADMAP.md`): mindestens 6 Monate Paper; Notgroschen-Ziel; alle Limits eingehalten, ausgelöste Notbremse analysiert; Satellite nach Kosten und Steuern mindestens gleichauf mit Core; keine starke Abweichung zum Backtest; stufenweiser Start (erst ≈ ein Viertel). Zusätzlich zählen Stresstests 2008/2020/2022.
- **Phasen:** Phase 1 und 2 abgeschlossen (Phase 2 mit dokumentierter Ausnahme: Kriterium 2 knapp verfehlt, −0,51 Pp. p. a. gegen Grenze 0,5, strukturell durch Restkasse/Kosten, Zwilling gleich); Phase 3 (News: Briefing-Auswertung, Makro-Kalender, PEAD; Regime vorgezogen) und Phase 4 (Smart Money) offen; Phase 5 (ESG, Stresstests, Dashboard).

---

## 8. Entscheidungen der letzten Wochen (Auswahl, mit Datum)

| Datum | Entscheidung | Quelle |
| --- | --- | --- |
| 15.11. | Regime V1 nicht bestanden, nicht nachjustiert; Schattenbuch „regime“ mit Verkaufslimit −2 %, Senden freigeschaltet; Betriebsregel für Datenlücken (Sahm überspringt fehlenden Monat) | `docs/REGIME.md` 9, 9b |
| 16.11. | Unabhängige Prüfung; c3-Absicherung; Tresor-Fundstellen in `TRESOR_BEKANNT.md`; Steuer fließt aus der Kasse | `docs/berichte/` |
| 18.11. | Universum eingefroren (Revision 29.10.), eigener Betriebsstand, Probe-Schicht | `docs/berichte/2026-11-18_universum_eingefroren.md` |
| 23.11. | SEC-Aktualisierung im Betrieb festgelegt (Prüfregel, Fehlerschwelle, 9/120-Tage-Meldungen); verpasste Ausstiege nur bei gültiger Bedingung | `docs/BETRIEB.md` |
| 24.11. | Erster echter SEC-Lauf (vorgezogen); sechste Datenkorrektur (gleicher `filed`) | `docs/FUNDAMENTAL.md` |
| 25.11. | USD-Kasse im Buchwert zum Tageskurs; Risiko-Übersicht festgelegt; SEC-Lücke A2: Option (b) XBRL-Instanz | `docs/BETRIEB.md`, `docs/RISIKO_UEBERSICHT.md` |
| 30.11. | Risiko-Übersicht B1–B5, Briefing-Übernahme als Windows-Aufgabe, Zustandsverlust bei leerem Buch behoben, alte Oberfläche entfernt | `docs/BETRIEB.md` |
| 01.12. | A2-Umsetzungsplan A1–A10 (nur `filed` ab 01.01.2025, 3 Tage Wartefrist, scharf erst nach 04.01.2027); K1 Vollmachtsformulare festgelegt | `docs/BETRIEB.md`, `docs/FUNDAMENTAL.md` |
| 02.12. | c3-Neulauf: a/b verfehlt, Gegenprobe bestanden; 1-%-Sicherung wieder vom Schluss | `docs/FUNDAMENTAL.md`, `docs/BETRIEB.md` |
| 03.12. | P als Tagesorder statt OPG; 04.12. Zinsgutschrift per Vormerkung + Flex | `docs/BETRIEB.md` |
| 07.12. | SEC-Lauf täglich prüfen, nur bei Fälligkeit; K1 umgesetzt; Abspaltungen S5/S6; Tochter wird gehalten; CLX/HON quittiert | `docs/BETRIEB.md`, `docs/ABSPALTUNGEN.md` |
| 15.12. | Prognose-Engine Plan und Schnappschuss monatlich ab 04.01.2027; Quartals-Review Q1–Q7 eingefroren | `docs/PROGNOSE.md`, `docs/BETRIEB.md` |
| 16.12. | Review-Nachtrag: ein Schnitt am Stichtag S, Orders nach Signaltag, Benchmark letzter Schluss bis S; Abnahme Review bestanden | `docs/BETRIEB.md` |
| 17.12. | Erwartete Dividende auf den Gutschriftstag (Anlass Stopp 16.12., USD +14,36 = BBY + DPZ + HCA); SEC-Ergänzung Schritte 7–9, `scharf_ab` 16.01.2027; Diagnose Vollständigkeit der Bewertung | `docs/BETRIEB.md`, `docs/berichte/` |
| 18.12. | Datenkorrektur Bewertung freigegeben (Betrieb ab 04.01.2027), Handrechnung KO/VZ/XOM/AMZN abgenommen; c3 mit Korrektur (a) bestanden, Gesamturteil verfehlt, Entscheidung vom 02.12. bleibt; Prognose lernt auf korrigierten Scores | `docs/FUNDAMENTAL.md`, `docs/PROGNOSE.md` |
| 18.12. | Reparatur S&P-500-Liste des Betriebs (MOS/ARE doppelt, JCP); Sperre der Bewertung am 04.01.2027 damit abgewendet | `c5c7bd8`, CLAUDE.md |
| 21.12. | Prognose V1: Festlegungen vor der Rechnung, Walk-forward nicht bestanden; Vorwärtsprotokoll erweitert, Daten 2012–2016 für Version 2 reserviert, Gleichgewichtung als Information (auch Quartals-Review A/B) | `docs/PROGNOSE.md`, `docs/BETRIEB.md` |
| 21.12. | Abspaltungen: S8a Gegenprobe, G2 im Label, S8b Korrekturschicht Version 1 (Regel ≈ 5 Pp.), G1 vorläufiger Anspruch, `abspaltung_abgesagt`, ungeprüfte Einträge als Datendatei; S5-Erweiterung vorgemerkt | `docs/ABSPALTUNGEN.md` 6–9 |
| 21.12. | Dividenden: gebuchter Beleg erklärt keine „vermutet“-Übernahme mehr; Flex-Ausfälle gezählt und ab 2 Handelstagen gemeldet | `745165e`, `29b252b` |
