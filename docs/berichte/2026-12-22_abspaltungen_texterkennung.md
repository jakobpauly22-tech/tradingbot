# Abspaltungen: erweiterte Texterkennung und Befund FLEX (22.12.2026)

Kein Gateway, keine Einträge im Betrieb. Werkzeug für Teil 1: `tools/abspaltungen_texterkennung_vergleich.py`.

## 1. Alte gegen neue Erkennung

**Freigegeben von Jakob am 22.12.2026** auch für gehaltene Titel, Vorwarnung und vorläufigen Anspruch, mit Einheitenprüfung
(`docs/ABSPALTUNGEN.md`, Abschnitt 12). In allen 53 Fällen passt die Einheit, soweit ein Verhältnis lesbar ist.

Verglichen wurden 53 bekannte Abspaltungen von 2016 bis 2027 mit 225 Meldungen (8-K). Verhältnis und Kürzel sind zusammen lesbar in 27
Fällen (alt) und 33 Fällen (neu). Neun Fälle ändern sich:

| Fall | alt (Verhältnis, Kürzel) | neu | Bewertung |
| --- | --- | --- | --- |
| JCI 31.10.2016 | –, ADNT | 0,1, ADNT | neu lesbar (Ordinary Shares) |
| HPE 01.09.2017 | **1**, – | 0,137326 ADS, – | alt falsch: Zwischenschritt über Seattle-Aktien |
| T 11.04.2022 | –, – | 0,241917, – | endgültiges Verhältnis ersetzt das geschätzte 0,24 |
| FBHS 15.12.2022 | 1, – | 1, MBC | Kürzel neu lesbar |
| WDC 24.02.2025 | **1**, SNDK | 0,333333, SNDK | alt falsch: „one-third (1/3) of one share“ |
| CMCSA 05.01.2026 | 0,04, – | 0,04, VSNT | Kürzel per Erscheinen (VSNTV) entfällt |
| APTV 01.04.2026 | –, VGNT | 0,333333, VGNT | neu lesbar (Ordinary Shares) |
| IP 07.12.2026 | –, SMDS | 0,36 ADS erwartet, SMDS | neu lesbar (ADS) |
| FLEX 04.01.2027 | –, AXM | 1, AXM | neu lesbar (Ordinary Share, AXMVV entfällt) |

- **Kein Fall wird schlechter:** Kein bisher richtig gelesener Wert geht verloren oder ändert sich.
- **WDC betrifft den Anspruch:** Wäre WDC gehalten worden, hätte die alte Erkennung den vorläufigen Anspruch dreimal zu hoch angesetzt.
- **Mehr als bestellt:** Der Bruchteil einer Aktie (WDC) stand nicht im Auftrag. Er ist in der neuen Erkennung behoben, die alte ist unverändert.
- **Weiter nicht lesbar:** 20 Fälle, meist weil das Kürzel fehlt oder nicht eindeutig ist, mehrere Töchter genannt sind (RTX) oder der Text im
  Fenster kein Verhältnis nennt. Dort gibt es wie bisher nur eine Meldung.

## 2. Befund FLEX (Axiom 1:1, Ex-Tag 04.01.2027)

**FLEX kommt für Buch A in Frage, für Buch B nicht.** Mit den ab 04.01.2027 geltenden Datenkorrekturen und Kursen vom 07.12.2026 steht FLEX
auf Rang 38 (A) und 62 (B). Gehalten wird FLEX in keinem Buch, es geht also nur um einen Neukauf am 04.01.

**Das Problem ist weniger Yahoo als der Gewinn.** Der Kurs verliert am 04.01. den Wert von Axiom, der Jahresgewinn bis 31.03.2026 enthält
Axiom aber noch: 413 von rund 880 Mio. USD, also 47 % (Informationsblatt in der 8-K 0001193125-26-495915). FLEX sieht dadurch zu billig aus.

Gerechnet mit dem Bewertungscode des Betriebs, der 07.12.2026 spielt den Ex-Tag. Übrige Titel mit Bewertungsstand 07.12.2026:

| Anteil Axiom am Kurs | Yahoo ohne Ereignis | Yahoo richtig, noch nicht eingeordnet | Yahoo-Faktor falsch (1,2) | als Abspaltung eingeordnet |
| --- | --- | --- | --- | --- |
| 30 % | Rang 22 | Rang 38 | Rang 31 | Rang 22 |
| 50 % | Rang 16 | Rang 38 | Rang 22 | Rang 16 |
| 70 % | Rang 8, **Kauf statt TPR** | Rang 38 | Rang 12, **Kauf statt TPR** | Rang 8, **Kauf statt TPR** |

- **Buch A:** Bis 60 % Anteil kein Kauf, weil gehaltene Titel bis Rang 30 ihre Plätze behalten. Bei 70 % kauft A. Buch B bleibt immer bei Rang 62.
- **Marktwert:**
  - Ohne Yahoo-Ereignis ist er richtig (Marktwert ohne Axiom).
  - Führt Yahoo das Ereignis, gilt es zunächst als ungeklärt. Der Marktwert bleibt auf dem Stand mit Axiom, mit Meldung (Festlegung 4).
  - Dieser formal falsche Marktwert passt zufällig besser zum Gewinn, der Axiom noch enthält.
- **Schnappschuss der Prognose am 04.01.:** Er wird danach nicht mehr geändert.
  - Fehlt das Ereignis, steht der Kurssturz als echter Verlust darin. Die Volatilität ist zu hoch, der Abstand der Durchschnitte leicht zu niedrig. Das
    Momentum im Januar ist nicht betroffen.
  - Die Gewinnrendite ist wie oben verzerrt.
  - Das Label ist nicht betroffen: Es beginnt mit der Ausführung am 05.01., nach dem Ex-Tag.
- **Anspruch und Regel 5** greifen nicht, weil vor dem Ex-Tag kein Buch FLEX hält.

**Vorschlag (freigegeben von Jakob am 22.12.2026, Punkt 1 stößt Jakob am 02.01.2027 an):**

1. **Am 02.01.2027**, mit der Wiederholung der Top 40: den Anteil von Axiom aus den Kursen per Erscheinen bestimmen (AXMVV und FLEXV,
   28. bis 31.12.2026) und den Rang neu rechnen. Dann ist vor dem Stichtag bekannt, ob A kaufen würde.
2. **Am 04.01.2027 FLEX nicht als geprüft einordnen**, auch wenn Yahoo das Ereignis führt. Festlegung 4 bleibt, die Einordnung folgt danach.
3. **Schlägt A trotzdem einen Kauf vor:** im Paper normal freigeben und als Einspruch vermerken (Grund „Gewinn enthält Axiom“). Der Backtest
   rechnet Abspaltungen genauso; eine Sonderregel für FLEX würde den Vergleich mit dem Backtest stören.
4. **Schnappschuss unverändert lassen** und FLEX im Review als bekannten Sonderfall vermerken.
