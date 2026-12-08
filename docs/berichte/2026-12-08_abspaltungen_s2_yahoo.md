# Abspaltungen S2: Yahoo-Reihen bis 2024 ohne Abspaltungs-Ereignis (L4)

**Kein gültiges Ergebnis (Stand 08.12.2026).** Läufe 1–3 ungültig, Lauf 4 abgebrochen (Speicher); der gültige Lauf
folgt am 09.12.2026 und schreibt den Bericht `docs/berichte/2026-12-09_abspaltungen_s2_yahoo.md`. Kriterien, Schwelle und
Kandidatentage (Festlegung 3, `docs/ABSPALTUNGEN.md`) bleiben unverändert; nur lesend, nichts korrigiert.

| Lauf | Zeit | Status | Grund |
| --- | --- | --- | --- |
| 1 | 10:14 | ungültig (Werkzeugfehler) | EFTS-Formularliste „8-K,8-K/A“ lieferte 0 Treffer (Stichprobe 1 von 65, keine bekannte Abspaltung gefunden); Form 10 zählte bei bloßer Nennung des Namens. Korrektur: 8-K und 8-K/A je eigene Abfrage. |
| 2 | 11:57 | ungültig (Werkzeugfehler) | Form 10 zählte, wenn der Name der Mutter irgendwo nahe „separation“ stand: Lebenslauf eines Direktors (COP bei Carrier/Otis, MU bei Veoneer), Gattungswort („target“ bei TGT). Korrektur: Form 10 nur, wenn die Mutter als Verteilerin an ihre Aktionäre genannt ist (auch unter einem im Dokument festgelegten Kurznamen wie „UTC“). |
| 3 | 12:18 | ungültig (Werkzeugfehler) | Frühere SEC-Namen (z. B. „United Technologies“ für RTX) fielen wegen eines Importfehlers aus (548 Abruffehler). Korrektur: Form 10 unter dem heutigen und allen früheren SEC-Namen ab 11/2015. |
| 4 | 12:29 | abgebrochen | Speicher des Rechners knapp (Claude Code hat den Hintergrundlauf beendet), kein Werkzeugfehler. Danach: SEC-Prüfung je Firma der Reihe nach, Form-10-Dokumente einzeln geladen. |

Stand nach Lauf 2 (8-K-Vorfilter, unabhängig von den Form-10-Korrekturen): Stichprobe 65 von 65 Regex-Treffern von EFTS
gefunden, bekannte Abspaltungen HLT, DD (Dow), DD (Corteva) und MTCH gefunden.

Der Lauf am 09.12. schreibt das Ergebnis nach Festlegung 3 unverändert als Obergrenze und zusätzlich Stufe 2
(Einordnung, keine Kriterienänderung): nur die Tage mit Form 10 einer Tochter, in dem die Mutter als Verteilerin genannt
ist, je Tag mit Wirkung auf Backtest A und Index-Nachbau. Liste an Jakob, korrigiert wird nichts.
