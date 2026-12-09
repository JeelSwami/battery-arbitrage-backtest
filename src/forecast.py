"""Probabilistic forecast of negative day-ahead prices, scored with the Brier score.

Event: the day-ahead price in hour h of day D is below zero.
A forecast is a probability for that event, issued before day D and built
only from prices of earlier days (no look-ahead).

Three forecasts are compared on 2020 to 2025 (2019 is the warm-up year):

1. climatology   share of negative hours in the trailing 365 days, the same
                 number for every hour (the reference forecast)
2. persistence   yesterday's outcome in the same hour, as 0 or 1
3. frequency     share of negative prices in the same hour over the trailing
                 28 days of the same day type (working day or weekend),
                 pulled towards climatology by two pseudo-days

The window of 28 days and the weight of two pseudo-days were fixed before
the first run and were not tuned afterwards.

Run:
    python src/forecast.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

from backtest import YEARS, load_prices

ROOT = Path(__file__).parent.parent
RESULTS = ROOT / "results"

CLIM_WINDOW_DAYS = 365
FREQ_WINDOW_DAYS = 28
PRIOR_DAYS = 2.0
FIRST_SCORED_YEAR = 2020
N_BINS = 10
N_BOOTSTRAP = 2000
SEED = 0


# ---------------------------------------------------------------- data

def outcome_matrix(years=YEARS):
    """Return (dates, outcomes). outcomes[d, h] is 1.0 if the price in hour h
    of day d was negative, else 0.0. Days with a clock change (23 or 25 hours)
    are rows of NaN: they are neither used as history nor scored."""
    prices = pd.concat([load_prices(y) for y in years])
    dates, rows = [], []
    for date, day in prices.groupby(prices.index.date):
        dates.append(pd.Timestamp(date))
        if len(day) == 24:
            rows.append((day.to_numpy() < 0).astype(float))
        else:
            rows.append(np.full(24, np.nan))
    return pd.DatetimeIndex(dates), np.vstack(rows)


# ---------------------------------------------------------------- forecasts

def forecast_climatology(outcomes, window=CLIM_WINDOW_DAYS):
    """Share of negative hours over the previous `window` days, one number per day."""
    n_days = outcomes.shape[0]
    p = np.full(n_days, np.nan)
    for d in range(window, n_days):
        p[d] = np.nanmean(outcomes[d - window:d])
    return np.repeat(p[:, None], 24, axis=1)


def forecast_persistence(outcomes):
    """Outcome of the most recent earlier day with 24 hours, same hour."""
    n_days = outcomes.shape[0]
    p = np.full(outcomes.shape, np.nan)
    last = None
    for d in range(n_days):
        if last is not None:
            p[d] = outcomes[last]
        if not np.isnan(outcomes[d, 0]):
            last = d
    return p


def forecast_frequency(outcomes, weekend, climatology, window=FREQ_WINDOW_DAYS, prior_days=PRIOR_DAYS):
    """Share of negative prices in the same hour over the previous `window` days
    of the same day type, shrunk towards climatology:

        p = (k + prior_days * climatology) / (n + prior_days)

    with k negative prices in n earlier days of the same type."""
    n_days = outcomes.shape[0]
    p = np.full(outcomes.shape, np.nan)
    for d in range(window, n_days):
        past = outcomes[d - window:d][weekend[d - window:d] == weekend[d]]
        past = past[~np.isnan(past[:, 0])]
        k = past.sum(axis=0)
        n = past.shape[0]
        p[d] = (k + prior_days * climatology[d]) / (n + prior_days)
    return p


# ---------------------------------------------------------------- scoring

def brier_score(p, o) -> float:
    """Mean squared difference between forecast probability and outcome (0 or 1).
    0 is perfect; a constant forecast of 0.5 scores 0.25."""
    p, o = np.asarray(p, dtype=float), np.asarray(o, dtype=float)
    return float(np.mean((p - o) ** 2))


def brier_skill_score(p, p_ref, o) -> float:
    """1 - BS / BS_ref. Above zero means better than the reference forecast."""
    return 1.0 - brier_score(p, o) / brier_score(p_ref, o)


def calibration_table(p, o, n_bins=N_BINS) -> pd.DataFrame:
    """Forecasts grouped into equal-width probability bins: how many forecasts,
    their mean probability and how often the event occurred."""
    p, o = np.asarray(p, dtype=float), np.asarray(o, dtype=float)
    idx = np.minimum((p * n_bins).astype(int), n_bins - 1)
    rows = []
    for b in range(n_bins):
        m = idx == b
        rows.append({
            "bin_low": b / n_bins,
            "bin_high": (b + 1) / n_bins,
            "n": int(m.sum()),
            "mean_forecast": float(p[m].mean()) if m.any() else np.nan,
            "observed_frequency": float(o[m].mean()) if m.any() else np.nan,
        })
    return pd.DataFrame(rows)


def murphy_decomposition(p, o, n_bins=N_BINS):
    """Reliability, resolution and uncertainty (Murphy 1973), from binned forecasts.

    BS = reliability - resolution + uncertainty holds exactly when all forecasts
    in a bin are equal; with a spread inside the bins a small remainder is left.
    Reliability: lower is better (0 = calibrated). Resolution: higher is better."""
    o = np.asarray(o, dtype=float)
    t = calibration_table(p, o, n_bins)
    t = t[t["n"] > 0]
    n = t["n"].sum()
    base = o.mean()
    reliability = float((t["n"] * (t["mean_forecast"] - t["observed_frequency"]) ** 2).sum() / n)
    resolution = float((t["n"] * (t["observed_frequency"] - base) ** 2).sum() / n)
    uncertainty = float(base * (1.0 - base))
    return reliability, resolution, uncertainty


def bootstrap_skill_interval(sq_err, sq_err_ref, blocks, n_boot=N_BOOTSTRAP, seed=SEED):
    """95 % interval of the Brier skill score from a block bootstrap.

    Whole calendar weeks are resampled with replacement, because hours within
    a day and days within a week are not independent."""
    df = pd.DataFrame({"a": sq_err, "b": sq_err_ref, "block": blocks}).groupby("block").sum()
    a, b = df["a"].to_numpy(), df["b"].to_numpy()
    rng = np.random.default_rng(seed)
    draw = rng.integers(0, len(a), size=(n_boot, len(a)))
    skill = 1.0 - a[draw].sum(axis=1) / b[draw].sum(axis=1)
    lo, hi = np.percentile(skill, [2.5, 97.5])
    return float(lo), float(hi)


# ---------------------------------------------------------------- run

def build():
    """Outcomes and the three forecasts as one long table, one row per scored hour."""
    dates, outcomes = outcome_matrix()
    weekend = np.asarray(dates.dayofweek >= 5)
    clim = forecast_climatology(outcomes)
    pers = forecast_persistence(outcomes)
    freq = forecast_frequency(outcomes, weekend, clim[:, 0])

    n_days = len(dates)
    iso = dates.isocalendar()
    week = (iso["year"].to_numpy() * 100 + iso["week"].to_numpy()).astype(int)
    long = pd.DataFrame({
        "date": np.repeat(dates.to_numpy(), 24),
        "year": np.repeat(dates.year.to_numpy(), 24),
        "week": np.repeat(week, 24),
        "hour": np.tile(np.arange(24), n_days),
        "outcome": outcomes.ravel(),
        "climatology": clim.ravel(),
        "persistence": pers.ravel(),
        "frequency": freq.ravel(),
    })
    long = long[long["year"] >= FIRST_SCORED_YEAR].dropna().reset_index(drop=True)
    return long


def score(long: pd.DataFrame) -> pd.DataFrame:
    rows = []
    groups = [("2020-2025", long)] + [(str(y), g) for y, g in long.groupby("year")]
    for label, g in groups:
        o = g["outcome"].to_numpy()
        ref = g["climatology"].to_numpy()
        for name in ["climatology", "persistence", "frequency"]:
            p = g[name].to_numpy()
            rel, res, unc = murphy_decomposition(p, o)
            row = {
                "period": label, "forecast": name, "n_hours": len(g),
                "base_rate": round(float(o.mean()), 4),
                "brier_score": round(brier_score(p, o), 5),
                "skill_vs_climatology": round(brier_skill_score(p, ref, o), 3),
                "skill_lo95": np.nan, "skill_hi95": np.nan,
                "reliability": round(rel, 5), "resolution": round(res, 5),
                "uncertainty": round(unc, 5),
            }
            if name != "climatology":
                lo, hi = bootstrap_skill_interval((p - o) ** 2, (ref - o) ** 2, g["week"].to_numpy())
                row["skill_lo95"], row["skill_hi95"] = round(lo, 3), round(hi, 3)
            rows.append(row)
    return pd.DataFrame(rows)


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    long = build()
    scores = score(long)
    scores.to_csv(RESULTS / "forecast_scores.csv", index=False)
    table = calibration_table(long["frequency"].to_numpy(), long["outcome"].to_numpy())
    table.round(4).to_csv(RESULTS / "forecast_calibration.csv", index=False)

    print("Probability that a day-ahead hour is negative, scored on", len(long), "hours\n")
    print(scores.to_string(index=False))
    print("\nCalibration of the frequency forecast\n")
    print(table.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
