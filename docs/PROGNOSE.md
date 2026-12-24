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
- **Gebaut am 24.12.2026 in kleinerer Form** (Freigabe Jakob): nur gehaltene Titel und Top 40 von A und B, wöchentlich, 11 Abrufe am Tag, zwei getrennte
  Kontingente statt eines gemeinsamen Zählers (`docs/BETRIEB.md`, „Analysten-Schätzungen mitschreiben“). Der Plan darunter bleibt als Stand vom 23.12.2026 stehen.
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

## Nachtrag 24.12.2026 (5): Kursabruf fertig, 19 Tiingo-Reihen unbrauchbar

Nur Zählungen, keine Kurse oder Renditen. Alle 672 Reihen sind abgerufen (444 Yahoo, 228 Tiingo).

| Quelle | Firma-Stichtage | mit Kurs | Reihe beginnt später | schon beendet | Lücke |
| --- | --- | --- | --- | --- | --- |
| Yahoo | 21.638 | 21.638 | 0 | 0 | 0 |
| Tiingo, wie gezählt | 7.175 | 6.141 | 694 | 335 | 5 |

**Ursache der Tiingo-Lücken: neu vergebene Kürzel.** Die Titelliste von Tiingo nennt den alten Inhaber mit Zeitraum, der Abruf unter dem Kürzel
liefert aber nur den heutigen (S ist heute SentinelOne, SIX und PINC sind ETFs). Die Zeitraumprüfung im Plan sah nur die Liste, nicht die Antwort.

| Befund | Reihen | Firmen |
| --- | --- | --- |
| Antwort leer | 18 (655 Firma-Stichtage) | WR, S, SIX, USG, WOOF, GPOR, WOLF, DO, ULTI, RGC, MIC, PAY, XPRO, PINC, INOV, PS, BEPC, INFA |
| **Falsche Firma** | 1 (23) | P: Pandora hat die Kurse von Pure Storage. Die Zählung oben führt sie als „mit Kurs“. |
| Reihe viel zu kurz | 2 (47) | WLL erst ab 09/2020 (neue Aktie nach der Insolvenz), KLG nur bis 02.10.2023 (Ursache offen) |

- **Umfang:** 697 von 28.866 Firma-Stichtagen (2,4 %, gezählt bis zum Handelsende laut Liste). Höchstens 5,4 % an einem Stichtag (01.08.2017),
  **an 43 von 98 Stichtagen mehr als 2 %. Damit greift die Stopp-Regel aus E7.** NetSuite und Extraction kommen noch hinzu.
- Von den 12 Firmen aus Nachtrag (4) sind GPOR und WOLF weiter ohne Kurse.
- **Geprüft:** Bei den übrigen 207 Reihen passen Anfang und Ende zum Plan, zur Abmeldung oder zum Handelsbeginn, bei BUFF fehlt das erste Jahr (Beginn 20.10.2016).
- **Version 1 und der Fundamental-Rücktest:** Dort prüft `daten/kursquellen.py` den Zeitraum der Antwort, mit Tests zu neu vergebenen Kürzeln.
- **Weg zu den richtigen Reihen:** Tiingo führt je Aktie eine feste Kennung (permaTicker). Die Suche findet sie für die meisten Firmen.
  **Test an Sprint gelungen:** 1.154 Handelstage vom 01.09.2015 bis 01.04.2020, genau der Zeitraum aus dem Plan. Offen sind die Kennungen für VCA, USG, Premier,
  Frank's (XPRO), Brookfield Renewable Corp und Macquarie: Die Namenssuche fand dort keinen eindeutigen Eintrag. KLG und Pandora sind noch nicht gesucht.
- **Noch nicht abgerufen:** Der eigene Zähler steht bei 450 von 450 erlaubten Titeln; 50 weitere sind Reserve für den Betrieb. Ob die Kennung bei
  schon gezählten Kürzeln als neuer Titel zählt, ist nicht belegt.

**Abgänge** (letzter Kurs gegen Abmeldung, ohne die Fälle oben noch nicht neu gezählt): 126 von 133 Übernahmen am selben Tag, 2 ein bis fünf
Handelstage davor, 5 ohne passende Abmeldung in 45 Tagen; Pleiten 4 am selben Tag, 12 ohne Abmeldung in 45 Tagen, 1 über fünf Tage; unbekannt 3; nach 2024: 57.
**Handelbarkeit:** 47 von 27.823 Firma-Stichtagen haben keine 60 Handelstage.

**Abspaltungen und Splits:** 27 Firmen melden eine vollzogene Abspaltung (8-K Punkt 2.01). In der verwendeten Quelle stehen sie so:

| Eintrag in der Quelle | Firmen |
| --- | --- |
| krummer Split-Faktor | 15 |
| glatter Split-Faktor | 2 |
| Ausschüttung über 10 % des Kurses | 3 |
| nichts | 7 (Armstrong World, Computer Sciences, Integra, Clear Channel Outdoor, LogMeIn, Alkermes, CommerceHub) |

Weitere 22 krumme Faktoren haben keinen solchen Beleg (umgekehrter Split, Aktiendividende, Umbau oder Abspaltung ohne 8-K). Sie sind einzeln über die Aktienzahl zu klären.

## Entwurf Version 2 (23.12.2026): Festlegung des Tests – **ENTWURF, NICHT EINGEFROREN**

Grundlage: Entscheidungen Jakob vom 23.12.2026 in der letzten Fassung (sechs Gruppen, Hürden, Folgen) und das Universum aus den
Nachträgen (2) bis (4). Die offenen Punkte hat Jakob am 23.12.2026 entschieden (E13); was dort noch offen ist, trägt den Vermerk **[Vorschlag]**.
Eingefroren wird frühestens am 28.12.2026 nach Jakobs Durchsicht. Nichts davon ist gerechnet: Es wurden keine
Merkmale, Labels oder Renditen der Testfirmen angesehen, nur Meldungen gezählt (E3). „Nur zählen“ gilt weiter, bis eingefroren und
freigegeben ist. Version 1 und die Bücher Fundamental A und B bleiben unverändert.

### E1. Was geprüft wird

**Grundentscheidungen Jakob vom 22.12.2026 (nachgetragen am 23.12.2026, kein Widerspruch zum Entwurf):**
(a) Erfolg in zwei Stufen: Stufe 1 besser als die Gleichgewichtung des Universums, dann Übungsbuch; Stufe 2 vor echtem Geld auch besser als der Markt (E11).
(b) Feste gleiche Gewichte. (c) Horizont ein Monat. (d) Monatliche Stichtage.

- **Frage:** Ordnet eine feste, gleich gewichtete Mischung aus sechs bekannten Signalgruppen mittelgroße US-Firmen nach ihrer Rendite im nächsten
  Monat, und bleibt davon nach Kosten etwas übrig?
- **Die Liste der Signale ist geschlossen** (Jakob 23.12.2026). Weitere Ideen kommen in die Liste für Version 3 (E14). EV/EBITDA, Kurs-Umsatz und
  Kurs-Buchwert messen weitgehend dasselbe wie E/P, EBIT/EV und FCF Yield.
- **Eine gewertete Variante.** Kein geschätztes Modell, keine Parametersuche. Feste gleiche Gewichte, weil geschätzte Gewichte außerhalb
  der Stichprobe oft nicht besser sind (DeMiguel/Garlappi/Uppal 2009) und Version 1 genau an geschätzten Gewichten scheiterte.
- **Universum:** Regel (a), 98 Monatsstichtage 10/2016 bis 11/2024. **Keine** Filter aus Version 1 (Piotroski, Altman, Beneish), weil das
  Urteil gegen alle Firmen des Stichtags fällt (Entscheidung Jakob).
- **Teilnahme:** Die Firma hat am Stichtag einen Schlusskurs und ist an NYSE oder Nasdaq notiert. Nach einer Löschung (Form 25) nimmt sie ab dem
  folgenden Handelstag nicht mehr teil, auch wenn außerbörslich noch Kurse kommen.
- **Nur halb frisch:** Die Firmen sind neu, die Jahre nicht. Dass Momentum bleibt und der Crossover wegfällt, stammt aus Version 1, und
  wie sich bekannte Faktoren in diesen Jahren ungefähr entwickelt haben, ist allgemein bekannt. Ganz sauber ist nur das Vorwärtsprotokoll.

### E2. Gesamtwert und Regeln für alle Signale

    K = (R_Qualität + R_Bewertung + R_Trend + R_Gewinnüberraschung + R_Insider + R_Aktienausgabe) / 6

- **Je Gruppe ein Sechstel, innerhalb der Gruppe gleiche Teile.** Aus den Teilen entsteht ein Mittelwert, daraus der Rang der Gruppe.
- **Rang je Gruppe:** R = (Rang − 1) / (N − 1) ∈ [0, 1] über alle Firmen des Stichtags, höher = besser, Gleichstand Durchschnittsrang
  (wie 2.4). Ränge statt Rohwerte, damit Ausreißer nicht bestimmen.
- **Fehlt eine Gruppe ganz:** R = 0,5 (neutral), gezählt je Gruppe und Stichtag. Die Firma bleibt im Test.
- **Branchenvergleich:**
  - **Ja** bei Qualität und Bewertung (zweistellige SIC ab 5 Firmen, sonst SIC-Division, wie heute): Bilanzkennzahlen sind zwischen
    Branchen schlecht vergleichbar, und der Bewertungseffekt liegt vor allem innerhalb der Branchen (Cohen/Polk 1998; Asness/Porter/Stevens 2000).
  - **Nein** bei Momentum: Ein Teil des Effekts liegt gerade zwischen Branchen (Moskowitz/Grinblatt 1999). Nein bei Gewinnüberraschung (schon an der
    eigenen Schwankung bzw. am Vergleich gemessen), bei Insider-Käufen (in kleinen Branchen fast nur Gleichstände) und bei der Aktienausgabe
    (die Aktienzahl ist über Branchen vergleichbar).
- **Gewichtung in der Praxis:** Gruppen mit vielen Gleichständen oder fehlenden Werten streuen weniger und zählen deshalb in K etwas weniger als
  ein Sechstel. Das wird nicht ausgeglichen, nur ausgewiesen.
- **Zeitpunkt:** Signal mit dem Schlusskurs des Stichtags (erster NYSE-Handelstag des Monats), Ausführung zur Eröffnung des nächsten
  Handelstags e. Alles von der SEC zählt erst **ab dem Handelstag nach dem Meldedatum**. Das deckt auch Meldungen nach Börsenschluss ab,
  bei Form 4 bis 22 Uhr New Yorker Zeit mit Meldedatum desselben Tages (17 CFR 232.13).
- Es gilt immer die Erstmeldung, nie eine spätere Berichtigung.

### E3. Qualität, Bewertung, Trend

**Qualität (Entscheidung Jakob): je ein Drittel** Rang Piotroski, Rang der negativen Accruals und Rang **ROIC** je Vergleichsgruppe. ROIC ersetzt nach der
Abdeckungsregel unten die zuerst vorgesehene Gross Profitability,
mit allen Datenkorrekturen, die ab 04.01.2027 im Betrieb gelten. Abschluss höchstens 15 Monate alt, sonst fehlt der Wert.

    Gross Profitability = Bruttoergebnis / Bilanzsumme,    beides aus demselben Geschäftsjahr, Bilanzsumme am Jahresende

- **Warum:** Piotroski (2000) misst vor allem die Verbesserung, Sloan (1996) die Güte des Gewinns, Novy-Marx (2013) das Niveau der Ertragskraft möglichst
  weit oben in der Gewinnrechnung. Die Bilanzsumme ist die aktuelle, nicht die des Vorjahres (so auch Hou/Xue/Zhang 2017, Anhang A.4.9).
- **Bruttoergebnis:** `bruttoergebnis` in `config/fundamental.yaml`, sonst `umsatz` − `umsatzkosten` (heutige Regel). Fehlt beides oder ist die Bilanzsumme
  nicht größer als 0, fehlt der Wert. Ein negatives Bruttoergebnis ist gültig und landet unten.
- **Fehlt eines der drei Maße:** Median der Vergleichsgruppe, markiert. Fehlen alle drei, fehlt die Gruppe: R = 0,5.

**Regel zur Abdeckung, festgelegt vor der Zählung (Jakob 23.12.2026):**
- **Zähler:** Firmen, für die Gross Profitability am Stichtag aus bis dahin gemeldeten Zahlen berechenbar ist (Abschluss höchstens 15 Monate alt).
  **Nenner:** alle Firmen in (a) am Stichtag, auch ausländische ohne 10-K.
- **Entscheidung:** Liegt der **Durchschnitt der 98 Stichtags-Quoten unter 80 %**, ersetzt ROIC die Gross Profitability, für alle Firmen und alle Stichtage.
  Kein Mischen je Firma oder Branche. Die Quoten je Branche werden gezeigt, ändern die Entscheidung aber nicht.
- **ROIC, falls nötig:**

      ROIC = EBIT · (1 − 21 %) / (Eigenkapital + lang- und kurzfristige Finanzschulden − Zahlungsmittel)

  EBIT, Schulden und Zahlungsmittel wie bei EBIT/EV (samt Datenkorrektur Bewertung), Eigenkapital aus derselben Bilanz. Der feste Steuersatz ändert keinen Rang.
  Fehlende langfristige Schulden: Der Wert fehlt; fehlende kurzfristige Schulden oder Zahlungsmittel zählen 0 (heutige Regel bei EBIT/EV).
  **Investiertes Kapital nicht größer als 0: Der Wert fehlt**, weil das Verhältnis dann nichts mehr aussagt.
- **Zweite Regel, festgelegt vor der Zählung (Jakob 23.12.2026):** Vor dem Einfrieren wird gezählt, bei wie vielen Firma-Stichtagen das investierte Kapital
  nicht größer als 0 ist (nur ja oder nein, keine Beträge). Liegt der Durchschnitt der 98 Stichtags-Quoten für ROIC danach **unter 80 %, besteht Qualität nur aus
  Piotroski und Accruals, je zur Hälfte**. Zähler: Firmen mit berechenbarer ROIC und investiertem Kapital größer 0. Nenner wie oben.
- Entschieden wird nur nach dieser Zählung, nie nach einem Ergebnis.

**Ergebnis der Zählung (23.12.2026, 21:29 Uhr, nach dem Commit der Regel 4923c5a): ROIC ersetzt Gross Profitability.** Gezählt über 98 Stichtage und 28.866
Firma-Stichtage, nach Meldedatum, ohne Beträge anzusehen:

| Maß | Durchschnitt der Stichtage | niedrigster | höchster |
| --- | --- | --- | --- |
| **Gross Profitability** | **71,8 %** | 66,6 % | 74,6 % |
| **ROIC** | **89,4 %** | 81,8 % | 93,5 % |
| Free Cash Flow (ohne Software, Marktwert nicht geprüft) | 95,3 % | 86,6 % | 98,9 % |
| Netto-Aktienausgabe (vor den Ausschlüssen in E6) | 92,5 % | 84,4 % | 95,5 % |
| Abschluss höchstens 15 Monate alt | 96,3 % | 88,5 % | 98,9 % |

| Branche (SIC-Division) | Firmen | Firma-Stichtage | Gross Profitability | ROIC |
| --- | --- | --- | --- | --- |
| A Landwirtschaft | 2 | 17 | 88 % | 88 % |
| B Bergbau, Öl und Gas | 37 | 1.172 | 25 % | 93 % |
| C Bau | 9 | 287 | 63 % | 51 % |
| D Verarbeitendes Gewerbe | 269 | 12.687 | 88 % | 91 % |
| E Transport, Versorger, Kommunikation | 57 | 2.588 | 30 % | 98 % |
| F Großhandel | 25 | 1.399 | 91 % | 99 % |
| G Einzelhandel | 46 | 1.877 | 85 % | 88 % |
| I Dienstleistungen | 219 | 8.223 | 64 % | 88 % |
| ohne SIC-Zuordnung | 15 | 616 | 33 % | 36 % |

- Grund: 22,5 % der Firmen melden einen Umsatz, aber keine Umsatzkosten nach unserer Begriffsliste, vor allem Versorger, Ölförderer, Kliniken und Kabelnetze. Die Liste wird
  nach dieser Zählung nicht erweitert, um die Grenze doch noch zu erreichen.
- Ob das investierte Kapital größer als 0 ist, war hier noch nicht geprüft; das folgt im nächsten Absatz.

**Ergebnis der zweiten Regel (24.12.2026): ROIC bleibt.** `tools/prognose_v2_roic.py`, mit der Funktion aus `cashflow.py` und dem Wissensstand jedes Stichtags. Der
Durchschnitt der 98 Stichtags-Quoten ist **90,0 %** (niedrigste 81,8 % am 01.03.2022, höchste 94,1 % am 01.03.2019), kein Stichtag liegt unter 80 %.

| Lage am Stichtag | Firma-Stichtage | Firmen |
| --- | --- | --- |
| berechenbar | 25.956 | 631 |
| investiertes Kapital nicht größer als 0 | 535 (1,9 %) | 40 |
| EBIT, Eigenkapital oder langfristige Schulden fehlen | 1.328 | 63 |
| kein Abschluss der letzten 15 Monate | 1.047 | 141 |

- Eine Firma kann in mehreren Zeilen stehen. Die Quote liegt trotz der strengeren Bedingung etwas über den 89,4 % oben, weil dort nur eine Näherung über die gemeldeten
  Begriffe gezählt wurde, hier rechnet die echte Funktion.
- **Zu beachten:** ROIC und EBIT/EV nutzen dasselbe EBIT, die Gruppen Qualität und Bewertung hängen dadurch etwas enger zusammen als mit Gross Profitability.

**Umsatz (Entscheidung Jakob 23.12.2026):** Es gilt der Umsatz aus der Umsatzzeile der Gewinn- und Verlustrechnung (Konzernsumme), nicht eine feste Reihenfolge der
Begriffe. Befund und Regel: `docs/berichte/2026-12-23_umsatzbegriff.md`, Abschnitt 6. Es zählt der zuerst gemeldete Jahresbericht; ist die Zeile nicht lesbar, gilt die heutige
Begriffsliste, mit Vermerk und Zählung; ohne Wert fehlt der Umsatz. Betroffen sind nur ΔMARGIN und ΔTURN. Noch nicht gebaut; die dafür nötigen Seiten der Jahresberichte
gehören in Schritt 2 (E12).

**Vergleichbares Vorjahr bei Piotroski (offen, Nr. 16 in E13):** Sollen die Veränderungssignale das Vorjahr aus demselben Jahresbericht nehmen wie das Jahr t, wie schon
EQ_OFFER und SUE (E4)?
- **Dafür:**
  - Beide Jahre haben denselben Firmenumfang und dieselbe Bilanzierung. Nach dem Verkauf einer Sparte wirkt die Firma nicht mehr geschrumpft.
  - Übernahmen, für die der Bericht das Vorjahr anpasst, zählen nicht mehr als Wachstum (Beispiel TKO im Bericht zum Umsatzbegriff).
  - Der Wert war mit dem Bericht öffentlich, es entsteht kein Wissen aus der Zukunft.
- **Dagegen:**
  - Gewöhnliche Übernahmen ändern das Vorjahr nicht. Sie zählen weiter als Wachstum, die Regel wirkt also uneinheitlich.
  - Firmen passen das Vorjahr auch nach Fehlern oder neuen Regeln an. Das Signal misst dann gegen eine Zahl, die der Markt vor einem Jahr nicht kannte.
  - Eine Bilanz zeigt nur zwei Stichtage. ΔROA, ΔLEVER und ΔTURN brauchen aber auch die Bilanzsumme von vor zwei Jahren; sie käme weiter aus dem älteren Bericht. Zähler und
    Nenner des Vorjahres könnten dann einen verschiedenen Umfang haben. Wie oft das vorkommt, wird mitgezählt.
  - Piotroski würde anders gerechnet als bei Fundamental A und B, solange die Regel dort nicht gilt.
- **Zählung, festgelegt vor dem Lauf (23.12.2026):** `tools/prognose_v2_vorjahr.py`, nur Anzahlen, keine Beträge, keine Richtung, keine Signale.
  - Firmenjahre: alle Geschäftsjahre, die an mindestens einem der 98 Stichtage das jüngste bekannte sind (höchstens 15 Monate alt, Firma in (a)).
  - Verglichen wird je Posten der zuerst gemeldete Vorjahreswert (heutige Regel) mit dem Vorjahreswert im ersten Jahresbericht des Jahres t, dort unter demselben Begriff wie
    der Wert für t. „Deutlich“ heißt mehr als **5 %**; 1 % und 10 % werden zum Vergleich gezeigt.
  - Zusätzlich gezählt: Begriffswechsel, Vorjahr fehlt im Bericht, 8-K mit Punkt 2.01 (Kauf oder Verkauf abgeschlossen) in den 15 Monaten vor dem Bericht.
- Entschieden wird nach dieser Zählung durch Jakob, vor dem Einfrieren, nie nach einem Ergebnis.

**Ergebnis der Zählung (24.12.2026):** 2.878 Firmenjahre von 656 Firmen; bei 21 Firmen gibt es kein vergleichbares Jahrespaar. Ein erster Aufruf brach vor jeder Ausgabe
mit einem Technikfehler ab (Firmen ohne Jahrespaar), behoben mit Test; Regel und Schwellen blieben unverändert.

| Mindestens ein Posten weicht ab um mehr als | Firmenjahre | Firmen | Firma-Stichtage | davon Firmenjahre mit 8-K zu Kauf oder Verkauf |
| --- | --- | --- | --- | --- |
| 1 % | 482 (16,7 %) | 324 | 4.404 (15,3 %) | 150 |
| **5 %** | **287 (10,0 %)** | **208** | **2.690 (9,3 %)** | **111** |
| 10 % | 206 (7,2 %) | 157 | 1.970 (6,8 %) | 94 |

| Posten des Vorjahres | verglichen | über 5 % | davon anderer Begriff | Vorjahr nicht im Bericht |
| --- | --- | --- | --- | --- |
| Umsatz | 2.601 | 122 | 27 | 4 |
| Umsatzkosten | 1.883 | 88 | 14 | 7 |
| Bruttoergebnis (gemeldet) | 1.431 | 60 | 0 | 1 |
| Umlaufvermögen | 2.624 | 71 | 0 | 2 |
| Kurzfristige Verbindlichkeiten | 2.623 | 38 | 0 | 2 |
| Jahresüberschuss | 2.691 | 66 | 10 | 9 |
| Langfristige Finanzschulden | 2.087 | 52 | 31 | 146 |
| Bilanzsumme | 2.701 | 21 | 0 | 1 |

- **Die Bilanzsumme von vor zwei Jahren steht nur in 581 von 2.878 Berichten (20 %).** ΔROA, ΔLEVER und ΔTURN brauchen sie. Dort stünde sonst ein angepasster Zähler über einem
  nicht angepassten Nenner.
- Gezählt sind Abweichungen der Posten, nicht wie oft ein Signal dadurch kippt. Das wäre schon ein Merkmalswert.
- **Empfehlung (Entscheidung Jakob offen): ja, aber nur für ΔMARGIN und ΔLIQUID.** Beide brauchen nur Posten, deren Vorjahr im selben Bericht steht. ΔROA, ΔLEVER und ΔTURN
  bleiben bei den zuerst gemeldeten Werten. Fehlt ein Vorjahreswert im Bericht, gilt für das ganze Signal die heutige Regel, mit Vermerk und Zählung.
- **Nachteil der Empfehlung:** Bei ΔTURN und ΔROA zählen Käufe und Verkäufe von Sparten weiter als Wachstum oder Schrumpfung (Fall TKO). Und Piotroski weicht von
  Fundamental A und B ab, bis die Regel dort eigens geprüft ist.

**Bewertung (Entscheidung Jakob): je ein Drittel** Rang E/P, Rang EBIT/EV und Rang FCF Yield je Vergleichsgruppe.

    FCF Yield = (operativer Cashflow − Investitionen) / Marktwert des Eigenkapitals am Stichtag

- **Warum:** Cashflow im Verhältnis zum Kurs ist ein eigenes, belegtes Bewertungsmaß (Lakonishok/Shleifer/Vishny 1994). In der Nachprüfung von
  Hou/Xue/Zhang (2017) liegt oberstes minus unterstes Zehntel beim operativen Cashflow bei 0,77 % je Monat (t = 3,5), beim einfachen Cashflow bei
  0,49 % (t = 2,47). Das galt für lange Zeiträume vor allem vor unserem Test. Kein DCF: zu viele Annahmen.
- **Zeitraum:** letztes Geschäftsjahr, Wissensstand des Stichtags; beide Größen aus demselben Geschäftsjahr. Marktwert derselbe wie bei E/P.
- **Operativer Cashflow:** Begriffe `operativer_cashflow` in `config/fundamental.yaml` (unverändert).
- **Investitionen, feste Rangfolge:**
  1. `PaymentsToAcquirePropertyPlantAndEquipment`;
  2. sonst `PaymentsToAcquireProductiveAssets`;
  3. sonst die Summe der gemeldeten Teile: `PaymentsForCapitalImprovements`, `PaymentsToAcquireOtherPropertyPlantAndEquipment`,
     `PaymentsToAcquireMachineryAndEquipment`, `PaymentsToAcquireOtherProductiveAssets`, `PaymentsToAcquireBuildings` und ein Öl- und Gas-Begriff
     (`PaymentsToAcquireOilAndGasPropertyAndEquipment`, sonst `PaymentsToAcquireOilAndGasProperty`, sonst
     `PaymentsToExploreAndDevelopOilAndGasProperties`).
  - Bei 1 und 3 kommt **getrennt gemeldete Software** dazu (`PaymentsToDevelopSoftware`, sonst `PaymentsForSoftware`, sonst
    `PaymentsToAcquireSoftware`), weil andere Firmen sie schon in 1 oder 2 führen (Entscheidung Jakob, gilt auch für die Anzeige). Bei 2 nicht, sonst droht Doppelzählung.
  - Käufe von Firmen, Patenten und anderen immateriellen Werten zählen nicht.
- **Investitionen fehlen:** FCF Yield fehlt. Nie 0 annehmen, das würde die Firma zu günstig aussehen lassen. Ein negativ gemeldeter
  Investitionsbetrag gilt als fehlend und wird gezählt.
- **Negativer Free Cash Flow** ist ein gültiger Wert und landet unten im Rang, wie ein negatives E/P. Das geht, weil der Nenner immer positiv ist.
  EBIT/EV bei negativem EV bleibt wie bisher „fehlt“.
- **Fehlt eines der drei Maße:** Median der Vergleichsgruppe, markiert (heutige Regel). Fehlen alle drei, fehlt die Gruppe: R = 0,5.
- **Eine Definition für alles:** Test und Anzeige nutzen dieselbe Funktion und dieselbe Begriffsliste (`engines/fundamental/cashflow.py`, `config/cashflow.yaml`; im Aufbau durch
  Fenster 2, Stand 23.12.2026). Beim Einfrieren werden beide mit Prüfsumme gesperrt. Die Lehrbuchformel
  EBIT·(1 − t) + Abschreibungen − Investitionen − ΔWorking Capital (`wissen/01`, Abschnitt 9) misst den Cashflow vor Zinsen; diese hier
  misst ihn nach Zinsen und passt deshalb zum Marktwert des Eigenkapitals.
- **Abdeckung, nur gezählt** (SEC-Sammellisten je Begriff, 23.12.2026; Firmen, die im Folgejahr mindestens einmal in (a) sind):

  | Geschäftsjahr | Firmen | operativer Cashflow | davon Stufe 1 | Stufe 2 | nur Teile | ohne Investitionen |
  | --- | --- | --- | --- | --- | --- | --- |
  | 2016 | 359 | 346 | 274 | 55 | 15 | 2 |
  | 2019 | 356 | 344 | 286 | 41 | 12 | 5 |
  | 2022 | 345 | 333 | 275 | 41 | 12 | 5 |

  Rund 95 bis 96 % sind damit berechenbar. Getrennt gemeldete Software betrifft 19, 36 und 41 Firmen. Gezählt ist nur, ob ein Jahreswert gemeldet wurde, nicht das Meldedatum. Firmen, die nur einen
  Software-Begriff oder immaterielle Werte melden, zählen als „ohne Investitionen“.

**Trend:** Momentum 12−1 wie Version 1, C(Ende M−2) / C(Ende M−13) − 1 (Jegadeesh/Titman 1993). Gerechnet aus der bereinigten Reihe nach E7. Unter 13
Monatsenden fehlt der Wert.

### E4. Gewinnüberraschung

    Wert = ½ · Rang(SUE) + ½ · Rang(REA)
    (a) SUE = (G_q − G_{q−4}) / σ,    σ = Standardabweichung der letzten 8 früheren Differenzen (q−1 bis q−8, mindestens 6)
    (b) REA = Rendite der Firma − Rendite des Vergleichs über die Handelstage −1, 0 und +1 um den Meldetag

**(a) Überraschung der Zahl**
- **Formel** nach Foster/Olsen/Shevlin (1984) in der Fassung von Hou/Xue/Zhang (2017, Anhang A.1.1): Vergleich mit dem Vorjahresquartal, geteilt
  durch die übliche Schwankung. Analystenschätzungen gibt es für die Ausgeschiedenen nicht.
- **Abweichung (Entscheidung Jakob):** G ist der Quartalsgewinn in USD (`NetIncomeLoss`, sonst durchgehend `ProfitLoss`), nicht der Gewinn je Aktie. So stören
  Aktiensplits nicht, und das vierte Quartal lässt sich sauber ableiten. Nachteil: Eine große Übernahme mit neuen Aktien sieht wie ein Gewinnsprung aus.
- **Vorjahreswert aus derselben Meldung** wie der aktuelle Wert (gleiche Bilanzierung, Lehre aus der Korrektur EQ_OFFER).
- **Quartal:** Zeitraum 70 bis 120 Tage (auch 16-Wochen-Quartale). **Viertes Quartal** = Geschäftsjahr minus neun Monate; der Vorjahreswert ebenso
  aus den Vergleichszahlen. Fehlt ein Teil, fehlt das Quartal.
- **σ = 0 oder unter 6 Differenzen:** SUE fehlt. Nach einer Insolvenz mit neuer Aktie beginnt die Reihe neu.
- **Belegt ab dem Handelstag nach dem Meldedatum von 10-Q oder 10-K** (Entscheidung Jakob). Pressemitteilungen in 8-K-Anhängen werden nicht durchsucht: Das wäre fehleranfällig, und
  die Zahl könnte sich bis zum Bericht noch ändern.
- **Preis dieser Vereinfachung, nur in Tagen gezählt (23.12.2026):** Handelstage zwischen der ersten 8-K mit Punkt 2.02 nach dem Quartalsende und dem Bericht, 670 Firmen
  mit solchen 8-K:

  | Bericht | Anzahl | ohne vorherige 8-K | Median | 90 % höchstens | gleicher Tag | bis 5 Tage | über 10 Tage |
  | --- | --- | --- | --- | --- | --- | --- | --- |
  | 10-Q | 13.720 | 569 | 1 | 7 | 46 % | 86 % | 5 % |
  | 10-K | 4.192 | 124 | 4 | 22 | 25 % | 54 % | 32 % |

  An 1.630 von 28.866 Firma-Stichtagen (5,6 %) ist die Kursreaktion schon vollständig, der Bericht aber noch nicht bekannt. Dort ist nur SUE neutral. An 2.614 (9,1 %) gibt es gar
  keine Meldung, die höchstens 63 Handelstage alt ist (vorsichtig gezählt: jede Meldung wie nach Börsenschluss).

**(b) Kursreaktion**
- **Warum:** Der Kurs verarbeitet auch Ausblick, Umsatz und Erwartungen, die in SUE fehlen. Das Maß stammt von Chan/Jegadeesh/Lakonishok (1996), dort mit
  Tagen −2 bis +1 gegen den Markt (nach Hou/Xue/Zhang, Anhang A.1.2). Hier gelten die drei Tage −1 bis +1 (Entscheidung Jakob).
- **Meldetag (Tag 0)** aus der Annahme-Uhrzeit des ersten 8-K mit Punkt 2.02 nach dem Quartalsende, New Yorker Zeit. **Achtung:** Die Einreichungslisten der SEC geben die Uhrzeit in Weltzeit
  an, nicht in New Yorker Zeit. Ohne Umrechnung läge jede Meldung vier bis fünf Stunden zu spät, und Meldungen ab dem späten Vormittag gälten als „nach Börsenschluss“. Geprüft an 169
  gespeicherten Original-Köpfen von 2013 bis 2026: alle 169 passen nur mit Umrechnung.
  - vor Börsenschluss angenommen: derselbe Handelstag; **nach Börsenschluss** (auch verkürzte Handelstage) oder an einem Feiertag: der nächste Handelstag.
  - Nennt das 8-K als Ereignistag einen früheren Tag als den der Annahme, ist die Pressemitteilung älter. Dann ist Tag 0 dieser Ereignistag; seine Uhrzeit ist
    unbekannt, das Fenster bis +1 fängt eine Meldung nach Börsenschluss trotzdem auf. Solche Fälle werden gezählt.
  - Ohne 8-K mit Punkt 2.02 gilt die Annahme-Uhrzeit von 10-Q oder 10-K.
- **Rendite:** vom Schluss am Tag −2 bis zum Schluss am Tag +1, Dividenden enthalten, bereinigte Reihe nach E7.
- **Vergleich:** gleich gewichteter Durchschnitt aller Firmen in (a) am letzten Stichtag vor Tag −1, über dieselben drei Tage, ohne die Firma selbst (Entscheidung Jakob). Das sind
  Firmen ähnlicher Größe; ein Index großer Werte würde den Größeneffekt in das Signal tragen.
- Fehlt an einem der vier nötigen Tage ein Schluss, fehlt REA.

**Für beide Teile**
- **Ein gemeinsames Quartal:** das jüngste, dessen Fenster **am Stichtag zum Schluss vollständig vorbei** ist. Vorher zählt die Meldung gar nicht. Ist SUE für dieses
  Quartal am Stichtag noch nicht belegt, fehlt nur SUE.
- **Fehlt ein Teil:** sein Rang ist 0,5. Fehlen beide, ist die Gruppe neutral (0,5).
- **Höchstalter:** 63 Handelstage ab Tag 0, und das Quartalsende liegt höchstens sechs Monate zurück. Danach neutral. Bernard/Thomas (1989) messen die Drift über 60 Handelstage, rund ein Quartal; die Sechs-Monats-Grenze nutzen Hou/Xue/Zhang.
- **Ausländische Firmen ohne 10-Q** (20-F, 40-F, 6-K) sind neutral.
- **Ehrlicher Hinweis:** Nach Martineau (2022) gibt es die klassische Drift seit 2006 bei allen Firmen außer den kleinsten nicht mehr, also auch nicht bei unseren mittelgroßen; neuere Arbeiten widersprechen teils. Das ist
  in E9 berücksichtigt.

### E5. Insider-Käufe

    Wert = ½ · Rang(n) + ½ · Rang(A),    n = Zahl verschiedener Käufer,    A = Kaufsumme / Marktwert

- **Quelle:** Insider-Datensätze der SEC (Form 4), Tabelle der direkten Aktiengeschäfte, Code P, erworben, Preis über 0. Berichtigungen (4/A)
  zählen nicht.
- **Echte Käufe am Markt:** Code P bedeutet laut Form 4 „Open market **or private** purchase“. Deshalb zwei Filter nach Jeng/Metrick/Zeckhauser: Der Preis
  liegt in der Tagesspanne des Handelstags (1 % Toleranz, Splits herausgerechnet), und die Stückzahl übersteigt nicht den Tagesumsatz.
  Was durchfällt, wird gezählt.
- **Wer zählt:** Vorstände, leitende Angestellte und Aufsichtsräte. Reine Großaktionäre über 10 % zählen nicht (gleiche Quelle). Mehrere Personen auf
  einer Meldung sind ein Käufer.
- **Zeitraum:** Meldedatum und Handelstag liegen in den sechs Kalendermonaten bis zum Stichtag. Käufe sagen auf Sicht von Monaten etwas aus, und ein
  kürzeres Fenster ließe noch mehr Firmen ohne Kauf übrig.
- **Bezugsgröße Marktwert**, nicht die absolute Summe, sonst misst man die Firmengröße (Jeng/Metrick/Zeckhauser).
- **Mehrere Käufer** sind die Hälfte des Werts: Kaufen mehrere, folgt laut Studien mehr als bei Einzelkäufen (Alldredge/Blank 2019; Kang/Kim/Wang 2018).
- **Verkäufe** zählen nicht: ohne erkennbare Aussagekraft (Lakonishok/Lee 2001; Jeng/Metrick/Zeckhauser).
- **Firmen ohne Käufe:** n = 0 und A = 0 sind bekannte Werte, nicht „fehlt“. Alle teilen sich den Durchschnittsrang. Beispiel: Haben 70 % keinen
  Kauf, liegen sie alle bei etwa 0,35 und die Käufer zwischen 0,70 und 1. Untereinander unterscheidet das Signal sie nicht.
- **Fehlt (0,5) statt 0:** wenn in den letzten 24 Monaten gar keine Insider-Meldung (Form 3, 4, 5) zur Firma vorliegt. Das trifft vor allem ausländische Firmen,
  die im Testzeitraum von der Meldepflicht befreit waren (beim Bau zu belegen).

### E6. Netto-Aktienausgabe

    NSI = ln(Aktienzahl am Ende des Geschäftsjahrs t / Aktienzahl am Ende des Geschäftsjahrs t−1),    R = Rang von −NSI

- **Warum:** Firmen, die Aktien ausgeben, haben sich danach schlechter entwickelt als Firmen, die zurückkaufen (Pontiff/Woodgate 2008; Fama/French 2008).
  Definition wie bei Hou/Xue/Zhang (2017, Anhang A.3.10).
- **Beide Zahlen aus derselben Einreichung** (10-K): ausstehende Aktien (`CommonStockSharesOutstanding`) der beiden Bilanzstichtage. Sonst, für beide Jahre gemeinsam, die
  gewichtete Aktienzahl (`gewichtete_aktien`), gekennzeichnet. Nie zwei Begriffe mischen.
- **Zwölf Monate** heißt damit: das letzte gemeldete Geschäftsjahr (Entscheidung Jakob). Eine Fassung je Quartal wäre frischer, aber 10-Q-Berichte nennen als Vergleich meist
  nicht den Vorjahresstichtag; dann müsste man Splits selbst herausrechnen.
- **Bekannt ab** dem Handelstag nach dem Meldedatum, höchstens 15 Monate alt, sonst neutral.
- **Splits:** Bilanzierungsregeln verlangen rückwirkend angepasste Vorjahreszahlen, deshalb die Zahlen aus derselben Einreichung. Kontrolle: Ein Verhältnis, das auf 1 % genau einem
  belegten Splitfaktor des Zeitraums entspricht, gilt als nicht angepasst; dann fehlt der Wert, gezählt.
- **Abspaltungen** ändern die Aktienzahl der Mutter nicht. Faktoren aus Kursreihen werden hier nie benutzt, also kann dieser Fehler nicht entstehen.
- **Aktien aus Übernahmen zählen als Ausgabe:** Die Firma bezahlt mit eigenen Aktien, und auch die Literatur rechnet sie mit. Fälle mit über 10 % mehr Aktien und einem 8-K zu
  einem Abschluss (Punkt 2.01) werden gezählt und in der Diagnose getrennt.
- **Keine Ausgabe, sondern neue Rechnung:** Börsengang (Umwandlung von Vorzugsaktien), neue Aktie nach Insolvenz, Umgründung mit anderem Umtauschverhältnis. Liegt so ein Ereignis zwischen
  den beiden Stichtagen, fehlt der Wert.
- **Mehrere Aktiengattungen:** nur, wenn die Einreichung für beide Jahre eine Gesamtzahl nennt, sonst die gewichtete Aktienzahl, sonst fehlend.
- **Überschneidung mit Piotroski:** Einer der neun Punkte (EQ_OFFER) fragt schon, ob die Aktienzahl gestiegen ist. Das ist gewollt und klein: ein Neuntel von einem Drittel von
  einem Sechstel, rund 0,6 % von K. Der Punkt kennt nur ja oder nein, NSI misst das Ausmaß. Piotroski bleibt unverändert.

### E7. Label

- **Rendite** F − 1 in USD von der Eröffnung an e bis zur Eröffnung am nächsten Ausführungstag e′, Dividenden reinvestiert, Formel wie 2.1
  (`prognose/ziel.label_faktor`). Der letzte Stichtag 01.11.2024 endet Anfang Dezember 2024, also vor dem Tresor. Labels überlappen nicht.
- **Kein Eröffnungskurs an e:** kein Label, gezählt. **An e′:** Schluss des letzten Tages davor.
- **Abgang vor e′:** letzter Kurs, bei Übernahme ohne Abschlag, sonst minus 30 % (`daten/delisting.py`; Shumway 1997). Solange echte Kurse
  weiterlaufen, auch außerbörslich, gelten diese bis e′, ohne zusätzlichen Abschlag. Der Erlös liegt bis e′ als Kasse ohne Zins.
- **Insolvenz mit neuer Aktie:** zwei Reihen, nie eine Rendite über den Bruch. Für die alte gilt die Abgangsregel. Die Teilung in zwei Gattungen
  (Lions Gate) ist keine Pleite: letzter Kurs ohne Abschlag.
- **Splits und Abspaltungen, die nur eine Quelle führt [Vorschlag, Zahlen in Nachtrag (5)]:**
  1. Es entscheidet die Aktienzahl aus den SEC-Berichten vor und nach dem Ereignis: Verhältnis gleich Faktor = Split; unverändert = Abspaltung.
  2. **Split:** Reihe mit dem Faktor bereinigen, egal welche Quelle ihn führt.
  3. **Abspaltung:** Der Wert der Tochter ist Ertrag des Aktionärs, D = P_{t−1} · (1 − 1/f), am Ex-Tag reinvestiert, für Label und Momentum gleich.
  4. **Belegte Abspaltung ohne Eintrag** (8-K Punkt 2.01): Faktor aus dem ersten Tochterkurs und dem Verhältnis in den SEC-Unterlagen. Ist er nicht
     belegbar, fehlt das Label dieses Monats, und das Momentum fehlt, solange das Ereignis im Fenster liegt.
  5. Unklare Fälle entscheidet Jakob **vor** dem Einfrieren anhand einer Liste ohne Kurse.

  **Zählung (24.12.2026, ohne die 21 unbrauchbaren Reihen; Fenster = 13 Monate vor dem ersten bis 1 Monat nach dem letzten Stichtag der Firma):**

  | Faktor in der Quelle | Einträge | Firmen | davon im Fenster |
  | --- | --- | --- | --- |
  | gewöhnlicher Split (2:1, 3:2 und ähnlich) | 38 | 29 | 20 |
  | umgekehrter Split | 25 | 25 | 8 |
  | krumm (Abspaltung, Aktiendividende, Umbau) | 37 | 30 | 33 bei 26 Firmen |

  Von der Regel betroffen sein können damit rund 36 von 677 Firmen: 26 mit krummem Faktor, 3 mit einer großen Ausschüttung und 7 mit gemeldeter
  Abspaltung ohne Eintrag (Nachtrag (5)). Bei den gewöhnlichen und umgekehrten Splits ist nur Schritt 1 und 2 nötig.
- **NetSuite (2 Firma-Stichtage) und Extraction Oil & Gas (32):** nicht im Test, nichts ersetzt. Extraction war eine Pleite, ihr Fehlen beschönigt. Grobe Obergrenze: Wäre
  sie im besten Fünftel (rund 58 Firmen) ganz wertlos geworden, kostete das über acht Jahre einmalig 1,7 %, also etwa 0,2 Prozentpunkte pro Jahr. Liegt das
  Ergebnis näher als das an der Hürde, steht im Urteil „mit Vorbehalt“.
- **Stopp-Regel:** Fehlen an einem Stichtag mehr als 2 % der noch gehandelten Firmen, wird nicht gerechnet, sondern Jakob gefragt.

### E8. Messung und Hürden

**Bestes Fünftel:** die floor(N/5) Firmen mit dem höchsten K, gleich gewichtet, jeden Monat neu auf gleiche Gewichte. Gleichstand an der Grenze: kleinere CIK
zuerst. **Vergleich:** alle Firmen mit Label, gleich gewichtet, ebenfalls monatlich.

**Kosten:** je gehandelter Seite 0,10 % halbe Spanne + 0,05 % Slippage = **0,15 %** (`config/backtest.yaml`, Klasse `aktie`), auf Σ|neues Gewicht − Gewicht
nach Kursbewegung|. Das Fünftel zahlt auch den ersten Aufbau. Die Klasse `aktie` statt `klein` (0,25 %) passt zu Firmen, bei denen die bisher abgerufenen
Reihen im Median 31 bis 54 Mio. USD Tagesumsatz zeigen, je nach Stichtag (Entscheidung Jakob; 0,25 % läuft als Diagnose). IBKR-Mindestgebühren hängen vom Depot ab und stehen nur im 20-Titel-Depot.
Der Vergleich läuft **ohne** Kosten, das ist die strengere Lesart (Entscheidung Jakob). Alles vor Steuern.

| Hürde (alle drei) | Genau |
| --- | --- |
| 1. Rang-IC | Mittel der 98 Spearman-Werte zwischen K und F größer 0 **und** t ≥ 2,00 |
| 2. Rendite | (Π(1+R))^(12/98) − 1 des besten Fünftels nach Kosten mindestens 1,00 Prozentpunkte über dem Vergleich |
| 3. Hälften | Rendite des besten Fünftels nach Kosten in beiden Hälften über dem Vergleich (strikt) |

- **t-Wert:** Mittel geteilt durch den Newey-West-Standardfehler mit 3 Verzögerungen (übliche Regel ⌊4·(98/100)^(2/9)⌋ = 3). Die Labels überlappen nicht, aber
  Signale ändern sich langsam, deshalb können Monate zusammenhängen (`wissen/09`). Der einfache t-Wert steht als Diagnose daneben.
- **Warum t ≥ 2 reicht:** Harvey/Liu/Zhu (2016) fordern t > 3 für neu gefundene Effekte nach vielen Versuchen. Hier läuft ein einziger, vorab
  festgelegter Test. Es bleibt eine niedrige Hürde.
- **Hälften:** je 49 Stichtage, 10/2016 bis 10/2020 und 11/2020 bis 11/2024. Die Grenze folgt nur aus der Anzahl.

### E9. Was der Test überhaupt erkennen kann

Geschätzt mit allgemeinen Annahmen und künstlichen Zufallszahlen, **ohne unsere Daten**. Annahmen: Streuung der Aktienrenditen 10 % je Monat
(Hou/Xue/Zhang: 8,9 % bei großen, 11,9 % bei kleinen Werten), Schwankung des monatlichen Rang-IC 0,10 (reiner Zufall bei 290 Firmen
0,06, dazu Stil- und Branchenschwankung), Kosten 1,2 % pro Jahr (rund ein Drittel des Fünftels wechselt je Monat).

| Wahrer mittlerer Rang-IC | Vorteil vor Kosten je Jahr | t ≥ 2 | alle drei Hürden | Spanne bei IC-Schwankung 0,08 bis 0,12 |
| --- | --- | --- | --- | --- |
| 0 | 0 | 3 % | 2 % | 2 bis 3 % |
| 0,010 | 1,7 Pp. | 17 % | 14 % | 12 bis 19 % |
| 0,015 | 2,5 Pp. | 32 % | 27 % | 21 bis 36 % |
| 0,017 | 2,9 Pp. | 39 % | 34 % | 26 bis 46 % |
| 0,020 | 3,4 Pp. | 52 % | 46 % | 36 bis 58 % |
| 0,030 | 5,0 Pp. | 84 % | 78 % | 67 bis 90 % |
| 0,040 | 6,7 Pp. | 98 % | 95 % | 88 bis 99 % |

**Was ist realistisch?** Annahme: Jede der sechs Gruppen hatte vor ihrer Veröffentlichung einen IC von 0,02, die Gruppen hängen untereinander schwach zusammen
(Korrelation 0,1). Die Mischung hat dann den doppelten IC einer einzelnen Gruppe.

| Fall | IC der Mischung | Chance zu bestehen |
| --- | --- | --- |
| Effekte wie vor der Veröffentlichung | 0,040 | 95 % |
| 26 % schwächer (Rückgang schon außerhalb der ursprünglichen Stichprobe) | 0,030 | 78 % |
| **58 % schwächer** (Rückgang nach Veröffentlichung, McLean/Pontiff 2016) | 0,017 | 34 % |
| 58 % schwächer und SUE ganz ohne Wirkung (Martineau 2022) | 0,015 | 27 % |

- **Verlässlich erkennbar** (80 %) ist erst ein mittlerer IC von etwa **0,03**. Alle sechs Effekte waren lange vor 2016 veröffentlicht oder bekannt, der dritte und vierte Fall
  sind also die passenden.
- **Offen gesagt:** Selbst wenn ein echter, aber abgeschwächter Effekt da ist, **fällt der Test eher durch, als dass er besteht**: etwa zwei von drei Mal. Unerreichbar sind
  die Hürden nicht.
- **Folgerung:** Die Hürden bleiben (Entscheidung Jakob). Sie halten Zufallstreffer bei 2 bis 3 %. „Nicht bestanden“ heißt „nicht belegt“, nicht „widerlegt“; der Bericht nennt deshalb
  auch den Unsicherheitsbereich des IC.
- **Grenze der Schätzung:** IC, Schwankung, Zusammenhang der Gruppen und Kosten sind angenommen, und Rang-IC und Vorteil des Fünftels hängen hier eng zusammen. Eine
  Größenordnung, keine Vorhersage.

### E10. Diagnosen (ohne Einfluss auf das Urteil)

Vollständige Liste, gezählt in `daten/prognose/varianten.csv`. Was hier fehlt, wird nicht gerechnet.

1. Rang-IC je Gruppe und je Teilmaß; Zusammenhang der Gruppen untereinander; fehlende Werte und Gleichstände je Gruppe und Stichtag.
2. Größe und Volatilität: eigener Rang-IC und mittlerer Rang im besten Fünftel.
3. Rendite aller fünf Fünftel; bestes minus schlechtestes.
4. Umschlag; Kosten, bei denen der Vorteil verschwindet; Rechnung mit 0,25 % halber Spanne; Vergleich mit Kosten.
5. Einfacher t-Wert, 95-%-Bereich des IC, Ergebnis je Kalenderjahr und nach Regime V1.
6. Branchenanteile des besten Fünftels; Rang-IC innerhalb der Branchen.
7. Nur Firmen mit mindestens fünf vorhandenen Gruppen.
8. Bewertung ohne FCF Yield; Qualität ohne ROIC (jeweils wie Version 1); K ohne SUE und K ohne Aktienausgabe.
9. Labels roh gegen bereinigt (Abspaltungen); Obergrenze Extraction; Aktienausgabe ohne Übernahmefälle.
10. **Depot mit 20 Titeln** nach K, Regeln und Kosten von Buch A, monatlich, 10.000 €, nur zur Information.
11. MSCI ACWI IMI und S&P 500 in Euro, nur zur Einordnung.

### E11. Folgen

- **Stufe 1 bestanden** (alle drei Hürden, also besser als die Gleichgewichtung des Universums): Plan für ein Übungsbuch im Paper Trading, eigene Freigabe. Kein echtes Geld.
- **Stufe 2, vor echtem Geld:** Die Strategie muss zusätzlich **besser als der Markt** sein, nach Kosten. Gemessen vorwärts am Übungsbuch und am Vorwärtsprotokoll, nicht am Rücktest,
  gegen den Hauptmaßstab MSCI ACWI IMI in Euro [Vorschlag]. Dauer und Steuern legt der Plan des Übungsbuchs fest, bevor es startet. Die übrigen Go-Live-Kriterien gelten zusätzlich.
- **Nicht bestanden:** Bericht, kein Übungsbuch, kein Nachbessern auf denselben Daten.
- **Nachprüfung im S&P 500, nur nach Bestehen, einmalig:** gleiche Regeln, Monatsstichtage bis 09/2016. Beginn ist der erste Stichtag, an dem mindestens die Hälfte der
  Firmen eine SUE hat (nur gezählt, vorab festgelegt). Vorher nötig: Gegenprobe der Abspaltungen 2012–2016. Vor 10/2016 fehlen bekannte
  Kurse über der 2-%-Grenze, und die Zeit ist kurz. Das Ergebnis heißt daher nur „gestützt“ (IC über 0 und Fünftel nach Kosten besser) oder „nicht gestützt“ und
  ändert das Urteil nicht (Entscheidung Jakob).
- **Tresor bleibt zu.** 2012–2016 bleibt bei Nichtbestehen unberührt.

**Vorwärtsprotokoll für Version 2 (nur Plan, noch kein Code).** Es ist die einzige ganz unberührte Prüfung und läuft **unabhängig vom Ergebnis** des Haupttests.

- **Beginn:** erster Monats-Stichtag nach dem Einfrieren, frühestens der 04.01.2027.
- **Inhalt je Stichtag und Firma:** Universum nach Regel (a) mit dem Wissensstand des Stichtags, Ränge und Teilwerte der sechs Gruppen mit Herkunft und Meldedatum, K, Mitglieder des besten
  Fünftels. Labels erst, wenn der Monat vorbei ist, in einer eigenen Datei.
- **Unveränderlich:** am Stichtag nach dem Schluss abgelegt, mit SHA-256 je Datei und einer Kette (jede Prüfsumme enthält die des Vormonats), die Kettensumme im selben Monat in Git. Späteres
  Überschreiben verweigert der Code. Berichtigungen kommen als eigene Zeile dazu.
- **Ist der Code am ersten Stichtag noch nicht fertig und eingefroren,** werden an diesem Tag nur die Rohdaten mit Prüfsumme gesichert. K wird später allein daraus gerechnet und als
  „nachgerechnet“ gekennzeichnet. Was am Tag selbst nicht gesichert wurde, wird nicht nachgeholt.
- **Eigener Bereich** für Betriebsdaten ab 2025, den Backtest-Werkzeuge nicht lesen. Kein Einfluss auf Handel, Freigaben oder Journal.
- **Auswertungsregel [Vorschlag], vorab fest:** Vorher nur zählen (Stichtage, Firmen, fehlende Werte). **Eine** Auswertung nach **36 Stichtagen**: Januar 2027 bis Dezember 2029, letztes Label
  Januar 2030, also zeitgleich mit der des Protokolls von Version 1. Ausgewiesen werden mittlerer Rang-IC mit t-Wert und 95-%-Bereich sowie das beste Fünftel nach Kosten gegen die
  Gleichgewichtung und gegen den Markt. „Gestützt“ heißt: IC über 0 und Fünftel nach Kosten besser als die Gleichgewichtung. Sonst „nicht gestützt“.
- **Was 36 Monate zeigen können:** wenig. Bei einem wahren IC von 0,02 und einer Schwankung von 0,10 erreicht t ≥ 2 nur in rund 21 % der Fälle, bei 0,03 in rund 42 %. Deshalb ist das
  Protokoll eine Stütze und ändert das Urteil des Haupttests nicht.

### E12. Ablauf, jeder Schritt mit eigener Freigabe

0. **Rohdaten** (freigegeben 23.12.2026): nur Ablage und Zählung, siehe unten.
1. **Einfrieren, frühestens am 28.12.2026 nach Jakobs Durchsicht:** offene Punkte entschieden, Festlegung als Konfiguration, Prüfsummen-Test auf Konfiguration und Datenstände.
2. **Code** mit Tests: Look-ahead (Daten nach dem Stichtag abschneiden, Ergebnis bleibt gleich), Handrechnung nur an künstlichen Beispielen oder Firmen
   **außerhalb** des Testuniversums.
3. **Blinder Trockenlauf:** alles rechnen, aber nur Anzahlen, Fehlquoten, Laufzeit und Prüfsummen zeigen; zweimal, die Prüfsummen müssen gleich sein. Keine
   Renditen, Ränge oder IC. Danach wird auch der Code eingefroren.
4. **Der eine gewertete Lauf** auf sauberem Git-Stand. Bricht er technisch ab, bevor ein Ergebnis sichtbar war, darf er nach Meldung wiederholt werden, sonst nicht.

**Plan der Rohdaten** (`tools/prognose_v2_rohdaten.py`, `prognose/v2_rohdaten.py`, Zeiträume in `config/prognose_v2.yaml`; Ablage `daten/prognose/v2_rohdaten/`, nicht in Git):

| Teil | Quelle | Umfang | Stand 23.12.2026 |
| --- | --- | --- | --- |
| Meldungen: 10-Q, 10-K, 8-K mit Punkt 2.02 oder 2.01, Uhrzeit in New Yorker Zeit | gespeicherte Einreichungslisten | 686 CIK (677 Firmen und 9 alte CIK), ab 09/2015 | fertig: 40.460 Zeilen, 19.882 mit Punkt 2.02 von 670 Firmen |
| Form 3, 4, 5 | Quartalsdatensätze der SEC | 41 Quartale ab 10/2014 (24 Monate vor dem ersten Stichtag, E5) | fertig: 41 Quartale, 311.950 Einreichungen, 563.727 Geschäfte |
| Abschlüsse | companyfacts | 686 CIK, Zeiträume ab 2012 (Vorgeschichte für SUE) | fertig am 24.12.: 686 von 686, keine Fehler |

- **Tresor:** Alles endet nach Meldedatum am 31.12.2024; der Code schneidet vor der Ablage ab und verweigert ein späteres Ende. Daten vor 10/2016 sind nur Vorgeschichte, für
  2012–2016 wird nichts gerechnet.
- **Schonend:** eine Firma nach der anderen, höchstens 8 Abrufe je Sekunde, Pause von 09:45 bis 11:30 Uhr (SEC-Aktualisierung des Betriebs), Abbruch bei einer Sperre durch die SEC. Große Dateien
  werden in Stücken gelesen.
- **Fortsetzbar und nachprüfbar:** Vorhandenes wird übersprungen. Je Abruf stehen Zeit und SHA-256 der Originaldatei im Protokoll.
- **Zeitpunkt:** Der Abruf wartet auf die Sperrdatei des Ablaufs vom 23.12. und beginnt erst, wenn Kursabruf, Messung und Kurszählung beendet sind.
- **Danach, nur zählen:** investiertes Kapital nicht größer als 0 (E3, erledigt 24.12.); Splits und Abspaltungen (E7, erledigt 24.12.); vergleichbares Vorjahr (E3, erledigt 24.12.).

### E13. Entscheidungen und offene Punkte

| Nr. | Punkt | Entscheidung Jakob 23.12.2026 |
| --- | --- | --- |
| 1 | Filter aus Version 1 | keine |
| 2 | Gewinnüberraschung | Quartalsgewinn statt Gewinn je Aktie, erst ab 10-Q oder 10-K |
| 3 | Getrennt gemeldete Software | zählt als Investition, auch in der Anzeige |
| 4 | Vergleich | ohne Kosten |
| 5 | Halbe Spanne | 0,10 %; 0,25 % als Diagnose |
| 6 | Splits und Abspaltungen (E7) | **offen**, nach der Zählung, vor dem Einfrieren |
| 7 | Nachprüfung im S&P 500 | ändert das Urteil nicht |
| 8 | Hürden | bleiben trotz geringer Trennschärfe |
| 9 | Vergleich der Kursreaktion | Durchschnitt der mittelgroßen Firmen |
| 10 | Aktienausgabe | je Geschäftsjahr |
| 11 | Grundentscheidungen vom 22.12. | nachgetragen in E1, kein Widerspruch |
| 12 | Qualität | ROIC statt Gross Profitability; ROIC unter 80 %: nur Piotroski und Accruals. Gezählt 24.12.: 90,0 %, ROIC bleibt |
| 15 | Umsatz | Umsatzzeile der Gewinn- und Verlustrechnung statt fester Reihenfolge der Begriffe (E3) |

**Noch offen vor dem Einfrieren:**

| Nr. | Frage | Empfehlung |
| --- | --- | --- |
| 6 | Regel für Splits und Abspaltungen | Regel aus E7 übernehmen (rund 36 Firmen betroffen) |
| 13 | Vorwärtsprotokoll: eine einzige Auswertung nach 36 Stichtagen (E11)? | Ja |
| 14 | „Der Markt“ in Stufe 2: MSCI ACWI IMI in Euro? | Ja, Hauptmaßstab des Projekts |
| 16 | Piotroski: Vorjahr aus demselben Jahresbericht (E3)? | Ja, aber nur bei ΔMARGIN und ΔLIQUID (gezählt 24.12.: 10,0 % der Firmenjahre über 5 %) |

### E14. Liste für Version 3 (nicht in Version 2, nichts davon wird mitgerechnet)

- Crossover, DCF, EV/EBITDA, Kurs-Umsatz, Kurs-Buchwert, Gross Profitability (Abdeckung in Version 2 zu gering)
- Analysten-Revisionen aus dem Vorwärtssammeln ab 2027
- Insider-Käufe getrennt nach Routine und Gelegenheit (Cohen/Malloy/Pomorski 2012)
- 13F-Bestände, Nachrichten

### E15. Quellen

Geprüft am 23.12.2026. Nichts stützt sich mehr allein auf Fachkenntnis; nicht belegbare Angaben sind gestrichen oder als Annahme gekennzeichnet.

- **Im Original nachgelesen (die genutzten Stellen):** McLean/Pontiff (2016), Journal of Finance 71; Hou/Xue/Zhang, Replicating Anomalies (NBER-Konferenzfassung 2017,
  https://conference.nber.org/conf_papers/f102921/f102921.pdf); Jeng/Metrick/Zeckhauser, The Profits to Insider Trading (Arbeitspapier 1999, Rodney L. White Center 99-19);
  Martineau (2022), Critical Finance Review 11 (https://cfr.ivo-welch.info/published/papers/martineau2021rest.pdf); SEC Form 4 (https://www.sec.gov/about/forms/form4.pdf);
  17 CFR 232.13 (https://www.law.cornell.edu/cfr/text/17/232.13).
- **Zusammenfassung des Originals gelesen:** Asness/Porter/Stevens (2000), AQR; DeMiguel/Garlappi/Uppal (2009), Review of Financial Studies 22; Moskowitz/Grinblatt (1999), Journal of Finance 54;
  Cohen/Malloy/Pomorski (2012), Journal of Finance 67; Lakonishok/Lee (2001), Review of Financial Studies 14; Alldredge/Blank (2019), Journal of Financial Research 42;
  Kang/Kim/Wang (2018), Arbeitspapier; Pontiff/Woodgate (2008), Journal of Finance 63; Fama/French (2008), Average Returns, B/M, and Share Issues, Journal of Finance 63.
- **Nach einer anderen Arbeit:** nach Hou/Xue/Zhang: Harvey/Liu/Zhu (2016), Lakonishok/Shleifer/Vishny (1994), Chan/Jegadeesh/Lakonishok (1996), Novy-Marx (2013), Foster/Olsen/Shevlin (1984),
  Jegadeesh/Titman (1993), Piotroski (2000), Sloan (1996). Bernard/Thomas (1989) nach Fink (2020), Arbeitspapier Universität Graz: Drift von rund 2 % über 60 Handelstage. Cohen/Polk (1998) nach
  Novy-Marx (2009, Arbeitspapier). Shumway (1997) nach Boualam/Gomes/Ward (2012, Arbeitspapier): durchschnittlich −29,9 % beim Abgang an NYSE und AMEX 1962–1993.
- **Zu Shumway:** Der Wert gilt für NYSE und AMEX. Für Nasdaq nennen Shumway/Warther (1999) −55 %. Die Regel bleibt bei −30 % für alle (`daten/delisting.py`, wie Version 1). Dieselbe Arbeit
  von 2012 findet über alle Börsen im Schnitt −28 bis −30 %.
- **Konvention, keine Quelle:** Die Verzögerungsregel ⌊4·(T/100)^(2/9)⌋ für Newey-West ist in Statistikprogrammen üblich; ihre Herkunft wird unterschiedlich angegeben.
- **Annahme, keine Quelle:** Höhe und Schwankung des Rang-IC in E9.
