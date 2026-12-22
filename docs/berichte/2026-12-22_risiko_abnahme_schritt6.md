# Abnahme Risiko-Übersicht, Schritt 6 (22.12.2026)

Abnahme nach `docs/RISIKO_UEBERSICHT.md`, Abschnitt 10, Kriterien 1–8, unverändert seit Schritt 0. Stichtag 18.12.2026
(letzter Lauf im Betrieb; am 21.12. lief kein echter Tageslauf). Alles in der Probe-Schicht und ohne Gateway, nie ein
Fenster. Die Nachrechnung ist unabhängig vom Code der Übersicht: eigene Formeln für Gesamtrendite-Index, Xetra-Fenster,
GuV und k-te schlechteste Beobachtung, nur Journal-Kopie und Kurs-Cache.

**Ergebnis: alle acht Kriterien erfüllt.**

| Nr. | Kriterium | Ergebnis |
| --- | --- | --- |
| 1 | VaR-Handrechnung momentum | erfüllt: VaR/ES 1 T und 10 T, 95 % und 99 % stimmen auf den Cent; größte Abweichung je Posten und Tag 5·10⁻⁸ € |
| 2 | Währung, zwei USD-Titel fundamental_a, drei Tage | erfüllt: CMCSA und TSCO am 03.01.2025, 04.04.2025 (schlechtester Tag) und 18.12.2026, Abweichung ≤ 3·10⁻⁹ € |
| 3 | Stress real 2020 | erfüllt: 42 × 11,6440 × (3,7560 / 5,7432 − 1) = −169,2151 €, Werkzeug −169,2151 € |
| 4 | Klumpen | erfüllt: alle Dimensionen je Buch summieren auf 100 % einschließlich Kasse; Buchwert gleich dem gespeicherten (Unterschied 0,00 €); kein ETF auf Länder oder Sektoren aufgeteilt (alle 8 ETF-Posten „Näherung: Indexregion“) |
| 5 | Plausibilität real | erfüllt: VaR(1 T, 95 %) 6,64 € gegen 1,65 · σ · V = 7,77 € → Verhältnis 0,855 (zulässig 0,70–1,30) |
| 6 | Keine Wirkung | erfüllt (siehe unten) |
| 7 | Kein Netz, Probe-Schicht | erfüllt: Übersicht samt Schwellen unter Netzsperre ohne Abruf; Journal, `uebersicht.parquet`, `stress.parquet` und Kurs-Cache vor und nach allen Proben byteweise gleich (SHA-256) |
| 8 | Laufzeit, Suite | erfüllt: Abschnitt „Risiko-Übersicht“ im Tageslauf 2,9 s (Werkzeug 1,4 s Rechenzeit); volle Suite grün (siehe Commit) |

## Kriterium 6 im Einzelnen

Drei Tagesläufe für den Signaltag 18.12.2026 auf je einer Kopie des Journals, aus der die zwei Vorschläge dieses Tages
entfernt wurden, damit sie neu entstehen: (a) mit Übersicht, (b) ohne Übersicht, (c) mit absichtlich ausgelöster
Ausnahme in der Übersicht.

- Vorschläge und Urteile in allen drei Läufen gleich: crossover EUNN.DE Kauf 7 Stück, Limit 73,71 €; crossover IUSA.DE Kauf
  34 Stück, Limit 69,33 €; beide frei.
- Alle Journaltabellen der drei Kopien inhaltlich gleich (ohne Zeitstempelspalten).
- Lauf (c) läuft weiter, Meldung „Risiko-Übersicht nicht berechenbar (RuntimeError …) – Tageslauf läuft weiter“, keine
  Telegram-Zeile (die Fehlermeldung kommt nur beim Wechsel, und die Kopie zeigte vorher keinen Fehler; im Schritt-5-Test
  abgedeckt).
- Der ganze Lauf (a) war 13 s länger als (b), weil im ersten Lauf die S&P-500-Liste 31 s brauchte (Laden in die leere
  Probe-Schicht); das hat mit der Übersicht nichts zu tun.

## Handrechnungs-CSV (für Jakob)

Ordner `C:\Users\jakob\Projekte\tradingbot\daten\betrieb\probe\abnahme_risiko_2026-12-22\` (nicht in Git; Trennzeichen „;“,
Dezimalkomma, öffnet direkt in Excel):

| Datei | Inhalt |
| --- | --- |
| `K1_momentum_1T_handrechnung.csv` | je Tag und Posten Stück, Schluss 18.12., Wert, Gesamtrendite-Index, r, GuV; Summe und Rang (1 = schlechteste) → VaR 95 % = −(Rang 25), 99 % = −(Rang 5), ES = Mittel der Ränge 1..k |
| `werkzeug_var_1T_momentum_szenarien.csv`, `werkzeug_var_10T_momentum_szenarien.csv` | dasselbe aus dem Werkzeug (zum Vergleich) |
| `K2_waehrung_fundamental_a.csv` | CMCSA, TSCO an drei Tagen: r_USD, EURUSD Vortag/Tag, r_FX = EURUSD(t−1)/EURUSD(t) − 1, GuV = Wert · ((1 + r_USD)(1 + r_FX) − 1), Werkzeugwert, Abweichung |
| `werkzeug_var_1T_fundamental_a_szenarien.csv` | GuV aller Posten aus dem Werkzeug |
| `K3_stress_real_2020.csv`, `werkzeug_2020_real_posten.csv`, `werkzeug_2020_real_pfad.csv` | Stresstest real 2020: Handrechnung und Werkzeug |
| `ergebnis.csv` | Ergebnis der Nachrechnung je Kriterium |

Alle 64 Werkzeug-CSV des Stichtags liegen unter `daten\betrieb\probe\risiko\handrechnung\2026-12-18\` (der Ordner wird beim
nächsten Werkzeuglauf geleert).

## Befunde ohne Wirkung

- **Stress-Schwelle bei Büchern mit Index-ETF dauerhaft über:** real und regime (SPYI 97–98 %) liegen 2008 bei −54 %,
  2020 bei −34 % und damit immer über 20 %. Das ist kein Fehler, sondern die Eigenschaft eines Aktien-Weltportfolios.
- **2008 „eingeschränkt“ zählt bei der Stress-Schwelle** (Festlegung aus Schritt 5): real 97,6 % des Werts über ^SP500TR in
  USD-Sicht, das überzeichnet für Euro-Anleger. crossover und momentum sind 2008 „nicht aussagekräftig“ (Lücke 68 % bzw.
  50 %) und zählen nicht.
- **Prüfhinweise Tagesrenditen** (APA −54,5 % am 09.03.2020, UAL −29,4 %, DPZ +25,4 %, DVA −26,2 % am 28.10.2022): echte
  Marktbewegungen (Ölpreiskrieg, Corona, Quartalszahlen), nichts korrigiert.
- **Datenlücke Yahoo:** SPYI.DE hat am 21.12.2026 einen Schlusskurs NaN (Open/High/Low vorhanden). Eine Probe mit Signaltag
  21.12. brach in `buecher.realbuch` ab (`ValueError: cannot convert float NaN`). Das betrifft nicht die Übersicht, aber
  den Tageslauf heute Abend, falls Yahoo den Wert nicht nachliefert. Keine Reparatur ohne Plan.

## Vorlage für die Entscheidung am 29.12.2026

Seit Schritt 5 melden nur „VaR nicht berechenbar“ und „Ersatzanteil > 25 %“ per Telegram (beim Wechsel unter → über).
Am 29.12. zu entscheiden, je Schwelle: (A) weiter nur Anzeige, (B) Telegram beim Wechsel unter → über, (C) andere Grenze.

| Schwelle | Grenze heute | Stand 18.12.2026 | Hinweis |
| --- | --- | --- | --- |
| VaR 10 T 99 % in % des Buchwerts | Core 15 %, Satellite 10 % | real 10,5 %, regime 10,5 %, fundamental_a 10,3 %, fundamental_b 8,0 %, momentum 5,5 %, crossover 3,7 %: alle unter | Blöcke ohne Rolle, deshalb ohne diese Schwelle |
| Einzelaktie über Positionsgrenze | Core 7,5 %, Satellite 12,5 % | keine Überschreitung (größte: CMCSA 5,5 % in fundamental_a, P 5,0 % in fundamental_b) | ETFs ausgenommen |
| Stress schlechtester MDD | 20 % | über bei real, fundamental_a, fundamental_b, regime und beiden Blöcken | bei Index-Büchern dauerhaft über; Telegram meldet nur den Wechsel unter → über, also höchstens einmal und danach nichts mehr, (A) naheliegend |
| VaR-Kontrolle (Überschreitung 1 T 99 %) | Änderung schlechter als −VaR des Vortags | keine Überschreitung in 37 Prüfungen (11 Läufe, 01.–18.12.) | Kassenbuchungen ausgeschlossen |

Meine Empfehlung: VaR 10 T und Einzelaktie (B), Stress (A), VaR-Kontrolle (A, im Quartals-Review gezählt). Entscheidung
liegt bei Jakob.

Begründung Stress (A): Gemeldet wird nur der Wechsel von „unter“ auf „über“. Die betroffenen Bücher stehen schon heute auf
„über“; bei einer Aktivierung käme für sie gar keine Meldung, solange sie nicht zwischendurch unter die Schwelle fallen.
Die Meldung hätte damit keinen Nutzen (ebenso `2026-12-22_risiko_schritt5.md`, Hinweis für den 29.12.).

**Korrektur 22.12.2026 (nach der ersten Fassung):** Grenze Einzelaktie 7,5 %/12,5 % statt 5 %/10 % (die Positionsgrenzen
gelten beim Kauf, die Schwelle liegt darüber); „Dauerton“ bei der Stress-Schwelle war falsch. Die Empfehlungen bleiben.

## Gelesene Daten

Journal-Kopie, Betriebs-Kurscache, SEC-Stammdaten des Betriebs. Das VaR-Fenster (500 Xetra-Tage bis 18.12.2026) liegt
ganz in der Zeit ab 2025 (Tresor); die Werte dienen nur der Abnahme der Rechnung, nicht der Bewertung einer Strategie
(`docs/TRESOR_BEKANNT.md`, Nr. 19).
