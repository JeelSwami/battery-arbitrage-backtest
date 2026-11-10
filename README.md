# Battery arbitrage backtest on German day-ahead prices

How much could a grid battery have earned by buying cheap hours and selling expensive ones on the German day-ahead market, and how much of that survives when the battery cannot see the future?

This repository answers both questions with public price data for 2019 to 2025, a small optimisation model, and three strategies that range from an upper bound to a rule a wall clock could follow.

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

## What this does not show

These numbers are a ceiling on one revenue stream, and the model leaves out a good deal.

- Only the day-ahead market is modelled. Intraday trading and balancing services, which are a large part of real battery revenue, are absent.
- The battery is a price taker. Its own trades do not move the price, which holds for 1 MW and fails for a fleet.
- Degradation, grid fees, taxes, levies and financing costs are not included, so revenue is not profit.
- Each day is optimised alone, with no energy carried overnight.
- Perfect foresight is unattainable. The persistence result is the more honest guide, and a real forecast should land between the two.

## Reproducing the results

```bash
pip install -r requirements.txt
python src/fetch_prices.py    # downloads prices to data/ (already included)
python tests/test_backtest.py # six sanity tests
python src/backtest.py        # writes results/metrics.csv
python src/plots.py           # writes the figures
```

The backtest solves about 2,500 small optimisation problems and runs in under ten seconds on a laptop.

## Repository structure

```
battery-arbitrage-backtest/
├── src/
│   ├── fetch_prices.py   price download with retry
│   ├── backtest.py       optimiser and the three strategies
│   └── plots.py          figures
├── tests/                sanity tests for the optimiser
├── data/                 day-ahead prices, one CSV per year
├── results/              metrics.csv and the hourly price profile
└── figures/              the two charts above
```

## Data and licence

Price data: Bundesnetzagentur | SMARD.de, CC BY 4.0, retrieved through the Energy-Charts API (Fraunhofer ISE). Code, text and figures: CC BY-NC 4.0, see [LICENSE](LICENSE).

This is a personal educational project. It is not affiliated with any company and it is not investment advice.
