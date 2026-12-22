# S5-Erweiterung: Probe (22.12.2026)

Probe-Schicht, kein Gateway, keine Einträge im Betrieb. Toleranz vorher festgelegt (Commit bf6fdfa), danach nicht geändert. IP war
beim Festlegen schon gerechnet, CTVA und HON nicht.

## Drei bekannte Fälle

| Fall | Kurse (unbereinigt, USD) | Rest e | 3 σ | d / 2 | Ergebnis |
| --- | --- | --- | --- | --- | --- |
| CTVA 01.10.2026 | 77,65 → 12,57, 1 × VYLR 68,26 | +3,9 % | 7,2 % | 44,0 % | bestanden, Kursfaktor 6,430 (Yahoo 6,665) |
| HON 29.06.2026 | 232,21 → 227,80, 0,5 × HONA 220,19 | +43,9 % | 5,1 % | 23,7 % | abgelehnt: am selben Tag Reverse-Split 1:2 |
| IP 07.12.2026 | 32,73 → 32,05, 0,36 × SMDS 8,74 | +8,5 % | 8,0 % | 4,8 % | abgelehnt (von Hand gerechnet, siehe unten) |

- Der Ex-Tag kam in allen drei Fällen aus dem Yahoo-Ereignis und ist der Verteilungstag selbst.
- **IP kommt im Betrieb gar nicht bis zur Gegenprobe:** Das Verhältnis „0.36 DS Smith ADSs for every share“ ist nicht lesbar.
- CTVA wird nur vermerkt (Entscheidung Jakob 22.12.2026) und hier nicht eingetragen.

## Voller Durchgang

- 449 weitere Titel, Fenster 60 Tage, 465 s, 17 Meldungen von 8 Firmen, 0 Abruffehler, kein Eintrag. Wöchentlich umfasst das Fenster nur rund
  10 Tage; die Dauer dafür ist noch nicht gemessen.
- **FLEX:** spaltet am **04.01.2027** Axiom (AXM) ab, 1:1 (8-K vom 11.12.2026, 0000866374-26-000048). Titel nicht im Bestand und nicht in den
  Top 40 vom 18.12.2026.
  - Eine Fehllesung (31.12.2027, 8-K vom 14.12.) verdeckte diesen Termin. Behoben: Jeder genannte Termin zählt einzeln.
  - Auch hier fehlt das Verhältnis („one share of Axiom common stock for each Ordinary Share“), und neben AXM steht das Kürzel des Handels per
    Erscheinen (AXMVV). FLEX bliebe deshalb ohne Eintrag und stünde nur im Protokoll und im Review.

## Offen, Entscheidung bei Jakob

Die Texterkennung liest zwei übliche Formulierungen des Verhältnisses nicht (ADS, „Ordinary Share“). `verhaeltnis_aus_text` speist auch den
vorläufigen Anspruch G1 gehaltener Titel, deshalb nicht geändert.
