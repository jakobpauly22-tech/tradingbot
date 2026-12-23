# Umsatzbegriff: Befund, Wirkung zum 04.01.2027 und Vorschlag

Erstellt am 23.12.2026 auf Auftrag von Jakob. **Nur Befund und Vorschlag, nichts geändert.** Code, Konfiguration,
Journal und Betriebsdaten sind unverändert; gerechnet wurde auf Kopien in eigenen Probe-Schichten. Tresor geschlossen.

## Entscheidungen von Jakob (23.12.2026)

1. Die Umsatzregel (Abschnitt 6) ist für Fundamental A und B freigegeben: Bau und Test nach dem 05.01.2027, wirksam ab der
   Umschichtung im April 2027 (`docs/ROADMAP.md`). Beim Bau wird die offene Lücke aus Abschnitt 5 mitgeprüft. Der gewertete
   Rücktest wird ohne eigene Freigabe nicht neu gerechnet.
2. Dieselbe Regel steht im Entwurf von Prognose Version 2 (`docs/PROGNOSE.md`, E3), noch ohne Bau.
3. TKO wird am 04.01.2027 nach der geltenden Regel behandelt, ohne Ausnahme. Das vergleichbare Vorjahr wird für A und B
   später eigens geprüft, für Version 2 zuerst gezählt.

## Ergebnis in Kürze

- **Letzte drei Geschäftsjahre:** Bei 4 Firmen ist der Umsatz des Bots falsch. RSG und HAS enthalten konzerninterne
  Umsätze (zu hoch), NTAP und GIS nur einen Teil oder etwas Fremdes (zu niedrig). Bei 7 weiteren Firmen fehlt der
  Umsatz oder ist unvollständig.
- **Umschichtung am 04.01.2027:** Mit berichtigten Umsätzen bleibt die Auswahl von Fundamental A und B gleich.
- **Nebenbefund TKO:** Buch B würde TKO kaufen, weil der Umsatz scheinbar stark steigt. Grund ist eine Übernahme, nicht
  Wachstum. Mit vergleichbarem Vorjahr käme FICO statt TKO ins Buch.
- **Rücktest von A:** direkt betroffen, bei zwei Titeln (CAG und GIS). Das Gesamturteil „verfehlt“ ändert sich nach
  meiner Einschätzung nicht.

## 1. Vorgehen

Die Umsatzregel nimmt den zuerst gemeldeten Wert. Meldet eine Firma am selben Tag mehrere Umsatzbegriffe, gewinnt immer
`Revenues`. Als Maßstab dient die Umsatzzeile der Gewinn- und Verlustrechnung (GuV) aus dem Jahresbericht bei der SEC.

- Geprüft: S&P 500 ohne Finanzwerte, 397 Firmen, je drei Geschäftsjahre.
- Für 390 Firmen war der Vergleich automatisch möglich. 12 von 402 abgefragten Firmen wurden einzeln angesehen
  (5 davon haben im Betrieb keine Branchennummer oder noch keinen eigenen Jahresbericht: XOM, LNG, HONA, VYLR, ROIV).
- Weicht ein Vorjahr ab, wurde zusätzlich der Jahresbericht des betreffenden Jahres gelesen. So lassen sich Fehler von
  späteren Anpassungen (Verkauf oder Abspaltung einer Sparte) trennen.

## 2. Welche Firmen sind betroffen?

Bei 39 Firmen unterscheiden sich `Revenues` und der Umsatz aus Kundenverträgen um mehr als 0,5 %. Bei 35 davon ist das
berechtigt: Der Umsatz des Bots stimmt mit der GuV überein. Von den 105 Firmen, die nur `Revenues` melden, stimmen alle.

| Firma | Geschäftsjahr bis | Bot (Mio. $) | GuV (Mio. $) | Ursache |
| --- | --- | ---: | ---: | --- |
| RSG | 31.12.2025 | 19.027 | 16.591 | 2.436 konzernintern, im Segmentteil belegt |
| RSG | 31.12.2024 | 18.418 | 16.032 | wie oben |
| RSG | 31.12.2023 | 17.279 | 14.965 | wie oben |
| HAS | 28.12.2025 | 5.366 | 4.701 | 664,6 konzernintern, im Segmentteil belegt |
| HAS | 29.12.2024 | 4.746 | 4.136 | wie oben |
| NTAP | 24.04.2026 | 6.237 | 6.925 | nur Sparte Hybrid Cloud; das Vorjahr ist richtig (6.572) |
| GIS | 26.05.2024 | 2.038 | 19.857 | Umsatz der Gemeinschaftsunternehmen CPW und HDJ, nicht von GIS |

**Fehlend oder unvollständig** (der Begriff der GuV steht nicht in unserer Liste):

- Umsatz fehlt ganz: XEL, DTE und APA.
- LHX: Für 2025 fehlt die Summe in den Daten der Firma selbst.
- Nur der Vertragsumsatz ist erfasst (letztes Geschäftsjahr, Mio. $): NEE 25.800 statt 27.412, DUK 31.741 statt 32.237,
  AWK 5.121 statt 5.140.

**Gehaltene Titel und Top 40 von A und B** (65 Titel): 61 stimmen mit der GuV überein. Falsch sind RSG (gehalten in B) und
NTAP (nicht gehalten). Ohne Umsatz sind APA (gehalten in A) und LHX. Die auffälligen Titel WMB und WMT sind richtig; bei
WMT sind es Mitgliedsbeiträge.

**Seit wann:**

| Firma | Falsch in den Geschäftsjahren |
| --- | --- |
| RSG | seit 2013, in fast allen geprüften Jahren |
| HAS | 2015 und 2016 (Teilumsatz), wieder seit 2024 (konzernintern) |
| GIS | 2021 bis 2024 |
| NTAP | erst seit dem Jahresbericht vom 05.06.2026 |

## 3. Wirkung zum 04.01.2027

Gerechnet auf einer Kopie, Stichtag 21.12.2026, mit allen beschlossenen Datenkorrekturen.

| Rechnung | Piotroski, Altman, Beneish | Filter | Auswahl A | Auswahl B |
| --- | --- | --- | --- | --- |
| Nur die 4 falschen Umsätze berichtigt | Kein Piotroski-Punkt. HAS: Altman 3,44 → 3,32. NTAP: Altman 3,46 → 3,53, Beneish −2,82 → −2,75 | keiner | gleich | gleich |
| Zusätzlich fehlende und unvollständige Umsätze (ohne LHX) | APA und XEL: neues Signal mit 0 Punkten. DTE: neues Signal mit 1 Punkt, hochgerechnet 6 → 7 | keiner | gleich | gleich |

- **RSG** (gehalten in B, Rang 7): kein Punkt ändert sich, weil der Umsatz in allen Jahren ähnlich stark überhöht ist.
- **APA** (gehalten in A, Rang 5): der hochgerechnete Wert bleibt 6, der Rang bleibt 5.

## 4. Nebenbefund TKO: Vorjahr nicht vergleichbar

Bei 12 Firmen wurde das Vorjahr später angepasst: APP, BDX, DD, FTV, GPN, HON, IP, KMB, LYB, MLM, OXY und TKO. Der Bot
nutzt wie festgelegt den zuerst gemeldeten Wert. Das ist kein Fehler im Umsatzbegriff, kann aber den Vergleich mit dem
Vorjahr verzerren.

- TKO hat am 28.02.2025 IMG, On Location und PBR übernommen. Der Bot vergleicht 4.735 Mio. $ (2025, mit Übernahme) mit
  2.804 Mio. $ (2024, ohne). Vergleichbar wären 4.884 Mio. $, der Umsatz ist also leicht gefallen.
- Mit vergleichbarem Vorjahresumsatz verliert TKO den Punkt für den Kapitalumschlag (Piotroski 7 → 6). In B fällt TKO von
  Rang 16 auf etwa Rang 80, und **FICO käme statt TKO** ins Buch. A bleibt gleich.
- Mit angepasstem Vorjahr bei allen 12 Firmen ist das die einzige Änderung der Auswahl.
- Einschränkung: Angepasst wurde nur der Umsatz, nicht Bilanzsumme, Gewinn und Cashflow. Das Ergebnis ist ein Hinweis,
  keine fertige Korrektur.

## 5. Kann der gewertete Rücktest von A betroffen sein?

Ja, aber nur wenig. Das ist eine Einschätzung ohne Neulauf (Grundlage: Lauf vom 02.12.2026). Geprüft wurden die
319 Firmenjahre, in denen am selben Tag mehrere Begriffe gemeldet wurden und der Umsatz des Bots nicht schon durch andere
Zahlen bestätigt war.

- Falsch sind 52 Firmenjahre bei 15 Firmen. Im Universum betrifft das 130 von 13.085 Firma-Stichtagen (1,0 %).
- **GIS:** am 01.07.2021 zu Unrecht verkauft. Der falsche Umsatz ergab Beneish 1,67 (Grenze −1,78); richtig gerechnet
  sind es −2,39. GIS blieb danach an vier Stichtagen zu Unrecht ausgeschlossen. Vorher lag GIS auf Rang 5.
- **CAG:** am 02.10.2017 mit Rang 15 gekauft und am 02.04.2018 verkauft. Mit richtigem Umsatz wären es 7 statt 8
  Piotroski-Punkte. Ob CAG trotzdem gekauft worden wäre, ist offen.
- **HAS** war an zwei Stichtagen (03.10.2016, 02.01.2017) wegen Beneish ausgeschlossen, ebenfalls mit falschem Umsatz.

**Urteil:** Es geht um einzelne von 20 Positionen über wenige Quartale. Sharpe und Drawdown sind verfehlt, das
Gesamturteil bleibt deshalb nach meiner Einschätzung „verfehlt“. Das Renditekriterium (a) lag im Neulauf vom 18.12. mit
13,15 % gegen 13,01 % so knapp, dass es in beide Richtungen kippen könnte.

**Nicht geprüft:** Fälle im Rücktest, in denen der Umsatz ganz fehlt oder nur ein unvollständiger Begriff gemeldet ist
(wie bei den Versorgern), sowie Verschiebungen der Ränge anderer Titel.

## 6. Vorschlag für eine allgemeine Regel

Es gilt der Umsatz, der in der GuV steht, statt einer festen Reihenfolge der Begriffe:

1. Je Jahresbericht die GuV lesen und den Begriff der Umsatzzeile (Konzernsumme) verwenden.
2. Es zählt weiter der zuerst gemeldete Bericht des Geschäftsjahres. Damit bleibt die Regel frei von späterem Wissen.
3. Begriffe, die bisher fehlen, werden dadurch erfasst, zum Beispiel der Gesamtumsatz der Versorger.
4. Ist die GuV nicht lesbar, gilt die heutige Regel, mit Vermerk „nicht geprüft“ und Zählung im Bericht.
5. Hat die Umsatzzeile keinen Wert (LHX), bleibt der Umsatz „fehlt“. Es wird nichts geschätzt.

Einfachere Regeln helfen nicht (Vergleich mit der GuV, 390 Firmen):

| Regel | Firmen mit falschem Umsatz |
| --- | ---: |
| Heute: `Revenues` zuerst | 4 |
| Größter Wert | 7 |
| Kleinster Wert | 33 |
| Vertragsumsatz zuerst | 34 |

### Wirkung auf Fundamental A und B

- Eigene Datenkorrektur mit Freigabe und Datum. Zum 04.01.2027 ändert sie die Auswahl nicht.
- **Empfehlung:** freigeben, im Januar bauen und testen, wirksam ab der Umschichtung im April 2027. Vor dem 04.01. bringt
  neuer Code nur Risiko.

### Wirkung auf Prognose Version 2 (nur gezählt)

- Der Umsatz wirkt dort nur über zwei der neun Piotroski-Signale. ROIC, Free Cash Flow und Accruals nutzen ihn nicht.
- In 1.094 von 4.982 Firmenjahren (280 von 686 Firmen) sind am ersten Meldetag mehrere Umsatzbegriffe gemeldet, davon 867
  mit `Revenues` (217 Firmen). Das ist die Obergrenze möglicher Verwechslungen, nicht die Zahl der Fehler.
- **Empfehlung:** dieselbe Regel vor dem Einfrieren in die Festlegung aufnehmen, weil sie danach nicht mehr geändert wird.

### TKO und vergleichbare Vorjahre

- **Empfehlung:** keine Ausnahme für einen einzelnen Titel, TKO also nach der geltenden Regel behandeln. Buch B ist ein
  Schattenbuch und soll den Score messen, wie er festgelegt ist.
- Eine allgemeine Lösung wäre, für die Veränderungssignale das Vorjahr aus demselben Jahresbericht zu nehmen, wie seit dem
  13.11.2026 bei der Aktienzahl. Das ändert die Regel „zuerst gemeldeter Wert“ und braucht eine eigene Prüfung.

## 7. Anzeige (Fenster 2)

RSG und HAS haben bereits einen Hinweis. NTAP sollte ihn auch bekommen: Dort ist die FCF Margin zu hoch, nicht zu niedrig.
Bei NEE, DUK und AWK ist sie leicht zu hoch.
