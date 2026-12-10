"""Day-ahead price forecast, tested walk-forward and traded by the battery.

Question: persistence (copy yesterday's optimal schedule) leaves a gap to the
perfect-foresight optimum. How much of that gap does a price forecast recover
when the battery is scheduled on the forecast and settled at the real prices?

Model: LEAR, the lasso-estimated autoregression of Lago et al. (2021). One
linear model per hour of the day, refitted every day on the previous 728 days.
The lasso penalty is chosen inside each training window by the Akaike
criterion, so nothing is tuned on the test period.

Two versions are run:

    prices        lagged prices and the weekday only
    fundamentals  the same plus the day-ahead forecasts of load, wind and
                  solar from SMARD (see the README on when these are published)

The window length, the lags and the transformation were fixed before the
first run.

Run:
    python src/price_forecast.py
"""

import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.linear_model import LassoLarsIC

from backtest import DATA, RESULTS, YEARS, load_prices, optimise_day, revenue

WINDOW_DAYS = 728
FIRST_TEST_YEAR = 2021
PRICE_LAGS = (1, 2, 3, 7)
EXOG_LAGS = (0, 1, 7)
MODELS = ("prices", "fundamentals")
N_BOOTSTRAP = 2000
SEED = 0


# ---------------------------------------------------------------- data

def to_daily(s: pd.Series) -> pd.DataFrame:
    """Hourly series in local time -> one row per day, 24 columns.

    On the day with 25 hours the repeated hour is averaged; on the day with
    23 hours the missing hour is interpolated. These rows only serve as lagged
    inputs. Days with a clock change are not traded (see `tradable`)."""
    wide = s.groupby([s.index.date, s.index.hour]).mean().unstack()
    wide = wide.interpolate(axis=1, limit_direction="both")
    wide.index = pd.DatetimeIndex(wide.index)
    return wide


def load_data(years=YEARS):
    """Return (dates, prices[d, 24], exog dict of [d, 24], raw_days).

    raw_days[d] holds the real prices of day d: 23 or 25 values on the days
    with a clock change, otherwise the same 24 values as prices[d]."""
    hourly = pd.concat([load_prices(y) for y in years])
    prices = to_daily(hourly)
    raw_days = [g.to_numpy() for _, g in hourly.groupby(hourly.index.date)]

    f = pd.read_csv(DATA / "smard_forecasts_DE-LU.csv", parse_dates=["time_utc"], index_col="time_utc")
    f.index = f.index.tz_convert("Europe/Berlin")
    f["wind_fc_mw"] = f["wind_onshore_fc_mw"] + f["wind_offshore_fc_mw"]
    exog = {}
    for name in ("load_fc_mw", "wind_fc_mw", "solar_fc_mw"):
        wide = to_daily(f[name]).reindex(prices.index)
        # A forecast that SMARD does not hold is replaced by the one for the
        # same hour a week earlier, which was known at the time.
        for _ in range(4):
            wide = wide.fillna(wide.shift(7))
        exog[name] = wide.to_numpy()
    return prices.index, prices.to_numpy(), exog, raw_days


def tradable(n_hours, years) -> np.ndarray:
    """backtest.py lets persistence trade a day only if it and the day before
    have 24 hours and lie in the same year. Every strategy here trades exactly
    these days, so the revenues are comparable with results/metrics.csv."""
    ok = n_hours == 24
    same_year = years[1:] == years[:-1]
    return ok & np.concatenate([[False], ok[:-1] & same_year])


# ---------------------------------------------------------------- model

def design_matrix(dates, prices, exog=None) -> np.ndarray:
    """Row d holds everything known at the auction for day d: the prices of
    days d-1, d-2, d-3 and d-7, the weekday, and (optionally) the forecasts
    for days d, d-1 and d-7. Rows without a full history are NaN."""
    def lag(a, k):
        out = np.full(a.shape, np.nan)
        out[k:] = a[:len(a) - k]
        return out

    blocks = [lag(prices, k) for k in PRICE_LAGS]
    for a in (exog or {}).values():
        blocks += [lag(a, k) for k in EXOG_LAGS]
    blocks.append(np.eye(7)[dates.day_of_week])
    return np.hstack(blocks)


def _scale(a, centre, spread):
    return np.arcsinh((a - centre) / spread)


def forecast_day(X, Y, d, window=WINDOW_DAYS) -> np.ndarray:
    """Forecast the 24 prices of day d from rows d-window .. d-1 only.

    Prices and inputs are centred on the median, divided by the scaled median
    absolute deviation and passed through arcsinh, which tames spikes and
    allows negative values. The statistics come from the training window."""
    lo = max(d - window, 0)
    rows = np.arange(lo, d)
    rows = rows[~np.isnan(X[rows]).any(axis=1)]
    x_train, y_train, x_day = X[rows], Y[rows], X[d:d + 1]

    n_dummies = 7
    xc = np.median(x_train[:, :-n_dummies], axis=0)
    xs = 1.4826 * np.median(np.abs(x_train[:, :-n_dummies] - xc), axis=0)
    xs[xs == 0] = 1.0
    yc = np.median(y_train)
    ys = 1.4826 * np.median(np.abs(y_train - yc))

    def tx(x):
        return np.hstack([_scale(x[:, :-n_dummies], xc, xs), x[:, -n_dummies:]])

    xt, xd, yt = tx(x_train), tx(x_day), _scale(y_train, yc, ys)
    out = np.empty(24)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for h in range(24):
            model = LassoLarsIC(criterion="aic").fit(xt, yt[:, h])
            out[h] = model.predict(xd)[0]
    return np.sinh(out) * ys + yc


def walk_forward(X, Y, days, window=WINDOW_DAYS, n_jobs=-1) -> np.ndarray:
    """Forecast each day in `days`, refitting every day on the days before it."""
    rows = Parallel(n_jobs=n_jobs)(delayed(forecast_day)(X, Y, d, window) for d in days)
    return np.vstack(rows)


# ---------------------------------------------------------------- trading and scoring

def recovered_share(model_eur, persistence_eur, perfect_eur) -> float:
    """Share of the gap between persistence and perfect foresight that the model closes."""
    return (model_eur - persistence_eur) / (perfect_eur - persistence_eur)


def bootstrap_recovered(daily: pd.DataFrame, model: str, n_boot=N_BOOTSTRAP, seed=SEED):
    """95 % interval of the recovered share from resampling whole calendar weeks."""
    iso = daily.index.isocalendar()
    weekly = daily.groupby([iso.year, iso.week])[[model, "persistence", "perfect"]].sum().to_numpy()
    rng = np.random.default_rng(seed)
    draws = weekly[rng.integers(0, len(weekly), size=(n_boot, len(weekly)))].sum(axis=1)
    share = recovered_share(draws[:, 0], draws[:, 1], draws[:, 2])
    return np.percentile(share, [2.5, 97.5])


def trade(dates, prices, forecasts: dict, raw_days, days) -> pd.DataFrame:
    """Daily revenue of each strategy, settled at the real prices. On a day
    that is not traded, persistence and the models earn nothing."""
    ok = tradable(np.array([len(r) for r in raw_days]), dates.year.to_numpy())
    rows = []
    for i, d in enumerate(days):
        p = prices[d]
        row = {"date": dates[d], "tradable": bool(ok[d]),
               "perfect": revenue(raw_days[d], *optimise_day(raw_days[d])), "persistence": 0.0}
        row.update({m: 0.0 for m in forecasts})
        if ok[d]:
            row["persistence"] = revenue(p, *optimise_day(prices[d - 1]))
            for m, f in forecasts.items():
                row[m] = revenue(p, *optimise_day(f[i]))
                row[f"mae_{m}"] = np.mean(np.abs(f[i] - p))
            row["mae_persistence"] = np.mean(np.abs(prices[d - 1] - p))
        rows.append(row)
    return pd.DataFrame(rows).set_index("date")


def summarise(daily: pd.DataFrame) -> pd.DataFrame:
    """Per year and for the whole test period. As in backtest.py, the optimum
    includes the few days that persistence and the models do not trade."""
    def one(label, g):
        perfect = g["perfect"].sum()
        row = {"period": label, "perfect_foresight_eur": round(perfect), "persistence_eur": round(g["persistence"].sum()),
               "persistence_capture": round(g["persistence"].sum() / perfect, 3),
               "mae_persistence": round(g["mae_persistence"].mean(), 2)}
        for m in MODELS:
            lo, hi = bootstrap_recovered(g, m)
            row.update({f"{m}_eur": round(g[m].sum()), f"{m}_capture": round(g[m].sum() / perfect, 3),
                        f"{m}_recovered": round(recovered_share(g[m].sum(), g["persistence"].sum(), perfect), 3),
                        f"{m}_recovered_lo": round(lo, 3), f"{m}_recovered_hi": round(hi, 3),
                        f"mae_{m}": round(g[f"mae_{m}"].mean(), 2)})
        return row

    rows = [one(str(y), g) for y, g in daily.groupby(daily.index.year)]
    rows.append(one(f"{daily.index.year.min()}-{daily.index.year.max()}", daily))
    return pd.DataFrame(rows).set_index("period")


def main() -> None:
    dates, prices, exog, raw_days = load_data()
    days = np.flatnonzero(dates.year >= FIRST_TEST_YEAR)
    designs = {"prices": design_matrix(dates, prices), "fundamentals": design_matrix(dates, prices, exog)}
    forecasts = {}
    for name, X in designs.items():
        print(f"walk-forward, {name}: {len(days)} days, {X.shape[1]} inputs")
        forecasts[name] = walk_forward(X, prices, days)

    hourly = pd.DataFrame({"date": np.repeat(dates[days], 24), "hour": np.tile(np.arange(24), len(days)),
                           "price": prices[days].ravel(), **{m: f.ravel().round(2) for m, f in forecasts.items()}})
    hourly.to_csv(RESULTS / "price_forecast_hourly.csv", index=False)

    daily = trade(dates, prices, forecasts, raw_days, days)
    daily.round(2).to_csv(RESULTS / "price_forecast_daily.csv")
    summary = summarise(daily)
    summary.to_csv(RESULTS / "price_forecast_metrics.csv")
    print(summary.T.to_string())


if __name__ == "__main__":
    main()
