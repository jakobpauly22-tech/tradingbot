# Abspaltungen S8b: Vergleichslauf Index-Nachbau mit Kurskorrektur Version 1

Werkzeug `tools/abspaltungen_s8b_vergleich.py`; Korrekturschicht `config/kurskorrekturen.yaml` Version 1 (SHA-256 7343af241638182f…). Nur Information: Kriterien und Urteil der c3-Gegenprobe bleiben unverändert, keine neue Variante, kein Eintrag in `varianten.csv`.

**Reproduzierbarkeit:** Nachbau ohne Korrektur gegen c3-Lauf (daten/universum/gegenprobe_index.csv), 2264 Tage, größte relative Abweichung des Indexstands 0.00e+00 – identisch.

Zeitraum 2016-10-01 bis 2024-12-31.

| Lauf | Korrelation | größte Jahresabweichung | Abweichung annualisiert | Gesamt |
| --- | --- | --- | --- | --- |
| c3 (ohne Korrektur) | 0.99975 | 0.41 Pp. | +0.141 Pp. | bestanden |
| mit Kurskorrektur 1 | 0.99975 | 0.41 Pp. | +0.148 Pp. | bestanden |

Annualisierte Rendite Nachbau: c3 15.0438%, korrigiert 15.0505%, Unterschied +0.0067 Pp. p.a.

## Je Korrekturtag

| Titel | Ex-Tag | Rendite Reihe c3 | Rendite korrigiert | Gewicht im Nachbau | Wirkung Indextag (Pp.) | Index c3 | Index korrigiert |
| --- | --- | --- | --- | --- | --- | --- | --- |
| RTX | 2020-04-03 | -7.76% | +5.23% | 0.357% | +0.0464 | -1.5474% | -1.5010% |
| DD | 2019-06-03 | +17.82% | +10.21% | 0.308% | -0.0234 | -0.2646% | -0.2881% |
| BIIB | 2017-02-02 | -6.20% | +1.79% | 0.345% | +0.0275 | +0.0237% | +0.0512% |
| K | 2023-10-02 | +0.52% | -6.17% | 0.046% | -0.0031 | +0.0152% | +0.0122% |

## Jahresrenditen des Nachbaus

| Jahr | c3 | korrigiert | Differenz |
| --- | --- | --- | --- |
| 2016 | 4.4204% | 4.4204% | +0.0000 Pp. |
| 2017 | 21.9748% | 22.0084% | +0.0336 Pp. |
| 2018 | -4.3186% | -4.3186% | -0.0000 Pp. |
| 2019 | 31.7932% | 31.7622% | -0.0310 Pp. |
| 2020 | 18.3949% | 18.4508% | +0.0558 Pp. |
| 2021 | 28.8182% | 28.8182% | +0.0000 Pp. |
| 2022 | -17.6985% | -17.6985% | +0.0000 Pp. |
| 2023 | 26.2217% | 26.2178% | -0.0039 Pp. |
| 2024 | 24.7693% | 24.7693% | -0.0000 Pp. |
