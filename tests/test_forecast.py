"""Sanity tests for the forecast and its scoring. Run: python tests/test_forecast.py"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from forecast import (  # noqa: E402
    brier_score, brier_skill_score, forecast_climatology, forecast_frequency,
    forecast_persistence, murphy_decomposition,
)


def test_brier_matches_hand_calculation():
    # (0.1^2 + 0.1^2 + 0.2^2 + 0.3^2) / 4 = 0.0375
    p = np.array([0.1, 0.9, 0.8, 0.3])
    o = np.array([0.0, 1.0, 1.0, 0.0])
    assert abs(brier_score(p, o) - 0.0375) < 1e-12


def test_perfect_forecast_scores_zero_and_coin_flip_scores_a_quarter():
    o = np.array([0.0, 1.0, 1.0, 0.0, 1.0])
    assert brier_score(o, o) == 0.0
    assert abs(brier_score(np.full(5, 0.5), o) - 0.25) < 1e-12


def test_reference_forecast_has_zero_skill():
    rng = np.random.default_rng(0)
    o = (rng.random(500) < 0.2).astype(float)
    ref = np.full(500, 0.2)
    assert abs(brier_skill_score(ref, ref, o)) < 1e-12


def test_brier_score_is_proper():
    # For an event with true probability 0.3, the expected score
    # q (1 - f)^2 + (1 - q) f^2 is smallest when the forecast f equals 0.3.
    q = 0.3
    f = np.linspace(0, 1, 101)
    expected = q * (1 - f) ** 2 + (1 - q) * f ** 2
    assert abs(f[np.argmin(expected)] - q) < 1e-9


def test_decomposition_adds_up_for_discrete_forecasts():
    # With one forecast value per bin: BS = reliability - resolution + uncertainty.
    rng = np.random.default_rng(1)
    p = rng.choice([0.05, 0.25, 0.55, 0.85], size=4000)
    o = (rng.random(4000) < p).astype(float)
    rel, res, unc = murphy_decomposition(p, o)
    assert abs(brier_score(p, o) - (rel - res + unc)) < 1e-12


def test_forecasts_do_not_look_ahead():
    # Changing the outcomes from day 300 onwards must leave every forecast
    # for days up to and including day 300 unchanged.
    rng = np.random.default_rng(2)
    n_days, cut = 420, 300
    outcomes = (rng.random((n_days, 24)) < 0.1).astype(float)
    weekend = (np.arange(n_days) % 7) >= 5
    changed = outcomes.copy()
    changed[cut:] = 1.0 - changed[cut:]

    def forecasts(o):
        clim = forecast_climatology(o, window=200)
        return clim, forecast_persistence(o), forecast_frequency(o, weekend, clim[:, 0])

    for a, b in zip(forecasts(outcomes), forecasts(changed)):
        assert np.array_equal(a[:cut + 1], b[:cut + 1], equal_nan=True)


def test_frequency_forecast_matches_hand_calculation():
    # 28 earlier days, all working days, hour 12 negative on 5 of them,
    # climatology 0.10, two pseudo-days: (5 + 2 * 0.10) / (28 + 2) = 0.1733...
    outcomes = np.zeros((29, 24))
    outcomes[:5, 12] = 1.0
    weekend = np.zeros(29, dtype=bool)
    clim = np.full(29, 0.10)
    p = forecast_frequency(outcomes, weekend, clim)
    assert abs(p[28, 12] - 5.2 / 30) < 1e-12
    assert abs(p[28, 3] - 0.2 / 30) < 1e-12


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok  ", t.__name__)
    print(len(tests), "tests passed")
