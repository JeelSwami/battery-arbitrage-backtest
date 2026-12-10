"""Figures for the backtest and the forecast. Run after backtest.py and forecast.py:  python src/plots.py"""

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


def forecast_calibration() -> None:
    """Reliability diagram of the frequency forecast, with the number of forecasts per bin."""
    t = pd.read_csv(RESULTS / "forecast_calibration.csv")
    t = t[t["n"] > 0]
    fig, (ax, axn) = plt.subplots(2, 1, figsize=(6.0, 7.0), sharex=True,
                                  gridspec_kw={"height_ratios": [4, 1], "hspace": 0.1})
    ax.plot([0, 1], [0, 1], color=MUTED, linewidth=1, linestyle=(0, (4, 3)))
    ax.annotate("perfect calibration", (0.985, 0.93), ha="right", va="top", fontsize=8.5, color=INK2)
    ax.vlines(t["mean_forecast"], t["observed_lo95"], t["observed_hi95"], color=BLUE, linewidth=1.5, alpha=0.55)
    ax.plot(t["mean_forecast"], t["observed_frequency"], color=BLUE, linewidth=2,
            marker="o", markersize=7, markeredgecolor=SURFACE, markeredgewidth=1.5)
    ax.annotate("bars: 95 % interval of the observed share", (0.02, 0.97), ha="left", va="top",
                fontsize=8.5, color=INK2)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_ylabel("Observed share of negative prices")
    ax.set_title("Calibration of the frequency forecast, 2020 to 2025",
                 loc="left", fontsize=11, color=INK)
    mid = (t["bin_low"] + t["bin_high"]) / 2
    axn.bar(mid, t["n"], width=0.085, color=BLUE, linewidth=0)
    axn.set_yscale("log")
    axn.set_ylabel("Forecasts")
    axn.set_xlabel("Forecast probability of a negative price")
    axn.set_xticks(np.linspace(0, 1, 11))
    axn.grid(axis="x", visible=False)
    for x, n in zip(mid, t["n"]):
        axn.annotate(f"{n:,}", (x, n), xytext=(0, 2), textcoords="offset points",
                     ha="center", fontsize=7.5, color=INK2)
    axn.set_ylim(10, t["n"].max() * 6)
    fig.savefig(FIGS / "fig3_forecast_calibration.png", bbox_inches="tight")
    plt.close(fig)


def forecast_skill_by_year() -> None:
    """Brier skill score of the frequency forecast against both references, with 95 % intervals."""
    s = pd.read_csv(RESULTS / "forecast_scores.csv")
    s = s[(s["forecast"] == "frequency") & (s["period"] != "2020-2025")]
    x = np.arange(len(s))
    series = [("clim", "against climatology (one rate for all hours)", BLUE, -0.09),
              ("hourly", "against hourly climatology (by hour and day type)", ORANGE, 0.09)]
    fig, ax = plt.subplots(figsize=(8.2, 4.4))
    ax.axhline(0, color=MUTED, linewidth=1)
    for tag, label, colour, shift in series:
        skill = s[f"skill_vs_{tag}"].to_numpy()
        ax.vlines(x + shift, s[f"lo95_vs_{tag}"], s[f"hi95_vs_{tag}"], color=colour, linewidth=2)
        ax.plot(x + shift, skill, linestyle="none", marker="o", markersize=8, color=colour,
                markeredgecolor=SURFACE, markeredgewidth=1.5, label=label)
        ax.annotate(f"{skill[-1]:.2f}", (x[-1] + shift, skill[-1]), xytext=(9, 0), textcoords="offset points",
                    va="center", fontsize=8.5, color=INK2)
    ax.annotate("no better than the reference", (x[-1] - 0.5, 0), xytext=(0, -11),
                textcoords="offset points", ha="center", fontsize=8.5, color=INK2)
    ax.set_xticks(x, s["period"])
    ax.set_xlim(-0.5, len(s) - 0.4)
    ax.set_ylabel("Brier skill score")
    ax.set_title("Skill of the frequency forecast by year, with 95 % intervals",
                 loc="left", fontsize=11, color=INK)
    ax.grid(axis="x", visible=False)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIGS / "fig4_forecast_skill_by_year.png")
    plt.close(fig)


def price_forecast_capture() -> None:
    """Share of the perfect-foresight optimum captured per year, by what the schedule was built on."""
    m = pd.read_csv(RESULTS / "price_forecast_metrics.csv")
    m = m[~m["period"].str.contains("-")]
    x = np.arange(len(m))
    series = [("persistence_capture", "Persistence (yesterday's schedule)", ORANGE),
              ("prices_capture", "Forecast from past prices", AQUA),
              ("fundamentals_capture", "Forecast with load, wind and solar forecasts", BLUE)]
    fig, ax = plt.subplots(figsize=(8.2, 4.4))
    ax.axhline(100, color=MUTED, linewidth=1)
    ax.annotate("perfect foresight", (x[0], 100), xytext=(0, -11), textcoords="offset points",
                fontsize=8.5, color=INK2)
    for col, label, colour in series:
        share = 100 * m[col].to_numpy()
        ax.plot(x, share, marker="o", markersize=7, linewidth=2, color=colour,
                markeredgecolor=SURFACE, markeredgewidth=1.5, label=label)
        ax.annotate(f"{share[-1]:.0f} %", (x[-1], share[-1]), xytext=(9, 0), textcoords="offset points",
                    va="center", fontsize=8.5, color=INK2)
    ax.set_xticks(x, m["period"])
    ax.set_xlim(-0.3, len(m) - 0.6)
    ax.set_ylim(60, 102)
    ax.set_ylabel("Share of the optimum captured, %")
    ax.set_title("What a price forecast adds to the battery schedule, walk-forward test",
                 loc="left", fontsize=11, color=INK)
    ax.grid(axis="x", visible=False)
    ax.legend(frameon=False, fontsize=8.5, loc="lower right")
    fig.tight_layout()
    fig.savefig(FIGS / "fig5_price_forecast_capture.png")
    plt.close(fig)


if __name__ == "__main__":
    FIGS.mkdir(exist_ok=True)
    revenue_by_strategy()
    hourly_profile()
    if (RESULTS / "forecast_scores.csv").exists():
        forecast_calibration()
        forecast_skill_by_year()
    if (RESULTS / "price_forecast_metrics.csv").exists():
        price_forecast_capture()
    print("figures written to", FIGS)
