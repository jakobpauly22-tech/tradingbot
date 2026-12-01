# SEC-Lücke A2: Diagnose der Kandidatenliste (01.12.2026)

Anlass: Die Kandidatenregel aus Schritt 2 hat am 01.12.2026 auf den Betriebsdaten 64 Kandidaten gefunden: 33 bei den
19 Firmen der Gruppe „bekannt“, 31 bei 23 sonstigen Firmen (`docs/BETRIEB.md`, „Stand Schritt 2“). Jakob hat vor
Schritt 3 eine Diagnose verlangt (01.12.2026), nur lesend, ohne Bau.

**Vorgehen:**
- Gelesen wurde direkt aus `daten/betrieb/cache` (submissions, companyfacts, Erstmeldungen, Universum, SIC-Historie),
  Stand des Samstagslaufs vom 30.11.2026. Abgerufen wurden nur Stichproben von submissions und companyfacts von 30
  vermuteten Mitanmeldern. Sie liegen in einer eigenen Ablage im Scratchpad, nicht in den Caches. Die CIKs der
  Mitanmelder sind über den Namen in ihren submissions bestätigt.
- Für Jahresabschlüsse wurde im Betriebsmodus gerechnet (Protokoll in eine Datei im Scratchpad, nicht in
  `betriebsfreigaben.log`); außerhalb davon kappt der Tresor bei 2024.
- Nichts wurde gebaut oder geändert.

## Kurzfassung

1. **Die Altersprüfung hat eine Lücke.** Als „neueste Meldung“ zählt das neueste `filed` aller Erstmeldungen. Dazu
   gehören auch Gebührenangaben (Taxonomie `ffd`) aus Prospekten und Registrierungen (424B2, 424B5, 424B7, S-3,
   S-3ASR, S-4, S-8). Bei Duke zählt ein 424B2 vom 18.11.2026 (13 Tage), obwohl das letzte 10-Q vom 05.05.2026 ist.
   Zweitens erkennt eine Grenze von 120 Tagen ein einzelnes fehlendes Quartal grundsätzlich nicht. REITs und Banken
   (SIC 6000–6999) stehen gar nicht in der Prüfung, weil die Bewertung sie vorher überspringt; das ist gewollt.
2. **Exxon ist ein CIK-Wechsel**, belegt mit 8-K12B vom 01.07.2026. Das Universum führt ihn schon richtig (34088 als
   Vorgänger von 2115436), und das fehlende 10-Q steht in den companyfacts der neuen CIK. Der Kandidat ist ein Fehlfund
   der Regel, die nur die companyfacts derselben CIK ansieht.
3. **Von den 31 sonstigen Funden sind 20 der A2-Mechanismus** (Tochter-CIK belegt), 3 sind Berichtigungen (10-Q/A,
   10-K/A) und 8 sind Einzellücken der SEC ohne Mitanmelder (Ursache unbekannt). Ein CIK-Wechsel ist nicht darunter.
4. **In die Bewertung fließen 47 der 64 Kandidaten**; 17 betreffen Finanzwerte (8 REIT-Einreichungen der Gruppe
   „bekannt“, 9 sonstige). Davon ist 1 (Exxon) schon enthalten.
5. **Vorschläge für den Plan:** Kandidatenregel nicht auf „accn unter anderer CIK im Cache“ verengen, aber auf alle CIKs
   der Firma (Firma und Vorgänger) beziehen. Altersprüfung auf periodische Formulare beschränken und die Kandidatenliste
   selbst als Meldung nutzen. `sec_meldungen.bekannt` nicht von Hand erweitern. Alle Punkte entscheidet Jakob.
6. **Nebenbefund:** Clorox wird heute auf einem Geschäftsjahr 2026 bewertet, das die Bewertung nur aus der
   Hauptversammlungs-Einladung (DEF 14A, Tabelle „Pay versus Performance“) kennt, weil das 10-K vom 07.08.2026 in den
   companyfacts fehlt. Bei 30 Firmen stammt seit 2025 eine Erstmeldung des Jahresüberschusses aus einem DEF 14A.

## 1. Altersprüfung „SEC älter als 120 Tage“

**Code:** `engines/fundamental/aktuell.bewertung_am` überspringt Firmen mit SIC 6000–6999 vor dem Eintrag in
`sec_info`. Für alle übrigen setzt sie `neueste = neueste_meldung(erst)` (`betrieb/secmeldungen.py`): das größte
`filed` aller Erstmeldungen der Firma, über alle Formulare. `firmen_meldungen` meldet nur bei mehr als 120 Tagen.

**Folge für die Funde** (Alter am 01.12.2026; „periodisch“ = neuestes 10-K/10-Q):

| Firma | neueste Erstmeldung (zählt heute) | Alter | neuestes 10-K/10-Q | Alter | gemeldet? |
| --- | --- | --- | --- | --- | --- |
| Duke | 424B2 18.11.2026 | 13 | 10-Q 05.05.2026 | 210 | nein |
| Entergy | 424B2 05.08.2026 | 118 | 10-Q 01.05.2026 | 214 | nein |
| Evergy | 424B2 18.08.2026 | 105 | 10-Q 07.05.2026 | 208 | nein |
| Ameren | 424B2 09.09.2026 | 83 | 10-Q 03.08.2026 | 120 | nein |
| PSEG | S-3ASR 06.11.2026 | 25 | 10-Q 04.08.2026 | 119 | nein |
| CMS | 424B2 30.10.2026 | 32 | 10-Q 28.07.2026 | 126 | nein |
| Eversource | 10-Q 03.08.2026 | 120 | 10-Q 03.08.2026 | 120 | nein (Grenze ≤ 120) |
| Constellation | 10-Q 06.08.2026 | 117 | 10-Q 06.08.2026 | 117 | nein |
| Edison | 10-Q 29.10.2026 | 33 | 10-Q 29.10.2026 | 33 | nein (nur Q2 fehlt) |
| Prologis, Digital Realty | – | – | – | – | nicht in der Prüfung (SIC 6798) |

Auch in der Gruppe „bekannt“ verdecken Prospekte das Alter: Southern (424B2, 18 Tage), Dominion (424B2, 28),
FirstEnergy (S-3, 6) und Consolidated Edison (424B2, 14) erscheinen heute nicht, obwohl ihre 10-Qs fehlen. Gemeldet
werden AEP, Alliant, NextEra, PPL, DTE, PG&E, Sempra, Exelon und CenterPoint.

**Lücke:**
- (a) Prospekte und Registrierungen zählen als Meldung. Sie tragen nur Gebührenangaben (`ffd:TtlFeeAmt`,
  `NetFeeAmt` usw.) und keine Abschlusszahlen; bei Duke etwa sechs `ffd`-Zeilen aus 424B2.
- (b) Selbst nur mit 10-K/10-Q findet die Grenze von 120 Tagen ein einzelnes fehlendes Quartal nicht, solange das
  vorige Quartal jünger als 120 Tage ist (Edison, Constellation, Eversource, PSEG, Ameren).

Die Kandidatenregel aus Schritt 2 erkennt genau diesen Fall direkt (Einreichung in den submissions, fehlt in den
companyfacts).

**Abschluss, den die Bewertung heute nutzt** (Stichtag 01.12.2026, Aktualität 15 Monate):
- Duke: Geschäftsjahr 31.12.2025 aus dem 10-K `0001326160-26-000014`, `filed` 26.02.2026.
- Entergy: Geschäftsjahr 31.12.2025 aus dem 10-K `0000065984-26-000174`, `filed` 19.02.2026.
- Beide sind nicht `veraltet` und bleiben es bis 31.03.2027. Die fehlenden 10-Qs wirken heute nur auf die Aktienzahl
  (Deckblatt, Quartalsfakten). Gefährlich wird erst das 10-K für 2026 im Februar 2027, wenn es wie die 10-Qs unter
  einer Tochter landet.

## 2. Exxon (CIK 34088 → 2115436)

**Belege aus den submissions (Betriebs-Cache):**
- 34088: 8-K vom 01.07.2026 (Items 1.01, 2.01, 3.01, 3.03, 5.02, 5.03) und 25-NSE vom 02.07.2026 (Börsenstreichung der
  alten Aktie).
- 2115436 (ExxonMobil Holdings Corp, Ticker XOM): 8-K12B vom 01.07.2026 (Nachfolge-Emittent, Items 1.01, 2.01, 2.03,
  3.03, 5.02, 5.03), dazu 26 S-8 POS am selben Tag.

Das ist eine Holding-Umstrukturierung mit neuer CIK. Den Text des 8-K habe ich nicht gelesen; die Formulare und Items
reichen als Beleg.

**Zuordnung:**
- Das Betriebsuniversum führt XOM bereits mit CIK 2115436 und Vorgänger 34088.
- Das 10-Q Q2 2026 (`0000034088-26-000093`) ist eine gemeinsame Einreichung beider CIKs. Die companyfacts führen es
  unter 2115436.
- Die Bewertung legt die Erstmeldungen beider CIKs zusammen und hat es damit schon.

**Ergebnis:** ein Fall der CIK-Wechsel-Zuordnung, die schon greift, nicht der Ergänzung. Der Kandidat entsteht nur,
weil die Regel die companyfacts je CIK prüft und nicht je Firma. Der Eintrag „Exxon Mobil (alte CIK)“ in
`sec_meldungen.bekannt` stammt aus der Zeit vor diesem Befund.

## 3. Ursache je sonstigem Fund

Kategorien:
- **A2:** Die Einreichung steht in den submissions der genannten Tochter, und die companyfacts der Tochter enthalten
  die accn. Belegt per Stichprobe; nur Dow Chemical lag schon im Cache.
- **Berichtigung:** Formular /A.
- **Einzellücke:** Kein Mitanmelder bekannt oder gefunden; die SEC führt die Einreichung in keinen geprüften
  companyfacts.

| Firma (CIK) | Einreichung(en) | Ursache |
| --- | --- | --- |
| Entergy (65984) | 10-Q Q2, Q3 2026 | A2 – Entergy Arkansas (7323); weitere Mitanmelder: Louisiana, Mississippi, New Orleans, Texas, System Energy |
| Duke (1326160) | 10-Q Q2, Q3 2026 | A2 – Duke Energy Progress (17797); weitere: Carolinas, Progress Energy, Florida, Ohio, Indiana, Piedmont |
| Evergy (1711269) | 10-Q Q2, Q3 2026 | A2 – Evergy Kansas Central (54507); weiterer: Evergy Metro |
| Ameren (1002910) | 10-Q Q3 2026 | A2 – Union Electric (100826) |
| PSEG (788784) | 10-Q Q3 2026 | A2 – Public Service Electric & Gas (81033) |
| Eversource (72741) | 10-Q Q3 2026 | A2 – NSTAR Electric (13372) |
| CMS Energy (811156) | 10-Q Q3 2026 | A2 – Consumers Energy (201533) |
| Edison International (827052) | 10-Q Q2 2026 | A2 – Southern California Edison (92103) |
| Constellation (1868275) | 10-Q Q3 2026 | A2 – Constellation Energy Generation (1168165) |
| Prologis (1045609) | 10-Q Q2, Q3 2026 | A2 – Prologis, L.P. (1045610) |
| Digital Realty (1297996) | 10-Q Q2, Q3 2026 | A2 – Digital Realty Trust, L.P. (1494877) |
| BXP (1037540) | 10-Q Q3 2026 | A2 – Boston Properties LP (1043121) |
| Vivmark Residential (906107) | 10-Q Q3 2026 | A2 – ERP Operating LP (931182); Vivmark ist der neue Name von Equity Residential seit 08/2026, gleiche CIK |
| United Rentals (1067701) | 10-Q Q2 2026 | A2 – United Rentals North America (1047166) |
| Dow (1751788) | 10-Q Q2 2026 | A2 – Dow Chemical (29915), im Cache |
| Hershey (47111) | 2 × 10-Q/A zum Q1 2025 (20.05., 03.07.2025) | Berichtigung; das ursprüngliche 10-Q steht in den companyfacts |
| Skydance (2041610) | 10-K/A 24.04.2026 (Dokument eines Filing Agents) | Berichtigung des 10-K 2025, das in den companyfacts steht |
| Citigroup (831001) | 10-Q Q1, Q2, Q3 2026 | Einzellücke. Das 10-K 02/2026 und alle 10-Qs 2025 stehen in den companyfacts; Citigroup Global Markets Holdings (200245) ist kein Mitanmelder (accn nicht in ihren submissions). Ursache unbekannt. |
| S&P Global (64040) | 10-K 11.02.2025 | Einzellücke. Alle anderen 10-K/10-Q ab 10/2024 sind vorhanden. Der Jahresüberschuss 2024 ist erst über das 10-K vom 11.02.2026 bekannt. |
| A. O. Smith (91142) | 10-K 11.02.2025 | Einzellücke, gleiches Bild wie S&P Global (Jahresüberschuss 2024 erst aus dem 10-K vom 10.02.2026) |
| Clorox (21076) | 10-K 07.08.2026 | Einzellücke; Folgen siehe Abschnitt 6 |
| Cardinal Health (721371) | 10-Q Q3 GJ 2026 (30.04.2026) | Einzellücke |
| Williams (107263) | 10-Q Q3 2026 | Einzellücke |

Zusammen: 20 A2 (15 Firmen), 3 Berichtigungen (2 Firmen), 8 Einzellücken (6 Firmen), 0 CIK-Wechsel.

**Die Gruppe „bekannt“:**
- In der Liste aus Schritt 2 standen 4 der 64 accn in den companyfacts einer anderen CIK des Caches: Southern 10-Q Juli
  unter Southern Company Gas, Exxon unter 2115436, PG&E unter der Tochter 75488 und Dow unter Dow Chemical.
- Die übrigen Fälle der Gruppe haben ihre Mitanmelder außerhalb des Caches. Sie sind schon seit 25.11. als A2
  festgestellt.

## 4. Was davon in die Bewertung einfließt

Die Bewertung lässt SIC 6000–6999 aus (Festlegung 02.11.2026).

| | Kandidaten | davon Finanzwerte (SIC 6xxx) | in der Bewertung |
| --- | --- | --- | --- |
| Gruppe „bekannt“ | 33 | 8 (Federal Realty 2, Kimco 1, Regency 2, Mid-America 2, Essex 1) | 25 (davon Exxon 1, schon enthalten) |
| sonstige | 31 | 9 (Citigroup 3, Prologis 2, Digital Realty 2, BXP 1, Vivmark 1) | 22 |
| zusammen | 64 | 17 | 47 |

**Wirkung auf die Bewertung:**
- **10-Qs:** Sie verbessern heute nur die Aktienzahl und die Quartalsfakten. Die Jahreswerte kommen aus den 10-Ks; die
  Bewertung rechnet mit dem letzten Geschäftsjahr.
- **10-K Clorox:** Das einzige fehlende 10-K eines aktuellen Geschäftsjahres in der Bewertung. Es wirkt sofort
  (Abschnitt 6).
- **10-Ks 02/2025 (S&P Global, A. O. Smith):** Sie ändern heute keine Kennzahl. Sie machen das Geschäftsjahr 2024
  point-in-time ein Jahr früher bekannt.

## 5. Folgen für den Plan (Vorschläge, Entscheidung Jakob)

**V1 – Kandidatenregel nicht auf „accn unter anderer CIK im Cache“ verengen.**
- Von den 64 Kandidaten erfüllen das nur 4.
- Die Mitanmelder der A2-Fälle (Töchter wie Duke Energy Progress oder Prologis, L.P.) sind keine Mitglieder des
  Universums und liegen deshalb nicht im Cache.
- Die Verengung würde fast alle echten Fälle verlieren und den Abruf fremder companyfacts verlangen.
- Der Schutz gegen falsche Zuordnung bleibt die Vorprüfung aus Schritt 1: Identifier und `EntityCentralIndexKey` müssen
  die Mutter-CIK sein.

**V2 – Präzisierung „eigene companyfacts“ = alle CIKs der Firma (Firma und Vorgänger wie in `ciks_betrieb`).**
- Die Regel spricht von den „eigenen companyfacts“; Schritt 2 hat das je CIK umgesetzt. Damit entfällt der
  Exxon-Fehlfund.
- Dieselbe Frage stellt sich bei jedem künftigen CIK-Wechsel mit gemeinsamer Einreichung.
- Das ist eine Änderung an der Regel und kommt nur mit Jakobs Okay in Schritt 3.

**V3 – Berichtigungen und Einzellücken bleiben in der Regel, Erklärung in C5.**
- Einzellücken (Clorox, Cardinal, Williams, Citigroup, S&P Global, A. O. Smith) haben dieselbe Ursache wie A2,
  Einreichung vorhanden und Werte fehlen, nur ohne Mitanmelder. Der Weg über die Instanz ist derselbe und durch die
  Vorprüfung gedeckt.
- Berichtigungen wirken nach der Erstmeldungs-Regel kaum, weil zuerst gemeldete Werte bleiben. Skydance ist ein
  10-K/A zu Teil III ohne Abschlusszahlen.
- Ein Ausschluss von /A-Formularen wäre eine Abweichung vom Plan ohne erkennbaren Nutzen.

**V4 – Altersprüfung reparieren (eigener kleiner Schritt, unabhängig von der Ergänzung).**
- (a) „neueste Meldung“ nur aus 10-K, 10-Q, 10-K/A, 10-Q/A, 10-KT.
- (b) Zusätzlich die Kandidatenliste als Meldung: „Einreichung bei der SEC, fehlt in den companyfacts“, je Firma mit
  Formular und `filed`. So bleibt keine fehlende Einreichung unsichtbar, auch nicht ein einzelnes Quartal.
- Beides ändert die Meldungen des Tageslaufs, nicht die Bewertung. Vorschlag: mit Schritt 8, oder vorgezogen, wenn
  Jakob die Lücke früher geschlossen haben will.

**V5 – `sec_meldungen.bekannt` nicht von Hand erweitern.**
- Die Liste ist ein Stand vom 23.11.; heute fehlen ihr mindestens 15 A2-Firmen und 6 Firmen mit Einzellücken. Jede
  neue gemeinsame Einreichung würde sie wieder veralten lassen.
- Vorschlag: Mit V4 (b) die Gruppe aus der Kandidatenliste ableiten.
- Bis dahin Liste unverändert lassen; der Eintrag Exxon (alte CIK) kann mit V2 entfallen.
- Falls Jakob die Liste trotzdem sofort erweitern will, kämen aus Abschnitt 3 hinzu:
  - 11 Firmen in der Bewertung: Duke, Entergy, Evergy, Ameren, PSEG, Eversource, CMS, Edison, Constellation, United
    Rentals, Dow;
  - 4 Finanzwerte: Prologis, Digital Realty, BXP, Vivmark.

**V6 – Zahlen des Plans anpassen (in Schritt 6, keine Regeländerung).**
- C5 erwartet „26 A2-Fälle (13 Versorger × Juli/Oktober)“. In der Gruppe „bekannt“ sind es heute 32 Kandidaten
  (Exxon abgezogen), weil auch die REITs dazugehören und einzelne Quartale schon vorhanden sind.
- Die Zahl für C5 wird in Schritt 6 aus dieser Diagnose festgelegt, vor dem Lauf.

## 6. Nebenbefund: Geschäftsjahr aus der Hauptversammlungs-Einladung (DEF 14A)

Seit 2023 tagt die Tabelle „Pay versus Performance“ im DEF 14A den Jahresüberschuss (`us-gaap:NetIncomeLoss`) je
Geschäftsjahr. Die companyfacts führen ihn wie jeden anderen Fakt.

**Clorox** (Geschäftsjahr bis 30.06.):
- Das 10-K vom 07.08.2026 fehlt in den companyfacts. Die Bewertung kennt das Geschäftsjahr 2026 trotzdem, über den
  Jahresüberschuss aus dem DEF 14A vom 07.10.2026: `abschluesse_am` zählt ein Jahr als bekannt, sobald Umsatz,
  Jahresüberschuss oder operativer Cashflow bekannt ist.
- Die Bilanzwerte zum 30.06.2026 kommen als Vorjahresspalte aus dem 10-Q vom 02.11.2026.
- Für das Jahr t fehlen Umsatz, Bruttoergebnis, operativer Cashflow, Ergebnis vor Steuern, Zinsaufwand und
  Abschreibungen.
- Piotroski, Altman, Beneish und die Multiples von Clorox beruhen heute also auf einem unvollständigen Jahr t. Wie stark
  das auf Filter und Rang wirkt, ist nicht geprüft.

**Umfang:**
- Bei 30 Firmen des Betriebs-Caches stammt seit 2025 mindestens eine Erstmeldung des Jahresüberschusses aus einem DEF
  14A.
- In den meisten Fällen kommt das 10-K vorher. Dann ist es vermutlich eine Periode mit anderen Grenzen (etwa
  52/53-Wochen-Jahre) und ohne Wirkung; das ist nicht geprüft.
- Ob es dieselbe Erscheinung bis 2024 im Entwicklungs-Cache gibt, ist ebenfalls nicht geprüft.

**Vorschlag:** eigener Befund, getrennt von der SEC-Lücke, zu besprechen mit Jakob. Mögliche Antworten:
- ein Geschäftsjahr nur aus 10-K/10-KT als „bekannt“ werten;
- oder die Ergänzung (Clorox ist ein Kandidat) abwarten.

Bis zur Entscheidung wird nichts geändert.

## Offene Entscheidungen für Jakob

1. V2 (eigene companyfacts = alle CIKs der Firma) für Schritt 3 übernehmen?
2. V4 (Altersprüfung) mit Schritt 8 oder vorgezogen?
3. V5: `bekannt` unverändert lassen und später ableiten, oder jetzt erweitern?
4. Nebenbefund DEF 14A: als eigenen Befund aufnehmen?
