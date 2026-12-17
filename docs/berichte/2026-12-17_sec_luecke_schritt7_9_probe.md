# SEC-Lücke A2, Schritte 7–9: Probe des SEC-Laufs offline (17.12.2026)

Aufruf: `tools/sec_aktualisieren.py --probe --offline --instanzen-aus daten/betrieb/probe/sec_c3_c5`. Er läuft nur in
der Probe-Schicht `daten/betrieb/probe/cache`, ohne jeden Netzzugriff (die Sitzung verweigert ihn, versucht: 0).
companyfacts und submissions kommen aus dem Betriebs-Cache. Die 65 Instanzen stammen aus der Abnahme-Schicht C3–C5.
Lauftag 17.12.2026, also vor `scharf_ab` 16.01.2027: **Schatten.** C4 lief außen herum mit derselben SHA-Liste wie in
der Abnahme.

## Ergebnis

- **SEC-Lauf:** erfolgreich, Ausgang 0. 515 CIKs: 514 übernommen, 1 „alter Stand“ (quittierte SIC-Verletzung 1288776,
  wie bisher).
- **Ergänzung:** 39 CIKs ergänzt, keine Prüfregel-Verletzung, kein Fehler.
  - Darunter sind die Versorger der Gruppe „bekannt“, Clorox, S&P Global, Edison und ConEd.
  - Dazu kommen Finanzwerte (REITs, Citigroup), die nicht in der Bewertung stehen, sowie Cardinal Health, Ross Stores,
    United Rentals, Dow, Williams und Constellation. Das sind dieselben Funde wie in der Abnahme C5 (A8).
- **Ohne Ergänzung:**
  - A. O. Smith: keine neuen Fakten.
  - CIK 47111 (2 Einreichungen) und 2041610: keine Fakten der genutzten Begriffe.
- **Schatten:** Bei Scharfschaltung änderten sich die Eingänge der Bewertung bei 33 Firmen.
  - Clorox: alle Jahreswerte von GJ 2025 auf GJ 2026.
  - Übrige Firmen: die Deckblatt-Aktienzahl `aktien_ausstehend`.
  - Auffällig: Vivmark Residential (CIK 906107, REIT, nicht in der Bewertung) mit 375 → 775 Mio. Aktien. Das ist nicht
    untersucht.
- **C4 bestanden:** 29.776 Dateien (SHA-256) unter `daten/cache` und `daten/betrieb/cache` gleich, 0
  geändert/neu/fehlend. Außerhalb der Schicht hat sich nur `betrieb/betriebsfreigaben.log` geändert (Protokoll des
  Betriebsmodus, wie in jeder Probe).

## Ausgabe des Laufs

Nach der Probe wurde nur die Anzeige geändert: Die Sammelzeile (Kurzfassung, Telegram) nennt höchstens 8 neue
Firmen und dann „und N weitere“. Unten steht noch die volle Liste.

```
=== SEC-Aktualisierung 17.12.2026 12:35:50 (Probe) ===
SEC-Cache des Betriebs: daten/betrieb/cache (übernommen am 24.11.2026 11:12, 6907 Dateien)
515 CIKs (heutige Mitglieder des Betriebsuniversums plus Vorgänger)
Probe offline: 65 Instanzen aus C:\Users\jakob\Projekte\tradingbot\daten\betrieb\probe\sec_c3_c5\betrieb\cache\sec\instanzen in die Schicht kopiert
  50/515 CIK 40533: übernommen – 0 neue Erstmeldungen
  100/515 CIK 80424: übernommen – 0 neue Erstmeldungen
  150/515 CIK 354190: übernommen – 0 neue Erstmeldungen
  200/515 CIK 820313: übernommen – 0 neue Erstmeldungen
  250/515 CIK 909832: übernommen – 0 neue Erstmeldungen
  300/515 CIK 1037868: übernommen – 0 neue Erstmeldungen
  350/515 CIK 1121788: übernommen – 0 neue Erstmeldungen
  382/515 CIK 1288776: alter Stand – 0 neue Erstmeldungen; SIC-Historie geändert: bisher [11.02.2016: 7370], neu [12.02.2010: 7370]
  400/515 CIK 1375365: übernommen – 0 neue Erstmeldungen
  450/515 CIK 1579241: übernommen – 0 neue Erstmeldungen
  500/515 CIK 1957132: übernommen – 0 neue Erstmeldungen
  515/515 CIK 2128626: übernommen – 0 neue Erstmeldungen

=== Ergebnis (Probe, nur Schicht) ===
erfolgreich: True
CIKs: 515 (übernommen 514, alter Stand 1, Fehler 0, ohne Daten 0)
neue Erstmeldungen: 0 in 0 CIKs
SIC: 0 CIKs mit neuen Einträgen
Anfragen: 0 {}, Status {}, höchste Rate 0/s
Daten: 0,0 MB übertragen, 0,0 MB entpackt
Dauer: Abruf 250.2 s, Übernahme vorher 0.0 s
Hinweise (nachgelieferte Einreichungen vor der Grenze): 0
QUITTIERT: SEC-Prüfregel verletzt, CIK 1288776 behält den alten Stand: 0 neue Erstmeldungen; SIC-Historie geändert: bisher [11.02.2016: 7370], neu [12.02.2010: 7370] (quittiert 24.11.2026: Startdatum verschoben, Code unverändert, Jakob 23.11.)

=== SEC-Ergänzung (Lücke A2) ===
SEC-Ergänzung (Schatten bis 16.01.2027); 39 Firmen ergänzt; neu: ALLIANT ENERGY CORPORATION, AMEREN CORP, American Electric Power Company, Inc., BXP, INC., CENTERPOINT ENERGY INC, CMS ENERGY CORP, CONSOLIDATED EDISON INC, CONSTELLATION ENERGY CORPORATION, Cardinal Health, Inc., Citigroup Inc, DIGITAL REALTY TRUST, INC., DOMINION ENERGY, INC, DTE ENERGY CO, Dow Inc., Duke Energy CORP, EDISON INTERNATIONAL, ENTERGY CORP /DE/, ESSEX PROPERTY TRUST, INC., EVERSOURCE ENERGY, EXELON CORPORATION, Evergy, Inc., FEDERAL REALTY INVESTMENT TRUST, FIRSTENERGY CORP, Kimco Realty Corporation, MID-AMERICA APARTMENT COMMUNITIES, INC., NEXTERA ENERGY INC, PG&E CORP, PPL Corp, PUBLIC SERVICE ENTERPRISE GROUP INC, Prologis, Inc., REGENCY CENTERS CORPORATION, Ross Stores, Inc., S&P Global Inc., SEMPRA, SOUTHERN CO, THE CLOROX COMPANY, United Rentals, Inc., Vivmark Residential, WILLIAMS COMPANIES, INC.; bei Scharfschaltung änderten sich 33 Firmen; keine Meldungen
Ergänzung übernommen: American Electric Power Company, Inc. (CIK 4904) – 2 Einreichungen ergänzt (0000004904-26-000059, 0000004904-26-000072); P2: 72 neue Erstmeldungen, davon 72 aus 2 nachgelieferten Einreichungen
Ergänzung übernommen: THE CLOROX COMPANY (CIK 21076) – 1 Einreichungen ergänzt (0000021076-26-000034); P2: 13 neue Erstmeldungen, davon 13 aus 1 nachgelieferten Einreichungen
Ergänzung übernommen: FEDERAL REALTY INVESTMENT TRUST (CIK 34903) – 2 Einreichungen ergänzt (0000034903-26-000042, 0000034903-26-000056); P2: 58 neue Erstmeldungen, davon 58 aus 2 nachgelieferten Einreichungen
Ergänzung CIK 47111: 0000047111-25-000055: keine Fakten der genutzten Begriffe – keine Ergänzung
Ergänzung CIK 47111: 0000047111-25-000061: keine Fakten der genutzten Begriffe – keine Ergänzung
Ergänzung übernommen: S&P Global Inc. (CIK 64040) – 1 Einreichungen ergänzt (0000064040-25-000052); P2: 2 neue Erstmeldungen, davon 2 aus 1 nachgelieferten Einreichungen
Ergänzung übernommen: ENTERGY CORP /DE/ (CIK 65984) – 2 Einreichungen ergänzt (0000065984-26-000283, 0000065984-26-000325); P2: 70 neue Erstmeldungen, davon 70 aus 2 nachgelieferten Einreichungen
Ergänzung übernommen: EVERSOURCE ENERGY (CIK 72741) – 1 Einreichungen ergänzt (0001628280-26-071541); P2: 33 neue Erstmeldungen, davon 33 aus 1 nachgelieferten Einreichungen
Ergänzung CIK 91142: 0000091142-25-000036: keine neuen Fakten (68 schon in den companyfacts) – keine Ergänzung
Ergänzung übernommen: SOUTHERN CO (CIK 92122) – 2 Einreichungen ergänzt (0000092122-26-000054, 0000092122-26-000069); P2: 54 neue Erstmeldungen, davon 54 aus 2 nachgelieferten Einreichungen
Ergänzung übernommen: WILLIAMS COMPANIES, INC. (CIK 107263) – 1 Einreichungen ergänzt (0000107263-26-000036); P2: 38 neue Erstmeldungen, davon 38 aus 1 nachgelieferten Einreichungen
Ergänzung übernommen: ALLIANT ENERGY CORPORATION (CIK 352541) – 2 Einreichungen ergänzt (0000352541-26-000043, 0000352541-26-000047); P2: 82 neue Erstmeldungen, davon 82 aus 2 nachgelieferten Einreichungen
Ergänzung übernommen: DOMINION ENERGY, INC (CIK 715957) – 2 Einreichungen ergänzt (0001193125-26-327487, 0001193125-26-440697); P2: 70 neue Erstmeldungen, davon 70 aus 2 nachgelieferten Einreichungen
Ergänzung übernommen: Cardinal Health, Inc. (CIK 721371) – 1 Einreichungen ergänzt (0000721371-26-000018); P2: 39 neue Erstmeldungen, davon 39 aus 1 nachgelieferten Einreichungen
Ergänzung übernommen: Ross Stores, Inc. (CIK 745732) – 1 Einreichungen ergänzt (0000745732-26-000050); P2: 33 neue Erstmeldungen, davon 33 aus 1 nachgelieferten Einreichungen
Ergänzung übernommen: NEXTERA ENERGY INC (CIK 753308) – 2 Einreichungen ergänzt (0000753308-26-000060, 0000753308-26-000081); P2: 64 neue Erstmeldungen, davon 64 aus 2 nachgelieferten Einreichungen
Ergänzung übernommen: PUBLIC SERVICE ENTERPRISE GROUP INC (CIK 788784) – 1 Einreichungen ergänzt (0001193125-26-443789); P2: 30 neue Erstmeldungen, davon 30 aus 1 nachgelieferten Einreichungen
Ergänzung übernommen: CMS ENERGY CORP (CIK 811156) – 1 Einreichungen ergänzt (0000811156-26-000032); P2: 36 neue Erstmeldungen, davon 36 aus 1 nachgelieferten Einreichungen
Ergänzung übernommen: EDISON INTERNATIONAL (CIK 827052) – 1 Einreichungen ergänzt (0000827052-26-000059); P2: 36 neue Erstmeldungen, davon 36 aus 1 nachgelieferten Einreichungen
Ergänzung übernommen: Citigroup Inc (CIK 831001) – 3 Einreichungen ergänzt (0000831001-26-000019, 0000831001-26-000045, 0000831001-26-000056); P2: 71 neue Erstmeldungen, davon 71 aus 3 nachgelieferten Einreichungen
Ergänzung übernommen: Kimco Realty Corporation (CIK 879101) – 1 Einreichungen ergänzt (0001193125-26-437341); P2: 33 neue Erstmeldungen, davon 33 aus 1 nachgelieferten Einreichungen
Ergänzung übernommen: Vivmark Residential (CIK 906107) – 1 Einreichungen ergänzt (0001193125-26-453735); P2: 41 neue Erstmeldungen, davon 41 aus 1 nachgelieferten Einreichungen
Ergänzung übernommen: REGENCY CENTERS CORPORATION (CIK 910606) – 2 Einreichungen ergänzt (0001193125-26-330021, 0001193125-26-451423); P2: 54 neue Erstmeldungen, davon 54 aus 2 nachgelieferten Einreichungen
Ergänzung übernommen: MID-AMERICA APARTMENT COMMUNITIES, INC. (CIK 912595) – 2 Einreichungen ergänzt (0001193125-26-326153, 0001193125-26-437813); P2: 60 neue Erstmeldungen, davon 60 aus 2 nachgelieferten Einreichungen
Ergänzung übernommen: ESSEX PROPERTY TRUST, INC. (CIK 920522) – 1 Einreichungen ergänzt (0000920522-26-000030); P2: 33 neue Erstmeldungen, davon 33 aus 1 nachgelieferten Einreichungen
Ergänzung übernommen: PPL Corp (CIK 922224) – 2 Einreichungen ergänzt (0000922224-26-000044, 0000922224-26-000052); P2: 68 neue Erstmeldungen, davon 68 aus 2 nachgelieferten Einreichungen
Ergänzung übernommen: DTE ENERGY CO (CIK 936340) – 2 Einreichungen ergänzt (0000936340-26-000146, 0000936340-26-000169); P2: 62 neue Erstmeldungen, davon 62 aus 2 nachgelieferten Einreichungen
Ergänzung übernommen: AMEREN CORP (CIK 1002910) – 1 Einreichungen ergänzt (0001002910-26-000032); P2: 35 neue Erstmeldungen, davon 35 aus 1 nachgelieferten Einreichungen
Ergänzung übernommen: PG&E CORP (CIK 1004980) – 1 Einreichungen ergänzt (0001004980-26-000055); P2: 31 neue Erstmeldungen, davon 31 aus 1 nachgelieferten Einreichungen
Ergänzung übernommen: FIRSTENERGY CORP (CIK 1031296) – 2 Einreichungen ergänzt (0001031296-26-000123, 0001031296-26-000144); P2: 64 neue Erstmeldungen, davon 64 aus 2 nachgelieferten Einreichungen
Ergänzung übernommen: SEMPRA (CIK 1032208) – 2 Einreichungen ergänzt (0001032208-26-000045, 0001032208-26-000054); P2: 64 neue Erstmeldungen, davon 64 aus 2 nachgelieferten Einreichungen
Ergänzung übernommen: BXP, INC. (CIK 1037540) – 1 Einreichungen ergänzt (0001037540-26-000043); P2: 32 neue Erstmeldungen, davon 32 aus 1 nachgelieferten Einreichungen
Ergänzung übernommen: Prologis, Inc. (CIK 1045609) – 2 Einreichungen ergänzt (0001193125-26-323746, 0001193125-26-436160); P2: 65 neue Erstmeldungen, davon 65 aus 2 nachgelieferten Einreichungen
Ergänzung übernommen: CONSOLIDATED EDISON INC (CIK 1047862) – 1 Einreichungen ergänzt (0001047862-26-000142); P2: 31 neue Erstmeldungen, davon 31 aus 1 nachgelieferten Einreichungen
Ergänzung übernommen: United Rentals, Inc. (CIK 1067701) – 1 Einreichungen ergänzt (0001067701-26-000026); P2: 35 neue Erstmeldungen, davon 35 aus 1 nachgelieferten Einreichungen
Ergänzung übernommen: EXELON CORPORATION (CIK 1109357) – 2 Einreichungen ergänzt (0001109357-26-000080, 0001109357-26-000095); P2: 64 neue Erstmeldungen, davon 64 aus 2 nachgelieferten Einreichungen
Ergänzung übernommen: CENTERPOINT ENERGY INC (CIK 1130310) – 2 Einreichungen ergänzt (0001130310-26-000041, 0001130310-26-000048); P2: 70 neue Erstmeldungen, davon 70 aus 2 nachgelieferten Einreichungen
Ergänzung übernommen: DIGITAL REALTY TRUST, INC. (CIK 1297996) – 2 Einreichungen ergänzt (0001104659-26-089296, 0001104659-26-120710); P2: 60 neue Erstmeldungen, davon 60 aus 2 nachgelieferten Einreichungen
Ergänzung übernommen: Duke Energy CORP (CIK 1326160) – 2 Einreichungen ergänzt (0001326160-26-000040, 0001326160-26-000051); P2: 66 neue Erstmeldungen, davon 66 aus 2 nachgelieferten Einreichungen
Ergänzung übernommen: Evergy, Inc. (CIK 1711269) – 2 Einreichungen ergänzt (0001711269-26-000100, 0001711269-26-000117); P2: 68 neue Erstmeldungen, davon 68 aus 2 nachgelieferten Einreichungen
Ergänzung übernommen: Dow Inc. (CIK 1751788) – 1 Einreichungen ergänzt (0001751788-26-000147); P2: 37 neue Erstmeldungen, davon 37 aus 1 nachgelieferten Einreichungen
Ergänzung übernommen: CONSTELLATION ENERGY CORPORATION (CIK 1868275) – 1 Einreichungen ergänzt (0001868275-26-000119); P2: 37 neue Erstmeldungen, davon 37 aus 1 nachgelieferten Einreichungen
Ergänzung CIK 2041610: 0001140361-26-016758: keine Fakten der genutzten Begriffe – keine Ergänzung
SCHATTEN American Electric Power Company, Inc. (CIK 4904): aktien_ausstehend 2026-05-05 544 Mio. → 2026-10-28 545 Mio.
SCHATTEN THE CLOROX COMPANY (CIK 21076): umsatz 2025-06-30 7.104 Mio. → 2026-06-30 6.720 Mio.; umsatzkosten 2025-06-30 3.891 Mio. → 2026-06-30 3.876 Mio.; bruttoergebnis 2025-06-30 3.213 Mio. → 2026-06-30 2.844 Mio.; jahresueberschuss 2025-06-30 810 Mio. → 2026-06-30 601 Mio.; operativer_cashflow 2025-06-30 981 Mio. → 2026-06-30 612 Mio.; abschreibungen 2025-06-30 219 Mio. → 2026-06-30 247 Mio.; vertriebs_verwaltungskosten 2025-06-30 1.124 Mio. → 2026-06-30 1.066 Mio.; zinsaufwand 2025-06-30 88 Mio. → 2026-06-30 130 Mio.; gewichtete_aktien 2025-06-30 124 Mio. → 2026-06-30 122 Mio.; bilanzsumme 2025-06-30 5.561 Mio. → 2026-06-30 7.794 Mio.; umlaufvermoegen 2025-06-30 1.608 Mio. → 2026-06-30 1.824 Mio.; kurzfristige_verbindlichkeiten 2025-06-30 1.919 Mio. → 2026-06-30 2.773 Mio.; verbindlichkeiten 2025-06-30 5.079 Mio. → 2026-06-30 7.542 Mio.; langfristige_finanzschulden 2025-06-30 2.484 Mio. → 2026-06-30 3.981 Mio.; eigenkapital 2025-06-30 321 Mio. → 2026-06-30 90 Mio.; gewinnruecklagen 2025-06-30 432 Mio. → 2026-06-30 386 Mio.; forderungen 2025-06-30 821 Mio. → 2026-06-30 791 Mio.; sachanlagen_netto 2025-06-30 1.267 Mio. → 2026-06-30 1.512 Mio.; zahlungsmittel 2025-06-30 167 Mio. → 2026-06-30 143 Mio.; ergebnis_vor_steuern 2025-06-30 1.078 Mio. → 2026-06-30 791 Mio.; langfristige_schulden_kurzfristiger_teil 2025-06-30 0 → 2026-06-30 1 Mio.; kurzfristige_kredite 2025-06-30 4 Mio. → 2026-06-30 1.086 Mio.; eigenkapital_inkl_minderheiten 2025-06-30 482 Mio. → 2026-06-30 252 Mio.
SCHATTEN FEDERAL REALTY INVESTMENT TRUST (CIK 34903): aktien_ausstehend 2026-04-28 86 Mio. → 2026-10-26 86 Mio.
SCHATTEN ENTERGY CORP /DE/ (CIK 65984): aktien_ausstehend 2026-03-31 458 Mio. → 2026-10-30 478 Mio.
SCHATTEN EVERSOURCE ENERGY (CIK 72741): aktien_ausstehend 2026-07-31 377 Mio. → 2026-10-31 377 Mio.
SCHATTEN SOUTHERN CO (CIK 92122): aktien_ausstehend 2026-03-31 1.127 Mio. → 2026-09-30 1.164 Mio.
SCHATTEN WILLIAMS COMPANIES, INC. (CIK 107263): aktien_ausstehend 2026-07-30 1.223 Mio. → 2026-10-29 1.250 Mio.
SCHATTEN ALLIANT ENERGY CORPORATION (CIK 352541): aktien_ausstehend 2026-03-31 258 Mio. → 2026-09-30 259 Mio.
SCHATTEN DOMINION ENERGY, INC (CIK 715957): aktien_ausstehend 2026-04-24 879 Mio. → 2026-10-23 880 Mio.
SCHATTEN Ross Stores, Inc. (CIK 745732): aktien_ausstehend 2026-08-14 319 Mio. → 2026-11-13 318 Mio.
SCHATTEN NEXTERA ENERGY INC (CIK 753308): aktien_ausstehend 2026-03-31 2.085 Mio. → 2026-09-30 2.097 Mio.
SCHATTEN PUBLIC SERVICE ENTERPRISE GROUP INC (CIK 788784): aktien_ausstehend 2026-07-20 498 Mio. → 2026-10-20 499 Mio.
SCHATTEN CMS ENERGY CORP (CIK 811156): aktien_ausstehend 2026-07-13 314 Mio. → 2026-10-12 314 Mio.
SCHATTEN Citigroup Inc (CIK 831001): aktien_ausstehend 2026-01-31 1.749 Mio. → 2026-09-30 1.655 Mio.
SCHATTEN Kimco Realty Corporation (CIK 879101): aktien_ausstehend 2026-07-28 671 Mio. → 2026-10-21 664 Mio.
SCHATTEN Vivmark Residential (CIK 906107): aktien_ausstehend 2026-07-24 375 Mio. → 2026-10-30 775 Mio.
SCHATTEN REGENCY CENTERS CORPORATION (CIK 910606): aktien_ausstehend 2026-04-30 183 Mio. → 2026-11-03 183 Mio.
SCHATTEN MID-AMERICA APARTMENT COMMUNITIES, INC. (CIK 912595): aktien_ausstehend 2026-04-27 116 Mio. → 2026-10-26 116 Mio.
SCHATTEN ESSEX PROPERTY TRUST, INC. (CIK 920522): aktien_ausstehend 2026-07-23 64 Mio. → 2026-10-21 64 Mio.
SCHATTEN PPL Corp (CIK 922224): aktien_ausstehend 2026-04-30 752 Mio. → 2026-10-30 753 Mio.
SCHATTEN DTE ENERGY CO (CIK 936340): aktien_ausstehend 2026-03-31 208 Mio. → 2026-09-30 208 Mio.
SCHATTEN AMEREN CORP (CIK 1002910): aktien_ausstehend 2026-07-30 277 Mio. → 2026-10-30 277 Mio.
SCHATTEN PG&E CORP (CIK 1004980): aktien_ausstehend 2026-07-15 2.680 Mio. → 2026-10-14 2.680 Mio.
SCHATTEN FIRSTENERGY CORP (CIK 1031296): aktien_ausstehend 2026-03-31 578 Mio. → 2026-09-30 579 Mio.
SCHATTEN SEMPRA (CIK 1032208): aktien_ausstehend 2026-05-04 654 Mio. → 2026-11-02 654 Mio.
SCHATTEN BXP, INC. (CIK 1037540): aktien_ausstehend 2026-07-31 160 Mio. → 2026-10-30 160 Mio.
SCHATTEN Prologis, Inc. (CIK 1045609): aktien_ausstehend 2026-04-28 932 Mio. → 2026-10-26 951 Mio.
SCHATTEN EXELON CORPORATION (CIK 1109357): aktien_ausstehend 2026-03-31 1.023 Mio. → 2026-09-30 1.035 Mio.
SCHATTEN CENTERPOINT ENERGY INC (CIK 1130310): aktien_ausstehend 2026-04-15 654 Mio. → 2026-10-21 663 Mio.
SCHATTEN DIGITAL REALTY TRUST, INC. (CIK 1297996): aktien_ausstehend 2026-04-29 351 Mio. → 2026-10-27 378 Mio.
SCHATTEN Duke Energy CORP (CIK 1326160): aktien_ausstehend 2026-04-30 780 Mio. → 2026-10-31 780 Mio.
SCHATTEN Evergy, Inc. (CIK 1711269): aktien_ausstehend 2026-04-30 231 Mio. → 2026-10-30 234 Mio.
SCHATTEN CONSTELLATION ENERGY CORPORATION (CIK 1868275): aktien_ausstehend 2026-07-31 354 Mio. → 2026-10-31 352 Mio.
Probe offline: Netzzugriffe versucht: 0
Probe offline: Vorwarnung Abspaltung ausgelassen (braucht Netz)
Ausgang 0
```

C4 (außen herum):

```
C4: 29776 Dateien (SHA-256) vorher, 29776 nachher, geändert/neu/fehlend: 0 []
C4 Zusatz: Dateien unter daten/ außerhalb daten/betrieb/probe mit anderer Größe/Änderungszeit: 1 ['betrieb/betriebsfreigaben.log']
```
