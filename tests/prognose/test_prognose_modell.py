"""Logistische Regression und Platt (prognose/modell.py) gegen Handrechnung."""
import numpy as np
import pytest

from tradingbot.prognose.modell import KeineKonvergenz, logit_schaetzen, platt, sigmoid


def _logit(q):
    return np.log(q / (1 - q))


def test_binaeres_merkmal_geschlossene_loesung():
    # x = 0: 10 Beobachtungen, 3 mal y = 1; x = 1: 20 Beobachtungen, 14 mal y = 1
    x = np.array([0] * 10 + [1] * 20, dtype=float)
    y = np.array([1] * 3 + [0] * 7 + [1] * 14 + [0] * 6, dtype=float)
    e = logit_schaetzen(x, y, ["x"])
    assert e.beta[0] == pytest.approx(_logit(0.3), abs=1e-9)
    assert e.beta[1] == pytest.approx(_logit(0.7) - _logit(0.3), abs=1e-9)
    # Standardfehler: Var(β₀) = 1/(n₀ p₀ q₀), Var(β₁) = Var(β₀) + 1/(n₁ p₁ q₁)
    v0, v1 = 1 / (10 * 0.3 * 0.7), 1 / (20 * 0.7 * 0.3)
    assert e.standardfehler == pytest.approx([np.sqrt(v0), np.sqrt(v0 + v1)], rel=1e-8)
    ll = 3 * np.log(0.3) + 7 * np.log(0.7) + 14 * np.log(0.7) + 6 * np.log(0.3)
    assert e.log_likelihood == pytest.approx(ll) and e.n == 30 and e.namen == ["konstante", "x"]
    assert e.vorhersage(np.array([[0.0], [1.0]])) == pytest.approx([0.3, 0.7])


def test_nur_konstante_ist_grundrate():
    y = np.array([1, 0, 0, 1, 1, 1, 0, 1], dtype=float)
    e = logit_schaetzen(np.empty((8, 0)), y, [])
    assert sigmoid(np.array([e.beta[0]]))[0] == pytest.approx(y.mean())


def test_bekannte_koeffizienten_werden_getroffen():
    rng = np.random.default_rng(42)
    x = rng.uniform(0, 1, size=(20000, 3))
    beta = np.array([-0.4, 0.8, -0.5, 0.0])
    y = (rng.uniform(size=20000) < sigmoid(beta[0] + x @ beta[1:])).astype(float)
    e = logit_schaetzen(x, y, ["a", "b", "c"])
    assert np.all(np.abs(e.beta - beta) < 4 * e.standardfehler)
    assert e.iterationen < 15


def test_trennung_ohne_konvergenz():
    x = np.array([0.1, 0.2, 0.3, 0.7, 0.8, 0.9])
    y = np.array([0, 0, 0, 1, 1, 1], dtype=float)
    with pytest.raises(KeineKonvergenz):
        logit_schaetzen(x, y, ["x"])


def test_eingaben_geprueft():
    with pytest.raises(ValueError):
        logit_schaetzen(np.array([[0.5], [np.nan]]), np.array([0.0, 1.0]), ["x"])
    with pytest.raises(ValueError):
        logit_schaetzen(np.array([[0.5], [0.4]]), np.array([0.0, 2.0]), ["x"])


def test_platt_monoton_und_deterministisch():
    rng = np.random.default_rng(1)
    k = rng.uniform(size=500)
    y = (rng.uniform(size=500) < 0.3 + 0.4 * k).astype(float)
    a, b = platt(k, y, "k"), platt(k, y, "k")
    assert np.array_equal(a.beta, b.beta) and a.beta[1] > 0
    p = a.vorhersage(np.array([[0.1], [0.5], [0.9]]))
    assert p[0] < p[1] < p[2]


def test_sigmoid_stabil():
    s = sigmoid(np.array([-1000.0, 0.0, 1000.0]))
    assert s[0] == pytest.approx(0.0) and s[1] == 0.5 and s[2] == pytest.approx(1.0) and np.isfinite(s).all()
