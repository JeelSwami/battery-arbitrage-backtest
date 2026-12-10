"""Sanity tests for the price forecast and its walk-forward test. Run: python tests/test_price_forecast.py"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from price_forecast import design_matrix, recovered_share, tradable, walk_forward  # noqa: E402


def synthetic(n_days=300, seed=0):
    """Prices that follow a 'load forecast' plus noise, so the answer is known."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2023-01-01", periods=n_days)
    load = 50 + 10 * np.sin(np.arange(24) / 24 * 2 * np.pi)[None, :] + rng.normal(0, 8, (n_days, 24))
    prices = 2.0 * load - 40 + rng.normal(0, 2, (n_days, 24))
    return dates, prices, {"load_fc_mw": load}


def test_design_row_holds_earlier_prices_and_todays_forecast_only():
    dates, prices, exog = synthetic()
    X = design_matrix(dates, prices, exog)
    d = 50
    assert np.array_equal(X[d, :24], prices[d - 1])           # first block: yesterday's prices
    assert np.array_equal(X[d, 72:96], prices[d - 7])         # fourth block: a week ago
    assert np.array_equal(X[d, 96:120], exog["load_fc_mw"][d])  # forecast for the day itself
    assert not np.isin(prices[d], X[d]).any()                 # today's prices are nowhere in the row
    assert np.isnan(X[:7]).any(axis=1).all() and not np.isnan(X[7:]).any()


def test_changing_the_future_does_not_change_earlier_forecasts():
    dates, prices, exog = synthetic()
    days = np.arange(280, 286)
    before = walk_forward(design_matrix(dates, prices, exog), prices, days, window=250, n_jobs=1)
    cut = 283  # everything from day 283 on is replaced
    prices2, load2 = prices.copy(), exog["load_fc_mw"].copy()
    prices2[cut:] += 500.0
    load2[cut:] *= 3.0
    after = walk_forward(design_matrix(dates, prices2, {"load_fc_mw": load2}), prices2, days, window=250, n_jobs=1)
    assert np.array_equal(before[:3], after[:3])    # days 280 to 282 are untouched
    assert not np.allclose(before[3:], after[3:])   # and the change is seen afterwards


def test_model_finds_a_known_relation_and_beats_persistence():
    dates, prices, exog = synthetic()
    days = np.arange(280, 300)
    f = walk_forward(design_matrix(dates, prices, exog), prices, days, window=250, n_jobs=1)
    mae_model = np.abs(f - prices[days]).mean()
    mae_persistence = np.abs(prices[days - 1] - prices[days]).mean()
    assert mae_model < 0.3 * mae_persistence   # noise of 2 against day-to-day changes of about 18
    assert mae_model < 3.0


def test_recovered_share_matches_hand_calculation():
    # Persistence 84, optimum 100, model 90: 6 of the missing 16 are recovered.
    assert abs(recovered_share(90.0, 84.0, 100.0) - 0.375) < 1e-12
    assert recovered_share(84.0, 84.0, 100.0) == 0.0
    assert recovered_share(100.0, 84.0, 100.0) == 1.0


def test_clock_change_days_and_new_year_are_not_traded():
    n_hours = np.array([24, 24, 23, 24, 24, 25, 24, 24, 24])
    years = np.array([2024] * 8 + [2025])   # the last day is 1 January, which backtest.py does not trade
    assert tradable(n_hours, years).tolist() == [False, True, False, False, True, False, False, True, False]


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok  ", t.__name__)
    print(len(tests), "tests passed")
