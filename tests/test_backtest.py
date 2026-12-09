"""Sanity tests for the optimiser. Run: python tests/test_backtest.py"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from backtest import clock_schedule, load_prices, optimise_day, revenue  # noqa: E402

# Hours with a negative day-ahead price as published by the Bundesnetzagentur
# in its annual press releases on SMARD data.
PUBLISHED_NEGATIVE_HOURS = {2019: 211, 2020: 298, 2021: 139, 2022: 69, 2023: 301, 2024: 457, 2025: 573}


def test_flat_prices_earn_nothing():
    p = np.full(24, 50.0)
    c, d = optimise_day(p)
    assert abs(revenue(p, c, d)) < 1e-6


def test_two_level_day_matches_hand_calculation():
    # 12 hours at 10, 12 hours at 100, lossless 1 MW / 2 MWh battery, one cycle:
    # buy 2 MWh at 10, sell 2 MWh at 100 -> 180 EUR.
    p = np.array([10.0] * 12 + [100.0] * 12)
    c, d = optimise_day(p, eta_rt=1.0, max_cycles=1.0)
    assert abs(revenue(p, c, d) - 180.0) < 1e-6


def test_efficiency_loss_reduces_revenue():
    p = np.array([10.0] * 12 + [100.0] * 12)
    lossless = revenue(p, *optimise_day(p, eta_rt=1.0, max_cycles=1.0))
    lossy = revenue(p, *optimise_day(p, eta_rt=0.86, max_cycles=1.0))
    assert lossy < lossless


def test_no_simultaneous_charge_and_discharge_at_negative_prices():
    p = np.array([-50.0] * 6 + [20.0] * 6 + [-30.0] * 6 + [80.0] * 6)
    c, d = optimise_day(p)
    assert np.all(np.minimum(c, d) < 1e-6)


def test_state_of_charge_stays_within_limits():
    rng = np.random.default_rng(0)
    p = rng.normal(60, 40, 24)
    c, d = optimise_day(p)
    eta = np.sqrt(0.86)
    soc = np.cumsum(eta * c - d / eta)
    assert soc.min() > -1e-6 and soc.max() < 2.0 + 1e-6


def test_negative_hours_match_the_published_counts():
    for year, published in PUBLISHED_NEGATIVE_HOURS.items():
        assert int((load_prices(year) < 0).sum()) == published, year


def test_optimum_beats_clock_rule():
    rng = np.random.default_rng(1)
    p = rng.normal(60, 40, 24)
    best = revenue(p, *optimise_day(p))
    clock = revenue(p, *clock_schedule(24))
    assert best >= clock - 1e-6


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok  ", t.__name__)
    print(len(tests), "tests passed")
    print(f"{len(tests)} tests passed")
