"""Figures for the backtest. Run after backtest.py:  python src/plots.py"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).parent.parent
RESULTS = ROOT / "results"
FIGS = ROOT / "figures"

# Categorical slots in fixed order, plus ink and chrome (same system as energiewende-decoded).
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#fcfcfb"

plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 10,
    "axes.edgecolor": GRID, "axes.linewidth": 0.8,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "text.color": INK, "axes.labelcolor": INK2, "xtick.color": MUTED, "ytick.color": MUTED,
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.dpi": 200,
    "axes.spines.top": False, "axes.spines.right": False,
})


def revenue_by_strategy() -> None:
    df = pd.read_csv(RESULTS / "metrics.csv", index_col="year")
    series = [("perfect_foresight_eur", "Perfect foresight (upper bound)", BLUE),
              ("persistence_eur", "Persistence (yesterday's schedule)", ORANGE),
              ("clock_rule_eur", "Clock rule (charge 12-14, sell 19-21)", AQUA)]
    x = np.arange(len(df))
    width = 0.24
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    for i, (col, label, colour) in enumerate(series):
        vals = df[col] / 1000
        bars = ax.bar(x + (i - 1) * (width + 0.02), vals, width, color=colour, label=label, linewidth=0)
        # Direct label on the latest year only.
        ax.annotate(f"{vals.iloc[-1]:.0f}", (bars[-1].get_x() + width / 2, vals.iloc[-1]),
                    xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8.5, color=INK2)
    ax.set_xticks(x, df.index)
    ax.set_ylabel("Revenue, thousand EUR per year")
    ax.set_title("Day-ahead arbitrage revenue of a 1 MW / 2 MWh battery, Germany (DE-LU)",
                 loc="left", fontsize=11, color=INK)
    ax.grid(axis="x", visible=False)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIGS / "fig1_revenue_by_strategy.png")
    plt.close(fig)


def hourly_profile() -> None:
    prof = pd.read_csv(RESULTS / "hourly_profile.csv", index_col="hour")
    picks = [("2019", BLUE), ("2023", ORANGE), ("2025", AQUA)]
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    for year, colour in picks:
        ax.plot(prof.index, prof[year], color=colour, linewidth=2, label=year)
        # Direct label at 13:00, where the three shapes differ most.
        ax.annotate(year, (13, prof[year].iloc[13]), xytext=(0, 7), textcoords="offset points",
                    ha="center", fontsize=9, color=INK2)
    ax.set_xticks(range(0, 24, 3))
    ax.set_xlim(0, 23)
    ax.set_xlabel("Hour of day (local time)")
    ax.set_ylabel("Mean day-ahead price, EUR/MWh")
    ax.set_title("Average hourly price shape: the midday dip deepens as solar grows",
                 loc="left", fontsize=11, color=INK)
    ax.grid(axis="x", visible=False)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left", title="Year", title_fontsize=8.5)
    fig.tight_layout()
    fig.savefig(FIGS / "fig2_hourly_price_profile.png")
    plt.close(fig)


if __name__ == "__main__":
    FIGS.mkdir(exist_ok=True)
    revenue_by_strategy()
    hourly_profile()
    print("figures written to", FIGS)
