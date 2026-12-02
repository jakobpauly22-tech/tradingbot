# Stichprobe Marktwert aus Rohkursen – gewertet mit Abweichung (Entscheidung Jakob 02.12.2026)

> **Titel nachträglich von Hand gesetzt.** Das Werkzeug schrieb „UNVOLLSTÄNDIG – zählt nicht“, weil GOOGL keinen Wert hat. Jakob hat am 02.12.2026 entschieden, dass die Stichprobe als bestanden gilt; Tabelle und Zahlen unten sind unverändert, Begründung im Abschnitt „Abweichung“ am Ende.

Erstellt 02.12.2026 10:38 mit `tools/stichprobe_marktwert_roh.py`. Kriterien vor dem Lauf festgehalten (docs/FUNDAMENTAL.md, „c2 (2)“): Quelle Streubesitz (dei:EntityPublicFloat), 20 Firmen-Messtage 2016–2024, Startwert 15112026, fest MA/UPS/GOOGL, ≥ 3 mit H ≠ 1, jedes Jahr; Kriterium 0.70 ≤ q ≤ 1.05. Nichts wird angepasst.

Kandidaten: 3119 Firmen-Messtage, Firmen mit H ≠ 1 im Universum: 23.

Ergebnis: 19 von 20 innerhalb, 0 außerhalb, 1 ohne Wert.

| Ticker | Messtag | Streubesitz | MW_Roh | q | MW Teil b | q bisher | Split-Faktor | Aktienzahl | Rohreihe | Kriterium |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MA | 2020-06-30 | 261.3 | 297.2 | 0.879 | 297.2 | 0.879 | 1 | Ersatz (Basic, Periode bis 2020-03-31) | roh | ja |
| UPS | 2021-06-30 | 151.3 | 181.3 | 0.834 | 181.3 | 0.834 | 1 | Ersatz (Basic, Periode bis 2021-03-31) | roh | ja |
| GOOGL | 2018-06-29 | 680.0 | nan | nan | 775.3 | 0.877 | nan | nan | Abnahme fehlt oder nicht bestanden (GOOG) | – |
| J | 2019-03-29 | 10.2 | 10.5 | 0.972 | 10.4 | 0.982 | 1 | Deckblatt | roh | ja |
| LEN | 2017-05-31 | 10.6 | 11.9 | 0.889 | 11.5 | 0.919 | 1 | Ersatz (Basic, Periode bis 2017-02-28) | roh | ja |
| AMCR | 2023-12-31 | 13.9 | 13.9 | 0.998 | 69.7 | 0.200 | 1 | Deckblatt | roh | ja |
| ANDV | 2016-06-30 | 8.8 | 9.0 | 0.979 | 9.0 | 0.979 | 1 | Deckblatt | roh | ja |
| CF | 2022-06-30 | 17.4 | 17.9 | 0.972 | 17.9 | 0.972 | 1 | Deckblatt | roh | ja |
| PANW | 2024-01-31 | 108.1 | 106.7 | 1.013 | 106.7 | 1.013 | 1 | Deckblatt | roh | ja |
| FISV | 2021-06-30 | 70.5 | 71.3 | 0.990 | 71.3 | 0.990 | 1 | Deckblatt | roh | ja |
| KMX | 2016-08-31 | 11.3 | 11.3 | 0.998 | 11.3 | 0.998 | 1 | Deckblatt | roh | ja |
| WAT | 2016-10-01 | 11.5 | 12.8 | 0.902 | 12.8 | 0.902 | 1 | Deckblatt | roh | ja |
| FANG | 2023-06-30 | 23.4 | 23.8 | 0.984 | 23.8 | 0.984 | 1 | Deckblatt | roh | ja |
| EIX | 2016-06-30 | 25.3 | 25.3 | 1.000 | 25.3 | 1.000 | 1 | Deckblatt | roh | ja |
| FLR | 2018-06-29 | 6.8 | 6.9 | 0.992 | 6.9 | 0.992 | 1 | Deckblatt | roh | ja |
| FBHS | 2020-06-30 | 8.8 | 8.8 | 0.996 | 8.8 | 0.996 | 1 | Deckblatt | roh | ja |
| SNA | 2019-06-28 | 9.0 | 9.2 | 0.981 | 9.2 | 0.981 | 1 | Deckblatt | roh | ja |
| NOV | 2017-06-30 | 12.5 | 12.5 | 0.999 | 12.5 | 0.999 | 1 | Deckblatt | roh | ja |
| HAS | 2016-06-24 | 9.4 | 10.3 | 0.915 | 10.3 | 0.915 | 1 | Deckblatt | roh | ja |
| KLAC | 2020-12-31 | 39.9 | 40.0 | 0.997 | 4.0 | 9.967 | 1 | Deckblatt | roh | ja |

## Abweichung: GOOGL ohne Wert (Entscheidung Jakob 02.12.2026)

- **Ergebnis:** 19 von 19 Einheiten mit Wert innerhalb 0,70 ≤ q ≤ 1,05 (q von 0,834 bis 1,013), keine außerhalb.
- **GOOGL 29.06.2018 ohne MW_Roh:** Die Firma (CIK 1652044) nutzt die Rohreihe nur, wenn jede Teilreihe abgenommen ist.
  GOOG und GOOGL bestehen seit dem Kriterium „Splitspalte“ (Befund 10, 16.11.2026) die Abnahme nicht, weil die Ausgabe der
  Class-C-Aktien 2014 bei Tiingo fehlt (Rohkurs selbst an 100 % der Tage innerhalb 1 %). Die Auswahl der Stichprobe war am
  15.11.2026 eingefroren, also vor Befund 10; die Einheit kann deshalb ohne Anpassung keinen Rohkurs-Wert bekommen.
- **Rückfall:** GOOGL rechnet in c3 mit Teil b (q bisher = 0,877, innerhalb des Kriteriums), gemeldet in den
  Rückfall-Listen; gleiche Logik wie bei SKYD (`config/fundamental.yaml`, `rohkurse_rueckfall_teil_b`).
- **Entscheidung Jakob 02.12.2026:** Die Stichprobe gilt als bestanden; Auswahl, Kriterium und Werkzeug bleiben unverändert.
