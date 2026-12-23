# Abspaltungen – Festlegungen und Plan (Jakob 07.12.2026)

Plan von Jakob am 07.12.2026 freigegeben, Annahmen 1–9 wie vorgeschlagen, mit zwei Ergänzungen (Annahme 2 als dauerhafte
Abweichung in `docs/BETRIEB.md`; S2 zählt zusätzlich die Tage −3 % bis −5 %). Festgehalten in S0, **vor** jedem Lauf und
jeder Änderung am Code. Grenzen und Kriterien werden nach einem Lauf nicht geändert; Verfehlungen bleiben stehen.

Der Betriebsteil muss vor dem Quartalsstichtag **04.01.2027** fertig sein.

## 1. Ausgangslage (Bestandsaufnahme 07.12.2026)

**Schon vorhanden:**
- **A4 (13.11.2026):** Abspaltungen werden im Betrieb gebucht (`betrieb/kapitalmassnahmen._buchen_abspaltung`,
  `tests/betrieb/test_kapitalmassnahmen_a4.py`, `docs/BETRIEB.md`, Abschnitt „Abspaltung buchen“): Flex-Beleg (SO),
  Bestätigung in der Oberfläche, Mutter-Stück unverändert, Tochter = floor(Stück × r) mit Spitzen nach größtem Rest,
  Einstand nach Schlusskursen am ersten gemeinsamen Handelstag, Form 8937, Stopp wie A3, Tochter ohne Conid gesperrt.
  Ein echter Beleg kam bisher nicht vor (Journal-Tabelle `kapitalmassnahmen` leer).
- **Befund 13.11.2026 (Yahoo führt Abspaltungen als „Split“):** im Marktwert behoben durch die Datenkorrektur Marktwert
  Teil b (K(d, T), Abspaltung s = 1, `config/kapitalmassnahmen_historie.yaml`), im Backtest zusätzlich durch Marktwerte
  aus Rohkursen (c3); Index-Nachbau mit `marktwert_korrektur=True` (Gegenprobe Lauf 5 bestanden); EQ_OFFER Weg B mit
  denselben Ereignissen (Befund 13); Tiingo-Reihen in c1 und c3 8b geprüft (außer CSC 2015, korrigiert, keine
  Abspaltung belegt). Im Betrieb wirkt die Korrektur ab 04.01.2027; am 07.12.2026 ist der Korrekturfaktor bei allen 397
  bewerteten Firmen 1,0.
- **Noch lesende Stellen ohne Unterscheidung** (zur Kenntnis, kein Handlungsbedarf): `engines/fundamental/aktuell.py`
  (`marktwert_alt_usd`, nur bis 03.01.2027 wirksam), `tools/auswertung_scores.py` (nur ohne `--marktwert-korrektur`),
  `daten/pruefung.py` (Sprungprüfung lässt Ereignistage aus), Diagnosewerkzeuge `pruefe_boersenwerte.py`,
  `rechenweg_10k.py`, `betrieb/kapitalmassnahmen.py` (`kennzahlen_passend`, nur Splits).

**Lücken:**
- **L1:** Ein Flex-Beleg SO fließt nicht in den Marktwert (`kapitalmassnahmen_historie.ereignisse_mit_flex` übernimmt nur
  Splits). Bis zum nächsten Periodenbericht bliebe das Ereignis „ungeklärt“ und würde wie ein Split gerechnet.
- **L2:** Yahoo führt Abspaltungen uneinheitlich: APTV 01.04.2026 (Versigent) ohne Ereignis, Tagesrendite −10,6 %;
  HON 29.06.2026 mit Faktor 0,9535 bei −6,5 %.
  *Richtigstellung S1 (07.12.2026):* HON ist kein Datenfehler. Am 29.06.2026 fielen Reverse-Split 1:2 und
  Abspaltung Honeywell Aerospace (1 HONA je 2 HON) zusammen; der Faktor 0,9535 passt dazu (Bericht S1). Für L2 bleibt
  das APTV-Muster (Abspaltung ohne Ereignis).
- **L3:** Betriebs-Ereignisse ab 2025 ohne geprüfte Einordnung: CVNA 08.05.2026 (5), HON 29.06.2026 (0,9535), MNST
  11.08.2026 (2), CTVA 01.10.2026 (6,665); IP (DS Smith, Verteilung 07.12.2026) sobald Yahoo das Ereignis führt.
- **L4:** Yahoo-Reihen bis 2024 wurden nie auf Abspaltungen ohne Ereignis geprüft (c1 prüfte nur Tiingo-Reihen).

## 2. Festlegungen (Annahmen 1–9, Jakob 07.12.2026)

1. **A4 bleibt;** der Plan schließt nur die Lücken L1–L4.
2. **Tochter in Backtest und Betrieb verschieden:** Im Backtest ist die Tochter über den Yahoo-Faktor stillschweigend in
   die Mutter reinvestiert (ohne Kosten); im Betrieb hält ein Fundamental-Buch sie bis zum nächsten Quartalsstichtag.
   **Dauerhafte Abweichung** für die Messung „Paper gegen Backtest“ (`docs/BETRIEB.md`, Abschnitt „Abweichungen zum
   Backtest“).
3. **Kriterien S2 (Yahoo-Reihen bis 2024):**
   - Kandidat: Tagesrendite ≤ −5 % in der Yahoo-Reihe, am Tag kein Ereignis in der Spalte `split`, und im Fenster
     ±10 Handelstage ein 8-K der Firma oder ein Form 10 (10-12B/10-12G) mit „spin-off“, „spinoff“ oder „distribution“.
   - Gezählt werden nur Tage mit Bestand in Backtest A (c3-Basis `20261202T105807_fundamental_schatten_c3`) oder mit
     Gewicht im Index-Nachbau; Zeitraum der jeweiligen Messung, Daten bis 31.12.2024 (Tresorgrenze).
   - Wirkungsschwelle wie c1: < 0,05 Pp. (Backtest A und Index-Nachbau, annualisiert), Rechnung wie in c1 (Kandidatentag
     als vollständiger Scheinverlust neutralisiert).
   - **Zusätzlich nur gezählt** (Jakob 07.12.2026): Tage mit −3 % bis −5 % und Abspaltungs-8-K im Fenster; keine Prüfung
     im Einzelnen, keine Korrektur.
   - Liste an Jakob; korrigiert wird nur ein belegter Fall (8-K/Pressemitteilung nennt die Abspaltung des Titels selbst).
4. **Ungeklärtes Ereignis am Quartalsstichtag:** Der Titel bleibt bewertet wie bisher (Kursfaktor bleibt, Meldung
   „Marktwert mit ungeklärter Kapitalmaßnahme“). In S8 ordnet Jakob alle Fälle unter den Top 40 von A und B vor dem
   04.01.2027 ein.
5. **Erwartete Abspaltung ohne Flex-Beleg:** Hat die Vorwarnung (S5) für einen gehaltenen Titel eine Abspaltung angekündigt
   und liegt 3 Xetra-Handelstage nach dem Ex-Tag kein Flex-Beleg SO vor, stoppt das Buch mit Meldung. Danach entscheidet
   Jakob (Ablehnen und Quittieren); der Scheinverlust bleibt dokumentiert. Werte von Hand gibt es nicht.
6. **Kursreihe der Mutter:** keine Bereinigung im Betrieb, nur Meldung bei fehlendem oder unplausiblem Yahoo-Ereignis
   (Buchwert und Marktwert hängen am Schlusskurs; in der VaR ein Ausreißertag).
7. **Steuer nur vermerken:** Steuerhinweis „zu prüfen“ besteht; zusätzlich Vermerk, wenn die Mutter die Verteilung in den
   USA als steuerpflichtig führt (z. B. IP/DS Smith), weil dann die Voraussetzungen von § 20 Abs. 4a Satz 7 EStG fraglich
   sind. Ruht bis Echtgeld.
8. **Reihenfolge:** Betriebsteil verbindlich vor dem 04.01.2027; der Backtest-Teil (S2/S3) darf bei Treffern danach fertig
   werden (keine Wirkung auf den Betrieb).
9. **Tresor:** Kurse von CMCSA/VSNT 2026 und die Ereignisse aus S1 sind Betriebswissen nach der Tresorgrenze, Eintrag in
   `docs/TRESOR_BEKANNT.md`; sie gehen in keinen Backtest ein.

## 3. Schritte (je ein Commit, einzeln abnehmbar)

| Schritt | Sitzung | Inhalt | Abnahme |
| --- | --- | --- | --- |
| S0 | Mo 07.12.2026 | Diese Festlegungen; Richtigstellung des „offenen Nebenbefunds“ in `CLAUDE.md` und `docs/FUNDAMENTAL.md`; Abweichung 2 in `docs/BETRIEB.md` | Text |
| S1 | Di 08.12.2026 | L3: Werkzeug (nur lesend) listet Betriebs-Ereignisse ab 2025 ohne geprüfte Einordnung mit SEC-Verhältnis und 8-K-Fundstelle; Jakob ordnet ein; Einträge mit `geprueft: true` und Quelle; TRESOR_BEKANNT | Jakobs Einordnung je Fall |
| S4 | Mi 09.12.2026 | L1: Flex-Beleg SO (erkannt oder gebucht) als Abspaltung (s = 1) in `ereignisse_mit_flex`; Tests; Handrechnung Marktwert CMCSA am 15.01.2026 (Deckblatt 10-Q Okt. 2025: alt C·A·1,067, neu C·A) mit Historie-Eintrag und mit Flex-Beleg | Handrechnung, `bewertung_vergleich.py` versiegelt |
| S5 + S6 | Do 10.12.2026 | S5: Vorwarnung Abspaltung (Teil von A5): wöchentlicher SEC-Abruf (Form 10-12B/10-12G der Tochter, 8-K der Mutter) für Bestand und Top 40, Meldung im Tageslauf; Regel 5. S6: Meldung „Kursreihe der Mutter ohne oder mit unplausiblem Yahoo-Ereignis“ nach gebuchter Abspaltung (APTV-/HON-Muster) | Tests (IP-Fall) |
| S7 | Fr 11.12.2026 (erledigt 08.12.2026) | Abnahme A4: Handrechnung CMCSA/VSNT (22 Stück, 1 VSNT je 25 CMCSA, Schlusskurse 05.01.2026, nachgestellter Flex-Beleg) gegen den Code; Probe auf einer Journal-Kopie ohne Fenster; versiegelter Vergleich, Quittungen nur wo einzeln erklärt | Handrechnung = Code |
| S2/S3 | KW 51 (14.–18.12.2026) | S2: Suche nach Festlegung 3, Bericht, Liste an Jakob, nichts korrigiert. S3 nur bei belegten Treffern mit Wirkung: Datenkorrektur (keine neue Variante), Vergleichslauf gegen die c3-Basis, Bericht, `daten/fundamental/varianten.csv` | Liste; Vergleich |
| S8 | 21. und 23.12.2026 (ursprünglich 28.–30.12.) | Vorlauf für den 04.01.2027. **Erledigt 21.12.2026:** S8a Gegenprobe der Ex-Tage (inkl. 16 Stufe-2-Firmen und USB, Abschnitt 6), S8b Korrekturschicht (Abschnitt 7), G1 vorläufiger Anspruch (Abschnitt 8). **Rest am 23.12.2026:** S5 einmal scharf, Liste ungeklärter Ereignisse der Top 40 (Festlegung 4), CTVA, IP; dazu die S5-Universum-Erweiterung (Abschnitt 9) | Liste leer oder eingeordnet |

## 4. Akut (Stand 07.12.2026, Websuche, kein Nachweis)

Für Bestand A (20 Titel), Bestand B (18) und die Top 30 von A und B keine angekündigte Abspaltung bis Ende Januar 2027
gefunden. In der Nähe: IP/DS Smith (0,36 ADS je IP-Aktie, Verteilung 07.12.2026; IP durch den Filter ausgeschlossen,
nicht im Buch); KBR/Trinzic (Ziel 04.01.2027, kein S&P-500-Mitglied); ETN, GPC, FLEX mit Ziel Q1 2027 (wichtig für den
Stichtag 01.04.2027). Systematisch prüft S5.

**IBKR Paper:** Für Live-Konten behandelt IBKR Abspaltungen als Pflichtmaßnahme (Verarbeitung am Stichtag bzw. bei
Eingang der Aktien; bei Record Date vor dem Ex-Tag Lieferung erst am Ex-Tag). Ob das Paper-Konto ebenso verarbeitet, ist
nicht belegt; deshalb Festlegung 5.

## 5. Stand

- **S1 (07.12.2026):** Werkzeug `tools/abspaltungen_betrieb_einordnen.py` (nur lesend, Probe-Schicht
  `daten/betrieb/probe/abspaltungen_s1`), Bericht `docs/berichte/2026-12-07_abspaltungen_betrieb_einordnung.md`:
  27 Ereignisse ab 2025 ohne geprüfte Einordnung, Vorschlag je Fall mit Beleg. Liste an Jakob; Einträge mit
  `geprueft: true` erst nach seiner Einordnung (eigener Commit).
- **S1, Einordnung (Jakob 07.12.2026, ae7c1ca):** alle 27 wie vorgeschlagen, `geprueft: true` mit Quelle. Vermerke: CTVA
  01.10.2026 (Yahoo-Faktor 6,665 gegen Nachrechnung 6,43, ca. 3,6 %; beim nächsten Periodenbericht prüfen, in S8 vor dem
  04.01.2027 erneut ansehen); IBKR 18.06.2025 Beleg nur SEC-Aktienzahl. IP 07.12.2026 in S8.
- **S4 (07.12.2026, L1 geschlossen):** `kapitalmassnahmen.flex_abspaltungen_je_symbol` (SO-Belege erkannt, bestätigt oder
  gebucht, nicht abgelehnt, je Yahoo-Symbol der Mutter) → Tageslauf → `bewertung_am(abspaltungen_flex=…)` →
  `ereignisse_mit_flex`: Ereignis der Kursreihe bis 3 Handelstage um den Flex-Stichtag als Abspaltung mit s = 1. Ohne
  Yahoo-Ereignis nichts (APTV-Muster, S6); eine geprüfte Einordnung der Liste bleibt (HON kombiniert); Flex-Split und
  Flex-Abspaltung am selben Tag: kombiniert ohne Faktor, ungeklärt (Festlegung 4). Meldung im Tageslauf.
  Handrechnung CMCSA am 15.01.2026: keine Deckblatt-Zahl nach 2010 (Klassen A/B), deshalb Ersatz = gewichtete
  Basic-Zahl Q3 2025, 3.679.000.000 (10-Q, filed 30.10.2025); C = 28,35 USD, f = 1,067 am 05.01.2026.
  Alt C·A·f = 111.287.728.047 USD, neu C·A = 104.299.651.403 USD; der Code ergibt mit Historie-Eintrag, nur mit
  Flex-Beleg (Stichtag 02.01. oder 05.01.) und mit Liste ohne den Eintrag plus Flex jeweils C·A (K = 1/1,067), ohne beides
  C·A·f mit Meldung „ungeklärt“. Versiegelter Vergleich: mit der Liste vor ae7c1ca identisch (nur CLX quittiert); mit
  der heutigen Liste zusätzlich HON geändert (`marktwert_neu_usd`, `marktwert_grund_neu`): Folge der Einordnung
  kombiniert 0,5, nicht von S4. Marktwert am 18.11. gleich (Deckblatt nach dem Ereignis), aber der Streubesitz von vor
  dem 29.06.2026 wird jetzt mit K = 0,5/0,9535 fortgeschrieben, die Plausibilitätsprüfung (vorher „Streubesitz 187 %“)
  besteht. Quittiert von Jakob 07.12.2026 (config/betrieb.yaml); versiegelter Vergleich danach identisch mit 2 Quittungen.
- **S5 + S6 (07.12.2026):** `betrieb/abspaltung_vorwarnung.py`.
  - *Ziele:* Der Tageslauf legt Bestand aller Bücher und Top 40 von A und B mit CIK und Namen ab
    (`daten/betrieb/abspaltung/ziele.json`; je Rangliste ohne neue Bewertung bleiben die Top 40 vom letzten Mal, siehe Abschnitt 13).
  - *Abruf im SEC-Lauf* (`tools/sec_aktualisieren.py`, nach der Aktualisierung, Fehler nur gemeldet): 8-K der Ziele
    (Hauptdokument, EX-99.x) mit Abspaltungsbezug **und** Ankündigung in der Nähe (record date, distribution date,
    expected to, intends to, will distribute/complete/…, Form 10, registration statement; Rückblicke in Quartalsberichten
    zählen nicht); Form 10-12B/10-12G (auch /A) aus der täglichen Formularliste, Mutter als ganze Wörter nahe spin-off,
    separation oder „distribution of … shares“. Fenster ab letztem Abruf − 3 Tage, höchstens 60 Tage, heutige Liste und
    US-Bundesfeiertage ausgelassen; HTTP 403 bricht nur die Vorwarnung ab. Ergebnis `daten/betrieb/abspaltung/vorwarnungen.json`
    (180 Tage). Erwarteter Verteilungstag aus dem Text (Datum nach „distribution …“ oder vor „, the distribution date“).
  - *Tageslauf:* Meldung je Ziel mit Termin (bis 10 Tage nach dem Termin; ohne Termin 90 Tage ab Einreichung), „veraltet“
    nach 8 Tagen ohne Abruf. *Regel 5:* Ex-Tag = erster NYSE-Handelstag nach dem Verteilungstag (vorsichtig);
    3 Xetra-Handelstage danach ohne Flex-Beleg SO (±10 Tage) → Buchstopp „ohne Beleg“ für jedes Buch, das die Mutter vor
    dem Ex-Tag hielt. Aufheben: Jakob trägt die Vorwarnung in `config/betrieb.yaml` `abspaltung_vorwarnung_quittiert` ein
    und quittiert den Stopp in der Oberfläche.
  - *S6:* Für Abspaltungen laut Flex (erkannt oder gebucht, letzte 30 Tage) Meldung (auch sofort), wenn die Kursreihe der
    Mutter kein Ereignis hat (APTV-Muster) oder der Faktor mehr als `abspaltung_kursreihe_toleranz` (3 %, Jakob 07.12.2026; CTVA mit 3,6 % würde gemeldet)
    von (C_M + r·C_T)/C_M (mal Flex-Split am selben Tag) abweicht. Keine Bereinigung.
  - *Probe* (Journal-Kopie, eigene Schicht, echter SEC-Abruf 07.12.2026): 66 Ziele (33 Bestand), Fenster 08.10.–07.12.,
    0 Vorwarnungen, 0 Abruffehler. Die erste Fassung meldete 19 Fehltreffer (Namen ohne Wortgrenzen, Fonds-„distributions“,
    Rückblicke); danach geschärft, je ein Test. Gegenprobe mit IP als Ziel: 8-K 23.11.2026 (0001628280-26-075360) erkannt,
    erwarteter Verteilungstag 07.12.2026.
  - *Abschnitt in `docs/BETRIEB.md`* „Vorwarnung Abspaltung und Kursreihe der Mutter“ (Jakob 07.12.2026).
- **S7 (08.12.2026, Abnahme A4):**
  - *Handrechnung* (Buch A, 22 CMCSA, Einstand 538,56 USD = 22 × 24,48, 483,23 € inkl. Gebühr): r = 1/25 = 0,04,
    Tochter 22 × 0,04 = 0,88 → 0 ganze VSNT, Spitze 0,88 bar (angenommen 0,88 × 40,57 = 35,70 USD; der echte Betrag
    steht im Beleg). Ex-Tag 05.01.2026 (Yahoo-Faktor 1,067), Schluss CMCSA 28,13, VSNT 40,57 USD:
    Anteil Tochter = 0,04 · 40,57 / (0,04 · 40,57 + 28,13) = 1,6228 / 29,7528 = 5,454 %. Einstand auf die Tochter
    29,37 USD (26,36 €), geht mit der verkauften Spitze ab; CMCSA danach 22 Stück, 509,19 USD (456,87 €); Kasse +35,70 USD.
  - *Erster Abgleich mit dem Code:* abweichend. Der Code fand ohne Tochter-Zeile mit Stück keine Tochter („keine Tochter im
    Beleg“), das Buch wäre gestoppt geblieben. Nebenbefund: Mit Stichtag 02.01. im Beleg hätte er die Kurse vom 02.01.
    genommen (CMCSA rückwirkend um 1,067 bereinigt, VSNT nicht) und 6,31 % statt 5,454 % aufgeteilt.
  - *Änderung (Jakob 08.12.2026):* (1) Keine ganze Tochter: Einstandsaufteilung und Barausgleich werden gebucht; Barbetrag
    aus der Tochter-Zeile mit 0 Stück oder, ohne Tochter-Zeile, aus genau einer Flex-Bargeldtransaktion „cash in lieu“
    (o. ä.) mit Bezug auf die Abspaltung im Fenster −3 bis +10 Kalendertage um den Stichtag (`barausgleich_aus_bargeld`,
    Tochter aus der Beschreibung); fehlt beides, Abbruch wie bisher. (2) Einstandsaufteilung immer am Ex-Tag = Yahoo-Ereignis
    der Mutter bis 3 Handelstage um den Stichtag (`ex_tag_kurse`, wie `ereignisse_mit_flex`), Kurse unbereinigt (`rohkurs`:
    close mal spätere Faktoren). Ohne Yahoo-Ereignis (APTV-Muster) wartet die Buchung mit Meldung, Buch bleibt gestoppt
    (Festlegung 5: keine Werte von Hand). Tageslauf reicht die Kursreihe mit `split` und die Flex-Abfrage durch.
  - *Probe* (Journal-Kopie im Scratchpad, Kauf in der Kopie auf 30.12.2025 vorverlegt, Kurse aus der Probe-Schicht
    `daten/betrieb/probe/abspaltungen_s7`, ohne Oberfläche): drei nachgestellte Belege (Tochter-Zeile 0 Stück mit
    Barbetrag; nur Mutter-Zeile plus Bargeld „VSNT(US92536B1052) CASH IN LIEU OF FRACTIONAL SHARES“; Tochter-Zeile mit
    Stichtag 02.01.) ergeben je: Kurstag 05.01.2026, Anteil 5,4543 %, CMCSA 22 Stück 509,19 USD / 456,87 €, Kasse +35,70 USD.
    **Handrechnung = Code.**
  - *Versiegelter Vergleich* vor und nach der Änderung: identisch, 397 Firmen, 2 quittierte Abweichungen (CLX, HON).
  - *Tests:* beide Varianten des Barausgleichs, Abbruch ohne Zeile und ohne Barbuchung (auch außerhalb des Fensters),
    zwei passende Barbuchungen, Stichtag 02.01. → 5,454 %, Rohkurs trotz späterem Split, ohne Yahoo-Ereignis wartet.
    Offen bis zum ersten echten Beleg: wie IBKR den Fall ohne ganze Tochter im Flex zeigt (Annahme beider Formen).
  - *Nachtrag (Jakob 08.12.2026), Ex-Tag-Rückfall und S6:*
    - Führt Yahoo kein Ereignis (APTV-Muster), gilt der Ex-Tag aus der S5-Vorwarnung: Vorwarnung zur Mutter mit
      Verteilungstag höchstens 10 Tage um den Stichtag des Belegs (wie Regel 5), jüngste Einreichung, Ex-Tag = erster
      NYSE-Handelstag nach dem Verteilungstag (`abspaltung_vorwarnung.ex_tag_aus_vorwarnung`, `ex_tag`). Die Quelle steht im
      Buchungstext und im Zustand (`ex_quelle`: „Yahoo-Ereignis“ oder „Vorwarnung <Nummer> (…)“). Yahoo hat Vorrang. Erst ohne
      passende Vorwarnung wartet die Buchung mit „Ex-Tag nicht bestimmbar“. Der Tageslauf reicht den Stand der Vorwarnung
      durch (nur wenn die Vorwarnung aktiv ist, d. h. im Betriebsmodus).
    - S6 (`kursreihe_mutter_pruefen`) rechnet die Erwartung (C_M + r·C_T)/C_M jetzt mit denselben Kursen wie die
      Einstandsaufteilung: Schlusskurse am Ex-Tag selbst, unbereinigt (`km.ex_tag_kurse`), statt am ersten gemeinsamen
      Handelstag. Die Tochter wird auch ohne ganze Stücke erkannt (`km.tochter_des_belegs`). Die Meldung zum APTV-Muster nennt
      den Ex-Tag aus der Vorwarnung, falls vorhanden.
    - Probe wie oben, zusätzlich APTV-Variante (Yahoo-Ereignis in der Kopie entfernt, nachgestellte Vorwarnung mit
      Verteilungstag 02.01.2026 → Ex-Tag 05.01.2026): wieder 5,4543 %, CMCSA 509,19 USD, Kasse +35,70 USD, Quelle Vorwarnung.
      S6 auf der Kopie: mit Yahoo-Ereignis keine Meldung (Faktor 1,067 gegen erwartet 1,0577, +0,9 %, Toleranz 3 %); im
      APTV-Fall Meldung mit Ex-Tag 05.01.2026 laut Vorwarnung. Versiegelter Vergleich identisch (2 Quittungen).
    - Tests: APTV-Muster mit Vorwarnung, ohne bzw. mit unpassender Vorwarnung wartet, Yahoo vor Vorwarnung, S6 am Ex-Tag mit
      Rohkurs (späterer Split, Tochter mit Kurs vor dem Ex-Tag), S6-Meldung mit Ex-Tag der Vorwarnung.
- **S2 (09.12.2026, gültiger Lauf, nichts korrigiert):** `tools/abspaltungen_s2_yahoo.py` (Werkzeug f0a2fa6, unverändert),
  Bericht `docs/berichte/2026-12-09_abspaltungen_s2_yahoo.md` (Lauf 12:22).
  - *Ergebnis nach Festlegung 3 (Obergrenze):* Schwelle verfehlt. Backtest A +13,75 Pp. (10,70 % → 24,45 %), Index-Nachbau
    +8,46 Pp. (15,04 % → 23,51 %). 5.425 Treffertage (506 Firmen), davon 4.688 nur mit „distribution“, 722 mit
    „spin-off“/„spinoff“, 34 mit Form 10; nur gezählt (−3 % bis −5 %): 11.820 Tage. Zur Information nur „spin-off“/Form 10:
    A +2,35 Pp., Nachbau +1,05 Pp. Die Obergrenze ist wegen der Fonds- und Dividenden-„distribution“-8-Ks weit überzeichnet.
  - *Vorfilter:* Stichprobe 150 8-K, 65 Regex-Treffer, alle von EFTS gefunden (verfehlt 0); die vier bekannten Abspaltungen
    aus c1 gefunden. 2 Abruffehler: Form-10-Suche für „US BANCORP \DE\“ (HTTP 400 wegen des Backslashs im SEC-Namen); USB ist
    Finanzwert (nur im Nachbau), Stufe 2 für USB damit ungeprüft.
  - *Stufe 2 (Einordnung, Jakob 08.12.2026):* 34 Tage, 16 Firmen, Summe der Tageswerte A +0,86 Pp., Nachbau +0,64 Pp. (nicht
    annualisiert); Wirkung auf A nur BWA 04.05.2023 (+0,33), TGT 23.05.2018 (+0,27), WYN 02.05.2018 (+0,26). Liste an Jakob.
    Auffällig (Einordnung Claude, nicht geprüft): Die Tage liegen um die Einreichung des Form 10, nicht am Ex-Tag der
    Abspaltung (z. B. RTX März 2020 Corona-Einbruch, Carrier/Otis ab 03.04.2020; WYN/WH Ex-Tag 01.06.2018; BWA/PHINIA
    Juli 2023); TGT (Mantelfirmen „AG Acquisition Group“, „W Technologies“) und NDAQ („California BanCorp“) sind Fehltreffer.
    Entscheidung über S3 bei Jakob.
- **S3 entfällt (Jakob 09.12.2026):** In Stufe 2 liegt kein Treffer auf einem Ex-Tag. BWA, WYN und RTX sind Kursrutsche vor
  der Abspaltung, TGT und NDAQ Fehltreffer. Keine Datenkorrektur, kein Vergleichslauf, kein Eintrag in `varianten.csv`.
- **Für S8 vorgemerkt (Jakob 09.12.2026):** Gegenprobe von der anderen Seite. Für die 16 Firmen mit bestätigtem Form 10
  (Stufe 2) den tatsächlichen Ex-Tag bestimmen (Verteilungstag aus Form 10/8-K) und prüfen, ob Yahoo dort ein Ereignis
  führt. Fehlt eines, ist das ein echter L4-Fall. USB dabei nachholen (Form-10-Suche scheiterte am Backslash im SEC-Namen
  „US BANCORP \DE\“).

## 6. S8a Gegenprobe von der Ereignisseite (Freigabe Jakob 21.12.2026)

Festlegungen vor dem Lauf:
- **Nur lesend:** keine Datenkorrektur, kein Vergleichslauf, kein Eintrag in `varianten.csv`. Bericht und Fallliste gehen
  an Jakob; erst danach wird unter S8b entschieden, was korrigiert wird.
- **Zeitraum:** Ex-Tage 01.10.2016 bis 31.12.2024 (Tresorgrenze). Muttern: alle Firmen des eingefrorenen Universums mit
  Kursreihe, die am Ex-Tag Mitglied waren. Plus die 16 Stufe-2-Firmen aus S2 und USB (Form-10-Suche ohne Backslash).
- **Fälle:** Form 10-12B/10-12G eines anderen Einreichers, in dem die Mutter als Verteilerin an ihre Aktionäre steht
  (`mutter_als_verteilerin`, wie S2); Ex-Tag = erster NYSE-Handelstag nach dem Verteilungstag aus den 8-K der Mutter
  (`termin_aus_text`, wie S5). Ergänzend bekannte Fälle aus der Bestandsaufnahme vom 21.12.2026.
- **Einordnung je Fall** (Yahoo- bzw. Tiingo-Reihe wie im Backtest, bis ±3 Handelstage um den Ex-Tag):
  *passt* (Ereignis vorhanden, Faktor plausibel), *Faktor fraglich* (Ereignis, aber Eröffnung·f/Vortagesschluss weicht
  über 3 % ab bzw. Faktor gegen Tochterkurs über 3 %), *als Dividende* (kein Ereignis, Dividende ≥ 2 % des
  Vortagesschlusses), *fehlt* (weder noch), *nicht prüfbar* (keine Reihe, Ex-Tag nicht bestimmbar).
- Wirkung nur benannt: welche Messungen den Tag enthalten (Backtest A/B, Index-Nachbau, Prognose V1 Merkmale/Labels).
- **Ungeprüft bleibt der Zeitraum 01.01. bis 30.09.2016 des Index-Nachbaus** (z. B. Fortive 05.07.2016); er wird im
  Bericht benannt. Abspaltungen 2012–2016 nur als spätere Einordnung vor dem Test der Prognose Version 2
  (`docs/PROGNOSE.md`, Nachtrag 21.12.2026 (3)).

Bestandsaufnahme 21.12.2026 (vor S8a, 34 bekannte Fälle aus dem Gedächtnis): 25 mit Ereignis am Ex-Tag, ILMN einen Tag
später; **JCI 31.10.2016 als Dividende** (4,70 USD, Schluss −7,9 %, Gesamtrendite +2,9 %); **HWM/Arconic 01.04.2020
ohne Ereignis** (+7,2 % bei fallendem Markt, Verdacht Faktor in der Reihe vorher); DD 03.06.2019 (+17,8 %, kombiniert mit
Reverse-Split) und RTX 03.04.2020 (−7,8 %) zu prüfen.

**G1 (Betrieb, Prüfung 21.12.2026, aus dem Code):** Der Buchwert je Buch ist Kasse + Σ Stück × Yahoo-Schluss
(`tageslauf.py`, `werte_buch`). Zwischen Ex-Tag und Buchung der Abspaltung (Flex-Beleg frühestens am Folgetag, Buchung
nach Bestätigung) fehlt die Tochter im Buch, die Mutter steht schon zum Ex-Kurs: **Scheinverlust im Buchwert**, der mit
der Buchung zurückkommt. Über ein Quartal hebt sich das in der TWR auf, außer der Stichtag S liegt dazwischen; Max-Drawdown,
Volatilität und die VaR-Kontrolle (Verlust über VaR des Vortags) zählen den Tag. Keine rückwirkende Buchung; Lösung
(Hinweis im Review bzw. Markierung der Tage) nach S8a mit Jakob.

**Stand S8a (21.12.2026, nur lesend, Bericht `docs/berichte/2026-12-21_abspaltungen_s8a_gegenprobe.md`, Liste
`daten/abspaltungen/s8a_fallliste.csv`):**
- Umfang: 652 Muttern; 40 Form-10-Einreicher bestätigt. Geprüft wurden 51 Fälle mit Prüftag (37 aus der Bestandsaufnahme;
  die Form-10-Suche fand davon 21) und 14 weitere.
- Ergebnis von Werkzeug und Nachrechnung: Vier Befunde sind Kandidaten für S8b.
  - **RTX 03.04.2020:** Faktor zu klein, Scheinverlust −13,0 Pp.
  - **DD 03.06.2019:** Faktor zu groß, Scheingewinn +7,6 Pp.
  - **BIIB 02.02.2017:** Ereignis fehlt, Scheinverlust etwa −6 %.
  - **K 02.10.2023 (Tiingo):** Tochter doppelt gezählt, Scheingewinn etwa +6 Pp.
- Vier Fälle sind als Dividende gebucht (JCI, XRX, VAR, TGNA): Die Gesamtrendite stimmt, nur der Schlusskurs ist
  betroffen.
- Bei HWM 01.04.2020 fehlt die Ereigniszeile, die Bereinigung ist aber angewandt.
- Backtest A ist nicht betroffen.
- Nach dem ersten Lauf geändert (vor jeder Korrektur, im Werkzeug vermerkt):
  - nur 10-12B und ein Vorfilter für Einreicher (Laufzeit);
  - Prüftag über ein Fenster statt über den Text-Tag;
  - Klassen „doppelt“ und „sprung_ohne_ereignis“;
  - fünf weitere bekannte Fälle.
- Keine Datenänderung. Über S8b entscheidet Jakob.

## 7. S8b Korrektur über eine versionierte Korrekturschicht (Nachtrag 21.12.2026, Entscheidung Jakob)

- **Belegt und korrigiert:** RTX 03.04.2020, DD 03.06.2019, BIIB 02.02.2017 und K 02.10.2023. Je Fall gibt es einen
  SEC-8-K und eine Handrechnung (`docs/berichte/2026-12-21_abspaltungen_s8b.md`).
- **Korrekturschicht:** `config/kurskorrekturen.yaml`, Version 1, Code `daten/kurskorrekturen.py`. Gebucht wird eine
  zusätzliche Ausschüttung am Ex-Tag, die Schlusskurse bleiben unverändert. Die Schicht wirkt nur mit
  `lade_firmendaten(..., kurskorrektur=1)`. Der Kurscache bleibt unverändert, c3 und Prognose V1 sind exakt
  reproduzierbar (Nachbau ohne Korrektur identisch mit dem c3-Lauf).
- **Vergleichslauf Nachbau** (`docs/berichte/2026-12-21_abspaltungen_s8b_vergleich.md`):
  - annualisiert +0,0067 Pp. p.a. (15,0438 % → 15,0505 %);
  - Gegenprobe weiter bestanden, nur als Information (Abweichung annualisiert +0,141 → +0,148 Pp.).
  - Keine neue Variante, Urteile unverändert.
  - Backtest A ist nicht betroffen (kein Bestand an den Ex-Tagen).
- **Grenzfälle:** WYN (−2,0 Pp.) und T (+1,5 Pp.) liegen im Rahmen der Methode. FBHS 15.12.2022 liegt knapp über der
  S6-Toleranz (Faktor +3,2 %, +3,4 Pp. am Ex-Tag); ob er in eine Version 2 kommt, entscheidet Jakob.
- **Nur vorgemerkt:** JCI, XRX, VAR, TGNA (als Dividende) für die Prognose Version 2.
- **G1 (vorläufiger Anspruch im Buchwert):** Plan an Jakob, nicht umgesetzt.

**Nachtrag 21.12.2026 (Jakob, nach Abnahme der Korrekturschicht):**
- **DD 03.06.2019 an den Tiingo-Rohkursen gegengeprüft.** Tiingo `close` (unbereinigt, nicht `adjClose`) zeigt DD
  30,52 am 31.05.2019 (DowDuPont vor dem Reverse-Split) und 76,10 am 03.06.2019 (nach dem Reverse-Split, splitFactor
  0,333333 genau an diesem Tag); also 76,10 / 3 = 25,37 je alte Aktie. CTVA zeigt am 03.06.2019 24,81 (Tiingo, in
  `daten/abspaltungen/tochterkurse`). Alle Werte gleichen den Yahoo-Rohkursen; beide Eingangswerte sind unbereinigt.
  - Die auffälligen +10,2 % entstehen im Handelsverlauf des ersten Tages: DD eröffnet bei 65,67 und schließt bei 76,10,
    CTVA fällt von 26,54 auf 24,81. Zur Eröffnung ergibt die Summe (65,67 + 26,54) / 3 gegen 30,52 nur +0,7 %.
  - Die Folgetage bestätigen das Niveau von DD (74,11 und 74,86).
  - Keine Abweichung, der Korrektureintrag (Version 1) bleibt unverändert.
- **Regel für Korrekturen (Jakob 21.12.2026):** Korrigiert wird nur, was deutlich über der Unschärfe der Methode liegt.
  - Richtwert: **5 Pp. Differenz der Ex-Tag-Rendite** (Reihe gegen Handrechnung aus unbereinigten Schlusskursen).
  - Begründung: Auch bei richtigem Faktor entstehen Differenzen, z. B. WYN −2,0 Pp. und T +1,5 Pp. (Yahoo bereinigt mit
    dem Vortagesschluss, die Handrechnung reinvestiert zum Ex-Tag).
  - Darunter wird nur vermerkt. **FBHS 15.12.2022 (+3,4 Pp.) wird deshalb nicht korrigiert**, nur vermerkt.
  - Die korrigierten Fälle liegen alle darüber: RTX −13,0, DD +7,6, BIIB −8,0, K +6,7 Pp.

## 8. G1 vorläufiger Anspruch ab Ex-Tag (umgesetzt 21.12.2026, Freigabe Jakob, Plan Schritte 1–7)

- **Anlass:** Nach S8a gilt G1 (Scheinverlust im Buchwert zwischen Ex-Tag und Flex-Buchung). Der Anspruch macht ihn
  sichtbar und gleicht ihn aus. Code `betrieb/abspaltung_anspruch.py`, Betrieb in `docs/BETRIEB.md` (Vorwarnung
  Abspaltung, „Vorläufiger Anspruch“).
- **Bewertung:** Bestand der Mutter vor dem Ex-Tag × Verhältnis laut Vorwarnung × Schlusskurs der Tochter, nur im
  Buchwert; abgelöst durch die Flex-Buchung (A4/S7).
- **Abnahme nachgestellt** (Test `tests/betrieb/test_abspaltung_anspruch.py`) mit CMCSA/Versant: 22 × 0,04 = 0,88 VSNT ×
  33,27 USD / 1,10 = 26,62 € im Buchwert. Nach der Buchung ist der Anspruch 0; das verhindert eine Doppelzählung.
- **Grenzen:**
  - Zwei Töchter (UTC-Muster) liefern kein eindeutiges Verhältnis; dann nur Meldung.
  - Das Verhältnis wird aus dem Text gelesen; Fehllesungen fallen spätestens beim Vergleich mit der Flex-Buchung auf.
  - Eine Quittung beendet den Anspruch nicht (gesehen, in Ordnung). Nur ein Eintrag unter `abspaltung_abgesagt`
    (mutter, datum, grund) beendet Anspruch und Vorwarnung (Jakob 21.12.2026).
  - Gebuchte Abspaltungen erfasst der Tageslauf aus dem Flex-Beleg als „ungeprüft“ in
    `daten/betrieb/prognose/abspaltungen_ungeprueft.jsonl`, nicht in Git (PROGNOSE.md, Nachtrag (5) mit Zusatz). Der
    Quartals-Review listet sie zur Bestätigung.
- Kein Einfluss auf Backtests, c3, Prognose V1 oder Quartals-Review.

## 9. S5 für das gesamte Prognose-Universum (Plan freigegeben von Jakob 22.12.2026)

**Festgelegt vor Code und Probe.** Bekannt war dabei nur die Handrechnung zu IP (Abschnitt 10); CTVA und HON waren noch nicht
gerechnet. Die Toleranz ist deshalb aus dem Zweck der Prüfung abgeleitet, nicht aus den Fällen.

- **Ziele:** alle Titel des Betriebsuniversums, die S5 noch nicht prüft (nicht im Bestand, nicht in den Top 40). Abruf nur im
  wöchentlichen SEC-Lauf, nach der bisherigen Vorwarnung, dieselbe Drossel. Eigene Ablage, getrennt von S5.
- **Erkennung:** 8-K der Mutter mit Abspaltungsbezug, daraus Verhältnis und Kürzel der Tochter (`verhaeltnis_aus_text`,
  `symbol_aus_text`). Keins oder mehrere: kein Eintrag, nur Meldung.
- **Ex-Tag (nur hier):** der Tag des Yahoo-Ereignisses (±3 Handelstage um den Verteilungstag), sonst der erste Handelstag der
  Tochter ab dem Verteilungstag, sonst nur Meldung. Regel 5 (Stopp gehaltener Bücher) bleibt unverändert.
- **Kursfaktor:** f = (C_M + r · C_T) / C_M aus unbereinigten Schlusskursen am Ex-Tag. Fehlt etwas: kein Eintrag, nur Meldung.
- **Gegenprobe des Rückgangs (Jakob 22.12.2026):**
  - Rest e = (C_M,Ex + r · C_T,Ex) / C_M,Vortag − 1 − m, mit m = Tagesrendite von SPY (Beta 1, unbereinigt).
  - Abgegebener Anteil d = r · C_T,Ex / C_M,Vortag. σ = Standardabweichung der täglichen Rendite der Mutter minus SPY über die
    60 Handelstage vor dem Ex-Tag (mindestens 40).
  - **Bestanden, wenn |e| ≤ 3 σ und |e| < d / 2.**
  - Begründung 3 σ: Mehr als drei übliche Tagesschwankungen erklärt die Aktie selbst selten; dann ist eher ein Kurs, das
    Verhältnis oder der Tag falsch.
  - Begründung d / 2: Bei falschem Ex-Tag fehlt der Rückgang ganz, dann ist e ungefähr d. Unter d / 2 liegt der Kurs näher an
    „heute ex“ als an „heute nicht ex“. Darüber kann die Prüfung den falschen Tag nicht ausschließen.
  - Folge: Kleine Abspaltungen und unruhige erste Tage fallen öfter durch. Das kostet nur eine Meldung und eine Handprüfung.
  - Nicht bestanden: kein Eintrag, nur Meldung im SEC-Protokoll. Die Toleranz wird nach der Probe nicht geändert.
- **Kennzeichnung:** Feld `quelle_art` (`flex` oder `sec`). Kommt später ein Flex-Beleg, wird er angehängt und der SEC-Eintrag
  als „ersetzt“ vermerkt; nichts wird gelöscht. Labels nutzen dann den Flex-Eintrag.
- **Nicht gehaltene Titel:** keine Stopps, kein Telegram. Meldungen nur gesammelt im SEC-Protokoll und im Quartals-Review.
- **Fehler** in dieser Erweiterung brechen weder den SEC-Lauf noch die bisherige Vorwarnung ab.

**Umgesetzt 22.12.2026** (`betrieb/abspaltung_universum.py`, `tools/sec_aktualisieren.py`), Regeln und Toleranz wie oben festgelegt:

- **Kursquelle:** Tiingo `close` für Mutter, Tochter und SPY. Yahoo rechnet nach einem Ereignis die Historie um (CTVA, HON), bei IP
  aber nicht; Yahoo liefert deshalb nur den Tag des Ereignisses. Je Ereignis drei Tiingo-Abrufe, kein Warten am Limit.
- **Top 40 ohne Bestand:** Die 8-K aus S5 werden ohne neuen Abruf mitbewertet. Gehaltene Titel kommen nur über Flex.
- **Warten:** Fehlen Kurse oder das Verhältnis, bleibt das Ereignis bis 30 Tage nach dem Verteilungstag offen, danach „nicht eingetragen“.
- **Probe mit drei bekannten Fällen** (Bericht `docs/berichte/2026-12-22_abspaltungen_universum_probe.md`): CTVA besteht, HON und IP
  werden abgelehnt. Die Toleranz blieb unverändert.
- **Mehrere Termine:** Jeder in den 8-K genannte Termin zählt einzeln, damit eine Fehllesung den richtigen nicht verdeckt (FLEX).
- **Bekannte Lücke (für das Prognose-Universum geschlossen, Abschnitt 11):** Verhältnisse in ADS („0.36 DS Smith ADSs for every share“)
  liest `verhaeltnis_aus_text` nicht. Seit Abschnitt 12 dient die Funktion nur noch dem Vergleich.

## 10. S8-Rest (22.12.2026)

- **S5 scharf:** Läufe am 15. und 19.12.2026 erfolgreich, 51 Ziele, 0 Fehler, 0 Treffer.
- **Top 40 (Festlegung 4):** Ereignisse ab 2025 nur bei CMCSA und J, beide geprüft. Wiederholung am **02.01.2027**.
- **CTVA 01.10.2026:** nur vermerkt (Jakob 22.12.2026). Faktorabweichung 3,6 %, seit 06.10.2026 nicht mehr im Index.
- **IP 07.12.2026:** Verhältnis und Tochterkurs belegt, der Rückgang der Mutter passt nicht (Rest +8,5 Prozentpunkte).
  **Nur vermerkt (Jakob 22.12.2026):** echte Kursbewegung, `docs/berichte/2026-12-22_ip_dssmith_handrechnung.md`.

## 11. Erweiterte Texterkennung (Jakob 22.12.2026)

Code `betrieb/abspaltung_text.py`, Vergleich und FLEX-Befund in `docs/berichte/2026-12-22_abspaltungen_texterkennung.md`.

- **Geltung:** zuerst nur für das Prognose-Universum, seit der Freigabe vom 22.12.2026 auch für Vorwarnung und Anspruch (Abschnitt 12).
- **Neu lesbar:** ADS, Ordinary Shares, Bruchteile einer Aktie („one-third (1/3) of one share“). Nennt eine Abspaltung ADS und Stammaktien,
  gelten die ADS; umgerechnet wird nicht.
- **Kürzel per Erscheinen** (Nasdaq, fünf Buchstaben mit V am Ende, z. B. AXMVV) zählen nicht.
- **Erwartet oder endgültig:** „erwartet“, wenn der Satz bis zum Verhältnis expected, approximately, estimated, anticipated oder assumed nennt.
  „Definitive/final distribution ratio“ ist immer endgültig, alles andere auch.
- **Endgültig ersetzt erwartet.** Beide stehen mit ihrer Meldung im Beleg.
  - Ist schon ein Eintrag mit dem erwarteten Verhältnis da, wird er als „ersetzt“ vermerkt und der neue angehängt; nichts wird gelöscht.
  - Ist das endgültige gleich dem erwarteten, bleibt der Eintrag unverändert.
  - Besteht der neue Wert die Gegenprobe nicht oder fehlen Kurse, bleibt der alte Eintrag, mit Zeile im SEC-Protokoll.
  - Weicht das endgültige um mehr als 5 % vom erwarteten ab, gilt das Verhältnis als unklar: Es gehört dann eher zu einer anderen Abspaltung.
- **Grenze:** Gelesen werden nur 8-K. Ein endgültiges Verhältnis, das nur in der Presse steht (IP), kommt nicht an.

## 12. Erweiterte Erkennung für gehaltene Titel (Jakob 22.12.2026)

Freigegeben nach dem Vergleich in Abschnitt 11: gilt ab jetzt auch für Vorwarnung (S5) und vorläufigen Anspruch (G1). Regel 5 nutzt
nur den Termin und bleibt gleich.

- **Verhältnis und Kurs müssen dieselbe Einheit haben:** ADS-Verhältnis nur mit ADS-Kurs, Stammaktien-Verhältnis nur mit
  Stammaktien-Kurs.
  - Nennt eine Meldung zur Abspaltung ADS oder American Depositary Receipts, ist der US-Kurs der Tochter ein ADS-Kurs; sonst ein
    Stammaktien-Kurs. Die Abkürzung „ADR“ allein zählt nicht, bei Hotels heißt sie „average daily rate“ (WYN 2018).
    DS Smith ist unter demselben Kürzel in New York (ADS) und London (Stammaktien) notiert, das Kürzel allein reicht also nicht.
  - Der Kurs muss in USD notieren.
- **Passt das nicht eindeutig:** kein Anspruch, nur Meldung. Dasselbe gilt im Prognose-Universum: kein Eintrag.
- **Ältere Meldungen ohne diese Angaben** begründen keinen Anspruch. Im Betrieb gab es am 22.12.2026 keine.

**Idee, nicht umgesetzt (Jakob 22.12.2026):** Nach einer Abspaltung enthalten die letzten Jahreszahlen noch die Tochter, der Kurs nicht mehr
(FLEX). Zu prüfen: wie oft das im Backtest vorkam und ob betroffene Titel in der Bewertung als „nicht vergleichbar“ gelten sollten. Nur mit
Vorab-Festlegung.

**02.01.2027:** mit der Wiederholung der Top 40 den Anteil von Axiom aus AXMVV und FLEXV bestimmen und den Rang von FLEX neu rechnen
(Jakob stößt es an). Am 04.01. FLEX nicht als geprüft einordnen, Schnappschuss nicht ändern.

## 13. Top 40 von A fehlten in der Zielliste (Befund 23.12.2026)

- **Fehler:** Der Tageslauf übernahm die alten Top 40 nur, wenn an dem Tag gar keine Rangliste gerechnet wurde. Wurde nur B bewertet, ging A
  verloren.
- **Seit wann:** von Anfang an. S5 kam am 07.12.2026 mittags dazu; im ersten echten Lauf am selben Abend wurde nur B bewertet (Nachkauf von P).
  Danach wurde bis 23.12. keines der beiden Bücher mehr bewertet. Eine Liste A stand nie in der echten Datei, nur in der Probe vom 07.12.
- **Folge:** 51 statt 67 Titel. In B stehen 39 statt 40, weil TECH den Index am 04.12. verlassen hat (kein Fehler).
- **Wer hat Titel ausgelassen?**

  | Nutzer | Wirkung |
  | --- | --- |
  | SEC-Lauf, Vorwarnung S5 (15. und 19.12.) | ja, prüfte nur 51 Titel; gehaltene Titel waren alle dabei |
  | US-Nachtrag (Probe 23.12.) | ja, Kandidaten aus A fehlten; echt eingetragen wurde nichts |
  | Offizielle Meldungen in der Oberfläche | ja, zeigt nur Titel der Zielliste |
  | Prognose-Universum (`abspaltung_universum.py`) | nein, prüft gerade die Titel, die S5 nicht hat; im Betrieb noch nicht gelaufen |
  | Vorwärtsprotokoll (`prognose_vorwaerts.py`) | nein, sucht nur die CIK und hat einen Ersatzweg |

- **Nachgeprüft:** Die Probe über das ganze Universum vom 22.12. (449 Titel, 60 Tage) enthielt die fehlenden Titel. Einziger Treffer war FLEX,
  schon bekannt (Abschnitt 11).
- **Vorschläge und Orders:** nicht betroffen, die Liste wird erst danach geschrieben und dort nicht gelesen.
- **Korrektur:** A und B werden getrennt übernommen. `top_stand` in der Datei nennt je Liste den Tag der Bewertung. Der Tageslauf meldet
  übernommene oder fehlende Listen, das SEC-Protokoll und der US-Nachtrag nennen ihr Alter.
- **Wiederherstellung, noch nicht freigegeben:** `tools/vorwarnung_ziele_ergaenzen.py` rechnet A nach (Schluss 21.12.2026, Regeln ab 04.01.2027)
  und schreibt erst mit `--schreiben`. **Erst nach dem SEC-Lauf vom 26.12.:** Der erste Lauf im Prognose-Universum schaut 60 Tage zurück, S5 nur
  bis 16.12. Stünde FLEX vorher in der Zielliste, würde die Meldung vom 11.12. (Verteilungstag 04.01.2027) in keinem der beiden Läufe gelesen.
- **Offen, allgemein:** Für neu aufgenommene Titel schaut S5 nur wenige Tage zurück. Vorschlag: neue Titel einmalig 60 Tage zurück prüfen.
