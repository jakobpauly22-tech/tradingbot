# Regime: Festlegung 7i, Vergleich mit dem regulären Werkzeug (22.12.2026)

- **Festlegung:** Commit 43a26a2 (`docs/REGIME.md`, Abschnitt 7i), löst 7g (6f4712c) ab.
- **Aufruf:** `tools/backtest_regime.py --festlegung 43a26a22a8a9989271e48e997c16717e62a28d88 --vergleich-ablage` mit den sechs
  Ablagen vom 16.11.2026. Werkzeug unverändert, Sperre nicht umgangen, nicht gewertet, nichts abgelegt.
- **Ergebnis:** Keine Abweichung (Code 0). V1, D1, D2, D3, D4 und die Mischung mit ihren Vergleichsportfolios: je 3085 Tage
  gleich, Trades 13, 17, 6, 15, 5 und 29, Kriterien von V1 gleich.
- **Bedeutung:** Die Änderung an `kennzahlen/performance.py` hat keine Wirkung auf den Regime-Backtest. Das Urteil „V1 nicht
  bestanden“ bleibt. Der frühere Vergleich über ein Hilfsskript ist damit durch den regulären ersetzt.
