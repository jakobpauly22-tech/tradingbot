# Diagnose: unvollständige Bewertung (48 Firmen) und Aktienzahl Vivmark Residential

Erstellt 17.12.2026. Nur gelesen, nichts geändert. Kein Gateway, kein Netz, keine Probe, kein Betriebsmodus.

**Quellen:**
- Bewertungstabelle mit Ergänzung: `daten/betrieb/probe/bewertung_referenz/vergleich_sec_betrieb_ergaenzung.pkl`, Stichtag
  18.11.2026, eingefrorene Kurse, Lauf vom 17.12.2026 11:08.
- SEC-Cache des Betriebs (`daten/betrieb/cache`: Erstmeldungen, companyfacts, Aktienfakten, Abruf 13.12.2026).
- XBRL-Instanz `0001193125-26-453735` aus der Probe-Schicht.
- Journal nur lesend (`mode=ro`).

Die Auswertungsskripte lagen nur im Scratchpad. Für den Rückblick auf den Entwicklungs-Cache (AMZN, Abschnitt 1.3)
wurden nur Einreichungen bis 31.12.2024 gelesen.

## Ergebnis in Kürze

- **Jede der 48 Firmen hat eine belegte Ursache.** Es gibt 11 Gruppen. Fehlende Begriffe in
  `config/fundamental.yaml` sind nur eine davon.
- **Größter Block: 20 Firmen ohne Marktwert.** 16 davon behebt die schon beschlossene Datenkorrektur Marktwert ab
  04.01.2027 von selbst, 15 werden damit vollständig.
- **Danach bleiben voraussichtlich 33 Firmen unvollständig.**
  - Vier weitere erledigen sich mit den 10-K für 2026 (Februar/März 2027).
- **Aus der Auswahl fällt heute fast niemand.**
  - 44 der 48 stehen in der Rangliste A.
  - Fehlende Ränge zählen dort als Median der Vergleichsgruppe.
  - Nur 4 Firmen ohne Bewertungszeile sind ganz draußen.
  - Gehalten wird davon nur **NEM**, in A und B.
- **Vivmark: die 775 Mio. sind echt.**
  - Es sind keine Partnerschaftsanteile, keine Gattungen und kein Einheitenfehler.
  - Ursache ist die Fusion mit AvalonBay am 17.08.2026 über einen Aktientausch.
  - Buchhalterischer Erwerber ist AvalonBay (umgekehrter Unternehmenserwerb).
  - Das Muster kann auch Firmen in der Bewertung treffen, mit zwei Folgen (Abschnitt 3).
- **Nebenbefund außerhalb der 48:**
  - Bei 104 von 398 bewerteten Firmen fehlt `LongTermDebtNoncurrent`/`LongTermDebt`.
  - Die langfristigen Schulden werden dann als 0 angesetzt.
  - Bei 87 dieser Firmen steht trotzdem ein EBIT/EV; der EV ist dort zu klein.
  - Die Vollständigkeitsprüfung erkennt das nicht (Abschnitt 4).

## 1. Die 48 Firmen nach Ursache

Rechenweg zur Erinnerung (`engines/fundamental/multiples.py`, `kennzahlen._ableiten`):

- E/P = Jahresüberschuss / Marktwert.
- EBIT/EV = `operatives_ergebnis` / EV.
- `operatives_ergebnis`:
  - zuerst `OperatingIncomeLoss`,
  - sonst abgeleitet als Ergebnis vor Steuern + Zinsaufwand.
  - Die Ableitung braucht beide Begriffe aus der Liste.
- Ohne Marktwert fehlen E/P, EBIT/EV und `marktwert_usd` zusammen.
- `piotroski_filter` fehlt bei weniger als 7 von 9 Signalen.

| Gruppe | Zahl | Firmen | Lücke |
| --- | ---: | --- | --- |
| M1 Deckblatt-Aktienzahl fehlt in companyfacts (Gattungen) | 14 | ABNB, CVNA, DASH, EL, FOX, HRL, LEN, META, MKC, OKTA, RDDT, RL, UHS, XYZ | Marktwert, E/P, EBIT/EV |
| M2 Abspaltung in der Yahoo-Kursreihe (Altrechnung) | 2 | BDX, HON | Marktwert, E/P, EBIT/EV |
| M3 Streubesitz-Anker falsch | 2 | DDOG, TKO | Marktwert, E/P, EBIT/EV |
| M4 keine Aktienzahl, auch kein Ersatz | 2 | STZ, TSN | Marktwert, E/P, EBIT/EV |
| E1 Zinsaufwand unter anderem Begriff | 9 | BALL, COHR, COP, CVX, DD, DOW, DVN, OXY, Q | EBIT/EV (Q auch Piotroski, s. P) |
| E2 nur Zinssaldo gemeldet | 6 | BKR, EMR, NEM, NKE, NWSA, TXT | EBIT/EV |
| E3 kein Zinsaufwand in companyfacts | 3 | DHI, GE, PCAR | EBIT/EV |
| E4 Ergebnis vor Steuern unter anderem Begriff | 4 | CASY, NVR, PHM, PSX | EBIT/EV |
| E5 Geschäftsjahr falsch erkannt (12-Monats-Werte aus 10-Q) | 1 | AMZN | EBIT/EV, Piotroski |
| N keine Bewertungszeile (Geschäftsjahr veraltet oder keins) | 4 | FERG, SKYD, HONA, VYLR | alles |
| P Piotroski unter 7 Signalen (neue Firma) | 1 | FDXF | Piotroski |
| **Summe** | **48** | | |

### 1.1 Marktwert (20 Firmen)

**M1 – Deckblatt-Aktienzahl fehlt in companyfacts (14).**

- Belegt:
  - Keine der 14 Firmen hat `dei:EntityCommonStockSharesOutstanding` mit aktuellem Wert in companyfacts.
  - Bei ABNB, DASH, EL, HRL, LEN, META, MKC, OKTA, RDDT, RL, UHS und XYZ fehlt der Begriff ganz.
  - Bei FOX steht nur ein Wert von 2019 (1 Aktie, Mantel vor der Abspaltung). Bei CVNA steht nur
    `CommonStockSharesOutstanding` von 2017, praktisch 0.
- Erklärung, nicht einzeln an der Instanz geprüft:
  - Firmen mit mehreren Aktiengattungen melden die Deckblatt-Zahl je Gattung mit Dimension.
  - companyfacts führt nur Werte ohne Dimension.
  - Bei HRL ist keine zweite Gattung bekannt; dort ist der Grund offen.
- Folge heute: Die Altrechnung (`marktwert_am`) hat keine oder nur eine unbrauchbare Aktienzahl, also keinen Marktwert.
- Ab 04.01.2027:
  - Die Datenkorrektur Marktwert (`marktwert_korrektur.ab`, Jakob 13.11.2026) nimmt als Ersatz die jüngste gewichtete
    Basic-Zahl.
  - Diese Zahl umfasst alle Gattungen.
  - Alle 14 haben schon heute einen `marktwert_neu_usd`.
  - Danach sind 13 vollständig. **LEN** bleibt ohne EBIT/EV (kein Zinsaufwand, wie E3).
- Vorschlag: nichts tun. Am 04.01.2027 prüfen, ob die 13 vollständig sind.
- Abnahme: keine neue.

**M2 – Abspaltung in der Kursreihe (2): BDX, HON.**

- Belegt:
  - Die Deckblatt-Zahl ist frisch: BDX 271,1 Mio. vom 24.11.2026, HON 317,4 Mio. vom 22.10.2026.
  - Die korrigierte Rechnung liefert mit derselben Zahl einen Marktwert (BDX 58,9 Mrd., HON 70,7 Mrd. USD).
  - Beide Rechnungen unterscheiden sich nur im Faktor K für Abspaltungen.
  - Yahoo führt Abspaltungen als Split: BDX 10.02.2026 Faktor 1,272; HON 30.10.2025 Faktor 1,061 und 29.06.2026
    Faktor 0,9535 (HONA-Abspaltung mit Reverse-Split 1:2).
  - Beide sind in `config/kapitalmassnahmen_historie.yaml` als geprüft eingetragen (Jakob 07.12.2026).
- Nicht einzeln nachgerechnet: welche Prüfung die Altrechnung genau verwirft (vermutlich die Plausibilität gegen den
  Streubesitz).
- Ab 04.01.2027 vollständig. Vorschlag: nichts tun. Abnahme: keine neue.

**M3 – Streubesitz-Anker falsch (2): DDOG, TKO.**

Gemeinsam: Die Ersatz-Aktienzahl ist plausibel. Die Plausibilitätsprüfung verwirft den Marktwert trotzdem, weil der
gültige Streubesitz falsch ist.

- Mechanismus (`daten/index_nachbau.streubesitz_pruefen`):
  - Ohne Deckblatt-Aktienzahl (Gattungen, wie M1) wird ein Streubesitzwert nur gegen den letzten akzeptierten
    verglichen.
  - Der erste Wert gilt ungeprüft.
- **DDOG:**
  - Erster Wert ist 2,4 Mrd. USD zum 31.12.2019, kurz nach dem Börsengang.
  - Alle späteren Werte von 24 bis 43 Mrd. weichen um mehr als das Dreifache der Kursveränderung davon ab und werden
    verworfen.
  - Der 2019er-Wert, mit dem Kurs fortgeschrieben, ergibt ~11 Mrd. gegen 60 Mrd. Marktwert, also 18 %.
- **TKO:**
  - Das 10-K für 2024 meldet einen Streubesitz von 8.505.980.836.000 USD, Faktor 1.000 zu hoch.
  - Der Wert liegt unter der Obergrenze von 10 Bio. USD und wird erster, ungeprüfter Anker.
  - Der richtige Wert 13,65 Mrd. (2025) wird danach als Sprung verworfen.
  - Ergebnis: 107.749 %.
- Vorschlag:
  - In `streubesitz_pruefen` fehlt die Deckblatt-Zahl. Dann soll die Ersatz-Aktienzahl (gewichtete Basic-Zahl, Messtag
    `filed`) als Vergleich gelten, wie bei der Datenkorrektur Marktwert.
  - Damit wird auch der erste Wert geprüft.
- Aufwand: 1 Sitzung.
- **Abnahme nötig:**
  - Die Funktion speist auch den Index-Nachbau und c3.
  - Nötig sind die Gegenprobe des Nachbaus nach `docs/DATENQUALITAET.md` und ein `bewertung_vergleich` mit Quittungen.
  - Das ist eine Änderung an den Regeln der Datenbasis, Entscheidung Jakob.

**M4 – keine Aktienzahl, auch kein Ersatz (2): STZ, TSN.**

- Belegt:
  - Weder Deckblatt-Zahl noch `WeightedAverageNumberOfSharesOutstandingBasic` in companyfacts.
  - TSN hat nur eine verwässerte Zahl, die jüngste für 2024.
- Erklärung, nicht an der Instanz geprüft:
  - Beide melden Ergebnis je Aktie nach Gattungen (Zweiklassenmethode).
  - Die Zahlen stehen nur mit Dimension in der Instanz.
- Vorschlag:
  - (a) Bewusst als fehlend lassen (Median), oder
  - (b) die Aktienzahl je Gattung aus der XBRL-Instanz lesen und summieren. Der Leser aus der SEC-Ergänzung
    (`daten/xbrl_instanz.py`) kennt Dimensionen bisher nicht.
- Aufwand (b): 1–2 Sitzungen. Abnahme nötig (neuer Datenweg).
- Empfehlung: (a), solange es bei zwei Firmen bleibt.

### 1.2 EBIT/EV bei vorhandenem Marktwert (23 Firmen)

Gemeinsam: Kein `OperatingIncomeLoss` im Jahr t, also muss abgeleitet werden. Die Ableitung scheitert an einem der zwei
Begriffe.

**E1 – Zinsaufwand unter anderem Begriff (9).**

- Ergebnis vor Steuern ist vorhanden, Zinsaufwand nur als:

  | Begriff | Firmen |
  | --- | --- |
  | `InterestExpenseDebt` | CVX, DOW, DVN |
  | `InterestAndDebtExpense` | DD, OXY, Q |
  | beide | BALL, COP |
  | `InterestExpenseOperating` | COHR |

- Vorschlag: `InterestAndDebtExpense`, `InterestExpenseDebt` und `InterestExpenseOperating` hinten an die Liste
  `zinsaufwand` anhängen.
- Aufwand: unter 1 Sitzung.
- **Abnahme nötig:**
  - Die Liste ist ein festgelegter Parameter.
  - Die Änderung wirkt auch im Backtest.
  - Wie bei den bisherigen Datenkorrekturen: vor jedem Ergebnis beschließen, Stichtag im Betrieb, Vergleich mit
    Quittungen.

**E2 – nur Zinssaldo (6).**

- Es gibt nur einen Saldo aus Zinsertrag und Zinsaufwand, keinen Zinsaufwand allein:
  - BKR, TXT: `InterestIncomeExpenseNet`.
  - EMR, NEM, NKE, NWSA: `InterestIncomeExpenseNonoperatingNet`.
- Vorschlag: EBIT = Ergebnis vor Steuern − Zinssaldo. Ein negativer Saldo ist Aufwand.
- Das ist eine **Änderung der Definition** (Zinserträge fallen aus dem EBIT), keine reine Begriffsfrage. Entscheidung
  Jakob.
- Aufwand: unter 1 Sitzung, zusammen mit E1. Abnahme wie E1.

**E3 – kein Zinsaufwand in companyfacts (3): DHI, GE, PCAR (dazu LEN aus M1).**

- DHI und LEN sind Bauträger. Sie aktivieren Zinsen in die Vorräte (`InterestCostsIncurred`, keine Zeile
  Zinsaufwand).
- PCAR bucht die Zinsen der Finanzsparte in die Umsatzkosten (nur `InterestPaid`).
- GE meldet in companyfacts keinen Zinsaufwand; vermutlich ein eigener Begriff (Erweiterung), nicht geprüft.
- Vorschlag:
  - Lassen (Median).
  - Alternativ für Bauträger EBIT = Ergebnis vor Steuern, weil der Zinsaufwand über die Umsatzkosten schon im
    Ergebnis steckt. Das wäre eine Branchenregel, Entscheidung Jakob.
- Aufwand: klein. Abnahme wie E1.

**E4 – Ergebnis vor Steuern unter anderem Begriff (4).**

- NVR und PHM melden nur `…BeforeIncomeTaxesDomestic` (keine Auslandsteile, also gleich der Summe).
- PSX meldet nur `…Domestic` und `…Foreign`.
- CASY hat keinen Begriff mit „BeforeIncomeTax“. Jahresüberschuss 714 + Steuern 223 = 937 Mio. USD steht dort unter
  `IncomeLossAttributableToParent`.
- Vorschlag: Ergebnis vor Steuern ableiten als Jahresüberschuss + `IncomeTaxExpenseBenefit` (neue Kennzahl
  „ertragsteuern“).
  - Probe: NVR 1.340 + 422 = 1.762 = Domestic. CASY 937.
- Danach vollständig:
  - PHM: Zinsaufwand vorhanden.
  - CASY: Zinsaufwand vorhanden.
  - PSX: nur zusammen mit E1, über `InterestAndDebtExpense`.
  - NVR bleibt ohne Zinsaufwand (E3).
- Aufwand: 1 Sitzung. Abnahme wie E1.

**E5 – Geschäftsjahr falsch erkannt (1): AMZN.**

- Belegt:
  - Das Geschäftsjahr t ist 30.09.2026.
  - Amazon meldet im 10-Q 12-Monats-Werte für Jahresüberschuss und operativen Cashflow (Free-Cashflow-Tabelle).
  - `abschluesse_am` erkennt jede Periode von 350–380 Tagen als Geschäftsjahr, gleich aus welchem Formular.
  - t besteht deshalb nur aus diesen zwei Werten: kein EBIT, Piotroski 6 Signale.
- Nicht nur heute:
  - Im Entwicklungs-Cache (Einreichungen bis 31.12.2024) hat AMZN 27 solche Quartalsenden ab 2016.
  - Amazon war im Backtest also regelmäßig mit einem Rumpfabschluss bewertet.
  - Gegenprobe über alle 782 Firmen des Entwicklungs-Caches: außer AMZN nur EMR mit 1 Quartalsende. Heute im Betrieb
    nur AMZN.
- Vorschlag: Ein Geschäftsjahr gilt nur, wenn mindestens ein Wert dafür aus einem 10-K, 10-KT oder 20-F stammt.
- Aufwand: 1 Sitzung.
- **Abnahme nötig:** Datenkorrektur mit Wirkung im Backtest (AMZN, EMR); Vergleich mit Quittungen.

### 1.3 Ohne Bewertungszeile (4) und Piotroski (1)

**N – keine Bewertungszeile (4).** Das sind echte Datenlagen, die sich von selbst erledigen.

- **FERG:**
  - Ferguson hat das Geschäftsjahr von Juli auf Dezember umgestellt.
  - Ein 10-KT für das Rumpfjahr August bis Dezember 2025 hat nur 5 Monate.
  - Letztes volles Geschäftsjahr: 31.07.2025. Am 18.11.2026 ist das mehr als 15 Monate her, also veraltet
    (`aktualitaet_monate`).
  - Das 10-K für 2026 kommt im Februar 2027.
- **SKYD:**
  - Skydance Corp (Paramount Skydance) teilt 2025 in Vorgänger- (01.01.–06.08.) und Nachfolgerperiode (08.08.–31.12.).
  - Für 2025 gibt es keinen 12-Monats-Wert.
  - Das jüngste volle Jahr ist 2024, also veraltet.
  - Das 10-K für 2026 behebt das.
- **HONA** (Honeywell Aerospace, abgespalten 29.06.2026) und **VYLR** (Vylor Inc.):
  - Bisher nur 10-Q, kein Geschäftsjahr.
  - Erstes 10-K im Februar/März 2027.
- Vorschlag: nichts tun. Abnahme: keine.

**P – Piotroski unter 7 Signalen (1): FDXF.**

- FedEx Freight ist abgespalten (erstes Geschäftsjahr 31.05.2026).
- Es fehlen Vorjahreswerte, nur 5 Signale.
- Der Filter wird nach der Regel vom 02.11.2026 übersprungen.
- Das gilt auch für Q (Qnity, abgespalten 11/2025, 6 Signale), gezählt in E1.
- Vorschlag: nichts tun.

### 1.4 Übersicht Vorschläge

| Schritt | Firmen | Aufwand | Abnahme |
| --- | --- | --- | --- |
| Datenkorrektur Marktwert ab 04.01.2027 (beschlossen) | 15 vollständig (M1 ohne LEN, M2) | 0 | nur Kontrolle am 04.01.2027 |
| Zinsbegriffe ergänzen (E1) | 8 sofort + PSX mit E4; Q bleibt Piotroski-unvollständig | < 1 Sitzung | ja |
| Zinssaldo (E2) | 6 | mit E1 | ja, Definitionsfrage |
| Ergebnis vor Steuern ableiten (E4) | CASY, PHM, PSX (mit E1) | 1 Sitzung | ja |
| Geschäftsjahr nur aus 10-K (E5) | AMZN (+ Backtest AMZN, EMR) | 1 Sitzung | ja |
| Streubesitz mit Ersatz-Aktienzahl prüfen (M3) | DDOG, TKO | 1 Sitzung | ja, inkl. Gegenprobe Index-Nachbau |
| Aktienzahl je Gattung aus Instanz (M4) | STZ, TSN | 1–2 Sitzungen | ja; Empfehlung: lassen |
| Branchenregel Bauträger (E3) | DHI, LEN, (NVR) | klein | ja, Definitionsfrage |
| neue 10-K abwarten (N) | FERG, SKYD, HONA, VYLR | 0 | nein |

Mit allen „ja“-Schritten außer M4 und E3 blieben am Ende etwa 9 unvollständige Firmen:

- STZ, TSN;
- DHI, GE, PCAR, LEN, NVR;
- Q und FDXF beim Piotroski.

E1, E2, E4 und E5 lassen sich als eine Datenkorrektur bündeln (ein Plan, eine Abnahme).

## 2. Folgen für Auswahl und Prognose-Engine

**Fundamental-Bücher (Stand der Rangliste vom 18.11.2026 im Vergleichslauf):**

- **Draußen sind nur die 4 Firmen ohne Bewertungszeile (N).** Sie stehen nicht in der Tabelle, also auch nicht in der
  Rangliste. Das entspricht der Aktualitätsregel.
- **Die übrigen 44 bleiben in der Auswahl.**
  - `rangliste()` filtert nur `ausgeschlossen`.
  - Ein fehlender Rang zählt nach `gesamtscore` (Regel 02.11.2026) als Median der Vergleichsgruppe, „nie besser“.
  - Ein fehlender Piotroski schließt nicht aus; der Filter wird übersprungen.
  - Rangliste A: alle 44 stehen unter 366 Titeln.
  - Rangliste B (nur Qualität) braucht E/P und EBIT/EV nicht; betroffen sind dort nur AMZN, Q und FDXF über den
    Piotroski.
- **Wirkung:**
  - Eine günstige Firma mit fehlendem Multiple wird zur Mitte gezogen, eine teure angehoben. Die Bewertungshälfte von
    A ist für diese 44 also verwässert.
  - In den Top 20: A nur NEM (Platz 7); B CASY (1), NEM (2), TKO (16). Für B spielt die Bewertungslücke keine Rolle.
- **Bestand (Journal, nur lesend):**
  - Von den 48 hält fundamental_a 1 Titel (NEM, 20 Positionen), fundamental_b ebenfalls NEM (19 Positionen).
  - NEM fehlt nur EBIT/EV (E2). Real-, Technik- und Regime-Buch sind nicht betroffen.

**Prognose-Engine (`docs/PROGNOSE.md`, 2.4):**

- Das Modell-Universum sind die Titel nach den Fundamental-Filtern. Die 4 Firmen ohne Bewertungszeile fehlen dort
  ganz; die 44 übrigen sind dabei.
- **Merkmal 2 (Bewertung)** ist `bewertung` aus `gesamtscore()`.
  - Dort ist der fehlende Rang schon durch den Gruppenmedian ersetzt.
  - Das Merkmal gilt deshalb als **vorhanden**. Die Regel „fehlt → r = 0,5, gezählt“ greift nicht, und die Lücke
    erscheint nicht in der Zählung je Merkmal.
  - Gleiches gilt für **Merkmal 1** (Piotroski bei AMZN, Q, FDXF).
  - Vorschlag: die Spalte `ersetzt` aus `gesamtscore` in den Bericht der Prognose-Engine übernehmen und mitzählen.
    Reine Berichtsfrage, Plan vor Phase 1.
- **Merkmal 5 (Größe)** nutzt den Marktwert.
  - Ohne Marktwert ist r = 0,5, gezählt.
  - Der erste Schnappschuss am 04.01.2027 fällt auf den Stichtag der Datenkorrektur Marktwert. Ab dann fehlt der
    Marktwert nur noch bei DDOG, TKO, STZ und TSN.
- **Training:**
  - Gelernt wird auf dem c3-Cache (2016–2024). Dort gelten dieselben Ersatzregeln.
  - AMZN ist dort wegen E5 regelmäßig mit Rumpfabschluss enthalten.

## 3. Vivmark Residential: Aktienzahl 375 → 775 Mio.

**Ursache: Fusion mit AvalonBay, Aktientausch, Vollzug 17.08.2026.** Belege aus der Instanz der 10-Q vom 09.11.2026
(`0001193125-26-453735`, gemeinsame Einreichung mit ERP Operating LP, CIK 931182):

- **Keine Gattung, keine Partnerschaftsanteile, keine falsche Einheit:**
  - `dei:EntityCommonStockSharesOutstanding` = 774.798.545 zum 30.10.2026.
  - Der Kontext hat nur die CIK 906107, ohne Dimension (keine `LegalEntityAxis`).
  - Einheit `shares`, `decimals="INF"`.
  - Die Partnerschaft hat eigene Registrierungsdaten in der Instanz. Ihre Einheiten sind nicht diese Zahl.
  - `us-gaap:CommonStockSharesOutstanding` zum 30.09.2026 = 773.374.666, ebenfalls ohne Dimension.
- **Rechnung geht auf:**
  - AvalonBay-Aktien zum 17.08.2026 (Kontext `BusinessAcquisitionAxis`/`AvalonBayMember`) = 142.612.000.
  - Umtauschverhältnis `BusinessCombinationSharesExchangeRatio` 2,793.
  - Das ergibt 398,3 Mio. neue Aktien. Plus 374,9 Mio. bisherige (10-Q Juli) = 773,3 Mio. ≈ 773,4 Mio.
- **AvalonBay ist buchhalterischer Erwerber:**
  - Die Instanz meldet für den 31.12.2025 `CommonStockSharesOutstanding` = 391.245.275.
  - Das ist genau AvalonBays Bestand zum 31.12.2025 (140.080.657, companyfacts CIK 915912) × 2,793.
  - Equity Residential hatte zum selben Tag 377,5 Mio. (10-K vom 13.02.2026).
  - Die Vergleichszahlen der 10-Q sind also AvalonBays Geschichte. Dazu passen `vmrk:MergerWithEquityResidential` und
    ein erworbener Stimmanteil von 51 %.
- **In der Bewertung:** keine Wirkung. Vivmark ist ein REIT (SIC 6798), also Finanzwert und ausgeschlossen.

**Kann das Muster bei bewerteten Firmen auftreten? Ja, mit zwei Folgen:**

1. **Fusion mit Aktienausgabe:**
   - Zwischen Vollzug und der ersten Einreichung danach gilt die alte Deckblatt-Zahl mit dem neuen Kurs.
   - Der Marktwert ist dann zu klein, E/P und EBIT/EV zu hoch. Die Firma wirkt zu günstig.
   - Bei Vivmark wären es knapp 3 Monate gewesen (17.08. bis 09.11.2026), mit halbem Marktwert.
   - Die Streubesitzprüfung fängt das nicht ab. Der Streubesitz stammt aus der Zeit vor der Fusion und passt zur alten
     Zahl.
   - Heute in der Bewertung: SWKS. Deckblatt 234,9 Mio. (10-Q vom 10.11.2026) gegen 150,0 Mio. gewichtete Basic-Zahl
     des Quartals, Faktor 1,57; die frische Deckblatt-Zahl wird schon genutzt.
2. **Umgekehrter Unternehmenserwerb:**
   - Unter der alten CIK stehen ab dem Vollzug die Zahlen einer anderen Firma.
   - Nach der Erstmeldungsregel bleiben die alten Werte der Rechtsnachfolgerin (Equity Residential) für 2025 gültig.
   - Das nächste 10-K vergleicht aber das kombinierte Jahr mit AvalonBays Vorjahr.
   - Piotroski-Veränderungen (t gegen t−1), Accruals und EQ_OFFER mischen dann zwei Firmen.
   - Der Code erkennt das nicht.
   - Vorschlag: bei einem Sprung der Deckblatt-Zahl um mehr als 25 % eine Meldung im SEC-Lauf. Sie wäre wie bei
     Vivmark im Schatten schon sichtbar. Erst einmal nur melden, nichts automatisch.
   - Aufwand: klein. Abnahme: Test, keine Wirkung auf die Bewertung.

Nebenbei aus derselben Prüfung (Deckblatt gegen Basic-Zahl, Abweichung über 25 %):

- **Alte Deckblatt-Zahlen:**
  - AOS (2015), NKE (2015), CHTR (2016), MA (2010) und CMCSA (2010) haben nur alte Deckblatt-Zahlen.
  - Die Altrechnung nutzt sie heute noch.
  - Die Datenkorrektur Marktwert ersetzt sie ab 04.01.2027, weil sie älter als 15 Monate sind.
- **Basic-Zahl in falscher Größenordnung:**
  - MCD (706,6 statt rund 706 Mio., ohne Skalierung gemeldet) und AMCR (1,5 Mio. gegen 462 Mio. Deckblatt).
  - Unschädlich, solange die Deckblatt-Zahl frisch ist. Als Ersatz wären sie falsch.

## 4. Nebenbefund: langfristige Schulden als 0 angesetzt

- `_ableiten` setzt `langfristige_finanzschulden` = 0, wenn weder `LongTermDebtNoncurrent` noch `LongTermDebt` im Jahr
  t steht und eine Bilanzsumme vorliegt.
- Am 18.11.2026 trifft das 104 von 398 bewerteten Firmen. 87 davon haben einen EBIT/EV-Wert, der EV ist dort zu klein.
- 70 der 104 melden die Schulden unter einem anderen Begriff, meist `LongTermDebtAndCapitalLeaseObligations`
  (ASC 842). Beispiele: KO, VZ, XOM, RTX, CVS, MDLZ, CMCSA, ORCL.
- Die übrigen sind teils wirklich schuldenfrei (z. B. PLTR, ANET, ISRG).
- Das ist kein Vollständigkeitsfehler: Der Wert ist da, aber falsch. Er verzerrt die Bewertungshälfte von Buch A
  vermutlich stärker als die 48 Lücken.
- Vorschlag:
  - `LongTermDebtAndCapitalLeaseObligations` (und ggf. `LongTermDebtAndFinanceLeaseObligations`) an die Liste anhängen.
  - Die Ableitung „0“ nur noch, wenn auch diese fehlen.
- Abnahme: ja, wie E1. Wirkt auch im Backtest.

## 5. Offene Entscheidungen für Jakob

1. Ob und wann E1, E2, E4 und E5 als eine Datenkorrektur geplant werden. E2 ist eine Definitionsfrage.
2. Ob die Liste der langfristigen Schulden ergänzt wird (Abschnitt 4).
3. M3: Streubesitzprüfung mit Ersatz-Aktienzahl (Regel der Datenbasis).
4. M4 und E3: bewusst fehlend lassen oder eigene Regel.
5. Prognose-Engine: Zählung `ersetzt` in den Bericht übernehmen.
6. Meldung bei Sprüngen der Aktienzahl (Fusion, umgekehrter Erwerb).
7. Ob der Inhalt dieses Berichts (SEC-Einreichungen 2025/2026 aus dem Betriebs-Cache) in `docs/TRESOR_BEKANNT.md`
   vermerkt wird. Er enthält keine Wertentwicklung.
