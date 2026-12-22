# Einspruch-Protokoll: Umsetzung und Probe (22.12.2026)

Festlegung in `docs/BETRIEB.md` (E1 bis E6), committet um 11:21 Uhr in 2469c1b, vor Code und Zahlen.

## Probe: Ändert ein Einspruch etwas?

**Nein.** Je zwei Läufe, einer ohne und einer mit Einsprüchen, ohne Fenster, ohne Gateway, nur in der Probe-Schicht. Verglichen wurden
Vorschläge, Urteile des Risk-Managers, Probe-Freigabe und das ganze Journal danach (ohne Uhrzeiten).

| Stand | Vorschläge | Einsprüche im Lauf | Ergebnis |
| --- | --- | --- | --- |
| 15.12.2026, 22:26 (Sicherung vom 14.12.) | 4 Verkäufe: EUNN 10, IUSA 27, EUNM 25, IUSA 27 | 27 | gleich |
| 18.12.2026, 22:36 (Sicherung vom 17.12.) | 2 Käufe: IUSA 34, EUNN 7 | 29 | gleich |
| 22.12.2026, 11:27 (aktuelle Kopie) | 0 | 15 | gleich, auch alle 930 übrigen Kennzahlen des Quartals-Reviews |

Am 22.12. mittags gab es keine Vorschläge, weil Yahoo die Xetra-Schlusskurse vom 21.12. noch fehlten. Dieser Lauf allein hätte nichts
bewiesen, deshalb die beiden Läufe mit früherem Stand. Die Betriebsdaten blieben unverändert.

## Grenzen

- Der Knopf wurde automatisch in einem unsichtbaren Fenster getestet, nicht von Hand am Bildschirm.
- `einsprueche.jsonl` war zunächst nicht Teil der Journal-Sicherung; seit dem Nachtrag vom selben Tag wird sie mitgesichert.
- Bei Verkäufen ohne Wiedereinstieg zählt der Schlusskurs des 20. Handelstags; bis dahin steht der Fall auf „offen“.
