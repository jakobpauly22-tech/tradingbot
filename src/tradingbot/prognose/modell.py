"""Modell der Prognose-Engine: logistische Regression ohne Regularisierung und Platt-Skalierung (docs/PROGNOSE.md 2.4, 2.6).

    logit(p) = β₀ + Σ βₖ xₖ,   p = 1 / (1 + e^−(β₀ + Σ βₖ xₖ))

Schätzung nach Maximum Likelihood mit Newton-Raphson (IRLS):
    β ← β + (Xᵀ W X)⁻¹ Xᵀ (y − p),   W = diag(p (1 − p))
Start β = 0, Abbruch bei max |Δβ| < `toleranz`; ohne Konvergenz nach `max_iter` Schritten (z. B. vollständige Trennung)
gibt es einen Fehler, keinen Ersatzwert (Plan Jakob 21.12.2026). Standardfehler aus der Diagonale von (Xᵀ W X)⁻¹ am
Optimum. Platt-Skalierung (Platt 1999) ist dieselbe Regression mit genau einem Merkmal.
Eigene Umsetzung mit numpy (scipy, statsmodels und sklearn sind nicht installiert): deterministisch, gegen Handrechnung
getestet (tests/prognose/test_prognose_modell.py).
Quellen: wissen/09 (Ökonometrie, Logit-Modell, Maximum Likelihood); Platt, J. (1999): Probabilistic Outputs for Support
Vector Machines.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


class KeineKonvergenz(RuntimeError):
    """Newton-Raphson hat nicht konvergiert (z. B. vollständige Trennung)."""


def sigmoid(eta: np.ndarray) -> np.ndarray:
    """1 / (1 + e^−η), numerisch stabil für große |η|."""
    eta = np.asarray(eta, dtype=float)
    aus = np.empty_like(eta)
    pos = eta >= 0
    aus[pos] = 1.0 / (1.0 + np.exp(-eta[pos]))
    e = np.exp(eta[~pos])
    aus[~pos] = e / (1.0 + e)
    return aus


@dataclass
class LogitErgebnis:
    namen: list[str]                      # ["konstante", merkmal1, …]
    beta: np.ndarray
    standardfehler: np.ndarray
    log_likelihood: float
    n: int
    iterationen: int
    extra: dict = field(default_factory=dict)

    def vorhersage(self, x: np.ndarray) -> np.ndarray:
        """p für eine Merkmalsmatrix ohne Konstante (Spalten in der Reihenfolge von `namen[1:]`)."""
        x = np.asarray(x, dtype=float).reshape(len(x), -1)
        return sigmoid(self.beta[0] + x @ self.beta[1:])

    def als_dict(self) -> dict:
        return {"namen": list(self.namen), "beta": [float(b) for b in self.beta],
                "standardfehler": [float(s) for s in self.standardfehler], "log_likelihood": float(self.log_likelihood),
                "n": int(self.n), "iterationen": int(self.iterationen), **self.extra}


def logit_schaetzen(x: np.ndarray, y: np.ndarray, namen: list[str], *, toleranz: float = 1e-10, max_iter: int = 50) -> LogitErgebnis:
    """Logistische Regression ohne Regularisierung (mit Konstante). `x`: n × k ohne Konstante, `y` ∈ {0, 1}."""
    x = np.asarray(x, dtype=float).reshape(len(y), -1)
    y = np.asarray(y, dtype=float)
    if len(y) == 0 or not np.isin(y, (0.0, 1.0)).all():
        raise ValueError("y muss aus 0 und 1 bestehen und darf nicht leer sein")
    if np.isnan(x).any():
        raise ValueError("Merkmale mit fehlenden Werten (fehlend muss vorher Rang 0,5 sein)")
    X = np.column_stack([np.ones(len(y)), x])
    beta = np.zeros(X.shape[1])
    for i in range(1, max_iter + 1):
        p = sigmoid(X @ beta)
        w = p * (1.0 - p)
        hesse = (X * w[:, None]).T @ X
        schritt = np.linalg.solve(hesse, X.T @ (y - p))
        beta = beta + schritt
        if not np.all(np.isfinite(beta)):
            raise KeineKonvergenz("Koeffizienten nicht endlich")
        if np.max(np.abs(schritt)) < toleranz:
            p = sigmoid(X @ beta)
            w = p * (1.0 - p)
            kovarianz = np.linalg.inv((X * w[:, None]).T @ X)
            eps = 1e-300
            ll = float(np.sum(y * np.log(np.maximum(p, eps)) + (1 - y) * np.log(np.maximum(1 - p, eps))))
            return LogitErgebnis(["konstante", *namen], beta, np.sqrt(np.diag(kovarianz)), ll, len(y), i)
    raise KeineKonvergenz(f"keine Konvergenz nach {max_iter} Newton-Schritten")


def platt(x: np.ndarray, y: np.ndarray, name: str, **kw) -> LogitErgebnis:
    """Platt-Skalierung: p = 1 / (1 + e^−(a + b·x)), a und b per logistischer Regression (2.6 Nr. 2 und 3)."""
    return logit_schaetzen(np.asarray(x, dtype=float).reshape(-1, 1), y, [name], **kw)
