"""Battery arbitrage backtest on German day-ahead prices (DE-LU), 2019 to 2025.

Three strategies are run on the same battery, day by day:

1. perfect foresight   daily optimum on the actual prices (an upper bound)
2. persistence         schedule optimised on yesterday's prices, settled at
                       today's prices (no look-ahead)
3. clock rule          charge 12:00-14:00, discharge 19:00-21:00, every day

Run:
    python src/backtest.py
"""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import Bounds, LinearConstraint, milp

ROOT = Path(__file__).parent.parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"
YEARS = range(2019, 2026)

# Battery: 1 MW / 2 MWh, 86 % round-trip efficiency, at most 2 full cycles a day.
POWER_MW = 1.0
ENERGY_MWH = 2.0
ETA_RT = 0.86
MAX_CYCLES = 2.0


def load_prices(year: int) -> pd.Series:
    """Hourly day-ahead prices in local time.

    From 1 October 2025 the auction clears in 15-minute steps. Those prices are
    averaged to hours and rounded to the cent, which is how SMARD publishes its
    hourly series. Without the rounding, three hours of 2025 whose four
    quarter-hour prices average -0.0025 EUR/MWh would count as negative."""
    df = pd.read_csv(DATA / f"day_ahead_DE-LU_{year}.csv", parse_dates=["time_utc"])
    s = df.set_index("time_utc")["price_eur_mwh"]
    s = s.resample("1h").mean().dropna().round(2)
    s.index = s.index.tz_convert("Europe/Berlin")
    return s[s.index.year == year]


def optimise_day(prices, power=POWER_MW, energy=ENERGY_MWH, eta_rt=ETA_RT, max_cycles=MAX_CYCLES):
    """Return (charge, discharge) in MW per hour that maximise revenue for one day.

    Mixed-integer programme: a binary per hour forbids charging and
    discharging at the same time, which matters when prices are negative.
    """
    p = np.asarray(prices, dtype=float)
    n = len(p)
    eta = np.sqrt(eta_rt)
    lower = np.tril(np.ones((n, n)))
    zero = np.zeros((n, n))
    eye = np.eye(n)

    # Variables: charge c (n), discharge d (n), mode u (n, 1 = charging allowed).
    cost = np.concatenate([p, -p, np.zeros(n)])  # minimise cost = -revenue
    soc = np.hstack([eta * lower, -lower / eta, zero])
    constraints = [
        LinearConstraint(soc, 0.0, energy),                                      # state of charge
        LinearConstraint(np.hstack([eye, zero, -power * eye]), -np.inf, 0.0),    # c <= P u
        LinearConstraint(np.hstack([zero, eye, power * eye]), -np.inf, power),   # d <= P (1 - u)
        LinearConstraint(np.concatenate([np.zeros(n), np.ones(n) / eta, np.zeros(n)])[None, :],
                         0.0, max_cycles * energy),                              # cycle limit
    ]
    bounds = Bounds(np.zeros(3 * n), np.concatenate([np.full(2 * n, power), np.ones(n)]))
    integrality = np.concatenate([np.zeros(2 * n), np.ones(n)])
    res = milp(cost, constraints=constraints, bounds=bounds, integrality=integrality)
    if not res.success:
        raise RuntimeError(res.message)
    return res.x[:n], res.x[n:2 * n]


def revenue(prices, charge, discharge) -> float:
    p = np.asarray(prices, dtype=float)
    return float(np.sum(p * (np.asarray(discharge) - np.asarray(charge))))


def clock_schedule(n: int, eta_rt=ETA_RT, power=POWER_MW):
    """Charge 12:00-14:00 at full power, discharge the stored energy 19:00-21:00."""
    charge, discharge = np.zeros(n), np.zeros(n)
    if n != 24:
        return charge, discharge
    charge[12:14] = power
    delivered = power * 2 * eta_rt
    discharge[19:21] = delivered / 2
    return charge, discharge


def backtest_year(year: int) -> dict:
    prices = load_prices(year)
    days = [g for _, g in prices.groupby(prices.index.date)]
    perfect = persistence = clock = 0.0
    spreads = []
    previous = None  # yesterday's optimal schedule
    for day in days:
        p = day.to_numpy()
        spreads.append(p.max() - p.min())
        c, d = optimise_day(p)
        perfect += revenue(p, c, d)
        # Days with a clock change (23 or 25 hours) are not traded by persistence.
        if previous is not None and len(previous[0]) == 24 and len(p) == 24:
            persistence += revenue(p, *previous)
        cc, dc = clock_schedule(len(p))
        clock += revenue(p, cc, dc)
        previous = (c, d)
    return {
        "year": year,
        "perfect_foresight_eur": round(perfect),
        "persistence_eur": round(persistence),
        "clock_rule_eur": round(clock),
        "capture_ratio": round(persistence / perfect, 3),
        "negative_price_hours": int((prices < 0).sum()),
        "mean_daily_spread_eur_mwh": round(float(np.mean(spreads)), 1),
        "mean_price_eur_mwh": round(float(prices.mean()), 1),
    }


def sensitivity(years=(2019, 2025)) -> pd.DataFrame:
    """Perfect-foresight revenue and persistence capture under other battery assumptions."""
    cases = [("base case", ETA_RT, MAX_CYCLES), ("efficiency 80 %", 0.80, MAX_CYCLES),
             ("efficiency 92 %", 0.92, MAX_CYCLES), ("one cycle a day", ETA_RT, 1.0)]
    rows = []
    for label, eta, cycles in cases:
        for year in years:
            prices = load_prices(year)
            perfect = persistence = 0.0
            previous = None
            for _, day in prices.groupby(prices.index.date):
                p = day.to_numpy()
                c, d = optimise_day(p, eta_rt=eta, max_cycles=cycles)
                perfect += revenue(p, c, d)
                if previous is not None and len(previous[0]) == 24 and len(p) == 24:
                    persistence += revenue(p, *previous)
                previous = (c, d)
            rows.append({"case": label, "year": year, "round_trip_efficiency": eta, "max_cycles": cycles,
                         "perfect_foresight_eur": round(perfect), "persistence_eur": round(persistence),
                         "capture_ratio": round(persistence / perfect, 3)})
    return pd.DataFrame(rows)


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    rows = [backtest_year(y) for y in YEARS]
    df = pd.DataFrame(rows).set_index("year")
    df.to_csv(RESULTS / "metrics.csv")
    print("Revenue in EUR per year for a 1 MW / 2 MWh battery, day-ahead market only\n")
    print(df.to_string())

    profile = pd.DataFrame({y: load_prices(y).groupby(lambda t: t.hour).mean() for y in YEARS})
    profile.index.name = "hour"
    profile.round(2).to_csv(RESULTS / "hourly_profile.csv")

    sens = sensitivity()
    sens.to_csv(RESULTS / "sensitivity.csv", index=False)
    print("\nSensitivity to the battery assumptions\n")
    print(sens.to_string(index=False))


if __name__ == "__main__":
    main()
