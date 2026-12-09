# Battery arbitrage backtest on German day-ahead prices

How much could a grid battery have earned by buying cheap hours and selling expensive ones on the German day-ahead market, and how much of that survives when the battery cannot see the future?

This repository answers both questions with public price data for 2019 to 2025, a small optimisation model, and three strategies that range from an upper bound to a rule a wall clock could follow. A second part forecasts the probability of negative prices and scores the forecast with the Brier score.

![Annual day-ahead arbitrage revenue of a 1 MW / 2 MWh battery by strategy, 2019 to 2025](figures/fig1_revenue_by_strategy.png)

## Results

Revenue in euros per year for a 1 MW / 2 MWh battery with 86 % round-trip efficiency and at most two full cycles a day. Day-ahead market only.

| Year | Perfect foresight | Persistence | Clock rule | Persistence / optimum | Negative-price hours | Mean daily spread (EUR/MWh) |
|------|------------------:|------------:|-----------:|----------------------:|---------------------:|----------------------------:|
| 2019 | 18,858 | 12,499 | 3,570 | 66 % | 211 | 30.1 |
| 2020 | 21,259 | 14,900 | 5,624 | 70 % | 298 | 32.5 |
| 2021 | 51,071 | 37,754 | 8,383 | 74 % | 139 | 80.3 |
| 2022 | 123,187 | 96,215 | 48,109 | 78 % | 69 | 187.0 |
| 2023 | 65,725 | 51,928 | 29,264 | 79 % | 301 | 97.9 |
| 2024 | 77,155 | 63,433 | 38,652 | 82 % | 457 | 111.2 |
| 2025 | 86,061 | 72,665 | 48,346 | 84 % | 576 | 124.1 |

Three things stand out.

**The prize grew more than fourfold.** The upper bound rose from about 19,000 euros per megawatt in 2019 to about 86,000 in 2025. The 2022 peak belongs to the gas crisis; the level after it is what stayed.

**The market became easier to read.** A battery that copies yesterday's optimal schedule, with no forecast at all, captured 66 % of the optimum in 2019 and 84 % in 2025. The daily price shape repeats more reliably than it used to.

**A clock is now a strategy.** Charging from 12:00 to 14:00 and selling from 19:00 to 21:00 earned 19 % of the optimum in 2019 and 56 % in 2025. The reason is visible in the average price shape: solar generation has carved a midday dip into the curve.

![Average hourly day-ahead price by hour of day for 2019, 2023 and 2025](figures/fig2_hourly_price_profile.png)

## Method

**Data.** Hourly day-ahead prices for the DE-LU bidding zone, published by the Bundesnetzagentur on SMARD.de and retrieved through the Energy-Charts API of Fraunhofer ISE. From 1 October 2025 the market clears in 15-minute steps; those prices are averaged to hourly values so that all seven years are treated alike.

**Battery.** 1 MW power, 2 MWh capacity, 86 % round-trip efficiency split evenly between charging and discharging, at most two full cycles a day, empty at the start of each day.

**Strategies.**

1. *Perfect foresight.* For each day, a mixed-integer programme finds the schedule that maximises revenue on the actual prices. A binary variable per hour forbids charging and discharging at the same time, which matters when prices are negative. This is an upper bound, since a real bidder does not know the prices in advance.
2. *Persistence.* The schedule that was optimal yesterday is executed today and settled at today's prices. Nothing about today is used, so there is no look-ahead. Days with a clock change (23 or 25 hours) are not traded.
3. *Clock rule.* Charge at full power from 12:00 to 14:00, deliver the stored energy from 19:00 to 21:00, every day.

**Validation.** Six tests check the optimiser against cases with a known answer: flat prices earn nothing, a two-level price day matches a hand calculation of 180 euros, efficiency losses reduce revenue, charging and discharging never overlap, and the state of charge stays within its limits. As an independent check on the data, the negative-price hours counted here match the published annual figures for 2019 to 2024 exactly (211, 298, 139, 69, 301, 457). For 2025 this count is 576 against a published 573, a difference that comes from averaging the 15-minute prices of the last quarter.

## A probabilistic forecast, scored

The strategies above replay a schedule. This part asks a narrower question and grades the answer: before the day begins, how likely is a negative price in a given hour?

**Event.** The day-ahead price in hour h of day D is below zero. A forecast is a probability for that event, built only from the prices of earlier days.

**Forecasts.**

1. *Climatology.* The share of negative hours over the previous 365 days, the same number for every hour. This is the reference.
2. *Persistence.* Yesterday's outcome in the same hour, stated as 0 or 1.
3. *Frequency.* The share of negative prices in the same hour over the previous 28 days of the same day type (working day or weekend), pulled towards climatology by two pseudo-days so that it never says exactly 0 or 1.

The 28 days and the two pseudo-days were fixed before the first run and were not tuned afterwards. 2019 is the warm-up year. Scoring covers 2020 to 2025: 52,320 hours, of which 3.4 % had a negative price.

**Scoring.** The Brier score is the mean squared difference between the forecast probability and the outcome (0 or 1). Lower is better. It is a proper scoring rule, which means a forecaster gets the best expected score by stating the probability they believe. The skill score is 1 minus the ratio of a forecast's Brier score to that of climatology, so zero means no better than the reference. The 95 % intervals come from a block bootstrap that resamples whole calendar weeks 2,000 times.

| Forecast, 2020 to 2025 | Brier score | Skill against climatology | 95 % interval |
|------------------------|------------:|--------------------------:|--------------:|
| Climatology | 0.0328 | 0 | reference |
| Persistence | 0.0442 | -0.35 | -0.49 to -0.22 |
| Frequency | 0.0272 | 0.17 | 0.11 to 0.23 |

| Year | Negative share of scored hours | Frequency skill | 95 % interval | Persistence skill |
|------|-------------------------------:|----------------:|--------------:|------------------:|
| 2020 | 3.3 % | 0.02 | -0.07 to 0.08 | -0.75 |
| 2021 | 1.5 % | -0.02 | -0.15 to 0.08 | -0.77 |
| 2022 | 0.8 % | -0.03 | -0.14 to 0.00 | -0.56 |
| 2023 | 3.4 % | 0.05 | -0.05 to 0.13 | -0.43 |
| 2024 | 5.2 % | 0.23 | 0.14 to 0.30 | -0.35 |
| 2025 | 6.4 % | 0.35 | 0.22 to 0.45 | 0.06 |

![Brier skill score of the frequency forecast against climatology by year, 2020 to 2025, with 95 % intervals](figures/fig4_forecast_skill_by_year.png)

**The forecast has skill only in the last two years.** Over the six years its Brier score is 17 % below that of climatology, and almost all of that comes from 2024 and 2025. From 2020 to 2023 the interval includes zero or ends at it, so in those years the forecast cannot be told apart from the base rate. In 2022, a year with 69 negative hours, it scored slightly worse than the reference. This agrees with the trading result above: the daily price shape became easier to read as solar capacity grew.

**A confident wrong answer is expensive.** Persistence is right about most hours. Its Brier score is still worse than climatology in five of the six years, because a miss stated with certainty costs the full squared error of 1.

**Calibration.** A forecast is calibrated when events given a probability of 30 % occur 30 % of the time. The figure below groups the frequency forecasts into ten probability bins.

![Reliability diagram of the frequency forecast: observed share of negative prices against forecast probability in ten bins, with the number of forecasts in each bin](figures/fig3_forecast_calibration.png)

Above 50 % the forecast is close to the diagonal: forecasts averaging 53 % came true 53 % of the time, and 62 % came true 62 % of the time. Between 10 % and 50 % it is overconfident, with forecasts averaging 22 % coming true 17 % of the time. In the lowest bin, which holds 89 % of all forecasts, it errs the other way (1.0 % stated, 1.6 % observed). In the decomposition of Murphy (1973) the calibration error is small (reliability 0.0002) next to what the forecast gains by separating likely hours from unlikely ones (resolution 0.0061).

**What the forecast leaves out.**

- It uses past prices only. The wind and solar forecasts that are public before the auction, the load forecast and the weather are absent.
- Public holidays are treated as working days, although their prices look like a Sunday's.
- The forecast is scored and is not yet used to trade. Connecting it to the battery schedule is the next step.
- The bootstrap treats weeks as independent. A sunny month links neighbouring weeks, so the intervals are somewhat too narrow.
- Days with a clock change are neither scored nor used as history.

**Validation.** Seven tests cover the forecast and its scoring. The Brier score and the frequency forecast are checked against hand calculations, the three terms of the decomposition add up to the Brier score, and the expected score is smallest at the true probability. One test changes the data after a cut-off day and confirms that no forecast up to that day moves, which rules out look-ahead.

References: G. W. Brier, Monthly Weather Review 78, 1-3 (1950); A. H. Murphy, Journal of Applied Meteorology 12, 595-600 (1973).

## What this does not show

The revenue numbers are a ceiling on one revenue stream, and the model leaves out a good deal.

- Only the day-ahead market is modelled. Intraday trading and balancing services, which are a large part of real battery revenue, are absent.
- The battery is a price taker. Its own trades do not move the price, which holds for 1 MW and fails for a fleet.
- Degradation, grid fees, taxes, levies and financing costs are not included, so revenue is not profit.
- Each day is optimised alone, with no energy carried overnight.
- Perfect foresight is unattainable. The persistence result is the more honest guide, and a real forecast should land between the two.

## Reproducing the results

```bash
pip install -r requirements.txt
python src/fetch_prices.py    # downloads prices to data/ (already included)
python tests/test_backtest.py # six sanity tests for the optimiser
python tests/test_forecast.py # seven tests for the forecast and its scoring
python src/backtest.py        # writes results/metrics.csv
python src/forecast.py        # writes results/forecast_scores.csv
python src/plots.py           # writes the figures
```

The backtest solves about 2,500 small optimisation problems and runs in under ten seconds on a laptop.

## Repository structure

```
battery-arbitrage-backtest/
├── src/
│   ├── fetch_prices.py   price download with retry
│   ├── backtest.py       optimiser and the three strategies
│   ├── forecast.py       probability of negative prices, Brier score, calibration
│   └── plots.py          figures
├── tests/                sanity tests for the optimiser and the forecast
├── data/                 day-ahead prices, one CSV per year
├── results/              metrics.csv, the hourly price profile and the forecast scores
└── figures/              the four charts above
```

## Data and licence

Price data: Bundesnetzagentur | SMARD.de, CC BY 4.0, retrieved through the Energy-Charts API (Fraunhofer ISE). Code, text and figures: CC BY-NC 4.0, see [LICENSE](LICENSE).

This is a personal educational project. It is not affiliated with any company and it is not investment advice.
