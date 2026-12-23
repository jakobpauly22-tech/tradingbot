# Risiko-Übersicht über alle Bücher

Festlegungen vor dem Code (Jakob, 25.11.2026). Roadmap: Entwicklungsreihenfolge Punkt 4, „Risiko-Übersicht über alle
Bücher mit Value at Risk und Stresstests“. Grundlagen: `wissen/04_Finanzielles_Risikomanagement.md`, Abschnitte 1 und 3
(VaR, Expected Shortfall, historische Simulation, Stressed VaR und Stresstests).

Grenzen, Fenster und Methoden in diesem Dokument werden nach dem ersten Lauf nicht geändert. Weicht ein Ergebnis von der
Erwartung ab, wird die Ursache gesucht und mit Jakob besprochen, nicht nachjustiert.

## 1. Zweck und Wirkung

- **Reine Auswertung.** Die Übersicht hat keine Wirkung auf Vorschläge, Urteile des Risk-Managers, Freigaben, Orders oder
  das Journal. Sie liest das Journal nur und schreibt in eine eigene Datei.
- **Je Buch und gesamt.** Gesamt in zwei getrennten Blöcken: „real“ und „Skalierungsbücher zusammen“. Die beiden werden
  nie zusammengezählt. Titel, die in mehreren Skalierungsbüchern liegen (z. B. fundamental_a und fundamental_b), werden
  in der Summe zusammengefasst und markiert.
- **Stand der Bestände:** nach dem Abgleich des Tageslaufs, ohne die Vorschläge des Tages. Gesendete, nicht ausgeführte
  Orders („unterwegs“) erscheinen nur als Hinweis und gehen nicht in die Kennzahlen ein.

## 2. Zuordnung der Bücher zu Core und Satellite

Quelle: `config/betrieb.yaml`, Abschnitt `buecher`, Feld `rolle` (Entscheidungen Jakob 02.11.2026 und 15.11.2026). Die
Übersicht liest die Rolle zur Laufzeit aus dieser Datei; die Tabelle hält den Stand vom 25.11.2026 fest.

| Buch | Art | Rolle | Inhalt |
| --- | --- | --- | --- |
| real | real | Core | 500 € in SPYI.DE (Satellite-Anteil fließt in den Core, Satellite nur als Schatten) |
| fundamental_a | Skalierung | Core | 20 Einzelaktien, Originalscore |
| fundamental_b | Skalierung | Core | Einzelaktien, nur Qualitätshälfte |
| crossover | Skalierung | Satellite | Satellite-ETFs, Crossover 50/200 |
| momentum | Skalierung | Satellite | Satellite-ETFs, Momentum 12−1 |
| regime | Skalierung | Core | SPYI.DE oder Kasse (Schattenbuch der Regime-Engine) |

Ein neues Buch ohne `rolle` wird in der Übersicht als „Rolle unbekannt“ gemeldet und bekommt keine Drift-Schwelle.

## 3. Bewertungsbasis

- Stückzahl je Titel aus `Journal.bestand` (Ausführungen und gebuchte Kapitalmaßnahmen), Kasse je Währung aus
  `Journal.kasse_je_waehrung`.
- Kurse aus dem Kurs-Cache des Betriebs (`daten/betrieb/cache/kurse`), so wie der Tageslauf sie geladen hat; USD in EUR
  mit EURUSD (`EURUSD=X`) aus demselben Cache.
- Abnahmebedingung: Die Summe aus Positionen und Kasse je Buch ist gleich dem Buchwert, den der Tageslauf für denselben
  Tag speichert und die Oberfläche zeigt.
- Konvention des Buchwerts (Jakob 25.11.2026): Die Übersicht übernimmt sie, weist Unterschiede sichtbar aus und gleicht
  nichts still an. Seit Befund 1 (25.11.2026) steht die USD-Kasse im Buchwert zum Kurs des Laufs
  (`Journal.kasse_bewertet`); die Zeile „Unterschied USD-Kasse“ bleibt als Kontrollzeile (erwartet 0,00 €, D5). Kurse
  kommen je Buch herein. Hintergrund und offener Punkt 2: `docs/BETRIEB.md`, Abschnitt „Punkte zum Buchwert“.

## 4. Zuordnung der Titel (Land, Sektor, Anlageklasse, Währung)

Jede Angabe trägt ein Kennzeichen: **exakt**, **Näherung** oder **unbekannt**.

### 4a. Einzelaktien (exakt, aus dem SEC-Cache des Betriebs)

- **Land:** Geschäftsadresse aus den SEC-`submissions` (`addresses.business`); US-Bundesstaaten zählen als USA.
  Zusatzspalte: Land der Inkorporation (`stateOfIncorporation`), z. B. PNR: Geschäftsadresse Vereinigtes Königreich,
  inkorporiert in Irland (SEC-Stand November 2026).
- **Sektor:** SIC-Division (A–J, amtliche Bereiche) und als zweite Ebene die zweistellige Major Group. Ausgewiesen als
  „SIC“, nicht als GICS.
- **Anlageklasse:** Aktie. **Währung:** USD (Notierung und wirtschaftlich).
- Fehlt der Titel im SEC-Cache des Betriebs, gilt „unbekannt“; das wird gezählt und gemeldet. Es wird nichts nachgeladen.

### 4b. ETFs und ETCs (Näherung: Indexregion, Variante A)

Ein ETF wird nie anteilig auf Länder oder Sektoren aufgeteilt; es gibt keine Durchschau auf die Einzeltitel. Die
Zuordnung steht von Hand in `config/risiko_uebersicht.yaml` mit Index und Quelle (`config/technik.yaml`, `config/betrieb.yaml`,
`config/kontrakte.yaml`). Kennzeichnung „Näherung: Indexregion“.

| Ticker | Anlageklasse | Region | Sektor | Währung wirtschaftlich |
| --- | --- | --- | --- | --- |
| SPYI.DE | Aktien | Welt (ACWI IMI), nicht aufgeteilt | breit gestreut | Welt gemischt |
| IUSA.DE | Aktien | USA | breit gestreut | USD |
| EUNK.DE | Aktien | Europa | breit gestreut | Europa gemischt |
| EUNN.DE | Aktien | Japan | breit gestreut | JPY |
| SXR1.DE | Aktien | Pazifik ex Japan | breit gestreut | Pazifik gemischt |
| EUNM.DE | Aktien | Schwellenländer | breit gestreut | Schwellenländer gemischt |
| EUNH.DE | Anleihen Staaten | Eurozone | – | EUR |
| EUN5.DE | Anleihen Unternehmen | Eurozone | – | EUR |
| IBCI.DE | Anleihen inflationsindexiert | Eurozone | – | EUR |
| IUSM.DE | Anleihen Staaten | USA | – | USD |
| IUSP.DE | Anleihen Staaten, Lokalwährung | Schwellenländer | – | Schwellenländer gemischt |
| 4GLD.DE | Gold (ETC) | – | – | Gold |

„–“ in der Spalte Sektor wird als „kein Sektor (Anleihen, Gold)“ ausgewiesen. Ein ETF oder ETC, der nicht in der Tabelle steht, gilt als „unbekannt“ und wird gemeldet. Schlüssel ist immer der
Yahoo-Ticker; IBKR-Symbole sind nur andere Namen desselben Titels (z. B. SEML = IUSP.DE, IJPA = EUNN.DE, laut
`config/kontrakte.yaml`).

### 4c. Währung in zwei Sichten

1. **Notierung und Kasse (exakt):** Notierungswährung aus `config/kontrakte.yaml`, Kasse je Währung aus dem Journal.
2. **Wirtschaftlich (Näherung):** Einzelaktien nach Notierung, ETFs nach Tabelle 4b. Diese Sicht zeigt zum Beispiel, dass
   IUSA in Euro notiert, aber ein USD-Risiko trägt.

## 5. Klumpen-Kennzahlen

Je Buch und je Gesamtblock: Anteil je Titel, Land/Region, Sektor, Anlageklasse und Währung (beide Sichten), jeweils mit
Kasse als eigenem Block; größte Position; Anteil der fünf größten Positionen; Herfindahl-Index HHI = Σ wᵢ² über die
Positionen ohne Kasse und die effektive Titelzahl 1/HHI.

## 6. Value at Risk und Expected Shortfall

- **Methode:** historische Simulation mit vollständiger Neubewertung. Szenario-GuV(t) = Σ heutige Stückzahl × heutiger
  Kurs in EUR × rᵢ(t). Kasse in EUR: 0 %. Kasse in USD: Wechselkursänderung.
- **Euro-Sicht:** für USD-Titel rᵢ,EUR = (1 + rᵢ,USD) · (1 + r_FX) − 1, r_FX aus EURUSD. In Euro notierte ETFs enthalten
  ihr Währungsrisiko bereits im Kurs.
- **Kalender:** Xetra-Handelstage (`betrieb/kalender.py`). US-Kurse und EURUSD werden auf Xetra-Tage vorgetragen. Bekannte
  Einschränkung: Xetra schließt 17:30, NYSE 22:00 Uhr; die Tagesrenditen sind nicht zeitgleich.
- **Fenster:** die letzten 500 Xetra-Tagesrenditen bis zum Stichtag (501 Kurse).
- **Haltedauer:** 1 Tag und 10 Tage. 10 Tage aus überlappenden echten 10-Tages-Renditen je Titel im selben Fenster
  (491 Szenarien), Pᵢ(t+10)/Pᵢ(t) − 1. √10 · VaR(1 Tag) nur als Vergleichswert.
- **Niveaus:** 95 % und 99 %.
- **Quantil-Konvention:** Die n Szenario-GuV werden aufsteigend sortiert. VaR = Verlust der k-ten schlechtesten Beobachtung
  mit k = ⌈n · (1 − α)⌉, ohne Interpolation; ES = Durchschnitt der k schlechtesten Beobachtungen (einschließlich der
  k-ten). Bei n = 500: k = 25 (95 %) und k = 5 (99 %); bei n = 491: k = 25 und k = 5. Neue Funktion in
  `kennzahlen/`, neben `performance.var_cvar_historisch`; diese bleibt unverändert (Backtests nutzen sie).
- **Hinweis 99 %:** Bei 500 Beobachtungen liegen nur 5 Werte im Rand. Der Wert wird als „unsicher“ gekennzeichnet.
- **Beitrag je Position:** ES-Beitrag = durchschnittliche GuV der Position in den k schlechtesten Szenarien des Buchs. Die
  Beiträge summieren sich zum ES des Buchs.
- **Laufende Kontrolle:** Überschreitungen des VaR(1 Tag, 99 %) vom Vortag gegen die tatsächliche Wertänderung des Buchs
  (ohne Tage mit Ausführungen, Ein- oder Auszahlungen) werden ab dem ersten Lauf gezählt. Nur Anzeige; ein
  statistischer Test (Kupiec) frühestens nach 250 Tagen und nur nach Entscheidung von Jakob.

- **Umsetzung (Schritt 2, 25.11.2026):** `kennzahlen/performance.var_es_kte_schlechteste` und `risiko/var.py`.
  Festlegungen im Code, die das Dokument offen ließ:
  - Renditen aus dem Gesamtrendite-Index (Kurs plus Dividende am Ex-Tag), damit ein Ex-Tag kein Scheinverlust ist.
    Lesart von „Pᵢ“ durch Claude, Jakob kann auf reine Kurse umstellen.
  - k = ⌈n · (1 − α)⌉ wird vor dem Aufrunden auf 9 Stellen gerundet (500 · 0,05 ergibt sonst 25,000…04 und k = 26).
  - Bei gleicher GuV gilt eine stabile Sortierung (frühere Beobachtung zuerst).
  - Ein Kurs gilt bis zu 7 Kalendertage vor dem Stichtag noch als aktuell.
  - Bewertungsbasis ist `klumpen.buchbasis` mit `Journal.kasse_bewertet`.
  - Erste Probe am 24.11.2026 (Journal-Kopie, nur gelesen): alle Bücher „ok“, kein Ersatz nötig, Laufzeit 0,6 s.
    Buch real: VaR(1 Tag, 95 %) 6,13 € gegen 1,65 · σ · V = 7,20 €.

### 6a. Kurze Historie: Ersatzreihen

Feste Rangfolge, je Titel offen gekennzeichnet:

1. eigene Reihe, wenn sie das ganze Fenster abdeckt;
2. Reihe des Vorgängers aus einer gebuchten Kapitalmaßnahme (Tickerwechsel);
3. Ersatz: US-Einzelaktie → IUSA.DE; ETF → ETF derselben Region und Anlageklasse aus dem Cache (Zuordnung in
   `config/risiko_uebersicht.yaml`); jeweils ohne Beta-Skalierung.

Das Fenster wird nie je Titel gekürzt (das würde die gemeinsame Verteilung zerstören). Je Buch wird der Anteil am Wert
ausgewiesen, der mit Ersatz gerechnet ist. Über 25 % gilt der VaR des Buchs als „eingeschränkt“.

## 7. Stresstests

- **Methode:** heutige Stückzahlen statisch auf historische Fenster: keine Stops, keine Signale, kein Rebalancing, Kasse
  0 % (USD-Kasse mit Wechselkurs, wo vorhanden). Ausgewiesen in EUR (Ausnahme 2008, siehe unten) und in %:
  Rendite vom ersten bis zum letzten Tag des Fensters und maximaler Drawdown des statischen Bestands innerhalb des
  Fensters.
- **Fenster (fest, nach Kalender, unabhängig vom Bestand):**

| Name | von | bis | Begründung |
| --- | --- | --- | --- |
| 2008 | 09.10.2007 | 09.03.2009 | Hoch bis Tief des S&P 500 |
| 2020 | 19.02.2020 | 23.03.2020 | Hoch bis Tief des S&P 500 |
| 2022 | 03.01.2022 | 30.12.2022 | Kalenderjahr; der Zinsschock traf Anleihen das ganze Jahr; der maximale Drawdown im Fenster deckt das Tief ab |

- **Ersatzreihen:** Rangfolge wie in 6a. Kein Titel wird still mit 0 % gerechnet: Was nicht abbildbar ist, steht als
  Lücke mit Anteil am Wert im Ergebnis.
- **2020 und 2022:** eigene Reihen (Kurs-Cache ab 2011/2012), Euro-Sicht mit EURUSD. Später gelistete Titel nach 6a.
- **2008, Variante b:** Der Kurs-Cache beginnt 2011/2012, EURUSD am 03.01.2011. Vor 2011 gibt es nur `_SP500TR`
  (S&P 500 Total Return, USD, ab 1988). Deshalb:
  - US-Einzelaktien, IUSA.DE und SPYI.DE werden mit `_SP500TR` in USD gerechnet; SPYI zusätzlich als „Näherung: Welt
    über USA“.
  - Alle übrigen Titel (Europa, Japan, Pazifik, Schwellenländer, Anleihen, Gold) sind „nicht abbildbar“ und stehen als
    Lücke im Ergebnis.
  - Kennzeichnung im Ergebnis: **„USD-Sicht ohne Währungseffekt, überzeichnet für Euro-Anleger“** (der US-Dollar stieg
    Ende 2008 gegenüber dem Euro).
- **Tresor:** Alle Stressfenster liegen vor dem 01.01.2025.

- **Umsetzung (Schritt 3, 30.11.2026, Plan und Annahmen A1–A9 freigegeben von Jakob):** `risiko/stress.py`, Fenster in
  `config/risiko_uebersicht.yaml` (`stress`), Werkzeug `tools/risiko_uebersicht.py`.
  - Bewertungsbasis wie beim VaR (`klumpen.buchbasis` mit `kasse_bewertet`); Wertpfad je Posten
    Vᵢ(t) = Wertᵢ · Iᵢ(t) / Iᵢ(von) mit dem Gesamtrendite-Index in EUR auf Xetra-Tagen; Reihen nach 6a über das
    Stressfenster. Gesamtblöcke wie in Abschnitt 1; Block = Summe der Bücher.
  - Kennzahlen je Buch, Block und Szenario: GuV erster bis letzter Tag (EUR, % des Buchwerts), maximaler Drawdown (EUR,
    %, Tag des Tiefs), **schlechtester 10-Tages-Verlust im Fenster** (A3, Ergänzung zum Vergleich mit VaR/ES über 10
    Tage), Ersatz- und Lückenanteil, Status, Sicht; Vergleich als Vielfaches von VaR und ES (10 Tage, 99 %).
  - **Lücke (A1):** nie mit 0 % gerechnet; Prozentwerte immer auf den ganzen Buchwert, Lücke daneben in EUR und %.
    Status: nicht berechenbar (Kurs fehlt) > nicht aussagekräftig (Lücke > 25 %, die Zusammenfassung zeigt dann keine
    Prozentzahl) > unvollständig (Lücke > 0) > eingeschränkt (Ersatz > 25 %) > ok.
  - **Ergänzung A1 (Jakob 30.11.2026, nach dem ersten Lauf):** „nicht aussagekräftig“ auch, wenn die Lücke mehr als 50 %
    des Positionswerts (Buchwert ohne Kasse) ausmacht; Anzeige „nicht aussagekräftig (Positionen x % Lücke)“. Gilt auch
    für die Blöcke. Anlass: crossover 2008, Lücke 22 % des Buchwerts, aber 100 % der Positionen, zeigte „0,00 €“.
  - **2008 (A2):** EUR-Betrag = heutiger Wert × USD-Rendite, immer mit dem Kennzeichen „USD-Sicht ohne Währungseffekt“;
    Fremdwährungskasse 0 %. Feste Zeile in der Werkzeug-Zusammenfassung (Jakob 30.11.2026):
    „2008: nur US-Index-Näherung (_SP500TR, USD-Sicht). Bücher ohne US-Bezug nicht abbildbar. Keine Aussage über das Gesamtportfolio.“
  - Schwelle „Stressverlust > 20 %“ (Abschnitt 8) bezieht sich auf den maximalen Drawdown (A4); Anzeige erst in Schritt 5.
  - Stichtag: letzter abgeschlossener Xetra-Tag, Kurse höchstens 7 Tage alt (A6). Tagesrenditen über ±25 % im Fenster
    werden gemeldet, nichts korrigiert (A7). Gewinne werden nicht gekappt (A9).
  - **EXE 2020 (A8):** Die Aktie vor 2021 (Chesapeake) wurde in der Insolvenz eingezogen, die heutige Reihe beginnt
    deshalb zu Recht 2021. Ersatz IUSA.DE nach 6a; der Ersatz unterzeichnet den Energiesektor 2020 deutlich (fester
    Hinweis in der Ausgabe, `stress.titel_hinweise`).
  - Nicht abgebildet (steht so in der Ausgabe): statischer Bestand von heute; keine Stops, Zeit-Stops, Signale,
    Umschichtungen oder Rebalancing; keine Käufe aus der Kasse; keine Steuern, Gebühren oder Spreads; keine Liquiditäts-
    oder Ausführungsprobleme; Kasse 0 %; Kurse auf Xetra-Tage vorgetragen; Ersatzreihen ohne Beta.
  - Ablage (A5): Format und Schreibfunktion für `daten/betrieb/risiko/stress.parquet` (eine Zeile je Stichtag × Buch/Block
    × Szenario × Kennzahl) stehen; geschrieben wird erst ab Schritt 4 im Tageslauf. Das Werkzeug schreibt nur die
    Handrechnungs-CSV, in den eigenen Ordner `daten/betrieb/probe/risiko/handrechnung/<Stichtag>/` (jeder Lauf leert
    `daten/betrieb/probe/risiko/`). Hinweis Pfade (30.11.2026): Dateien, die über `schreibpfad` in eine Schicht gehen,
    spiegeln den Baum unter `daten/` (z. B. `<Schicht>/betrieb/risiko/stress.parquet`); das ist kein doppelter Pfad.

## 8. Schwellen und Meldungen

Alle Schwellen sind Hinweise ohne jede Wirkung (kein Veto, kein Zwangsverkauf, keine Sperre).

| Schwelle | Bücher | Meldung |
| --- | --- | --- |
| VaR nicht berechenbar | alle | Telegram |
| Ersatzanteil > 25 % des Buchwerts | alle | Telegram |
| VaR(10 Tage, 99 %) > 10 % des Buchwerts | Satellite | nur Anzeige |
| VaR(10 Tage, 99 %) > 15 % des Buchwerts | Core | nur Anzeige |
| Einzelaktie > 7,5 % des Buchwerts | Core | nur Anzeige |
| Einzelaktie > 12,5 % des Buchwerts | Satellite | nur Anzeige |
| Stressverlust > 20 % | alle | nur Anzeige |

- **5-%-Regel im Core (Jakob 25.11.2026):** Die Grenze von 5 % je Einzelaktie gilt beim Kauf. Laufend durch Kursdrift
  nur Hinweis ab 7,5 % (Core) bzw. 12,5 % (Satellite, Grenze 10 % je Einzelaktie); kein Zwangsverkauf. Die ETF-Grenze
  von 25 % im Satellite wird nur angezeigt, ohne eigene Drift-Schwelle.
- **Telegram:** nur beim Wechsel von „unter“ auf „über“ der Schwelle; danach erst wieder, wenn der Wert zwischendurch unter
  die Schwelle gefallen ist. Probe und Kopie senden nie. Eurobeträge nur bei `benachrichtigung.eurobetraege: true`.
- **Risikoschwellen (VaR, Drift, Stress):** in den ersten 4 Wochen ab dem ersten echten Tageslauf mit Übersicht nur
  Anzeige. Danach entscheidet Jakob anhand der Werte, ob und welche davon melden. Das Datum des ersten Laufs wird hier
  eingetragen. **Erster echter Lauf: 01.12.2026** (Anzeigephase bis 29.12.2026, danach Entscheidung Jakob).

- **Umsetzung (Schritt 5, 22.12.2026, Plan freigegeben von Jakob 22.12.2026):** `risiko/schwellen.py`, Grenzen in
  `config/risiko_uebersicht.yaml` (`schwellen`, `drift`).
  - Ausgewertet je Buch und je Gesamtblock; Blöcke haben keine Rolle und bekommen keine rollenabhängige Schwelle (VaR
    10 Tage, Einzelaktie). Gleichheit mit der Grenze gilt als „unter“. Stress: schlechtester maximaler Drawdown über die
    Szenarien, die nicht „nicht aussagekräftig“ oder „nicht berechenbar“ sind. Ist der VaR nicht berechenbar, sind
    Ersatzanteil und VaR-Schwelle „nicht anwendbar“.
  - Ablage: Zeilen `schwelle:<name>` in `uebersicht.parquet` (1 über, 0 unter, leer nicht anwendbar; Text mit Messwert und
    Grenze). Schlägt die ganze Übersicht fehl, steht für den Tag die Zeile `uebersicht_fehler` (Buch „alle“).
  - Telegram (Entscheidung Jakob 22.12.2026: wie oben festgelegt): `VaR nicht berechenbar` und `Ersatzanteil > 25 %` von
    Anfang an, nur für Bücher, als Zeile in der Kurzfassung, nur beim Wechsel gegenüber dem letzten abgelegten Stand (ein
    früherer Lauf am selben Tag zählt, damit ein zweiter Lauf nicht doppelt meldet). Für Tage vor Schritt 5 wird der Stand
    aus `var_status` und `var_ersatz_anteil` gelesen. Ein Fehler der ganzen Übersicht meldet „VaR nicht berechenbar“
    einmal. Texte ohne Eurobeträge. Alle übrigen Schwellen bis zur Entscheidung am 29.12.2026 nur Anzeige
    (`schwellen.telegram`).
  - Oberfläche: je Buchkarte Zeilen Risiko (VaR/ES), Klumpen, Stress, VaR-Kontrolle (seit dem ersten Lauf) und
    „Hinweis“ für überschrittene Schwellen; Karte „Risiko gesamt“ mit den Blöcken real und Skalierung, nie zusammengezählt.
  - Darstellung (Jakob 23.12.2026, Zahlen und Schwellen unverändert): In „Risiko gesamt“ hat jeder Block eine eigene
    Überschrift. Hält ein Buch oder Block nur breite Aktien-ETFs (`etfs`: Aktien, breit gestreut), steht ein Stressverlust
    über der Grenze als Zusatz in der Stress-Zeile statt als Hinweis; bei genau einem solchen ETF zeigt die Klumpen-Zeile
    „effektive Titel 1,0 (1 ETF, breit gestreut)“.

## 9. Einbindung, Ablage und Daten

- **Tageslauf:** letzter Schritt, nachdem die Vorschläge gespeichert sind; in `try/except`, ein Fehler erzeugt nur eine
  Meldung (und Telegram „VaR nicht berechenbar“), der Tageslauf läuft weiter.
- **Werkzeug `tools/risiko_uebersicht.py`:** Neuberechnung für einen Stichtag, nur aus dem Cache, unter Netzsperre; Export
  der Szenarien je Position als CSV für die Handrechnung.
- **Ablage:** `daten/betrieb/risiko/uebersicht.parquet`, eine Zeile je Tag × Buch × Kennzahl. Keine neue Journal-Tabelle.
  In der Probe nur über `schreibpfad` in die Schicht (`daten/schicht.py`).
- **Netz:** keine Abrufe; nur Kurse, Wechselkurse und SEC-Daten, die schon im Betriebs-Cache liegen.
- **Tresor:** Das VaR-Fenster reicht in die Zeit ab 2025 und läuft deshalb nur im Betrieb; die Ablage liegt im
  Betriebsbereich und ist für Backtest- und Auswertungswerkzeuge nicht lesbar. Eintrag der Kategorie in
  `docs/TRESOR_BEKANNT.md` mit dem ersten echten Lauf.

- **Umsetzung (Schritt 4, 30.11.2026, Plan mit B1–B5 freigegeben von Jakob; Branch `risiko-schritt4`, Merge erst nach
  Freigabe):** gemeinsamer Kern `risiko/uebersicht.py` für Tageslauf und Werkzeug.
  - **Tageslauf** (`betrieb/tageslauf.py`, Parameter `risiko_uebersicht`, „auto“ = nur im Betriebsmodus): letzter Schritt
    nach Vorschlägen und Buchwerten, vor der Journal-Sicherung; Bewertung mit `erg.kurse_eur` und `erg.fx` des Laufs. Jede
    Ausnahme wird nur gemeldet („Risiko-Übersicht nicht berechenbar …“), Lauf und Sicherung gehen weiter (Test). Gestoppte
    Läufe rechnen keine Übersicht. Ausgabe nur im Bericht (`erg.risiko`, eigener Abschnitt), nicht in den Meldungen der
    Oberfläche, nicht in Kurzfassung oder Telegram (Schritt 5). Läuft auch in der Probe (B4), dort nur in die Schicht.
  - **Ablage:** `daten/betrieb/risiko/uebersicht.parquet` (Spalten tag, buch, art = buch|block, kennzahl, wert, text), eine
    Zeile je Tag × Buch/Block × Kennzahl; Anteile je Dimension als `anteil:<dimension>:<ausprägung>` (B1);
    `stress.parquet` wie in Schritt 3, täglich gerechnet (B3). Ein zweiter Lauf am selben Tag ersetzt die Zeilen.
  - **Buchwert-Abgleich (B5):** Unterschied je Buch immer in der Ablage; Meldung im Bericht erst über
    `buchwert_meldung_ab_eur` (0,05 €, `config/risiko_uebersicht.yaml`), kein Angleichen, kein Stopp.
  - **VaR-Kontrolle (B2):** Wertänderung vom Vortag (vorheriger Xetra-Handelstag) zum Tag gegen den abgelegten
    VaR(1 Tag, 99 %) des Vortags; nur Ablage (`kontrolle_*`), Anzeige in Schritt 5. Ausgeschlossen, Grund je Tag in der
    Spalte `text`: kein Tageslauf (Buchwert) am Vortag, kein VaR vom Vortag, Ausführung oder Devisentausch am Vortag oder
    Tag (konservativ, weil Orders vom Abend des Vortags erst am Tag ausgeführt werden), Kassenbuchung (Dividende,
    Ersatzzahlung, Ein- oder Auszahlung; Zahl- oder Buchungstag), Dividende (Ex-Tag), gebuchte Kapitalmaßnahme.
  - **Werkzeug:** zusätzlich Klumpen, VaR/ES, VaR-Kontrolle und mit `--csv` die VaR-Szenarien je Posten (1 und 10 Tage,
    für die Abnahmekriterien 1 und 2).

## 10. Abnahmekriterien

1. **Handrechnung VaR, Buch momentum:** Szenarien-CSV aus dem Werkzeug, Nachrechnung in Excel (Σ Stück × Kurs × r,
   sortieren, k-te schlechteste, ES); identisch bis auf Rundung (≤ 0,01 €).
2. **Handrechnung Währung:** zwei USD-Titel aus fundamental_a an drei Szenariotagen einzeln nachgerechnet.
3. **Handrechnung Stress, Buch real:** Stück × Kurs × (SPYI 23.03.2020 / SPYI 19.02.2020 − 1), exakt.
4. **Klumpen:** Anteile je Buch ergeben 100 % einschließlich Kasse; Buchwert exakt gleich dem gespeicherten Buchwert; kein
   ETF auf Länder oder Sektoren aufgeteilt.
5. **Plausibilität:** VaR(1 Tag, 95 %) des Buchs real innerhalb ±30 % von 1,65 · σ · V (σ aus demselben Fenster).
   Außerhalb: Ursache suchen, nicht nachjustieren.
6. **Keine Wirkung:** zwei Proben mit und ohne Übersicht liefern identische Vorschläge und Urteile; eine absichtlich
   ausgelöste Ausnahme in der Übersicht lässt den Tageslauf weiterlaufen.
7. **Keine Netzabrufe, Probe-Schicht:** Test unter Netzsperre; nach einer Probe sind die Betriebsdateien byteweise
   unverändert.
8. **Laufzeit** unter 10 s zusätzlich; volle Suite grün einschließlich `tests/musterloesungen/test_uebungen.py`.

## 11. Schritte

| Schritt | Inhalt |
| --- | --- |
| 0 | dieses Dokument |
| 1 | Zuordnung, Klumpen und Bewertungsbasis aus dem Journal, mit Tests |
| 2 | VaR/ES mit Währung, Ersatzreihen und Beiträgen |
| 3 | Stresstests 2020, 2022 und 2008 (Variante b); Werkzeug `tools/risiko_uebersicht.py` mit Stress, VaR-Vergleich und Handrechnungs-CSV (vorgezogen, Jakob 30.11.2026) |
| 4 | Einbindung in den Tageslauf, Ablage, Protokoll, Werkzeug um VaR- und Klumpen-Export ergänzen (Branch `risiko-schritt4`, 30.11.2026) |
| 5 | Oberfläche, Schwellen, Telegram |
| 6 | Abnahme mit Handrechnung, Probelauf, Bericht in `docs/berichte/` (erledigt 22.12.2026, alle Kriterien erfüllt: `docs/berichte/2026-12-22_risiko_abnahme_schritt6.md`) |

## 12. Backlog

- **2008 vollständig in Euro (Variante a):** einmaliger Download langer Reihen per eigenem Werkzeug außerhalb des
  Tageslaufs, als Entwicklungsdaten vor 2025 (z. B. FRED DEXUSEU, regionale Index- und Anleihereihen). Erst nach eigenem
  Plan und Zustimmung von Jakob.
- **Sektor-Ersatz statt Indexregion für Stresstests** (Jakob 30.11.2026, Anlass EXE 2020): Einzelaktien ohne Reihe im
  Stressfenster über einen Sektor-Ersatz statt IUSA.DE rechnen. Nicht umgesetzt; erst nach eigenem Plan.
