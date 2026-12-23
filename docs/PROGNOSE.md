# Prognose-Engine: Plan und Vorab-Festlegungen (Jakob 15.12.2026)

Ziel: Die Engine-Scores je Titel zu **einer kalibrierten Wahrscheinlichkeit** zusammenführen (Roadmap,
Entwicklungsreihenfolge Punkt 7 „Gesamt-Score“). Anlass c3: Keine Engine schlägt allein Vergleichsportfolio oder Index.
Ziel des Bots: positives Alpha, schlimmstenfalls Marktrendite.

Stand: Phase 0 (Planung) abgeschlossen. Freigegeben am 15.12.2026: Abschnitte 2.1, 2.7 (Stichtage), Modell (2.4) und
Vorgehen bei Nichtbestehen (2.8); Merkmale (2.4) und Vergleichsportfolio (2.6) mit Jakobs Ergänzungen vom selben Tag.
Alles in Abschnitt 2 gilt als Vorab-Festlegung; der Code dazu wird in Phase 2 mit Prüfsumme eingefroren.

## 1. Bestandsaufnahme (Stand 15.12.2026, nur gelesen)

| Engine | Was heute je Titel und Tag | Rückwirkend | Point-in-time | Universum |
| --- | --- | --- | --- | --- |
| fundamental_a | Gesamtscore 0–1 (½ Qualität + ½ Bewertung, Perzentilränge je SIC-Gruppe), Rangliste | **nur quartalsweise**: 33 Stichtage 03.10.2016–01.10.2024, Cache `fundamental/scores_eq_offer_marktwert_roh` (c3), ≈ 350 Firmen nach Filter | ja, durch Bau (SEC-Werte ab Handelstag nach `filed`, Erstmeldung); kein Feld `verfuegbar_ab` je Zeile | S&P 500 historisch ohne Finanzwerte, Schlüssel CIK |
| fundamental_b | nur Qualitätshälfte (linear in a enthalten) | wie a | wie a | wie a |
| momentum | Zeitreihen-Momentum 12−1 als Stärke; `technik.score()` zählt nur aktive Signale (0–4) | Kurse ab 2012 (gewertet ab 2013), aber **nur für die 11 Satellite-ETFs** | ja (Schlusskurs t, Test `test_indikatoren_ohne_blick_nach_vorn`) | 11 Xetra-ETFs |
| crossover | Stärke SMA50/SMA200 − 1, sonst an/aus | wie momentum | ja | 11 Xetra-ETFs |
| regime | ein Zustand **für den Markt** (Risiko an/aus), monatlich | 11/2012–12/2024 (`tools/backtest_regime.py`) | ja (ALFRED-Stände) | kein Titelbezug |

Für eine einheitliche Schnittstelle fehlt:

1. **Gemeinsames Format.** Fundamental liegt als Cache je Firma (CIK) und Stichtag vor, die Rangliste entsteht erst in
   `backtest_fundamental.ranglisten_aus_scores`; Technik hat keine Ablage; Regime ist kein Titel-Score.
2. **Technik, Größe und Volatilität für US-Aktien** wurden nie gerechnet; Definitionen jetzt in 2.4 festgelegt. Kurse
   liegen vor (636 Reihen inklusive Tiingo-Delistings).
3. **Fundamental nur quartalsweise.** Monatliche Werte bräuchten einen neuen Score-Lauf (entfällt, 2.7).
4. **Felder `verfuegbar_ab` und `engine_version`** gibt es nirgends.
5. **Betrieb:** Der Tageslauf speichert keine Score-Historie (Journal nur Vorschläge). Nötig für Phase 1b.
6. **Zielgröße:** Total-Return mit Delisting-Rendite gibt es (`schatten.haltefaktor`), als Label-Tabelle noch nicht.

## 2. Festlegungen

### 2.1 Zielgröße (freigegeben)

y = 1, wenn die Total-Return-Rendite des Titels von der Eröffnung des Ausführungstags bis zum Schluss vor dem nächsten
Rebalancing-Stichtag (H ≈ 63 Handelstage) **über dem Median des Modell-Universums** am selben Stichtag liegt; sonst 0.
Geschätzt wird p = P(y = 1 | Merkmale).

- Gleicher Haltezeitraum wie die Fundamental-Bücher, keine überlappenden Labels, letztes Label endet am 31.12.2024.
- **Grundrate etwa 0,5** (genau 0,5 bei gerader Titelzahl, knapp darunter bei ungerader). Die Grundrate als Prognose
  ergibt Log-Loss ln 2 ≈ 0,693 und Brier 0,25.
- Währungsneutral: der EUR/USD-Faktor ist für alle US-Titel gleich und ändert die Reihenfolge nicht.
- Delisting: Faktor bis zum letzten Kurs mal (1 + Delisting-Rendite), wie im Fundamental-Backtest.
- Index und Alpha werden nicht im Label gemessen, sondern im Portfolio-Test (2.6, 2.8).

**Präzisierung 21.12.2026 (Jakob, vor jeder Rechnung):** Der Haltezeitraum des Labels reicht von der **Eröffnung am
Ausführungstag e bis zur Eröffnung am nächsten Ausführungstag e'**, wie Kontrollportfolio und Kriterium (b). Damit gilt
„Schluss vor dem nächsten Rebalancing-Stichtag“ oben nicht mehr wörtlich.

    F = TRI(V) / TRI(e) · C(e) / O(e) · O(e') / C(V),    V = letzter Kurstag vor e'

- Ausführungstage nach `schatten.signal_und_ausfuehrung` mit demselben Kalender wie Buch A.
- Letzter Stichtag (01.10.2024): e' liegt im Tresor; das Label endet zum **Schluss am 31.12.2024** (F ohne den letzten
  Faktor O(e')/C(V)), wie das Kontrollportfolio im letzten Quartal.
- Kein Eröffnungskurs an e' (Handelsaussetzung): F endet zum Schluss von V.
- Delisting vor e': F bis zum letzten Kurs mal (1 + Delisting-Rendite) nach der bestehenden Regel (`daten/delisting.py`).
- Kein Eröffnungskurs an e: kein Label; der Titel zählt nicht zum Median, wird je Stichtag gezählt.
- Gerechnet in USD (Handelswährung, währungsneutral). y = 1 genau dann, wenn F größer als der Median aller F des
  Stichtags ist (Gleichstand mit dem Median: y = 0).

### 2.2 Universum

Am Stichtag investierbares S&P-500-Universum ohne Finanzwerte **nach den Fundamental-Filtern** (≈ 350 Titel), wie Buch A.
Spalte `anlageklasse` von Anfang an (`aktie_us`).

**Kein Survivorship-Bias (geprüft 15.12.2026):** Je Stichtag gilt die **damalige** Zusammensetzung des S&P 500
(`daten.universum.mitglieder_am`: von ≤ Stichtag < bis), rekonstruiert aus dem eingefrorenen Wikipedia-Stand (Revision
29.10.2026, `config/universum_stand.yaml`, SHA-geprüft). Später ausgeschiedene und delistete Titel sind enthalten, Kurse
über Tiingo, Delisting-Rendite nach Grund (Shumway 1997). SIC und Finanzwert-Ausschluss point-in-time. Restfehler, beide
bekannt und gemessen: (1) Mitglieder ohne brauchbare Kursreihe fehlen; nach der 2-%-Regel unter 2 % des Gewichts an jedem
Stichtag ab 10/2016. (2) Die Rekonstruktion selbst; Gegenprobe des Index-Nachbaus in c3 bestanden (Korrelation 0,9997).

### 2.3 Score-Schnittstelle je Engine

Eine Tabelle (Parquet) je Engine und Lauf, eine Zeile je Titel und Stichtag:

| Feld | Inhalt |
| --- | --- |
| `datum` | Stichtag |
| `ticker`, `firma` | Ticker und CIK (Schlüssel ist (firma, datum); Ticker ändern sich, Lehre aus Befund 19) |
| `anlageklasse` | `aktie_us`, später `etf`, `etc` … |
| `score` | Rohwert der Engine (z. B. 12−1-Rendite) |
| `rang` | Rang 0–1 im Modell-Universum des Stichtags (2.4) |
| `verfuegbar_ab` | frühester Zeitpunkt, ab dem der Wert bekannt war (Fundamental: Handelstag nach dem jüngsten `filed`; Kurse: Schluss des Signaltags) |
| `engine_version` | Version plus Git-Commit des Engine-Codes und Prüfsumme der Konfiguration |

Regel: Ein Merkmal darf am Stichtag nur genutzt werden, wenn `verfuegbar_ab` ≤ Signaltag (Test erzwingt das).
`engine.score(stichtag, universum)` aus CLAUDE.md bleibt, liefert aber diese Zeilen statt einer nackten Series.

### 2.4 Merkmale und Modell (Vorab-Festlegung 15.12.2026, keine Optimierung)

**Zeitpunkt:** Signaltag und Ausführungstag wie Buch A (`schatten.signal_und_ausfuehrung`). Kursmerkmale nutzen
Schlusskurse bis einschließlich Signaltag; ausgeführt wird zur Eröffnung des folgenden US-Handelstags.
**Kurse:** splitbereinigte Schlusskurse aus dem Kurs-Cache (Yahoo, Tiingo für Delistings), wie die ETF-Engines.

| Nr. | Merkmal | Definition | Fehlt, wenn |
| --- | --- | --- | --- |
| 1 | Qualität | `qualitaet` aus `gesamtscore()` (½ Rang Piotroski + ½ Rang −Accruals je SIC-Gruppe), Daten des c3-Caches | nicht im gefilterten Universum (dann gar nicht im Modell-Universum) |
| 2 | Bewertung | `bewertung` aus `gesamtscore()` (½ Rang E/P + ½ Rang EBIT/EV je SIC-Gruppe) | wie 1 |
| 3 | Momentum 12−1 | `indikatoren.momentum_12_1` mit Parametern der ETF-Engine (12 Monate, letzter Monat ausgelassen): C(Ende M−2) / C(Ende M−13) − 1, M = Monat des Signaltags; Monatsende = letzter Handelstag mit Kurs | weniger als 13 abgeschlossene Monatsenden |
| 4 | Crossover-Abstand | SMA50 / SMA200 − 1 am Signaltag (`indikatoren.sma`, Parameter der ETF-Engine 50/200) | weniger als 200 Schlusskurse |
| 5 | Größe | Marktwert des Eigenkapitals am Signaltag aus dem c3-Cache (Spalte `marktwert`, USD, Aktienzahl ab `filed`) | kein Marktwert im Cache |
| 6 | Volatilität | Standardabweichung der täglichen Renditen des Total-Return-Index (`rendite.total_return_index`) über die letzten 252 Handelstage bis zum Signaltag (12 Monate wie der Momentum-Rückblick) | weniger als 200 Renditen im Fenster |

- **Standardisierung:** Jedes Merkmal je Stichtag als Rang im Modell-Universum: r = (Rang − 1) / (N − 1) ∈ [0, 1],
  aufsteigend mit dem Wert (höher = besser bei 1–4; größer bzw. schwankender bei 5–6), Gleichstand Durchschnittsrang,
  N = Titel mit Wert. Fehlender Wert: r = 0,5 (neutral, wie im Gesamtscore); Anzahl je Merkmal und Stichtag im Bericht.
- **Regime nicht als Merkmal:** gleicher Wert für alle Titel am Stichtag, ändert bei einem Median-Label die Reihenfolge
  nicht. Diagnose (ungewertet): Rang-IC getrennt nach Regime an/aus.
- **Modell (freigegeben):** logistische Regression ohne Regularisierung, logit(p) = β₀ + Σ βₖ rₖ (7 Parameter).

### 2.5 Prüfmaße (alle außerhalb der Stichprobe)

| Maß | Rolle |
| --- | --- |
| Brier-Score, Log-Loss | Güte der Wahrscheinlichkeit; Grundrate ≈ 0,25 bzw. ≈ 0,693 |
| Kalibrierung | Zuverlässigkeitsdiagramm in 10 Klassen gleicher Besetzung, Abweichung beobachtet − prognostiziert je Klasse |
| Rang-IC | Spearman je Stichtag zwischen p und Überrendite; Mittel, t-Wert, Anteil positiver Quartale |
| Top-minus-Flop | Top- minus Flop-Quintil, gleich gewichtet, vor und nach geschätzten Kosten (nur Diagnose: Bot ist long-only) |
| Top-20-Portfolio | Auswahlregel von Buch A (20 Titel, Puffer 30, Branchenobergrenze, Drift-Band) mit Rangliste nach p, Simulator nach Kosten und Steuern, 10.000 € |

Erwartung offen gesagt: Bei guten Faktoren liegt der Rang-IC bei 0,02–0,05 und der Log-Loss nur knapp unter 0,693.

### 2.6 Vergleichsmaßstäbe

1. **Grundrate:** p = Anteil y = 1 in den Trainingsquartalen (≈ 0,5).
2. **Jede Engine einzeln:** logistische Regression mit nur ihrem Rang (Qualität, Bewertung, Gesamtscore A, Momentum,
   Crossover).
3. **Gleichgewichtete Kombination:** k = (r₁ + r₂ + r₃ + r₄) / 4 aus Qualität, Bewertung, Momentum, Crossover
   (Fundamental damit zur Hälfte, je Hälfte wie A). **Eingefroren (Jakob 15.12.2026):** je ¼; ein Drittel-Schema
   (A, Momentum, Crossover) würde den Trend übergewichten, weil Momentum und Crossover korreliert sind. **Übersetzung in eine Wahrscheinlichkeit:** einfache Kalibrierung
   auf denselben Trainingsquartalen wie das Modell (gleiches Fenster, gleiche Sperre), p = 1 / (1 + e^−(a + b·k)) mit a, b
   aus logistischer Regression (Platt-Skalierung). Dieselbe Übersetzung gilt für 2.
4. **Vergleichsportfolio (Zwilling, Jakob 15.12.2026):** Top 20 nach der gleichgewichteten Kombination k, nach denselben
   Regeln von Buch A, gleiche Kosten und Steuern. Prüft, ob das geschätzte Modell mehr bringt als Gleichgewichtung.
5. **Index:** S&P 500 ohne Finanzwerte in EUR. Zur Information: Kontrollportfolio von Buch A (gefiltertes Universum
   gleich gewichtet), MSCI ACWI IMI.

### 2.7 Zeiträume (freigegeben)

- Daten: Stichtage 03.10.2016–01.10.2024 (33, quartalsweise aus dem c3-Cache, kein neuer Score-Lauf), Labels bis
  31.12.2024. Davor keine gewertete Abdeckung (2-%-Regel).
- **Walk-forward, expandierendes Fenster, quartalsweise neu geschätzt.** Erstes Training 8 Stichtage
  (10/2016–07/2018). In das Training gehen nur Labels, deren Horizont vor dem Prognose-Stichtag endet.
- Außerhalb der Stichprobe: 25 Stichtage 01.10.2018–01.10.2024, Hälften 10/2018–07/2021 (12) und 10/2021–10/2024 (13).
- Keine Parametersuche, daher keine getrennte Validierung.
- **Tresor bleibt zu.** Einmal öffnen erst auf ausdrückliche Anweisung, nachdem alles feststeht.
- Vorbehalt: Engines und ihre Schwächen sind aus denselben Jahren bekannt (c3, Technik-Lauf). Der Walk-forward ist
  daher nur halb sauber; der eigentliche Prüfdatensatz entsteht vorwärts (Phase 1b).

### 2.8 Vorab-Festlegungen und Erfolg

Vor dem ersten Lauf in einem Commit eingefroren (wie Regime b628678), Prüfsummen-Test auf dem Modellcode:
Label, H, Universum, Stichtage, Merkmale (2.4), Modell, Kalibrierung der Vergleiche (2.6), Fensterregel, Hälften, Kosten
wie Buch A, Kriterien, Datenstände (Score-Cache c3, Kurse) mit Prüfsumme. Eine gewertete Variante; Diagnosen gezählt in
`daten/prognose/varianten.csv`. Nach dem Lauf wird nichts nachjustiert.

**Erfolg (alle drei, außerhalb der Stichprobe):**

- (a) Log-Loss der Prognose kleiner als Grundrate **und** kleiner als die kalibrierte gleichgewichtete Kombination, über
  den ganzen Zeitraum; Kalibrierung: keine der 10 Klassen weicht mehr als 5 Pp. ab.
- (b) Top-20-Portfolio nach Kosten, vor Steuern, schlägt das Vergleichsportfolio (2.6 Nr. 4) **in beiden Hälften**.
- (c) Top-20-Portfolio nach Kosten, vor Steuern, erreicht mindestens den S&P 500 ohne Finanzwerte (EUR) über den
  ganzen Zeitraum.

Bestanden → Schattenbuch „prognose“ im Paper Trading. Nicht bestanden (freigegeben) → nur Bericht, kein Schattenbuch,
kein Umbau auf denselben Daten. Phase 1b läuft in beiden Fällen.

### 2.9 Vorwärtsprotokoll (Phase 1b, Jakob 15.12.2026)

Ab dem Quartalsstichtag **04.01.2027** schreibt die Engine an jedem Quartalsstichtag ihre Prognosen mit, **nur
protokolliert, ohne Handel und unabhängig vom Ausgang des Backtests**. Das ist der eigentliche Prüfdatensatz.

- Modell: eingefroren aus Phase 2, geschätzt auf allen Entwicklungsquartalen (Labels bis 31.12.2024); kein Nachschätzen
  mit Daten ab 2025 ohne Jakobs Entscheidung.
- Je Titel: alle Merkmale mit `verfuegbar_ab` und `engine_version`, p, Rang; dazu Vergleiche aus 2.6 (Grundrate,
  Einzel-Engines, Kombination). Universum und Fundamentaldaten aus dem Betrieb (`lade_universum(stand="betrieb")`,
  Bewertung der Fundamental-Bücher am Stichtag).
- Ablage im Betriebsbereich (`daten/betrieb/prognose/`), nur anhängen, nie überschreiben, mit Prüfsumme je Stichtag.
  Labels werden nach Ablauf des Quartals ergänzt.
**Entkoppelt (Jakob 15.12.2026): Eingangs-Schnappschuss.** Bis zum 04.01.2027 ist nur der Schnappschuss nötig; die
Prognosen dazu werden später aus genau diesem Schnappschuss gerechnet, sobald Phasen 1, 2 und 1b fertig sind.

- **Wann (Nachtrag Jakob 15.12.2026: monatlich):** am ersten NYSE-Handelstag **jedes Monats** ab 04.01.2027, im
  Tageslauf; maßgeblich ist die letzte abgeschlossene NYSE-Sitzung. Grund: Die Prognose stellt später mit der News-Engine
  auf monatliche Stichtage um; dafür müssen die Eingänge von Anfang an lückenlos sein. **Modell-Version 1 bleibt
  quartalsweise** und nutzt nur die Schnappschüsse mit `quartalsstichtag: true` (gleiche Regel wie das Rebalancing von
  Buch A).
- **Fenster und Ausfall (Plan freigegeben 15.12.2026):** vom NYSE-Schluss am Stichtag bis zum nächsten NYSE-Schluss.
  Erster Lauf im Fenster „regulär“, jeder spätere erfolgreiche Lauf im Fenster „nachgeholt“; danach entfällt der
  Stichtag (Sofortmeldung, Journal-Ereignis), nichts wird nachgebaut. Fehlt ein ganzer Block (Universum, Bewertung),
  wird kein Teil-Schnappschuss geschrieben; einzelne Titel ohne Kurs stehen in der Fehlliste.
- **Inhalt**, so wie er an diesem Abend vorlag, **hart auf den Stichtag abgeschnitten** (auch bei einem nachgeholten Lauf
  am Folgetag):
  - `universum.parquet`: Betriebsuniversum, Zusammensetzung zum Stichtag (`mitglieder_am`); ein Austritt nach dem
    Stichtag ist geleert, weil er am Stichtag unbekannt war.
  - `bewertung.parquet`: Rohtabelle von `bewertung_am` (Piotroski, Accruals, E/P, EBIT/EV, SIC, Filter, Marktwert mit
    Herkunft, `bekannt_ab`), nur Zeilen mit `bekannt_ab` ≤ Stichtag und Kursdatum ≤ Stichtag. Am Quartalsstichtag die
    Bewertung der Fundamental-Bücher; an den übrigen Monatsstichtagen rechnet der Schritt `bewertung_am(stichtag)` selbst.
  - `kurse.parquet`: Rohkurse in USD (Eröffnung, Hoch, Tief, Schluss, Volumen, Dividende, Split) der bewerteten Titel,
    **24 Monate** bis einschließlich Stichtag (≥ 13 Monatsenden, ≥ 253 Schlusskurse), nur Zeilen mit Datum ≤ Stichtag.
- **Ablage:** `daten/betrieb/prognose/eingaenge/<stichtag>/` mit `manifest.json`: Stichtag, `quartalsstichtag`
  (true/false), Abschneidepunkt mit Zählung des Entfernten, Zeitstempel (lokal, UTC), Git-Commit, Vermerk (regulär,
  nachgeholt), SEC- und Universumsstand nur als Vermerk, Kursfenster, Fehlliste, SHA-256 je Datei. Unveränderlich:
  Aufbau in einem Hilfsordner, dann Umbenennen, danach schreibgeschützt; liegt der Ordner vor, wird nichts geschrieben
  (Meldung, Prüfsummen geprüft; beschädigt → Sofortmeldung). `prognose_schnappschuss.lesen` verweigert beschädigte.
- **Meldung:** Erfolg eine Zeile in der Telegram-Kurzfassung; Fehler und Entfall als Sofortmeldung. Ein Fehler stoppt
  den Tageslauf nie; der Schritt läuft auch bei gestopptem Abgleich.
- **Probe:** `tools/tageslauf.py --kopie --ohne-fenster --schnappschuss-simulieren` behandelt die aktuelle NYSE-Sitzung nur
  für diesen Schritt als Stichtag; Ablage nur in der Schicht unter `daten/betrieb/probe/`, ohne Schreibschutz.
- **Später gerechnet:** Prognosen aus dem Schnappschuss mit dem eingefrorenen Modell; nur Daten aus dem Schnappschuss,
  kein erneuter Abruf. Fehlt ein Eingang im Schnappschuss, fehlt das Merkmal (Rang 0,5, gezählt), nichts wird nachgeladen.
- Code: `betrieb/prognose_schnappschuss.py`, Einstellungen `config/betrieb.yaml` (`prognose_schnappschuss`), Tests
  `tests/betrieb/test_prognose_schnappschuss.py`.

### 2.10 Tilt-Auswertung (Diagnose, festgelegt 21.12.2026 vor jeder Rechnung)

Frage: Lohnt es, das ganze Universum nach der Wahrscheinlichkeit leicht umzugewichten, statt nur die Top 20 zu kaufen?
**Nur Diagnose, kein Erfolgskriterium**, ohne Einfluss auf das Urteil nach 2.8; gezählt als Diagnose in
`daten/prognose/varianten.csv`.

- **Titel:** je Stichtag außerhalb der Stichprobe (25, 2.7) alle N Titel des Modell-Universums mit Label (2.1).
- **Rang-Tilt mit fester Stärke (Jakob 21.12.2026):**

      w_i = (1/N) · (1 + (rang_i − 0,5)),    rang_i = (Rang von p_i − 1) / (N − 1) ∈ [0, 1]

  Aufsteigend in p, Gleichstand Durchschnittsrang. Die Gewichte liegen zwischen 0,5/N und 1,5/N und summieren sich zu 1.
- **Vergleich:** derselbe Tilt mit rang_i aus der gleichgewichteten Kombination k (2.6 Nr. 3) sowie die Gleichgewichtung
  w_i = 1/N. Weil beide Tilts dieselbe Rangformel nutzen, haben Modell und k denselben aktiven Anteil (bis auf
  Gleichstände).
- **Rendite je Stichtag:** R = Σ w_i · F_i − 1 mit dem Label-Faktor F_i (2.1, Präzisierung 21.12.2026). Vor Kosten, vor
  Steuern, in USD, ohne Umschichtungskosten.
- **Ausweis:** je Stichtag sowie verkettet je Hälfte (10/2018–07/2021, 10/2021–10/2024) und gesamt. Gezeigt werden die
  Renditen von Tilt p, Tilt k und Gleichgewichtung, die Überrenditen Tilt p − Gleichgewichtung, Tilt k −
  Gleichgewichtung und Tilt p − Tilt k sowie der aktive Anteil ½ · Σ |w_i − 1/N| je Stichtag. Bei gleichmäßigen Rängen
  liegt er bei rund 12,5 %.


| Phase | Inhalt | Aufwand |
| --- | --- | --- |
| S | Eingangs-Schnappschuss im Tageslauf (2.9), monatlich, mit Tests für Unveränderlichkeit und Prüfsummen | umgesetzt 15.12.2026 |
| 1 | Score-Schnittstelle und Ablage `daten/prognose/`; Fundamental aus c3-Cache übernehmen, Merkmale 3–6 rückwirkend rechnen, Label-Tabelle; PIT-Tests | 2–3 Sitzungen; Teil 1 umgesetzt 21.12.2026 (`prognose/schnittstelle.py`, `rang.py`, `fundamental.py`, `ziel.py`, `config/prognose.yaml`); Teil 2 umgesetzt 21.12.2026 (`prognose/kursmerkmale.py`, `tools/prognose_phase1.py`; Lauf `daten/prognose/20261221T095357_phase1`, Bericht `docs/berichte/2026-12-21_prognose_phase1_abdeckung.md`: 11.541 Zeilen, fehlend höchstens 2,7 % je Stichtag (Größe), Look-ahead 0 Abweichungen, 32 Delisting-Labels, 0 Grenzfälle); Handrechnung abgenommen 21.12.2026. **Phase 1 fertig** |
| 2 | Prüfmaße und Vergleichsmaßstäbe als Code (gegen Handrechnung getestet); Vorab-Festlegung einfrieren; Vorwärtsmodell schätzen und mit Prüfsumme ablegen | 1–2 Sitzungen; Teil A (Code, Tests, Einfrieren, blinder Trockenlauf) umgesetzt 21.12.2026; Vorwärtsmodell im gewerteten Lauf abgelegt |
| 1b | Vorwärtsprotokoll: Prognosen aus den Schnappschüssen ab 04.01.2027 rechnen und ablegen (2.9) | 1–2 Sitzungen |
| 3 | Ein gewerteter Walk-forward-Lauf, Bericht `docs/berichte/`, Urteil | 1 Sitzung; gelaufen 21.12.2026: **nicht bestanden** (Urteil unten) |
| 4 | Bei Bestehen: Schattenbuch „prognose“ (10.000 €) im Tageslauf | 2–3 Sitzungen |
| 5 | Weitere Engines (News, Smart Money) und Anlageklassen über dieselbe Schnittstelle; Tresor nur auf Anweisung | offen |

Reihenfolge: S (vor dem 04.01.2027) → 1 → 2 → 1b → 3 → 4. Nur S hat einen Termin; 1, 2 und 1b laufen danach ohne
Termindruck.

## Nachtrag 18.12.2026: Trainingsdaten auf den korrigierten Scores (Entscheidung Jakob)

Die Prognose-Engine lernt auf dem Cache `fundamental/scores_eq_offer_marktwert_roh_bewertung` (c3 mit Datenkorrektur
Bewertung, Git 8acdea4, `docs/berichte/2026-12-18_datenkorrektur_bewertung.md`) statt auf `scores_eq_offer_marktwert_roh`.
Das gilt überall, wo oben „c3-Cache“ steht (Bestandsaufnahme, Merkmale 1, 2 und 5, Daten und Phase 1). **Begründung:**
Datenfehler behoben (langfristige Schulden als 0, fehlende Zins- und Vorsteuerbegriffe, AMZN-Geschäftsjahr aus
10-Q-Werten), bevor Phase 2 gelaufen ist. Es gibt noch kein geschätztes Modell und keine Vorab-Festlegung, die sich damit
ändert. Der Betrieb rechnet ab 04.01.2027 mit derselben Korrektur, Training und Vorwärtsprotokoll passen also zusammen.

## Nachtrag 21.12.2026: Phase 1 abgenommen, Festlegungen für den Walk-forward (Entscheidungen Jakob)

Phase 1 abgenommen (Handrechnung bestätigt, `docs/berichte/2026-12-21_prognose_phase1_abdeckung.md`). Für den
Walk-forward gelten zusätzlich zu Abschnitt 2 die folgenden Entscheidungen. Sie sind zusammen mit dem Code eingefroren:
Prüfsummen-Test `tests/prognose/test_prognose_festlegung.py`, Konfiguration `config/prognose.yaml` Abschnitt `walkforward`.

- **A. Fensterregel:** Mit Labels von Eröffnung zu Eröffnung (Präzisierung 2.1) endet das Label von Stichtag t − 1 erst
  nach dem Signal von t. Die Regel aus 2.7 gilt deshalb unverändert: Ins Training gehen nur Labels, die vor dem
  Prognose-Stichtag enden. Das erste Training hat **7 Stichtage (10/2016–04/2018)** statt 8; die 25 Prüf-Stichtage
  bleiben.
- **B. Kriterium (b):** Rendite p.a. nach Kosten, vor Steuern, je Hälfte. Grenze ist der Schluss des Ausführungstags zum
  Stichtag 01.10.2021: Hälfte 1 bis einschließlich dieses Tags, Hälfte 2 ab diesem Tag. „Schlägt“ heißt strikt größer.
  (c) heißt „mindestens“ (≥), Rendite p.a. vom Start bis 31.12.2024.
- **C. Begriffe:** Das Vergleichsportfolio ist Top 20 nach der Kombination k (2.6 Nr. 4), gerankt nach k selbst, nicht
  nach der Platt-Wahrscheinlichkeit. Das Kontrollportfolio von Buch A dient nur zur Information.
- **D. Ablauf:** Teil A (Code, Tests, Einfrieren, Determinismus, blinder Trockenlauf ohne Kennzahlen) am 21.12.2026.
  Teil B, der eine gewertete Lauf (Phase 3 der Tabelle), erst nach Jakobs ausdrücklichem Okay:
  `tools/prognose_walkforward.py --gewertet`. Phase 1b folgt nach dem 04.01.2027.
- **E. Kosten Top-minus-Flop (Diagnose):** 2 · Umschlag · (halber Spread Aktie + Slippage) je Bein aus
  `config/backtest.yaml`. Umschlag = Σ max(wₜ − wₜ₋₁, 0) bei Gleichgewichtung; der Aufbau im ersten Quartal zählt 1.
- **Umsetzung:**
  - Schätzung: eigener Newton-Raphson-Schätzer (`prognose/modell.py`, scipy und statsmodels sind nicht installiert),
    Abbruch statt Ersatzwert bei fehlender Konvergenz.
  - Prüfmaße: `prognose/auswertung.py`. Kalibrierung in 10 Klassen gleicher Besetzung über alle Prüfbeobachtungen,
    sortiert nach p; Gleichstand nach Stichtag, dann Firma.
  - Walk-forward: `prognose/walkforward.py`; Portfolios: `prognose/portfolio.py` mit `FundamentalSchatten` und
    Simulator von Buch A, 10.000 €.
  - Rang-IC nach Regime V1 (Diagnose): Zustand `risiko_aus` am letzten Monatsende vor dem Stichtag, aus
    `daten/backtests/20261116T100449_regime_V1/verlauf_V1.csv` (SHA-256 in der Konfiguration).
  - Eingang: Phase-1-Ablage `daten/prognose/20261221T095357_phase1` (Manifest-SHA-256 in der Konfiguration) und der
    Score-Cache mit derselben SHA-256 wie dort.

## Urteil 21.12.2026: Walk-forward nicht bestanden

Der eine gewertete Lauf lief am 21.12.2026 auf Git 6db9873. Ablage: `daten/prognose/20261221T102210_walkforward`.
Bericht: `docs/berichte/2026-12-21_prognose_walkforward.md`. Vorab-Sicherung der Vorhersagen nach Jakobs Regel:
`daten/prognose/20261221T102132_walkforward_vorab`, inhaltlich identisch.

| Kriterium | Modell | Vergleich | Ergebnis |
| --- | --- | --- | --- |
| (a) Log-Loss < Grundrate und < kalibriertes k | 0,6960 | 0,6931 bzw. 0,6938 | verfehlt |
| (a) Kalibrierung, größte Abweichung ≤ 5 Pp. | 8,21 Pp. | 5 Pp. | verfehlt |
| (b) Top 20 nach p > Vergleichsportfolio, Hälfte 1 / 2 (p.a.) | 4,40 % / 2,40 % | 12,42 % / 14,51 % | verfehlt |
| (c) Top 20 nach p ≥ S&P 500 ohne Finanzwerte (p.a.) | 3,36 % | 16,43 % | verfehlt |

Rang-IC des Modells: −0,044 (t = −1,13; positiv in 40 % der Stichtage). Die Einzelränge liegen außerhalb der Stichprobe
bei höchstens rund ±0,013. Ursache laut Einordnung im Bericht: Das Modell lernt aus den korrelierten Rängen Momentum und Crossover
(0,74) die Differenz „Crossover minus Momentum“, und die trägt außerhalb der Stichprobe nicht.

**Folgen nach 2.8 (vor dem Lauf festgelegt):**
- Es gibt nur diesen Bericht: kein Schattenbuch „prognose“, kein Umbau auf denselben Daten, nichts nachjustiert.
- Phase 1b läuft trotzdem: Ab dem 04.01.2027 werden Prognosen aus den Schnappschüssen mit dem eingefrorenen
  Vorwärtsmodell nur protokolliert (`vorwaertsmodell.json`, Prüfsumme im Manifest).
- Eintrag in `daten/prognose/varianten.csv`: eine gewertete Zeile und drei Diagnosen.
- Der Tresor bleibt zu.

## Nachtrag 21.12.2026 (2): Vorwärtsprotokoll erweitert, Gleichgewichtung, Reservierung 2012–2016 (Entscheidungen Jakob)

Festgelegt nach dem Urteil und vor den ersten Daten ab dem 04.01.2027. Beides ist **reine Diagnose**: Es hat keinen
Einfluss auf gewertete Ergebnisse, Kriterien, Handel, Freigaben, Risk-Manager oder Journal. Version 1 (eingefrorener
Code, Prüfsummen-Test `tests/prognose/test_prognose_festlegung.py`) bleibt unverändert; die Erweiterungen stehen in
eigenen Modulen (`prognose/vorwaerts.py`, `prognose/gleichgewicht.py`, `engines/fundamental/gleichgewicht.py`) und rufen
den eingefrorenen Code nur auf.

**Reservierung 2012–2016.** Prognose-Daten (Merkmale, Labels, Vorhersagen, Prüfmaße) für Stichtage vor dem 01.10.2016
werden **nicht berechnet und nicht angesehen**. Sie bleiben für den Test einer Version 2 reserviert. Die neuen Module
verweigern solche Stichtage (`ReserviertFuerVersion2`, Test). Die bestehenden Vorlaufdaten der Fundamental- und
Technik-Backtests ab 2012 (Indikatoren, nicht gewerteter Vorlauf) sind davon nicht betroffen; aus ihnen wird keine
Prognose-Größe gerechnet.

### V1. Vorwärtsprotokoll (Phase 1b), Inhalt je Stichtag und Titel

- **Stichtage:** jeder Monats-Schnappschuss ab 04.01.2027 (Schritt S, erster NYSE-Handelstag des Monats). Die
  Quartals-Stichtage (Januar, April, Juli, Oktober; Schnappschuss mit `quartalsstichtag: true`) sind die Hauptreihe.
- **Gerechnet nur aus dem Schnappschuss** (Prüfsummen des Schnappschusses vorher geprüft; nichts nachgeladen):
  - Modell-Universum: gefilterte Rangliste wie Buch A aus `bewertung.parquet` (nicht ausgeschlossen, mit Symbol;
    Gesamtscore A mit der Konfiguration `fundamental`, Variante A).
  - Die sechs Merkmale nach 2.4 mit dem Code aus Phase 1: Qualität und Bewertung aus dem Gesamtscore, Größe =
    `marktwert_usd`, `verfuegbar_ab` der Fundamentalmerkmale = `bekannt_ab` (fehlt es: Stichtag, gezählt); Momentum,
    Crossover-Abstand und Volatilität aus `kurse.parquet`, Signaltag = Stichtag (Schluss). Je Merkmal Rohwert, Rang,
    `fehlt`.
  - p des eingefrorenen Vorwärtsmodells (`daten/prognose/20261221T102210_walkforward/vorwaertsmodell.json`, SHA-256
    675b276e8d3238e0…, gegen das Manifest geprüft).
  - Kombination k = (r_Q + r_B + r_Mom + r_Cross)/4 und p_k mit der Platt-Kalibrierung von k aus derselben Datei
    (geschätzt auf allen 33 Stichtagen des gewerteten Laufs); Grundrate 0,4992 aus derselben Datei.
  - Rang von p und Rang von k im Modell-Universum ((r − 1)/(N − 1)).
- **Label (Änderung 1 Jakob: exakt wie im Training, `prognose/ziel.label_faktor`):**
  - e = nächster NYSE-Handelstag nach dem Stichtag t (Ausführung), e' = nächster NYSE-Handelstag nach dem dritten
    folgenden Monats-Stichtag (Horizont drei Monate wie im Training, auch für Monats-Stichtage; Entscheidung b).
  - F von der Eröffnung an e bis zur Eröffnung an e', Dividenden reinvestiert, in USD; y = 1, wenn F über dem Median aller
    F des Stichtags liegt (Gleichstand 0).
  - **Ausgeschiedene Titel:** Endet die Kursreihe vor dem letzten NYSE-Handelstag vor e' und ist der Abgang aus dem
    Betriebsuniversum belegt (`bis` ≤ e'), gilt die Regel des Trainings: F bis zum letzten verfügbaren Kurs L, mal
    (1 + Delisting-Rendite) nach `daten/delisting.py` (Übernahme/Fusion 0 %, also Abfindung zum letzten Kurs wie CELG
    in Phase 1; Pleite, Performance oder unbekannt −30 %). Grund wie im Training über
    `delisting_grund_mit_korrektur` (SEC-Einreichungen, Abgangsgrund, `config/universum_korrekturen.yaml`).
  - Kein Eröffnungskurs an e' (Handelsaussetzung): F endet zum Schluss des letzten Kurstags davor, wie im Training.
  - **Kein Label** nur, wenn auch das nicht bestimmbar ist: kein Eröffnungskurs an e, keine Kurse, oder die Reihe endet
    vor e' ohne belegten Abgang (Datenlücke). Diese Fälle werden je Grund gezählt und im Tageslauf gemeldet.
  - Kurse für Labels: Kurscache des Betriebs (dieselbe Quelle wie Schnappschuss und Bücher), hart auf e' abgeschnitten.
  - Gerechnet im ersten Tageslauf, dessen NYSE-Sitzung e' oder später ist.
- **Ablage:** `daten/betrieb/prognose/vorwaerts/<stichtag>/prognose/` und `…/label/`, je mit `manifest.json`
  (SHA-256 je Datei, Git-Stand, Prüfsumme des Schnappschusses bzw. der Prognose). Unveränderlich: Liegt ein Ordner vor,
  wird nichts geschrieben. In der Probe nur über die Schicht.
- **Ablauf (Änderung 2 Jakob):** Im Tageslauf direkt nach Schritt S. Fehlertolerant: Ein Fehler wird als Sofortmeldung
  (Telegram) und im Log gemeldet und blockiert weder Schnappschuss noch Handel. Zusätzlich manuell:
  `tools/prognose_vorwaerts.py` (Betriebsmodus; `--probe` nur in der Probe-Schicht).

### V2. Auswertungsregel des Vorwärtsprotokolls (Entscheidung a)

- **Vorher nur Zählung:** Solange weniger als **12 Quartals-Stichtage** ein Label haben, werden keine IC-Werte, keine
  Log-Losses und keine Renditen gerechnet oder angesehen. Erlaubt ist nur die Zählung (Stichtage, Titel, Labels, kein
  Label je Grund). Der Code verweigert die Auswertung vorher. Der 12. Quartals-Stichtag ist der 01.10.2029, sein Label
  endet im Januar 2030; frühestens dann gibt es **eine** Auswertung.
- **Inhalt der Auswertung:** Rang-IC (Spearman des Rangs gegen F je Stichtag, `auswertung.rang_ic`) je Merkmal, für k und
  für p: Mittel, t-Wert, Anteil positiver Stichtage. Log-Loss von p und p_k gegen die Grundrate.
- **Hauptauswertung** nur über die Quartals-Stichtage (Horizonte ohne Überlappung). Die Monats-Stichtage ergänzend,
  wegen der Überlappung ohne t-Wert.
- **Folgen:** Diagnose ohne Urteil, Eintrag in `daten/prognose/varianten.csv`. Was daraus folgt (z. B. Version 2),
  entscheidet Jakob danach.

### V3. Gleichgewichteter Vergleichsmaßstab (nur Information)

- **Prognose-Berichte:** zusätzlich die Rendite der Gleichgewichtung des Modell-Universums: je Stichtag Mittel der
  Label-Faktoren F aller Titel mit Label (Eröffnung bis Eröffnung, Dividenden reinvestiert, USD, vor Kosten), verkettet,
  p.a. ganz und je Hälfte. Für den Walk-forward-Bericht vom 21.12.2026 als datierter Nachtrag; Kennzahlen, Kriterien
  und Urteil dort bleiben unverändert. Gezählt als Diagnose in `varianten.csv`.
- **Fundamental-Backtest** (`tools/backtest_fundamental.py`): zusätzliche Zeile „Gleichgewichtung investierbares
  Universum (vor Filtern, ohne Kosten, vor Steuern)“: Rechenweg des Kontrollportfolios auf allen bewertbaren Titeln
  (nicht veraltet, vor Piotroski-, Altman- und Beneish-Filter). Das Kontrollportfolio (nach Filtern) bleibt. Kriterien
  unverändert; alte Läufe werden nicht neu gerechnet.
- **Quartals-Review:** Nachtrag in `docs/BETRIEB.md` (Abschnitt Quartals-Review, Nachtrag 21.12.2026).

## Nachtrag 21.12.2026 (3): Abspaltungen im Label des Vorwärtsprotokolls, bekannte Datenschwäche von Version 1 (Entscheidungen Jakob)

Festgelegt vor dem ersten Label des Vorwärtsprotokolls (frühestens April 2027). Hintergrund und Fälle in
`docs/ABSPALTUNGEN.md`, Abschnitt 6 (S8a).

**G2: Label bei Abspaltung im Horizont.** Fehlt im Kurscache des Betriebs das Ereignis einer Abspaltung (APTV-Muster),
fällt F um den Wert der Tochter zu niedrig aus. Deshalb gilt für jeden Titel mit einer **bestätigten Abspaltung** im
Labelzeitraum (Ex-Tag d mit e < d ≤ e'):
- Gespeichert werden **beide** Faktoren: `faktor_roh` (Kursreihe wie geladen) und `faktor` (um den Tochterwert
  ergänzt, Rechenweg wie `daten/sp500_nachbau.buche_abspaltungen`: zusätzliche Ausschüttung am Ex-Tag
  D = Vortagesschluss · (1 − 1/f), f = Kursfaktor). Dazu `y_roh` (Median über die rohen Faktoren) und die Markierung
  `abspaltung` mit Ex-Tag, Faktor und Quelle.
- **Die Auswertung (V2) nutzt das ergänzte Label `faktor`/`y`; das rohe bleibt nur zur Kontrolle.**
- Führt die Kursreihe am Ex-Tag (±3 Handelstage) bereits ein Yahoo-Ereignis, ist der Tochterwert schon enthalten: Es wird
  nichts ergänzt (sonst doppelt), die Zeile wird nur markiert („yahoo_ereignis“), `faktor_roh` = `faktor`.
- Quelle der bestätigten Abspaltungen: `config/prognose_vorwaerts.yaml`, Liste `abspaltungen` (Firma/Ticker, Ex-Tag,
  Kursfaktor aus unbereinigten Schlusskursen am Ex-Tag wie in S6, Quelle). Eingetragen wird erst nach Prüfung durch
  Jakob (Anlass z. B. S5-Vorwarnung, S6-Meldung, Flex-Beleg). Ohne Eintrag bleibt das Label wie in V1 (unmarkiert).

**Bekannte Datenschwäche von Version 1 (für Version 2 vorgemerkt).** Yahoo führt manche Abspaltungen nicht als
Ereignis, sondern als Dividende in Höhe des Tochterwerts (z. B. JCI/Adient 31.10.2016: Dividende 4,70 USD, Schlusskurs
−7,9 %, Gesamtrendite +2,9 %). Gesamtrenditen und Labels sind dann richtig, aber der **Schlusskurs zeigt einen
Scheinverlust**. Das betrifft die Kursmerkmale **Momentum 12−1 und Crossover-Abstand** (und die Volatilität) der
Version 1. Version 1 bleibt eingefroren, Urteil und Kennzahlen unverändert; die Fälle stehen in der Fallliste von S8a.
Version 2 muss die Kursmerkmale aus einer um solche Ereignisse bereinigten Reihe rechnen.

**Vorgemerkt vor dem Test von Version 2 (nicht jetzt umgesetzt):** eine Gegenprobe der Abspaltungen 2012–2016,
**ausschließlich als Einordnung der Ereignisse** (passt / falscher Faktor / als Dividende / fehlt). Dabei werden keine
Renditen, Merkmale oder Labels berechnet; die Reservierung 2012–2016 (Nachtrag (2)) bleibt sonst unberührt.

## Nachtrag 21.12.2026 (4): Abspaltungen für Version 2 vorgemerkt (Entscheidung Jakob, S8b)

- Version 2 rechnet Kursmerkmale (Momentum, Crossover-Abstand, Volatilität) aus einer **selbst bereinigten Reihe**
  statt aus dem Rohschlusskurs. Abspaltungen, die als Dividende gebucht sind (JCI, XRX, VAR, TGNA, siehe
  `docs/berichte/2026-12-21_abspaltungen_s8a_gegenprobe.md`), werden dabei wie ein Kursfaktor behandelt.
- Für Labels und Renditen kann Version 2 die Korrekturschicht `config/kurskorrekturen.yaml` nutzen (ab Version 1: RTX,
  DD, BIIB, K). Version 1 bleibt ohne sie, eingefroren und reproduzierbar.

## Nachtrag 21.12.2026 (5): Abspaltungen für die Labels automatisch aus dem Flex-Beleg (Entscheidung Jakob, vor dem Code)

- **Automatischer Eintrag:** Ist eine Abspaltung laut Flex im Betrieb gebucht (A4/S7), trägt der Tageslauf sie selbst in
  `config/prognose_vorwaerts.yaml` unter `abspaltungen` ein, mit `status: ungeprüft`. Er schreibt nur im Betriebsmodus,
  nie in einer Probe (dort nur Meldung) und nie in Tests.
  - firma: CIK der Mutter (Ziele der Vorwarnung, sonst Betriebsuniversum).
  - ticker: Mutter.
  - datum: Kurstag der Einstandsaufteilung, also der Ex-Tag.
  - kursfaktor: f = (C_Mutter + r · C_Tochter) / C_Mutter aus den unbereinigten Schlusskursen der Buchung.
  - quelle: Flex-Beleg mit Buchungstag.
  - Eine Abspaltung mit schon vorhandenem Eintrag (gleiche Mutter, Ex-Tag ±3 Tage) wird nicht noch einmal eingetragen.
- **Auswertung:** Sie nutzt den Eintrag sofort, auch ungeprüft (wie Nachtrag (3): Label ergänzt, Rohlabel zur Kontrolle).
- **Bestätigung:** Das Quartals-Review listet alle ungeprüften Einträge in einem eigenen Abschnitt „Zur Bestätigung durch
  Jakob“. Der Abschnitt ist nicht gewertet und ändert keine Kennzahl des Reviews. Jakob bestätigt, indem er
  `status: bestätigt` setzt; das kommt mit einem Commit in Git. Bei einem falschen Eintrag korrigiert er den Kursfaktor
  oder löscht den Eintrag. Labels, die schon abgelegt sind, bleiben unverändert (nie überschrieben).
- **Grenze:** Erfasst werden nur Abspaltungen gehaltener Titel, denn nur dafür gibt es Flex-Belege. Abspaltungen anderer
  Titel des Prognose-Universums bleiben Handeinträge nach Prüfung.
- Der Tageslauf schreibt dabei in eine Datei, die in Git liegt. Bis Jakob sie committet, steht sie in `git status` als
  geändert; das ist gewollt und zeigt den offenen Eintrag.

**Zusatz 21.12.2026 (2) zu Nachtrag (5) (Entscheidung Jakob):** Der Tageslauf schreibt ungeprüfte Einträge nicht mehr in
`config/prognose_vorwaerts.yaml`. Eine geänderte Datei in Git ließe `git pull --rebase` abbrechen. Damit gilt für
„Automatischer Eintrag“, „Bestätigung“ und den letzten Absatz von Nachtrag (5) das Folgende:
- **Datendatei:** `daten/betrieb/prognose/abspaltungen_ungeprueft.jsonl` im Betriebsbereich, nicht in Git; in der Probe
  über die Schicht.
  - Je Zeile ein Satz: Art „eintrag“ mit firma, ticker, datum, kursfaktor, quelle und erfasst, oder Art „übernommen“.
  - Die Datei wird nur angehängt. Jede Zeile trägt die SHA-256 aller Bytes davor. Weicht die Kette ab, bricht das Lesen
    und Erfassen ab, mit Sofortmeldung, ohne Stopp des Laufs.
- **Konfiguration:** `config/prognose_vorwaerts.yaml` enthält nur bestätigte Einträge.
- **Labels:** Sie nutzen die Konfiguration und die offenen ungeprüften Einträge der Datendatei. Steht eine Abspaltung in
  beiden (gleiche Mutter, Ex-Tag ±3 Tage), gilt die Konfiguration.
- **Bestätigen:** Jakob übernimmt den Eintrag in die Konfiguration und committet. Der nächste Tageslauf hängt dann
  „übernommen“ an die Datendatei, und der Eintrag verschwindet aus der Liste des Quartals-Reviews.
- Alles andere aus Nachtrag (5) gilt unverändert: Kursfaktor, Datum, keine Doppel, nur gehaltene Titel.

**Nachtrag 22.12.2026 (Jakob), ungeprüfte Abspaltungen aus SEC-Meldungen:** Für nicht gehaltene Titel legt der wöchentliche SEC-Lauf
ungeprüfte Einträge an (`quelle_art: sec`; Regeln in `docs/ABSPALTUNGEN.md`, Abschnitt 9). Kommt später ein Flex-Beleg, gilt der
Flex-Eintrag; der SEC-Eintrag bleibt stehen und bekommt den Vermerk „ersetzt“. Ohne belegten Kursfaktor gibt es keinen Eintrag, der
Quartals-Review listet das Ereignis dann als Information.

## Nachtrag 23.12.2026: Mittelgroße US-Firmen bleiben der frische Test für Version 2 (Regel Jakob, vor der ersten Datenabfrage)

Geprüft wird, ob es saubere Daten für mittelgroße US-Firmen gibt (etwa Rang 501 bis 1000 nach Marktwert, ohne Finanzwerte,
einschließlich ausgeschiedener Firmen). Diese Firmen sind der frische Test für Version 2. Deshalb gilt ab sofort:

- **Verboten:** Für diese Firmen werden keine Renditen, Merkmalswerte (2.4), Labels oder Rangkorrelationen berechnet oder
  angesehen, auch nicht beispielhaft, je Titel oder als Durchschnitt.
- **Erlaubt:** zählen und Abdeckung prüfen. Dazu gehören: Zugehörigkeit je Stichtag, erster und letzter Kurstag, Zahl und Lücken der
  Kurstage, Vorhandensein und Meldedatum von SEC-Angaben, Anzahl von Meldungen, Handelsumsatz und Spread als Maß der Handelbarkeit.
- **Größe:** nur zur Einordnung in die Rangspanne, nicht als Merkmalstabelle.
- **Werkzeuge der Prüfung** geben nur Zählungen und Datumsangaben aus. Kursverläufe werden nicht angezeigt.
- **Weiter gesperrt:** 2012–2016 (Nachtrag 21.12.2026 (2)) und der Tresor ab 01.01.2025. Die Datenprüfung lockert beides nicht;
  Abdeckung in diesen Jahren wird höchstens gezählt.
- **Ende:** Die Regel gilt, bis die Festlegungen von Version 2 eingefroren und committet sind und Jakob den Test freigibt.
- Die Datenprüfung selbst ist nur Befund und Plan. Ein Umbau beginnt erst nach Jakobs Freigabe.

## Nachtrag 23.12.2026 (2): Universum von Version 2, Festlegung vor Code und Zählung (Entscheidungen Jakob)

Freigegeben ist nur Schritt 1 (Universum). Bekannt waren beim Festlegen die Zählungen der Datenprüfung vom selben Tag
(rund 350 Firmen ohne Finanzwerte je Jahresende, davon 222 bis 271 nie im S&P 500), keine Renditen und keine Merkmale.

**Stichtage**
- Erster NYSE-Handelstag jedes Monats, 10/2016 bis 11/2024, also 98 Stichtage. Das 1-Monats-Ergebnis des letzten endet Anfang
  Dezember 2024; beim Stichtag 12/2024 läge das Ende im Januar 2025 (Tresor).

**Zugehörigkeit je Stichtag, nur mit damals bekanntem Wissen**
- **Quelle:** Bestand des iShares Russell 1000 ETF aus der letzten SEC-Meldung (N-Q, N-CSR, N-CSRS, N-PORT) mit **Meldedatum
  vor dem Stichtag**. Es gilt die Erstmeldung; spätere Berichtigungen zählen nicht.
- **Lücke Juni 2019:** Für den 30.06.2019 gibt es keine Meldung. Die Meldung zum 31.03.2019 wird weitergeführt, die
  betroffenen Stichtage sind gekennzeichnet.
- **Firma** = CIK. Mehrere Aktiengattungen einer Firma werden zusammengezählt.
- **Rang** nach dem Fondswert der Firma in dieser Meldung, über alle Firmen des Bestands (auch Finanzwerte und S&P-500-Mitglieder).
  Der Fonds gewichtet nach Streubesitz. Nicht zugeordnete Namen behalten ihren Rang, damit sie andere nicht verschieben.
- **Rand der Rangspanne:** Aufnahme ab Rang 501. Wer dabei ist, bleibt bis Rang 451 und scheidet erst bei Rang 450 oder besser aus;
  Wiederaufnahme erst wieder ab Rang 501. Nach unten entscheidet die Mitgliedschaft im Russell 1000 selbst. Der Zustand ändert
  sich nur mit einer neuen Meldung. In der ersten Meldung gilt nur die Aufnahmeregel.
- **Finanzwert:** SIC 6000–6999 nach dem Code im Kopf des letzten 10-K bis zum Stichtag (`daten.universum.sic_historie`, wie
  Version 1). Vor dem ersten 10-K gilt dessen Code. Ohne 10-K gilt der heutige SEC-Code, gekennzeichnet und gezählt.
- **S&P 500, Regel (a):** Eine Firma ist nur dabei, wenn sie vom 01.10.2016 bis einschließlich Stichtag an keinem Tag im
  S&P 500 war (eingefrorener Stand). Sie bleibt also bis zu ihrem Aufstieg und wird nie rückwirkend gestrichen.
- **Nur gezählt:** (b) am Stichtag nicht im S&P 500, frühere Mitglieder erlaubt; (c) ab 10/2016 nie im S&P 500, auch später nicht
  (Vorausschau, verworfen). Es gilt (a), unabhängig von den Zählungen.
- **Nicht mehr gehandelt:** Wer zwischen Bericht und Stichtag von der Börse ging, steht noch in der Meldung. Schritt 2 streicht ihn,
  weil am Stichtag kein Kurs vorliegt (damals bekannt). Schritt 1 zählt diese Fälle.

**Zuordnung der Namen**
- Automatisch nur bei gleichem bereinigtem Namen (SEC-Namensverzeichnis mit früheren Namen, Insider-Datensätze) und 10-K, 20-F
  oder 40-F im Zeitraum. Ähnliche Namen werden nie still übernommen. Der Rest wird von Hand geklärt, mit Beleg in der Konfiguration.
- Offene Namen werden getrennt nach lebend und ausgeschieden gezählt. Fehlen vor allem Ausgeschiedene, geht es nicht weiter.

**Analysten-Revisionen (Entscheidung Jakob)**
- Sie gehören nicht in den Rückblick von Version 2: Bei 8 von 9 ausgeschiedenen Firmen fehlen sie, und der Bezugstag der
  Rückblicke (7/30/60/90 Tage) ist undokumentiert und widersprüchlich.
- **Plan fürs Vorwärtssammeln ab Januar 2027 (nicht gebaut, eigene Freigabe):**
  - Je Firma des aktuellen Universums ein Abruf im Monat, mit **eigenem Abrufdatum** (Uhrzeit, Prüfsumme der Antwort).
  - Ablage nur angehängt, nie überschrieben. Revisionen entstehen später nur aus dem Unterschied zweier eigener Abrufe, nie aus den
    Rückblickfeldern des Anbieters.
  - Limit 25 Abrufe am Tag für alles: werktags 2 für die Xetra-Messung, also höchstens 20 Schätzungen und 3 Reserve; samstags
    keine (12 für den Wochenvergleich). Rund 250 Firmen brauchen so etwa 13 Werktage, die Reihenfolge ist jeden Monat gleich.
  - Vorher nötig: ein gemeinsamer Zähler für beide Zwecke.

**Plan für Schritt 2, Kurse (nicht freigegeben)**
- **Zwei Quellen können verzerren** (Lebende Yahoo, Ausgeschiedene Tiingo). Deshalb zuerst ein Vergleich an 30 lebenden Firmen,
  Zufallsauswahl mit Startwert 20261223. Ausgabe nur Abweichungen: Anteil der Tage mit Schlusskurs-Abweichung über 0,5 %, fehlende
  Tage je Quelle, abweichende Split- und Dividendentage. Eine Firma ist auffällig, wenn über 1 % ihrer Tage abweichen. Sind mehr als
  3 von 30 auffällig, kommen alle Firmen aus einer Quelle (Tiingo).
- **Grenzen von Tiingo (kostenlos, laut Produktseite):** 50 Abrufe je Stunde, 1.000 am Tag, 1 GB im Monat. Eine Grenze für
  verschiedene Titel im Monat wird in Drittquellen genannt, offiziell ist sie nicht belegt; vor dem Massenabruf im Konto prüfen.
- **Abgänge:** dieselbe Regel wie in Version 1 (`daten/delisting.py`): Übernahme zum letzten Kurs, sonst letzter Kurs minus 30 %.
  Endet die Reihe vor dem Abgang (gesehen: 13 bzw. 12 Handelstage), gilt der letzte vorhandene Kurs. Fälle nur zählen, getrennt nach
  Übernahme, Pleite, unbekannt und nach Länge der Lücke.
- **Handelbarkeit:** je Firma und Stichtag der Median des Tagesumsatzes der letzten 60 Handelstage, ausgewiesen werden der Median
  und das unterste Zehntel über die Firmen, nicht der Mittelwert.

**Vermerk zur Regel „nur zählen“**
- Bei der Datenprüfung am 23.12.2026 wurde in einer Fehlerausgabe je ein Tageskurs von DraftKings (25.07.2019), Energen
  (03.10.2016) und Oak Street Health (06.08.2020) sichtbar, bei je einem Tag und ohne Rendite.
- Am Demo-Beispiel IBM (nicht im Testuniversum) waren Schätzungen und Gewinne je Aktie bis 2026 zu sehen, also auch aus dem
  Tresorzeitraum. Beides fließt in keine Festlegung ein.
- Ab jetzt zeigen die Werkzeuge der Version 2 bei Fehlern nur Fehlerart, Datei und Zeile, nie den Inhalt.

### Ergebnis Schritt 1 (23.12.2026, nur Zählungen)

Werkzeug `tools/prognose_v2_universum.py`, Regeln `src/tradingbot/prognose/v2_universum.py`, Festlegung und Handzuordnungen
`config/prognose_v2.yaml`, Ablage `daten/prognose/v2_universum/` (nicht in Git). Die Regel (a) blieb wie festgelegt.

| Stichtag | (a) gilt | (b) frühere S&P-Mitglieder erlaubt | (c) nie im S&P 500, verworfen | in (a), steigt später auf | in (a), heute ausgeschieden |
| --- | --- | --- | --- | --- | --- |
| 03.10.2016 | 311 | 311 | 257 | 54 | 107 |
| 02.10.2017 | 297 | 313 | 242 | 55 | 90 |
| 01.10.2018 | 281 | 294 | 240 | 41 | 78 |
| 01.10.2019 (weitergeführt) | 275 | 296 | 243 | 32 | 71 |
| 01.10.2020 | 280 | 304 | 256 | 24 | 65 |
| 01.10.2021 | 294 | 320 | 277 | 17 | 62 |
| 03.10.2022 | 314 | 348 | 296 | 18 | 53 |
| 02.10.2023 | 305 | 341 | 290 | 15 | 38 |
| 01.11.2024 (letzter) | 288 | 336 | 282 | 6 | 29 |

- Über alle 98 Stichtage: (a) 272 bis 319 Firmen, (b) 291 bis 349, (c) 234 bis 301. In (a) kommen 678 verschiedene Firmen vor,
  davon sind 211 heute ausgeschieden.
- **Meldungen:** 32 Fondsmeldungen. Bei den 12 Textmeldungen stimmt die Summe der Positionen mit der gedruckten Summe überein.
  Weitergeführt und gekennzeichnet sind die Stichtage 09, 10 und 11/2019.
- **Zuordnung:** ab Rang 451 ist kein Name mehr offen. Von den Firmen mit Handzuordnung sind 20 von 45 ausgeschieden (44 %), bei den über
  die Insider-Datensätze zugeordneten 294 von 1.063 (28 %). Die Lücke traf Ausgeschiedene also stärker; sie ist geschlossen.
- **Rangpuffer:** 178 statt 420 Wiederaufnahmen in das Band über alle Meldungen.
- **Schon abgemeldet, aber noch in der letzten Meldung:** je Stichtag höchstens 9 Firmen; Schritt 2 streicht sie über fehlende Kurse.

**Präzisierungen beim Bau (nach dem ersten Zähllauf, aus der Prüfung der Zuordnung, nicht aus Ergebnissen):**
- Umgründungen mit neuer CIK gelten als eine Firma und behalten ihre S&P-500-Vergangenheit (12 Paare in der Konfiguration). Ohne das
  wären Xerox und HF Sinclair fälschlich in (a) gewesen, Envision drei Monate zu lange.
- Als Beleg im Zeitraum zählt auch ein 10-Q, sonst fehlten Börsenneulinge und frische Abspaltungen.
- Ein Treuhandanspruch (GCI Liberty) zählt nicht als Firma.
- Dun & Bradstreet: bis 04/2017 im S&P 500, 2019 von der Börse genommen, 2020 neu an der Börse mit neuer CIK. Nach der Regel „Firma = CIK“
  ist der Börsenneuling ab 12/2020 in (a). Offen für Jakob.

**Für Schritt 2:** 20 Ticker gehörten im Zeitraum mehreren CIK, teils völlig verschiedenen Firmen (DCT, HCP, RBC, S, VAL, WOOF). Kurse werden
deshalb nur mit Ticker und Zeitraum geholt, nie über den Ticker allein.

## Nachtrag 23.12.2026 (3): Dun & Bradstreet und Schritt 2, Kurse (Entscheidungen Jakob)

- **Dun & Bradstreet** gilt als dieselbe Firma wie vor dem Börsenabgang 2019 und behält ihre S&P-500-Vergangenheit (bis 04/2017), wie
  die 12 Umgründungen. Sie ist damit an keinem Stichtag in (a). Neue Zählung: je Stichtag ab 12/2020 eine Firma weniger, z. B. 01.10.2021
  293, 03.10.2022 313, 02.10.2023 304, 01.11.2024 287; insgesamt 677 Firmen, davon 210 heute ausgeschieden. Spannen: (a) 272 bis 319,
  (b) 291 bis 349, (c) 234 bis 300.
- **Schritt 2 ist freigegeben**, zuerst der Vergleich beider Quellen. Merkmale und Labels bleiben gesperrt, Ausgaben sind nur Zählungen.

**Messregeln des Vergleichs, festgelegt vor dem ersten Abruf**
- **Auswahl:** Firmen, die an mindestens einem Stichtag in (a) sind, heute noch berichten und laut SEC an NYSE oder Nasdaq notieren; nach CIK
  sortiert, 30 Stück mit Startwert 20261223. Ticker ist der erste laut SEC. Es wird nicht nachgezogen oder ausgetauscht.
- **Zeitraum:** 01.09.2015 bis 31.12.2024. Der Vorlauf vor 10/2016 deckt 13 Monatsenden und 252 Tagesrenditen und wird nicht ausgewertet.
- **Kursbasis:** beide splitbereinigt, nicht um Dividenden bereinigt. Yahoo bereinigt auch um Splits nach 2024, Tiingo mit Abruf bis 2024
  nicht. Weicht der Median des Verhältnisses der letzten 20 gemeinsamen Tage um mehr als 0,5 % von 1 ab, wird Tiingo mit diesem festen
  Faktor umgerechnet; solche Fälle werden gezählt.
- **Ein Tag weicht ab**, wenn mindestens eines gilt: Schluss über 0,5 % auseinander; Tag fehlt in einer Quelle; Split nur in einer Quelle oder
  mit anderem Faktor; Dividende nur in einer Quelle oder Betrag über 1 % auseinander. Grundgesamtheit sind alle Tage mindestens einer Quelle.
- **Auffällig** ist eine Firma mit mehr als 1 % abweichender Tage. Liefert eine Quelle nichts, ist sie auffällig.
- **Folge:** höchstens 3 auffällig: Massenabruf (Lebende Yahoo, Ausgeschiedene Tiingo). Mehr: Stopp und Ursachen nach Art.
- **Tiingo-Grenzen, offiziell bestätigt** (Preisseite, 23.12.2026): 50 Abrufe je Stunde, 1.000 am Tag, 500 verschiedene Titel und 1 GB im Monat.
  Ob der Monat ab Kalendermonat zählt, steht dort nicht; gezählt wird deshalb über 31 Tage rückwärts, 50 Titel bleiben für den Betrieb frei.
- **Ablage:** `daten/prognose/v2_kurse/`, getrennt vom Betriebs- und vom Entwicklungs-Cache.

### Ergebnis Schritt 2, erster Teil (23.12.2026, nur Zählungen)

**Vergleich Yahoo gegen Tiingo: bestanden.** 1 von 30 Firmen ist auffällig (erlaubt 3), also Abruf wie geplant.
- Auffällig ist Ashland (ASH): 18,3 % der Tage. Ursache ist ein einziger Split-Eintrag, der nur in einer Quelle steht (vermutlich die
  Abspaltung von Valvoline 2017); alle 428 abweichenden Schlusskurse liegen davor. Dazu kommen 7 abweichende Dividendentage.
- Die übrigen 29 weichen an höchstens 0,64 % ihrer Tage ab. Kein Fall brauchte einen Umrechnungsfaktor.
- Für später: Yahoo führt manche Abspaltung als Split, Tiingo nicht. Das ist vor den Merkmalen zu regeln.

**Grenzen von Tiingo** sind auf der Preisseite des Anbieters belegt (23.12.2026): 50 Abrufe je Stunde, 1.000 am Tag, 500 verschiedene Titel
und 1 GB im Monat. Der Zähler hält 50 Titel Reserve, der Massenabruf 10 Abrufe je Stunde.

**Quelle je Firma** (677): 455 Lebende über Yahoo, 212 über Tiingo, 10 ohne Kursabruf:
- Handel endete schon vor dem ersten Stichtag (4): Dominion Questar, FEI, Medidata, Range Resources - Louisiana (früher Memorial).
- Bei Tiingo kein passender Eintrag (6): TECO Energy, Continental Resources, NetSuite, CDK Global, Patheon, Extraction Oil & Gas.

**Lebende (Yahoo) abgerufen:** 455 Firmen, 22.020 Firma-Stichtage, davon 21.638 mit Kurs (98,3 %). Innerhalb der Reihen fehlt kein Tag.
- Die 382 fehlenden Firma-Stichtage liegen bei 12 Firmen. Bei 9 liefert Yahoo bis 2024 gar nichts (VAL, TECH, WOLF, STRZ, IRDM, ROKU, VRM,
  ACA, DV), bei 3 beginnt die Reihe später (GPOR, WFRD, HTZ).
- Bei VAL, GPOR, WOLF, WFRD und HTZ passt das zu einer Insolvenz: Die alte Aktie steht nicht unter dem heutigen Kürzel. Blieben diese
  Fälle weg, fehlten gerade die schlechten Verläufe. Entschieden am 23.12.2026, siehe Nachtrag (4).

**Ausgeschiedene (Tiingo):** Abruf läuft, begrenzt durch die Stundengrenze. Abgänge und Lücken folgen nach dem Abruf
(`tools/prognose_v2_kurse.py --zaehlung`).

## Nachtrag 23.12.2026 (4): Lücken, zwei Reihen je Insolvenz, nicht gefundene Firmen (Entscheidungen Jakob)

**Abweichung wegen fehlender Abdeckung:** 12 heute noch berichtende Firmen kommen über Tiingo statt über Yahoo, mit derselben
Zeitraumprüfung wie die Ausgeschiedenen (`luecken_ueber_tiingo` in `config/prognose_v2.yaml`). Anlass ist nur die gezählte Abdeckung,
Kurse oder Renditen wurden dafür nicht angesehen.

| Firma | Reihe bei Tiingo | Bruch |
| --- | --- | --- |
| Valaris | VALPQ bis 02.05.2021 | Insolvenz, neue Aktie ab 03.05.2021 |
| Gulfport Energy | GPOR bis 17.05.2021 | Insolvenz, neue Aktie ab 18.05.2021 |
| Weatherford | WFTIQ bis 13.12.2019 | Insolvenz, neue Aktie ab 16.12.2019 |
| Hertz | HTZGQ bis 30.06.2021 | Insolvenz, neue Aktie ab 01.07.2021 (Yahoo HTZ) |
| Wolfspeed | WOLF | Insolvenz erst 09/2025, nach dem Zeitraum |
| Lions Gate | LGF bis 08.12.2016, danach LGF-A | Umstellung auf zwei Aktiengattungen, keine Insolvenz |
| Bio-Techne, Iridium, Roku, Vroom, Arcosa, DoubleVerify | TECH, IRDM, ROKU, VRM, ACA, DV | keiner |

- **Zwei Reihen (`brueche`):** Alte und neue Aktie nach einer Insolvenz sind zwei getrennte Reihen. Über den Bruch hinweg wird nie eine
  Rendite gebildet. Für die alte Aktie gilt die Abgangsregel aus Version 1 (`daten/delisting.py`). Die neue Aktie beginnt ohne Vorlauf;
  Merkmale mit Kurshistorie fehlen dort, bis genug eigene Tage da sind.
- **Bekannte Eigenheit:** HTZGQ enthält vor dem 01.07.2016 die Vorgängerfirma (heute Herc). Das ist Vorlauf vor dem ersten Stichtag und
  vor den Merkmalen zu prüfen.

**Die 6 bei Tiingo zunächst nicht gefundenen Firmen** (frühere Ticker geprüft, Abgangsart laut SEC-Meldungen):

| Firma | Abgangsart | Stichtage | davon bis zur Abmeldung | Ergebnis |
| --- | --- | --- | --- | --- |
| TECO Energy | Übernahme, 01.07.2016 | 3 | 0 | Handel endete vor dem ersten Stichtag, nichts fehlt |
| Continental Resources | Übernahme, 22.11.2022 | 77 | 74 | gefunden als CTLR |
| CDK Global | Übernahme, 06.07.2022 | 53 | 49 | gefunden, Reihe bis 06.07.2022 gekappt |
| Patheon | Übernahme, 01.09.2017 | 12 | 9 | gefunden, Reihe bis 01.09.2017 gekappt |
| NetSuite | Übernahme, 07.11.2016 | 6 | 2 | **fehlend: 2 Firma-Stichtage** |
| Extraction Oil & Gas | Insolvenz, 06/2020 | 32 | 32 | **fehlend: 32 Firma-Stichtage** (alte Aktie bei Tiingo nicht geführt) |

- Dieselbe Prüfung bei Dominion Questar, FEI, Medidata und Range Resources - Louisiana: je 3 Stichtage, keiner davon vor dem Handelsende.
- Stichtage nach der Abmeldung entstehen, weil das Universum an SEC-Meldungen hängt; dort gibt es keinen Kurs und keine Lücke.
- NetSuite und Extraction bleiben als fehlend ausgewiesen, nichts wird ersetzt. Extraction ist eine Pleite: Ihr Fehlen beschönigt
  Ergebnisse von Version 2 und ist dort zu nennen.
