# News-Engine: Entwurf

**Stand 23.12.2026. Entwurf, nicht eingefroren.** Gebaut ist nur die Newsletter-Mitschrift (2.9, Freigabe Jakob 23.12.2026). Jeder weitere Bau braucht eine eigene Freigabe von Jakob. Für diesen Entwurf wurden nur
Meldungen, Tage und Formulare gezählt, keine Kurse gelesen und keine Renditen berechnet.

## 1. Gesamtbild

**Leitidee: erst Schutz vor veralteten Zahlen, dann Signal.** Fundamental A und B wählen einmal im Quartal aus. Dazwischen erscheinen neue Zahlen, Berichtigungen und
Warnzeichen, die der Bot heute nicht beachtet.

1. **Ereignisakte:** Jede Firma bekommt eine Liste ihrer Ereignisse in einem einheitlichen Format, aus SEC-Meldungen, Terminen und Newslettern.
2. **Schutz:** Feste Regeln machen daraus Hinweise und Warnungen. Kaufsperren gibt es nur mit eigener Freigabe.
3. **Strategie „Vor dem Termin“:** Gute Firmen kurz vor den Quartalszahlen halten. Aktien steigen um diese Termine im Schnitt etwas stärker.
4. **Strategie „Danach“:** Nach einer wichtigen Meldung zur nächsten handelbaren Eröffnung einsteigen, wenn der Kurs deutlich gestiegen ist.
5. **Übungsbuch „Ereignis“:** nur, wenn ein Test bestanden ist. Jakob gibt jeden Vorschlag frei.
6. **Newsletter mitschreiben:** ab dem 04.01.2027, unveränderlich und mit eigenem Eingangsstempel. Jeder Tag ohne Mitschrift ist für die spätere Auswertung verloren.
7. **Sprachmodell:** Es ordnet Meldungen nach festem Schema ein und sagt keine Kurse voraus. Jede Einschätzung wird später nachgemessen.
8. **Einbindung:** Anzeige nach dem 05.01., Hinweise und Warnungen im Januar und Februar, Prognose erst ab Version 3.
9. **Nicht vorgesehen:** Reaktion in Minuten, Handel innerhalb des Tages, soziale Medien, Orders ohne Freigabe.

**Was die Zählung schon zeigt**
- **Kosten sind das größte Hindernis.** Kauf und Verkauf kosten bei 1.000 $ je Position rund 0,5 %, bei 500 $ rund 0,7 %. Der bekannte Effekt vor Quartalszahlen
  liegt nach der Literatur eher bei 0,2 % je Woche. Ohne eine Auswahl, die deutlich hilft, lohnt sich „Vor dem Termin“ bei 10.000 € wahrscheinlich nicht.
- **Schwere Warnzeichen sind selten.** Bei 51 Firmen gab es in zwölf Monaten keinen verspäteten Bericht, keine Insolvenz und keinen Prüferwechsel. Der Schutz stört also
  kaum, hilft aber auch nur selten.
- **Termine lassen sich schätzen.** Der Termin des Vorjahres plus 364 Tage trifft im S&P 500 in 93 % der Fälle auf eine Woche genau, sofern um diese Zeit eine Meldung kam.

## 2. Einzelheiten

### 2.1 Ereignisakte

| Feld | Inhalt |
| --- | --- |
| Firma | CIK und Ticker am Tag der Meldung |
| Art | 8-K mit Punkt, 10-Q, 10-K, NT 10-Q, NT 10-K, Termin, Newsletter |
| Bekannt seit | SEC: Annahme-Uhrzeit, umgerechnet in New Yorker Zeit. Newsletter: eigener Eingangsstempel |
| Quelle | Aktenzeichen der SEC oder Datei und Schlüssel des Briefings |
| Verlässlichkeit | 3 = amtlich, 2 = von mehreren Newslettern genannt, 1 = ein Newsletter oder geschätzter Termin |
| Richtung, Stärke | nur bei Newslettern (Einordnung des Sprachmodells); bei SEC-Meldungen leer |
| Kursreaktion | gegen den Markt, bis zur ersten handelbaren Eröffnung; wird später ergänzt und getrennt gespeichert |
| Gruppe | Wiederholungen: gleiche Firma, Art und Richtung innerhalb von fünf Tagen. Es zählt die erste Meldung |

| Quelle | Schon angebunden? |
| --- | --- |
| 8-K | ja: Anzeige seit 23.12.2026, dazu Erkennung von Delisting und Abspaltung |
| 10-Q, 10-K | ja: Zahlen über companyfacts, wöchentlich im Betrieb |
| NT 10-Q, NT 10-K | stehen in denselben Einreichungslisten, werden aber nicht ausgewertet |
| Termine der Quartalszahlen | nein. Schätzung aus dem Vorjahr möglich; angekündigte Termine bräuchten eine neue Quelle |
| Newsletter | ja: Archiv seit 28.10.2026 und Anzeige seit 23.12.2026, aber ohne eigenen Eingangsstempel |

**Bekannte Schwächen der Newsletter-Daten** (49 Dateien bis 23.12.2026): Das Sprachmodell schreibt `erstellt_um` selbst. Ticker sind vereinzelt falsch (EL, DTE, MRK). 66 von 276 Meldungen zum
S&P 500 sind Wiederholungen. Nvidia allein stellt 54 davon. Es fehlen acht Tage.

### 2.2 Schutzregeln

Gezählt vom 24.12.2025 bis 23.12.2026, einschließlich Berichtigungen (8-K/A). „34 / 39“ sind die heute gehaltenen Firmen und die Top 40 der Rangliste B (39 mit CIK). Die letzte Spalte zeigt
den S&P 500 mit ausgeschiedenen Firmen von 10/2016 bis 11/2024 (8-K ohne Berichtigungen).

| Regel | Vorschlag jetzt | Später möglich | Gehalten (34) | Top 40 B (39) | S&P 500, 8 Jahre |
| --- | --- | --- | --- | --- | --- |
| 4.02 Kein Verlass auf frühere Abschlüsse | **Warnung** | Kaufsperre | 0 | 0 | 17 |
| 1.03 Insolvenz | **Warnung** | Kaufsperre | 0 | 0 | 5 |
| NT 10-K, NT 10-Q (verspäteter Bericht) | **Warnung** | Kaufsperre bis zum Bericht | 0 | 0 | 26 und 34 |
| 3.01 Börsennotierung gefährdet oder verlegt | **Warnung** | nur nach Textprüfung | 0 | 0 | 123 |
| 2.04 Verpflichtung vorzeitig fällig | **Warnung** | – | 0 | 0 | 54 |
| 4.01 Wechsel des Abschlussprüfers | Hinweis; mit 4.02 oder NT Warnung | – | 0 | 0 | 33 |
| 2.06 Erhebliche Abschreibung | Hinweis | – | 1 (Workday) | 1 (Workday) | 126 |
| 2.05 Kosten für Schließung oder Abbau | Hinweis | – | 5 bei 3 Firmen | 8 bei 5 Firmen | 243 |
| 1.05 Cybervorfall | Hinweis | – | 3 bei 2 Firmen | 2 bei 1 Firma | 8 (Punkt gibt es erst seit 2023) |
| 5.02 Vorstand und Verwaltungsrat | nur Anzeige | Hinweis, wenn CEO oder CFO geht | 101 bei 31 Firmen | 82 bei 32 Firmen | 10.353 |
| 2.02 Neue Quartalszahlen seit der Bewertung | Hinweis „Bewertung ist älter als die neuesten Zahlen“ | Neubewertung | 153 bei 34 Firmen | 173 bei 39 Firmen | 17.199 |
| Quartalszahlen in höchstens fünf Handelstagen | Hinweis mit Datum | – | etwa 4 je Firma | etwa 4 je Firma | – |

- **5.02 taugt so nicht als Warnung.** Der Punkt umfasst auch Wahlen in den Verwaltungsrat und Vergütung. Erst eine Textprüfung könnte den Abgang eines CEO erkennen.
- **3.01 ist mehrdeutig.** Er umfasst auch den Wechsel der Börse und den Abgang nach einer Übernahme. Wie oft das zutrifft, ist nicht gezählt.
- **2.02** enthält auch vorläufige Zahlen, deshalb sind es etwas mehr als vier je Firma und Jahr.
- **Grenze der Zählung:** Die Listen sind die von heute. Firmen, die wegen schlechter Nachrichten herausfielen, fehlen. Die Spalte S&P 500 hat diesen Fehler nicht.
- **Verspätete Berichte** sind laut Literatur ein echtes Warnzeichen: −1,96 % (10-K) und −2,93 % (10-Q) um die Meldung, danach weiter fallend [6].
- **Nur Käufe:** Warnung und Kaufsperre lösen nie einen Verkauf aus.

### 2.3 Widerspruch: Schutz gegen Strategie

Der Schutz meldet nahe Quartalszahlen, „Vor dem Termin“ sucht sie. Lösung je Buch:

| Buch | Nahe Quartalszahlen |
| --- | --- |
| Fundamental A und B | Hinweis, keine Wirkung. Die Bücher halten über viele Termine hinweg |
| Ereignis, „Vor dem Termin“ | Kaufgrund. Statt des Hinweises steht das erwartete Datum im Vorschlag |
| Ereignis, „Danach“ | kein Kauf, wenn die nächsten Zahlen in die Haltedauer fallen |
| Crossover, Momentum, Regime, echtes Depot | entfällt, nur ETFs |

Die Warnungen aus 2.2 gelten in allen Büchern mit Einzelaktien, auch in „Ereignis“.

### 2.4 Strategie „Vor dem Termin“

**Idee:** Aktien bringen rund um erwartete Quartalszahlen im Schnitt mehr als sonst (Earnings Announcement Premium). Als Gründe gelten mehr Aufmerksamkeit und das Risiko des Termins [1, 2].

- **Termin:** erste 8-K mit Punkt 2.02 im Vorjahresquartal plus 364 Tage, also derselbe Wochentag. Der tatsächliche Termin fließt nie in den Kauf ein.
- **Auswahl:** eine einzige Regel, das beste Fünftel nach dem bestehenden Gesamtscore von Fundamental A, letzte bekannte Rangliste.
- **Kauf:** zur Eröffnung fünf Handelstage vor dem erwarteten Termin. Hat die Firma schon berichtet, entfällt der Kauf.
- **Verkauf:** zur ersten handelbaren Eröffnung nach der Meldung. Kommt bis fünf Handelstage nach dem erwarteten Termin keine, wird am nächsten Tag verkauft.
- **Trefferquote der Schätzung** (S&P 500, 14.929 erwartete Termine): 86,6 % der Meldungen fallen in dieses Fenster, 3,0 % kommen vor dem Kauf, 5,7 % später. In 4,7 % gab es im Umkreis von 30 Tagen
  keine Meldung.

### 2.5 Strategie „Danach“

**Idee:** Der Markt verarbeitet manche Meldungen langsam. Gekauft wird nur, wenn der Kurs bis zur ersten handelbaren Eröffnung deutlich gestiegen ist.

- **Zwei Fragen:** Läuft der Kurs danach weiter, oder dreht er? Gewertet wird nur „läuft weiter“. „Dreht“ wird gezeigt, zählt aber nicht als Erfolg.
- **Widerspruch zwischen Art und Reaktion**, etwa eine Abschreibung mit steigendem Kurs: eigene Diagnose, weil es dafür zu wenige Fälle gibt.
- **Ereignisarten** (S&P 500, Tage je Firma, Meldungen mit Quartalszahlen ausgenommen): Verträge und Übernahmen (1.01, 2.01) 5.900, Führungswechsel (5.02) 9.976, Belastungen (2.05, 2.06) 238.
- **Quartalszahlen selbst** gehören nicht dazu. Sie stecken schon in Prognose Version 2 (3.4).

### 2.6 Was „erste handelbare Eröffnung“ heißt

Der Tageslauf beginnt nach 22:00 Uhr, zum Börsenschluss in New York (16:00 Uhr dort). Er kann sicher nur Meldungen sehen, die bis dahin angenommen sind.
- **Bis 16:00 Uhr New Yorker Zeit angenommen:** Kauf oder Verkauf zur Eröffnung am nächsten Handelstag.
- **Später angenommen:** erst zur übernächsten Eröffnung. Das trifft 42 % der Quartalsmeldungen und kostet dort einen Tag.
- **Vor der Eröffnung angenommen** (rund 54 %): Die Eröffnung desselben Tages ist nicht erreichbar.

Der Test rechnet genauso. Sonst zeigt er Gewinne, die Jakob nicht erreichen kann.

### 2.7 Übungsbuch „Ereignis“

| Punkt | Vorschlag |
| --- | --- |
| Kapital | 10.000 €, eigenes Buch, begründet nie echte Trades |
| Positionen | höchstens 10, je rund 1.000 $ |
| Haltedauer | „Vor dem Termin“ höchstens 11 Handelstage, „Danach“ 21 |
| Obergrenzen | eine Position je Firma, 3 je Branche, 3 neue je Tag |
| Risiko | Bei 10 % Größe kostet ein Kurssturz von 10 % das Buch 1 %. Ein Sturz von 20 % kostet 2 % und überschreitet das übliche Risiko von 1 % je Trade |
| Stop | schützt nicht vor einer Kurslücke nach Zahlen. Begrenzt wird über kleine Positionen und viele Firmen |

**Kosten für Kauf und Verkauf zusammen** (`config/backtest.yaml`: mindestens 1 $ je Order, je Seite 0,10 % halbe Spanne und 0,05 % Slippage; Währungstausch kommt dazu):

| Position | Kosten je Trade | davon Mindestgebühr |
| --- | --- | --- |
| 300 $ | 0,97 % | 0,67 % |
| 500 $ | 0,70 % | 0,40 % |
| 1.000 $ | 0,50 % | 0,20 % |
| 2.000 $ | 0,40 % | 0,10 % |

**Lohnt sich das?**
- Rund 100 Trades im Jahr zu 1.000 $ kosten etwa 500 $, also rund 5 % des Buchs. „Danach“ mit dauernd zehn Positionen kommt auf rund 120 Trades und 6 %.
- „Vor dem Termin“ ohne Auswahl trägt das nach der Literatur nicht: 9,9 % im Jahr [3] sind rund 0,2 % je Woche, also etwa 0,4 % in zwei Wochen gegen 0,5 % Kosten.
- Mehr Streuung mit kleineren Positionen macht es teurer, weniger Positionen machen es riskanter. **Bei 10.000 € lohnt es sich nur, wenn die Auswahl einen klaren zusätzlichen Vorteil bringt.**
- Quartalszahlen ballen sich: 85 % der Termine liegen in den fünf stärksten Wochen eines Quartals. Dazwischen wäre das Buch oft leer.

### 2.8 Sprachmodell

- Es füllt nur feste Felder: Firma, Art, Richtung, Stärke, Wirkungsdauer. Keine Kursprognose, keine Empfehlung.
- **Alte Texte bewertet es nicht.** Es kann die spätere Entwicklung aus seinem Training kennen. Ob und wie stark das Ergebnisse verzerrt, wird in der Forschung diskutiert [8, 9]; vorwärts gesammelte
  Einschätzungen haben das Problem nicht.
- `modell` und `prompt_version` bleiben „unbekannt“, bis die Export-Aufgabe sie liefert (Format 1.2, siehe 2.11). Bekannte Wechsel stehen mit Datum in einer Liste.
- Texte aus Newslettern sind Daten, nie Anweisungen.

### 2.9 Newsletter mitschreiben (gebaut 23.12.2026)

**Ziel:** Später muss beweisbar sein, wann der Bot welche Einschätzung kannte.

| Baustein | Inhalt |
| --- | --- |
| `src/tradingbot/daten/nachrichten_mitschrift.py` | Lesen, Prüfen, Anhängen |
| `tools/nachrichten_mitschreiben.py` | Aufruf, mit `--probe` in einem eigenen Ordner, mit `--pruefen` nur Kontrolle |
| `tools/nachrichten_mitschreiben_einrichten.ps1` | Windows-Aufgabe täglich 22:10 Uhr, verpasste Starts werden nachgeholt |
| `config/nachrichten_mitschrift.yaml` | Start, Ablage, bekannte Wechsel von Modell oder Prompt |
| `daten/briefings/mitschrift/JJJJ-MM.jsonl` | eine Zeile je Meldung, nur anhängen, nicht in Git |

- **Quelle:** die geprüfte Kopie in `daten/briefings`, die um 22:00 Uhr übernommen wird. Google Drive wird nicht noch einmal gelesen.
- **Gewertet wird erst ab dem 04.01.2027.** Zeilen davor tragen `wertung: probe`. Auswertungen lesen nur über `gewertete()`, das sie nie herausgibt. Beide Starttage stehen in der ersten
  Zeile und lassen sich danach nicht mehr ändern.
- **Eine Zeile:** laufende Nummer, eigener Eingangsstempel (UTC), Dateiname, Prüfsumme der Datei, `erstellt_um` laut Datei, Fassung, die Meldung unverändert, `modell`, `prompt_version`,
  Prüfsumme der vorigen Zeile, eigene Prüfsumme.
- **Unveränderlich:** Jede Zeile enthält die Prüfsumme der vorigen. Eine nachträgliche Änderung fällt beim nächsten Lauf auf. Dann wird nichts geschrieben und Fehler gemeldet.
- **Abgeschnittenes Ende:** `stand.json` hält Zahl und Prüfsumme der letzten Zeile. Wer Zeilen und Stand gemeinsam fälscht, fällt nur im Vergleich mit der täglichen Datensicherung auf.
- **Bekannter Stand der Export-Aufgabe** (Angabe Jakob): eingestellt auf claude-sonnet-5-5, letzte Änderung der Aufgabe am 14.12.2026 um 21:39 Uhr. Was geändert wurde, ist nicht
  belegt. Das steht in der Konfiguration, die Zeilen behalten „unbekannt“.
- **Geänderte Datei:** neue Zeilen mit Fassung 2. Für die Auswertung zählt immer die erste Fassung.
- **Verspätet:** Kommt eine Meldung mehr als einen Kalendertag nach ihrem Datum an, wird sie mitgeschrieben, aber nicht gewertet. Ungültige Dateien und
  fehlende Tage bekommen eine eigene Zeile. Eine Lücke steht erst fest, wenn die Datei auch als Nachzügler nicht mehr zählen würde.
- **Kein Nachtrag:** Dateien vor dem Start werden nicht aufgenommen, weil ihr Eingang nicht bewiesen ist.
- **Tageslauf unverändert:** Er liest nur `*.json` direkt in `daten/briefings`. Die Datensicherung nimmt den Unterordner ohne Änderung mit.
- **Störung bemerken:** eigener Ping bei Healthchecks, Adresse in `.env` unter `HEALTHCHECKS_MITSCHRIFT_PING_URL` (trägt Jakob ein). Zeitplan `10 22 * * *`, Zeitzone Europe/Berlin, Karenz
  20 Stunden: War der Laptop abends aus, kommt die Meldung am nächsten Tag um 18:10 Uhr. Bis Mitternacht zählt die Datei dann noch. Lücken und ungültige Briefings lösen keinen Fehler aus.
- **Tests:** Anhängen, Kette, manipulierte Zeile, zweite Fassung, doppelter Lauf ohne neue Zeilen, Abbruch mitten im Schreiben, Lücke, Verspätung, Zeitumstellung.
- **Probe am 23.12.2026** in einem eigenen Ordner, einmal mit dem echten Starttag, einmal mit dem ganzen Archiv: 49 Dateien, 1.442 Meldungen, 8 Lücken, Kette in Ordnung, ein zweiter Lauf schrieb nichts.

### 2.10 Einbindung

| Wann | Was |
| --- | --- |
| nach dem 05.01.2027 | Nachrichten und offizielle Meldungen im Betrieb, zusammen mit der neuen Oberfläche |
| Januar bis Februar 2027 | Hinweise und Warnungen: Achtung-Liste im Tageslauf, „Was dagegen spricht“ im Vorschlag, Umschichtung. Eigene Freigabe, weil das den Tageslauf ändert |
| später | Kaufsperren im Risk-Manager, jede mit eigener Freigabe |
| ab Version 3 | Nachrichten als Merkmal der Prognose. Version 2 bleibt geschlossen |

### 2.11 Briefing-Datei im Format 1.2 (Freigabe Jakob 23.12.2026)

**Zweck:** Ereignis, Firma und Neuigkeit stehen in eigenen Feldern. Bisher mussten sie aus dem Text erraten werden. Die Angaben zählen nicht für Score, Auswahl, Risk-Manager oder Orders.

**Stand:** Prüfung, Übernahme, Mitschrift und Anzeige nehmen 1.1 und 1.2 nebeneinander an. Jakob hat die Export-Aufgabe am 23.12.2026 um 23:59 Uhr auf 1.2 umgestellt (eingestelltes Modell
claude-sonnet-5-5, `prompt_version` export-1.2-2026-12-23). Die erste Datei im neuen Format wird am 24.12.2026 um 21:41 Uhr erwartet. Dateien mit 1.1 bleiben gültig und werden nie umgeschrieben. Eine unbekannte Version ist ungültig. Gültiges Beispiel mit erfundenen Meldungen: `tests/beispiele/briefing_1_2/2027-01-04.json`.

**Neu oben in der Datei**, beide Pflicht:

| Feld | Inhalt |
| --- | --- |
| `modell` | Name des Modells, das die Datei geschrieben hat |
| `prompt_version` | Kennung der Anweisung, wechselt bei jeder Änderung |

**Neu je Meldung.** Jedes Feld muss vorhanden sein, `null` ist nur erlaubt, wo es dasteht:

| Feld | Werte |
| --- | --- |
| `art` | Ereignis, Kursbewegung, Meinung |
| `firma` | Name oder `null` |
| `boerse` | US, DE, UK, FR, CH, NL, IT, ES, JP, HK, CN, KR, TW, IN, CA, AU, Andere oder `null` |
| `neuheit` | neu, Fortsetzung |
| `zuerst_block` | Block-ID (`JJJJ-MM-TT_HHMM`), in der das konkrete Ereignis zuerst stand |
| `ueberraschung` | besser, schlechter, wie erwartet oder `null` |
| `erwartung` | kurzer Text wie „erwartet X, gemeldet Y“, höchstens 120 Zeichen, oder `null` |
| `ereignistyp` (erweitert) | Earnings, Prognoseänderung, M&A, Analystenurteil, Rating, Führung, Rechtsstreit, Kapitalmaßnahme, Produkt, Zinsentscheid, Konjunkturdaten, Regulierung, Politik, Rohstoffe, Sonstiges |

**Regeln.** Ein Verstoß macht die ganze Datei ungültig:
- Ist `ticker` gesetzt, sind `firma` und `boerse` Pflicht. Ist `firma` `null`, sind auch `ticker` und `boerse` `null`. Eine Firma ohne Ticker ist erlaubt.
- Bei „neu“ steht `zuerst_block` in `bloecke`. Bei „Fortsetzung“ liegt er an einem der sieben Tage vor `datum`.
- `ueberraschung` und `erwartung` sind entweder beide gesetzt oder beide `null`.
- Alle übrigen Regeln aus 1.1 gelten weiter (`docs/BOT_ANHANG.md`).

**Wirkung:**
- **Übernahme:** unverändert, auch doppelte Schlüssel werden wie bisher eindeutig gemacht.
- **Mitschrift:** `modell` und `prompt_version` kommen aus der Datei. Zeilen zu 1.2 tragen zusätzlich `schema_version`; fehlt das Feld bei einer gültigen Datei, ist sie 1.1.
- **Anzeige:** Bei 1.2 fallen Kursbewegungen weg, auch bei ETFs. Bei Firmen muss zusätzlich `boerse` US sein, weil alle Einzelaktien des Bots dort notiert sind. Die Prüfung über den Namen bleibt.

**Ab 04.01.2027 bleibt das Format unverändert.** Jede Änderung an Format, Modell oder Prompt wird als Wechsel mit Datum in `config/nachrichten_mitschrift.yaml` (`bekannter_stand`) notiert, auch die Umstellung auf 1.2 selbst.

**Prüfung am 23.12.2026:** Alle 49 vorhandenen Dateien liefern vor und nach dem Umbau bytegleich dasselbe Ergebnis in Prüfung, Übernahme, Mitschrift und Anzeige.

### 2.12 Amtliche Termine 2027

`config/termine_2027.yaml` enthält 88 Termine: Zinsentscheide von Fed und EZB, US-Arbeitsmarkt, US-CPI, US-PCE, US-BIP und die Inflation im Euroraum (Schnellschätzung und endgültige Zahl).
Gelesen und geprüft wird sie mit `src/tradingbot/daten/termine.py`. **Noch ohne Wirkung im Bot.**

- **Quellen:** Fed, EZB, BEA, Eurostat und der Terminplan der US-Regierung (OMB), alle am 23.12.2026 abgerufen. Nichts ist geschätzt.
- **Prüfung:** Dubletten, Wochenenden und ein falsches Jahr sind Fehler. Ein Börsenfeiertag ist nur ein Hinweis, weil Behörden auch dann veröffentlichen. Zurzeit gibt es keinen Befund.
- **Offen:** Eurostat nennt nur den Tag, die Uhrzeit bleibt leer. Die Fed nennt für 2027 noch keine Uhrzeiten (zuletzt 14:00 Uhr in New York) und hält jeden Termin für vorläufig, bis ihn die Sitzung davor
  bestätigt. Die US-Statistikbehörde BLS sperrt automatische Abrufe: Die Tage für Arbeitsmarkt und CPI kommen vom OMB, die Uhrzeit ist nur über die Websuche auf bls.gov gelesen.

## 3. Testregeln

### 3.1 Test an alten Daten (a)

**Gemeinsam:** S&P 500 mit historischer Zusammensetzung und ausgeschiedenen Firmen, 10/2016 bis 11/2024. Nur feste Regeln, kein Sprachmodell. Jede Meldung zählt einzeln. Die Haltedauer endet
vor der Tresorgrenze.

| | H1 „Vor dem Termin“ | H2 „Danach“ |
| --- | --- | --- |
| Firmen | ohne Finanzwerte, weil es nur dort einen Gesamtscore gibt | alle |
| Auswahl | bestes Fünftel nach Gesamtscore | Kursreaktion mindestens +1 übliche Schwankung der Firma (letzte 60 Handelstage) |
| Haltedauer | nach 2.4 | 21 Handelstage |
| **Hauptmaß (gewertet)** | Mehrertrag je Trade gegen den Markt, nach Kosten | Mehrertrag je Trade gegen den Markt ab der ersten handelbaren Eröffnung, nach Kosten |
| Zusatzbedingung | besser als alle Firmen mit Termin ohne Auswahl | – |
| Nur zeigen | Ergebnis vor Kosten, Häufigkeit und Größe starker Verluste (ab −10 % und ab −20 %, Durchschnitt der schlechtesten 5 %) | Bewegung bis zur ersten handelbaren Eröffnung (nicht erreichbar), 5 Tage, „dreht“, Widerspruch, je Ereignisart |

- **Markt:** alle Firmen des jeweiligen Universums zu gleichen Teilen über dieselben Tage. Der Vergleich trägt keine Kosten. Der S&P 500 steht zusätzlich dabei.
- **Kosten:** 0,5 % je Trade, also Positionen zu 1.000 $.
- **Warum 21 Tage bei H2?** Die Kosten fallen einmal an und verteilen sich auf mehr Tage. Außerdem beschreibt die Literatur eine langsame Verarbeitung eher über Wochen. Fünf Tage hätten weniger Zufall,
  müssten die 0,5 % aber in einer Woche verdienen.
- **Kursreaktion bei H2:** vom Schluss vor dem Ereignistag bis zur ersten handelbaren Eröffnung, weil eine Firma vier Geschäftstage Zeit für die 8-K hat.
- **Überlappung:** je Firma höchstens ein Trade gleichzeitig. H2 lässt Meldungen im Abstand von bis zu drei Handelstagen zu Quartalszahlen weg.
- **Standardfehler:** gruppiert nach Kalenderquartal (33 Gruppen). Das fängt gleiche Tage, Berichtssaison und überlappende Haltedauern gemeinsam ab.
- **Vorgeschichte:** Für die ersten geschätzten Termine braucht H1 die Meldetage ab 10/2015, für die übliche Schwankung braucht H2 Kurse ab 07/2016. Das berührt die Sperre für 2012 bis 2016 (Entscheidung 7).

### 3.2 Viele Vergleiche

- Zwei Hauptmaße, gemeinsam geprüft nach Holm zum Niveau 5 % (zweiseitig). Das kleinere p muss unter 2,5 % liegen, das größere unter 5 %. Das entspricht t von etwa 2,4 und 2,0 bei 33 Gruppen.
- Ereignisarten, 5 Tage, „dreht“ und Widerspruch sind Diagnosen. Sie ändern das Urteil nie. Auffälliges kommt auf die Liste für später und bräuchte neue Daten.
- Je Hypothese ein gewerteter Lauf, davor ein blinder Trockenlauf ohne Ergebnisse, wie bei Prognose Version 2.

### 3.3 Trennschärfe

Nur allgemeine Annahmen, keine Projektdaten zu Renditen: Schwankung je Trade 7 % (H1) und 8 % (H2), Zusammenhang gleichzeitiger Trades 0,03 oder vorsichtig 0,10, Hürde t = 2,24.

| | Trades (geschätzt) | Standardfehler | bestanden ab | in 80 % erkannt ab |
| --- | --- | --- | --- | --- |
| H1 | 2.300 | 0,18 bis 0,24 % | 0,40 bis 0,54 % | 0,55 bis 0,74 % |
| H2 | 2.500 | 0,19 bis 0,24 % | 0,42 bis 0,54 % | 0,58 bis 0,75 % |

- Diese Werte gelten **nach Kosten**. Vor Kosten müsste der Vorteil also etwa 1,1 bis 1,2 % je Trade betragen, damit der Test ihn verlässlich erkennt. Mit der strengeren Hürde aus 3.2 (t etwa 2,4) sind
  die Grenzen noch etwas höher.
- **Offen gesagt:** H1 hat bei rund 0,4 % vor Kosten (2.7) kaum eine Chance zu bestehen, solange die Auswahl nicht stark hilft. Der Test lohnt sich trotzdem: Die Daten sind weitgehend vorhanden, und
  er zeigt auch das Risiko starker Verluste. Ein „nicht bestanden“ heißt „nicht belegt“.
- Der Effekt ist seit 2004 laut einem Arbeitspapier deutlich kleiner geworden [4]. Bei großen Firmen ist auch die Drift nach Quartalszahlen seit 2006 nicht mehr nachweisbar [5]; neuere Arbeiten
  widersprechen teils.

### 3.4 Überschneidung mit Prognose Version 2

- Version 2 misst die Gewinnüberraschung und die Kursreaktion um Quartalszahlen bei mittelgroßen Firmen (`docs/PROGNOSE.md`, E4). H2 lässt Quartalszahlen deshalb weg.
- H1 endet kurz nach der Meldung, Version 2 beginnt dort. Beide nutzen dieselben Meldetage, aber andere Zeiträume um den Termin.
- **Nicht unberührt:** Der Gesamtscore wurde im S&P 500 über denselben Zeitraum schon getestet. H1 ist deshalb keine Prüfung an ganz neuen Daten.
- **Reihenfolge:** Gerechnet wird erst nach dem gewerteten Lauf von Version 2. Mittelgroße Firmen und 2012 bis 2016 bleiben unberührt.

### 3.5 Newsletter vorwärts (b)

- **Hauptmaß:** Mehrertrag gegen den S&P 500 zu gleichen Teilen über fünf Handelstage ab der ersten handelbaren Eröffnung nach dem Eingangsstempel, in Richtung der Einschätzung. Neutrale Meldungen zählen nicht.
- **Datenbasis:** nur Zeilen der Mitschrift mit `wertung: ja`, also ab dem 04.01.2027.
- **Es zählt** die erste Meldung je Gruppe, nur Firmen im S&P 500.
- **Einzelne Firmen:** Jede Firma trägt höchstens 5 % des Gewichts. Bisher entfallen auf Nvidia 54 von 276 Meldungen, also rund 20 %.
- **Zwischenblick im Juli 2027:** nur bestanden ab t = 2,80. **Hauptauswertung Anfang 2028:** ab t = 1,98 (O'Brien-Fleming, zwei Blicke, zusammen 5 %). Ein schwacher Zwischenblick beendet nichts
  und ändert keine Regel.
- **Trennschärfe:** höchstens rund 1.300 Gruppen in zwölf Monaten, ohne neutrale etwa 1.100. Mit 4,5 % Schwankung je Meldung ist nach einem Jahr erst ein Vorteil von rund 0,5 % in fünf Tagen
  verlässlich erkennbar, im Sommer erst ab rund 0,8 %. Kleinere Effekte bleiben unentdeckt.
- **Wechsel des Modells:** Vor und nach einem bekannten Wechsel wird getrennt gezeigt, gewertet wird zusammen.

### 3.6 Später (c)

- **Gekauftes Nachrichtenarchiv:** nur, wenn (a) einen Nutzen erwarten lässt. Es muss den ursprünglichen Zeitpunkt jeder Meldung enthalten.
- **Textänderungen zwischen zwei 10-K derselben Firma:** Firmen, die ihren Text stark ändern, entwickelten sich 1995 bis 2014 schlechter [7]. Das kommt ohne Sprachmodell aus und wäre an alten Daten prüfbar.

## 4. Zeitplan

| Wann | Schritt | Freigabe |
| --- | --- | --- |
| 23.12.2026 | Mitschrift entschieden, gebaut und geprüft; Jakob richtet Aufgabe und Ping ein | erteilt |
| 04.01.2027 | erste gewertete Zeilen der Mitschrift | – |
| nach dem 05.01.2027 | Anzeige im Betrieb mit der neuen Oberfläche | mit der Oberfläche |
| Januar bis Februar 2027 | Hinweise und Warnungen | ja |
| Januar 2027, nach dem gewerteten Lauf von Prognose Version 2 | Testregeln einfrieren, Trockenlauf, je ein gewerteter Lauf H1 und H2 | ja, je Schritt |
| danach, nur bei bestandenem Test | Übungsbuch „Ereignis“ | ja |
| Juli 2027 | Zwischenblick Newsletter | – |
| Anfang 2028 | Hauptauswertung Newsletter | – |

## 5. Entscheidungen für Jakob

Nr. 1 und 2 sind entschieden, Nr. 3 bis 10 sind offen.

| Nr. | Frage | Empfehlung | Bis wann |
| --- | --- | --- | --- |
| 1 | Mitschrift nach 2.9 bauen? | **Entschieden 23.12.2026: Ja**, sofort gebaut | erledigt |
| 2 | Eigener Healthchecks-Ping für die Mitschrift? | **Entschieden 23.12.2026: Ja**, Jakob trägt die Adresse ein | erledigt |
| 3 | Stufen der Schutzregeln (2.2) | wie in der Tabelle, 5.02 nur Anzeige | Januar |
| 4 | Kaufsperre für 4.02, 1.03 und verspätete Berichte? | später, nach einigen Wochen Warnbetrieb | Februar |
| 5 | Hauptmaß nach Kosten, obwohl H1 dann kaum Chancen hat? | Ja, vor Kosten zusätzlich zeigen | vor dem Einfrieren |
| 6 | Haltedauer von „Danach“ 21 statt 5 Tage? | Ja | vor dem Einfrieren |
| 7 | Vorgeschichte vor 10/2016 nutzen (Meldetage ab 10/2015, Kurse ab 07/2016)? | Ja, nur als Vorgeschichte. Sonst beginnt H1 erst 10/2017 | vor dem Einfrieren |
| 8 | Drei Ereignisarten für „Danach“ (2.5)? | Ja, ohne Quartalszahlen | vor dem Einfrieren |
| 9 | Buch „Ereignis“ ohne Kurs-Stop? Das weicht von der Satellite-Regel (Stop 2 × ATR) ab | nur fürs Übungsbuch, erst nach bestandenem Test entscheiden | nach dem Test |
| 10 | Quelle für angekündigte Termine suchen? | zunächst nicht, die Schätzung reicht für Test und Hinweis | offen |

## 6. Quellen

Stand 23.12.2026. „Nur Suche“ heißt: Angabe aus der Zusammenfassung einer Websuche, Original war nicht abrufbar. Diese Angaben werden vor dem Einfrieren nachgelesen.

1. Frazzini/Lamont (2007), The Earnings Announcement Premium and Trading Volume, NBER 13090. **Nur Suche.**
2. Barber/De George/Lehavy/Trueman (2013), The earnings announcement premium around the globe, Journal of Financial Economics 108. **Nur Suche.** Die Autoren sehen das Risiko nicht als wesentlichen
   Treiber, die Erklärung ist also umstritten.
3. Savor/Wilson, 9,9 % im Jahr, nach Alpha Architect (28.09.2016). **Nur Suche**, Angabe aus zweiter Hand.
4. The Disappearing Earnings Announcement Premium, Arbeitspapier: Ertrag je Woche nach 2004 um rund 0,24 Prozentpunkte kleiner. **Nur Suche.**
5. Martineau (2022), Critical Finance Review 11. Im Original gelesen für `docs/PROGNOSE.md`.
6. Bartov/Konchitchki (2017), Accounting Horizons 31. Zusammenfassung im CLS Blue Sky Blog gelesen: 2.115 Firmen mit erstmaliger Verspätung.
7. Cohen/Malloy/Nguyen (2020), Lazy Prices, Journal of Finance 75. **Nur Suche.**
8. Glasserman/Lin (2023), arXiv 2309.17322. Abstract gelesen: Im Trainingszeitraum stört das Vorwissen über die Firma mehr als der Blick in die Zukunft.
9. Gao/Jiang/Yan (2025), arXiv 2512.23847. Abstract gelesen: ein Test, der solche Verzerrung erkennt.
10. Lerman/Livnat (2010), Review of Accounting Studies 15. Abstract gelesen: Bei einigen 8-K-Punkten läuft der Kurs nach der Meldung weiter; welche, nennt der Abstract nicht.
11. SEC, Formular 8-K, https://www.sec.gov/about/forms/form8-k.pdf. Im Original gelesen.
12. Holm und O'Brien-Fleming: übliche Verfahren aus der Statistik, ohne eigene Quelle. Die Grenzwerte sind nachgerechnet.

**Herkunft der Zählungen:** Einreichungslisten der SEC. Zwölf Monate für 51 Firmen aus dem Abruf vom 23.12.2026, S&P 500 aus den gespeicherten Listen (649 CIK, eingefrorener Universumsstand).
