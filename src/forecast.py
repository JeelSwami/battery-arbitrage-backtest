"""Probabilistic forecast of negative day-ahead prices, scored with the Brier score.

Event: the day-ahead price in hour h of day D is below zero.
A forecast is a probability for that event, issued before day D and built
only from prices of earlier days (no look-ahead).

Four forecasts are compared on 2020 to 2025 (2019 is the warm-up year):

1. climatology          share of negative hours in the trailing 365 days, the
                        same number for every hour (first reference)
2. hourly climatology   share of negative prices in the same hour and day type
                        over the trailing 365 days (second, stricter reference)
3. persistence          yesterday's outcome in the same hour, as 0 or 1
4. frequency            share of negative prices in the same hour over the
                        trailing 28 days of the same day type (working day or
                        weekend), pulled towards climatology by two pseudo-days

The window of 28 days and the weight of two pseudo-days were fixed before
the first run and were not tuned afterwards.

Run:
    python src/forecast.py
"""

import warnings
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
FORECASTS = ["climatology", "hourly_climatology", "persistence", "frequency"]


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


def forecast_hourly_climatology(outcomes, weekend, window=CLIM_WINDOW_DAYS):
    """Share of negative prices in the same hour over the previous `window` days
    of the same day type. Unlike `forecast_climatology` it knows the daily and
    weekly pattern, so it is the stricter reference."""
    n_days = outcomes.shape[0]
    p = np.full(outcomes.shape, np.nan)
    for d in range(window, n_days):
        past = outcomes[d - window:d][weekend[d - window:d] == weekend[d]]
        p[d] = np.nanmean(past, axis=0)
    return p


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

    Whole blocks (calendar weeks by default) are resampled with replacement,
    because hours within a day and days within a week are not independent."""
    df = pd.DataFrame({"a": sq_err, "b": sq_err_ref, "block": blocks}).groupby("block").sum()
    a, b = df["a"].to_numpy(), df["b"].to_numpy()
    rng = np.random.default_rng(seed)
    draw = rng.integers(0, len(a), size=(n_boot, len(a)))
    skill = 1.0 - a[draw].sum(axis=1) / b[draw].sum(axis=1)
    lo, hi = np.percentile(skill, [2.5, 97.5])
    return float(lo), float(hi)


def bootstrap_calibration_interval(p, o, blocks, n_bins=N_BINS, n_boot=N_BOOTSTRAP, seed=SEED):
    """95 % interval of the observed frequency in each probability bin, from the
    same block bootstrap. Returns two arrays (low, high), NaN for empty bins."""
    p, o = np.asarray(p, dtype=float), np.asarray(o, dtype=float)
    idx = np.minimum((p * n_bins).astype(int), n_bins - 1)
    df = pd.DataFrame({"block": blocks, "bin": idx, "o": o, "n": 1.0})
    hits = df.pivot_table(index="block", columns="bin", values="o", aggfunc="sum", fill_value=0.0)
    count = df.pivot_table(index="block", columns="bin", values="n", aggfunc="sum", fill_value=0.0)
    hits = hits.reindex(columns=range(n_bins), fill_value=0.0).to_numpy()
    count = count.reindex(columns=range(n_bins), fill_value=0.0).to_numpy()
    rng = np.random.default_rng(seed)
    draw = rng.integers(0, len(hits), size=(n_boot, len(hits)))
    with np.errstate(invalid="ignore", divide="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # empty bins give all-NaN columns
        freq = hits[draw].sum(axis=1) / count[draw].sum(axis=1)
        lo, hi = np.nanpercentile(freq, [2.5, 97.5], axis=0)
    empty = count.sum(axis=0) == 0
    lo[empty], hi[empty] = np.nan, np.nan
    return lo, hi


# ---------------------------------------------------------------- run

def build():
    """Outcomes and the three forecasts as one long table, one row per scored hour."""
    dates, outcomes = outcome_matrix()
    weekend = np.asarray(dates.dayofweek >= 5)
    clim = forecast_climatology(outcomes)
    hourly = forecast_hourly_climatology(outcomes, weekend)
    pers = forecast_persistence(outcomes)
    freq = forecast_frequency(outcomes, weekend, clim[:, 0])

    n_days = len(dates)
    iso = dates.isocalendar()
    week = (iso["year"].to_numpy() * 100 + iso["week"].to_numpy()).astype(int)
    four_weeks = np.arange(n_days) // 28
    long = pd.DataFrame({
        "date": np.repeat(dates.to_numpy(), 24),
        "year": np.repeat(dates.year.to_numpy(), 24),
        "week": np.repeat(week, 24),
        "four_weeks": np.repeat(four_weeks, 24),
        "hour": np.tile(np.arange(24), n_days),
        "outcome": outcomes.ravel(),
        "climatology": clim.ravel(),
        "hourly_climatology": hourly.ravel(),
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
        week = g["week"].to_numpy()
        for name in FORECASTS:
            p = g[name].to_numpy()
            rel, res, unc = murphy_decomposition(p, o)
            row = {
                "period": label, "forecast": name, "n_hours": len(g),
                "base_rate": round(float(o.mean()), 4),
                "brier_score": round(brier_score(p, o), 5),
                "reliability": round(rel, 5), "resolution": round(res, 5),
                "uncertainty": round(unc, 5),
            }
            # Skill against both references, with a 95 % interval from weekly blocks.
            for ref_name, tag in [("climatology", "clim"), ("hourly_climatology", "hourly")]:
                ref = g[ref_name].to_numpy()
                if name == ref_name:
                    row[f"skill_vs_{tag}"], row[f"lo95_vs_{tag}"], row[f"hi95_vs_{tag}"] = 0.0, np.nan, np.nan
                    continue
                lo, hi = bootstrap_skill_interval((p - o) ** 2, (ref - o) ** 2, week)
                row[f"skill_vs_{tag}"] = round(brier_skill_score(p, ref, o), 3)
                row[f"lo95_vs_{tag}"], row[f"hi95_vs_{tag}"] = round(lo, 3), round(hi, 3)
            rows.append(row)
    return pd.DataFrame(rows)


def block_length_check(long: pd.DataFrame) -> pd.DataFrame:
    """The 2020 to 2025 interval of the frequency forecast under weekly and four-week blocks."""
    o = long["outcome"].to_numpy()
    p = long["frequency"].to_numpy()
    rows = []
    for ref_name in ["climatology", "hourly_climatology"]:
        ref = long[ref_name].to_numpy()
        for block in ["week", "four_weeks"]:
            lo, hi = bootstrap_skill_interval((p - o) ** 2, (ref - o) ** 2, long[block].to_numpy())
            rows.append({"reference": ref_name, "block": block,
                         "skill": round(brier_skill_score(p, ref, o), 3),
                         "lo95": round(lo, 3), "hi95": round(hi, 3)})
    return pd.DataFrame(rows)


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    long = build()
    scores = score(long)
    scores.to_csv(RESULTS / "forecast_scores.csv", index=False)
    p, o = long["frequency"].to_numpy(), long["outcome"].to_numpy()
    table = calibration_table(p, o)
    table["observed_lo95"], table["observed_hi95"] = bootstrap_calibration_interval(p, o, long["week"].to_numpy())
    table.round(4).to_csv(RESULTS / "forecast_calibration.csv", index=False)
    blocks = block_length_check(long)
    blocks.to_csv(RESULTS / "forecast_block_length.csv", index=False)

    rel, res, unc = murphy_decomposition(p, o)
    remainder = brier_score(p, o) - (rel - res + unc)

    pd.set_option("display.width", 250)
    print("Probability that a day-ahead hour is negative, scored on", len(long), "hours\n")
    print(scores.to_string(index=False))
    print("\nCalibration of the frequency forecast\n")
    print(table.round(4).to_string(index=False))
    print("\nBlock length check, frequency forecast, 2020 to 2025\n")
    print(blocks.to_string(index=False))
    print(f"\nBinned decomposition, frequency forecast: remainder BS - (REL - RES + UNC) = {remainder:.6f}")


if __name__ == "__main__":
    main()
