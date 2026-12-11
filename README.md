# Battery arbitrage backtest on German day-ahead prices

How much could a grid battery have earned by buying cheap hours and selling expensive ones on the German day-ahead market, and how much of that survives when the battery cannot see the future?

This repository answers both questions with public price data for 2019 to 2025 and a small optimisation model. Three strategies are compared, from an upper bound to a fixed clock rule. A second part forecasts the probability of negative prices and scores the forecast with the Brier score. A third part tests a price forecast walk-forward and lets it trade: in 2025 it recovered between 48 % and 65 % of what persistence left behind.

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
| 2025 | 86,061 | 72,657 | 48,346 | 84 % | 573 | 124.1 |

The table shows the following.

**The upper bound grew more than fourfold.** The upper bound rose from about 19,000 euros per megawatt in 2019 to about 86,000 in 2025. The 2022 peak belongs to the gas crisis; the level after it is what stayed.

**Yesterday's schedule captures a growing share of the optimum.** A battery that copies yesterday's optimal schedule, with no forecast at all, captured 66 % of the optimum in 2019 and 84 % in 2025. The daily price shape repeats more reliably than it used to.

**A fixed clock rule earned 56 % of the optimum in 2025.** Charging from 12:00 to 14:00 and selling from 19:00 to 21:00 earned 19 % of the optimum in 2019 and 56 % in 2025. The average price shape shows why: solar generation lowers midday prices.

![Average hourly day-ahead price by hour of day for 2019, 2023 and 2025](figures/fig2_hourly_price_profile.png)

## Method

**Data.** Hourly day-ahead prices for the DE-LU bidding zone, published by the Bundesnetzagentur on SMARD.de and retrieved through the Energy-Charts API of Fraunhofer ISE. From 1 October 2025 the market clears in 15-minute steps. Those prices are averaged to hourly values and rounded to the cent, which is how SMARD publishes its hourly series, so that all seven years are treated alike.

**Battery.** 1 MW power, 2 MWh capacity, 86 % round-trip efficiency split evenly between charging and discharging, at most two full cycles a day, empty at the start of each day. The efficiency and the cycle limit are assumptions of this study. They are not taken from a data sheet, and the table under "Sensitivity" shows how far the results move with them.

**Strategies.**

1. *Perfect foresight.* For each day, a mixed-integer programme finds the schedule that maximises revenue on the actual prices. A binary variable per hour forbids charging and discharging at the same time, which matters when prices are negative. This is an upper bound, since a real bidder does not know the prices in advance.
2. *Persistence.* The schedule that was optimal yesterday is executed today and settled at today's prices. Nothing about today is used, so there is no look-ahead. Days with a clock change (23 or 25 hours), the day after each, and 1 January are not traded, which is five days a year.
3. *Clock rule.* Charge at full power from 12:00 to 14:00, deliver the stored energy from 19:00 to 21:00, every day.

**Validation.** Seven tests cover the backtest. Six check the optimiser: flat prices earn nothing, a two-level price day matches a hand calculation of 180 euros, efficiency losses reduce revenue, charging and discharging never overlap, the state of charge stays within its limits, and the optimum is never below the clock rule. The seventh checks the data: the negative-price hours counted here equal the figures the Bundesnetzagentur published for each year from 2019 to 2025 (211, 298, 139, 69, 301, 457, 573; sources below). The annual mean prices for 2021 to 2025 also agree with the published values to the cent.

One detail decided the 2025 count. In three hours of that autumn the four quarter-hour prices average -0.0025 EUR/MWh. SMARD's hourly series lists them as 0.00, and without rounding to the cent they would count as negative and give 576 hours. For October to December 2025 the hourly values used here were compared with SMARD's own hourly series: over 2,209 hours the largest difference is 0.005 EUR/MWh.

**Sensitivity.** The backtest was repeated for 2019 and 2025 with other battery assumptions.

| Case | Optimum 2019 (EUR) | Persistence / optimum 2019 | Optimum 2025 (EUR) | Persistence / optimum 2025 |
|------|-------------------:|---------------------------:|-------------------:|---------------------------:|
| Base case (86 %, two cycles) | 18,858 | 66 % | 86,061 | 84 % |
| Efficiency 80 % | 15,844 | 56 % | 77,883 | 83 % |
| Efficiency 92 % | 22,063 | 73 % | 94,291 | 86 % |
| One cycle a day | 15,997 | 60 % | 73,118 | 86 % |

The level of revenue depends on the assumptions. The two findings do not: in every case the optimum grew more than fourfold between 2019 and 2025, and the share captured without a forecast rose.

## A probabilistic forecast, scored

The strategies above replay a schedule. This part asks a narrower question and grades the answer: the probability, before the day begins, of a negative price in a given hour.

**Event.** The day-ahead price in hour h of day D is below zero. A forecast is a probability for that event, built only from the prices of earlier days.

**Forecasts.**

1. *Climatology.* The share of negative hours over the previous 365 days, the same number for every hour. This is the first reference.
2. *Hourly climatology.* The share of negative prices in the same hour and day type (working day or weekend) over the previous 365 days. This is the second, stricter reference, because it already knows the daily and weekly pattern.
3. *Persistence.* Yesterday's outcome in the same hour, stated as 0 or 1.
4. *Frequency.* The share of negative prices in the same hour on the days of the same type among the previous 28 days, pulled towards climatology by two pseudo-days so that it never says exactly 0 or 1.

The 28 days and the two pseudo-days were fixed before the first run and were not tuned afterwards. 2019 is the warm-up year. Scoring covers 2020 to 2025: 52,320 hours, of which 3.4 % had a negative price.

**Scoring.** The Brier score [1] is the mean squared difference between the forecast probability and the outcome (0 or 1). Lower is better. It is a proper scoring rule: a forecaster gets the best expected score by stating the probability they believe [3]. The skill score is 1 minus the ratio of a forecast's Brier score to that of a reference, so zero means no better than the reference.

Two references are used for a reason. Hamill and Juras [5] showed that a skill score computed over samples with different event frequencies can report skill that comes only from those differences. Negative prices are far more frequent at midday and at weekends, so a forecast scored against one rate for all hours is rewarded for knowing the time of day. The hourly climatology removes that advantage.

The 95 % intervals come from a block bootstrap [8] that resamples whole calendar weeks 2,000 times. Blocks are needed because the hours of a day and the days of a week are not independent, and intervals that ignore this are too narrow [7].

| Forecast, 2020 to 2025 | Brier score | Skill against climatology | Skill against hourly climatology |
|------------------------|------------:|--------------------------:|---------------------------------:|
| Climatology | 0.0328 | reference | -0.12 (-0.15 to -0.08) |
| Hourly climatology | 0.0294 | 0.10 (0.07 to 0.13) | reference |
| Persistence | 0.0441 | -0.35 (-0.50 to -0.22) | -0.50 (-0.65 to -0.38) |
| Frequency | 0.0272 | 0.17 (0.11 to 0.23) | 0.07 (0.03 to 0.12) |

Skill of the frequency forecast by year, with 95 % intervals:

| Year | Negative share of scored hours | Against climatology | Against hourly climatology |
|------|-------------------------------:|--------------------:|---------------------------:|
| 2020 | 3.3 % | 0.02 (-0.07 to 0.08) | -0.03 (-0.11 to 0.04) |
| 2021 | 1.5 % | -0.02 (-0.15 to 0.08) | -0.05 (-0.12 to 0.03) |
| 2022 | 0.8 % | -0.032 (-0.142 to -0.002) | -0.04 (-0.12 to -0.01) |
| 2023 | 3.4 % | 0.05 (-0.05 to 0.13) | 0.02 (-0.07 to 0.09) |
| 2024 | 5.2 % | 0.23 (0.14 to 0.30) | 0.11 (0.03 to 0.18) |
| 2025 | 6.4 % | 0.35 (0.22 to 0.46) | 0.20 (0.08 to 0.32) |

![Brier skill score of the frequency forecast by year, 2020 to 2025, against climatology and against hourly climatology, with 95 % intervals](figures/fig4_forecast_skill_by_year.png)

**More than half of the apparent skill is the daily pattern.** Against one rate for all hours the frequency forecast has a skill of 0.17. The hourly climatology, which uses no recent information, already reaches 0.10 on the same measure. Against that stricter reference the skill of the frequency forecast is 0.07 (0.03 to 0.12). What the last 28 days add beyond the long-run pattern is small.

**The forecast has skill only in the last two years.** Against the hourly climatology the skill is 0.11 in 2024 and 0.20 in 2025. In 2020, 2021 and 2023 the interval includes zero, so the forecast cannot be told apart from the reference. In 2022, a year with 69 negative hours, it scored slightly worse than both references. Two published results put this in context. For rare events the uncertainty of the skill score is large and many forecasts are needed to establish skill [6]. A forecast that departs from climatology without information has an expected skill below zero, so a small negative value is weak evidence in either direction [4].

**Persistence scores worse than climatology in five of the six years.** Persistence is right about most hours. Its Brier score is still worse than climatology in five of the six years, because a miss stated with certainty costs the full squared error of 1.

**Calibration.** A forecast is calibrated when events given a probability of 30 % occur 30 % of the time. The figure below groups the frequency forecasts into ten probability bins, of which the highest is empty. The vertical bars are 95 % intervals of the observed share from the same block bootstrap, following the argument of Bröcker and Smith [9] that a reliability diagram cannot be read without its sampling uncertainty.

![Reliability diagram of the frequency forecast: observed share of negative prices against forecast probability in ten bins, with 95 % intervals and the number of forecasts in each bin](figures/fig3_forecast_calibration.png)

In three bins the diagonal lies outside the interval. In the lowest bin, which holds 89 % of all forecasts, the forecast states 1.0 % and 1.6 % is observed (interval 1.2 % to 2.0 %). Between 10 % and 30 % it is overconfident: forecasts averaging 12 % came true 8 % of the time (6 % to 11 %), and forecasts averaging 22 % came true 16 % of the time (12 % to 21 %). From 30 % upwards the diagonal lies inside the intervals, which are wide because few forecasts are that high.

In the decomposition of Murphy [2] the calibration error is small (reliability 0.0002) next to what the forecast gains by separating likely hours from unlikely ones (resolution 0.0061; uncertainty 0.0331). With binned forecasts the three terms do not add up exactly to the Brier score [10]. Here the remainder is 0.00003.

**What the forecast leaves out.**

- It uses past prices only. The wind and solar forecasts that are public before the auction, the load forecast and the weather are absent.
- Public holidays are treated as working days, although their prices look like a Sunday's.
- The probability forecast is scored and is not used to trade. Connecting it to the battery schedule is still open.
- The length of the bootstrap blocks matters. With blocks of four weeks instead of one, the 2020 to 2025 interval of the skill against climatology widens from (0.11, 0.23) to (0.08, 0.25). Against hourly climatology it widens from (0.03, 0.12) to (0.015, 0.13). The lower end stays above zero in both cases.
- The reliability diagram uses ten fixed bins. Dimitriadis et al. [11] show that such diagrams change with the binning and propose a method without that choice, which is not implemented here.
- Days with a clock change are neither scored nor used as history.

**Validation.** Nine tests cover the forecasts and their scoring. The Brier score and both rule-based forecasts are checked against hand calculations, the three terms of the decomposition add up to the Brier score when each bin holds one forecast value, the expected score is smallest at the true probability, and the bootstrap interval brackets a known skill. One test changes the data after a cut-off day and confirms that no forecast up to that day moves, which rules out look-ahead.

## A price forecast that trades

Persistence missed 16 % of the 2025 optimum. This part trains a price forecast, lets it schedule the battery, and measures how much of that gap comes back.

![Share of the perfect-foresight optimum captured per year by persistence and by two price forecasts, 2021 to 2025](figures/fig5_price_forecast_capture.png)

**Model.** LEAR, the lasso-estimated autoregression that Lago et al. [12] recommend as the simple model any new method has to beat. There is one linear model per hour of the day. Its inputs are the 24 prices of each of the days D-1, D-2, D-3 and D-7 and the weekday. Prices are centred on the median, scaled by the median absolute deviation and passed through arcsinh, which copes with spikes and negative values. The lasso penalty is chosen by the Akaike criterion inside each training window.

Two versions are run. *Prices* uses the inputs above and nothing else. *Fundamentals* adds the day-ahead forecasts of load, wind and solar that SMARD publishes for DE-LU, for the days D, D-1 and D-7.

**Walk-forward test.** For every day from 1 January 2021 to 31 December 2025 the model is refitted on the 728 days before it (724 to 727 for the first four days, because the lags need a week of history) and forecasts the next 24 prices. That makes 1,826 refits per version and no forecast ever sees its own day. The window, the lags and the transformation were fixed before the first run and nothing was tuned on the test years. 2019 and 2020 are training data only.

**Trading.** The optimiser from the backtest builds a schedule on the forecast, and the schedule is settled at the real prices. The forecast trades exactly the days persistence trades, so the revenues can be compared euro for euro.

| Year | Optimum (EUR) | Persistence | Prices | Fundamentals | Gap recovered, prices | Gap recovered, fundamentals |
|------|--------------:|------------:|-------:|-------------:|----------------------:|----------------------------:|
| 2021 | 51,071 | 74 % | 83 % | 88 % | 33 % (22 to 44) | 56 % (49 to 63) |
| 2022 | 123,187 | 78 % | 84 % | 89 % | 29 % (20 to 37) | 49 % (43 to 55) |
| 2023 | 65,725 | 79 % | 88 % | 89 % | 42 % (35 to 49) | 47 % (39 to 54) |
| 2024 | 77,155 | 82 % | 90 % | 93 % | 42 % (33 to 49) | 59 % (49 to 67) |
| 2025 | 86,061 | 84 % | 92 % | 95 % | 48 % (41 to 54) | 65 % (58 to 72) |
| 2021 to 2025 | 403,199 | 80 % | 87 % | 91 % | 37 % (33 to 41) | 54 % (51 to 57) |

The three middle columns give revenue as a share of the optimum. "Gap recovered" is (model - persistence) / (optimum - persistence). The brackets are 95 % intervals from a bootstrap that resamples whole calendar weeks 2,000 times.

**In 2025 the forecast with fundamentals recovered 65 % of the gap.** It earned 81,410 euros against 72,650 for persistence and 86,061 for perfect foresight, which is 94.6 % of the optimum. Of the 16 points persistence missed, about 10 came back and about 5 remain.

**Past prices alone recovered 48 %.** That version earned 79,071 euros, 91.9 % of the optimum, and it needs no data beyond the price series already in this repository.

**The forecast error fell by half, and the revenue gain is smaller than that suggests.** The mean absolute error in 2025 was 25.5 EUR/MWh for yesterday's prices, 18.0 for the prices model and 12.8 for the fundamentals model. A battery only needs the cheap and the dear hours in the right order, and yesterday's curve already gets most of that order right. Hirsch and Ziel [16] make the same point when they warn against ranking forecasts by battery profit.

**What this result does not settle.**

- The wind and solar forecasts may not have existed at auction time. Regulation (EU) 543/2013 [20] obliges the transmission system operators to publish them by 18:00 on the day before delivery, and the auction closes at 12:00. SMARD's handbook [21] repeats that deadline and does not say when the values were in fact published. The load forecast is due two hours before the auction closes. A trader has commercial weather-based forecasts in the morning, so the fundamentals result shows what such inputs are worth. The prices version has no timing problem, which makes 48 % the safe figure and 65 % the one that depends on this assumption. Lago et al. [12] use the same kind of day-ahead forecasts in their German benchmark.
- SMARD may hold revised values. The load forecast is republished when it changes by 10 % or more [21], so the stored series is not guaranteed to be the first vintage.
- One model family was run, with one window length. Lago et al. average four windows and also test a neural network. Their ensemble beat their best single model, so there is probably more to gain.
- Gas and carbon prices are absent because SMARD does not carry them. The lagged prices pick up their level with a delay, which shows in 2022.
- The schedule treats the forecast as certain. A schedule built on a predictive distribution could do better on days when the order of the hours is in doubt [17].
- Since 1 October 2025 the auction clears in quarter-hours. Everything here is hourly, as in the backtest.
- Where SMARD has no load forecast (8 days between February 2022 and August 2023), the value for the same hour a week earlier is used.

**Validation.** Five tests cover this part. One checks that each input row holds earlier prices and the forecasts for its own day and nothing later. One replaces all data after a cut-off day and confirms that the forecasts before it stay identical, which rules out look-ahead. One checks that the model recovers a known linear relation in synthetic data. The other two check the arithmetic of the recovered share and the set of traded days. As a cross-check, the optimum recomputed here equals the first table to the euro in every year. Persistence differs from it by 2 to 7 euros a year (72,650 against 72,657 in 2025), because on days with tied prices the solver can return a different, equally good schedule depending on the SciPy version.

## How this compares with published work

**Storage arbitrage without a forecast.** Sioshansi et al. [13] studied a price-taking storage device in the PJM market from 2002 to 2007. A dispatch optimised on the previous two weeks of prices captured about 85 % or more of the perfect-foresight value in each year, for a device with 12 hours of storage and 80 % round-trip efficiency. Zheng and Xu [14] report for the New York market that the accuracy of the price forecast matters most for storage of less than four hours, while storage of more than twelve hours reaches more than 80 % of the perfect-forecast utilisation with naive day-ahead predictions. The battery here stores two hours, the short end where forecasts matter, and its persistence result of 66 % to 84 % is in line with both studies.

**Negative prices.** Prokhorov and Dreisbach [15] rebuilt German-Luxembourg day-ahead supply curves with more renewable generation and found that negative clearing prices become gradually more frequent if support schemes and auction design stay unchanged. The published counts used here show that rise: 211 hours in 2019 and 573 in 2025.

**Forecasting and trading.** The price forecast in this repository is a baseline. Lago et al. [12] review day-ahead price forecasting and publish an open benchmark. They argue that new methods should be tested over several years and against simple models that perform well, with tests of significance. Uniejewski and Taylor [17] build probabilistic forecasts of German day-ahead prices that handle negative values and find that they improve a battery arbitrage strategy over a point-forecast benchmark. Wessel and Allen [18] recalibrate predictive distributions so that the probability of a negative price is calibrated, which is the weakness the reliability diagram above shows between 10 % and 30 %. Hirsch and Ziel [16] warn that ranking forecasts by the profit of a simple battery strategy can mislead. Lipiecki et al. [19] argue that for battery arbitrage the intraday price spread is a more relevant target than the hourly price. The last two points bear on the trading test above and on the step still open, which is to let the probability forecast trade.

## What this does not show

The revenue numbers are a ceiling on one revenue stream, and the model leaves out a good deal.

- Only the day-ahead market is modelled. Intraday trading and balancing services, which are a large part of real battery revenue, are absent.
- The battery is a price taker. Its own trades do not move the price, which holds for 1 MW and fails for a fleet.
- Degradation, grid fees, taxes, levies and financing costs are not included, so revenue is not profit.
- Each day is optimised alone, with no energy carried overnight.
- Perfect foresight is unattainable. The persistence result is the more realistic guide, and the two price forecasts above land between it and the optimum.

## Reproducing the results

```bash
pip install -r requirements.txt
python src/fetch_prices.py    # downloads prices to data/ (already included)
python tests/test_backtest.py # seven tests for the optimiser and the data
python tests/test_forecast.py # nine tests for the forecasts and their scoring
python src/backtest.py        # writes results/metrics.csv and results/sensitivity.csv
python src/forecast.py        # writes results/forecast_scores.csv
python src/fetch_fundamentals.py   # re-downloads the SMARD forecasts and overwrites data/smard_forecasts_DE-LU.csv; skip it to reproduce the committed results
python tests/test_price_forecast.py # five tests for the price forecast
python src/price_forecast.py        # writes results/price_forecast_metrics.csv
python src/plots.py           # writes the figures
```

The backtest solves about 2,500 small optimisation problems for the main table and about 2,900 more for the sensitivity table. The whole run takes about half a minute on a laptop, and the forecast scoring a few seconds. The price forecast refits 24 models for each of 1,826 days in two versions. One day of the larger version takes about 1.3 seconds on one core, so the script spreads the work over all cores and needs several minutes.

## Repository structure

```
battery-arbitrage-backtest/
├── src/
│   ├── fetch_prices.py   price download with retry
│   ├── backtest.py       optimiser and the three strategies
│   ├── forecast.py       probability of negative prices, Brier score, calibration
│   ├── fetch_fundamentals.py  download of the load, wind and solar forecasts
│   ├── price_forecast.py walk-forward price forecast and its trading test
│   └── plots.py          figures
├── tests/                tests for the optimiser, the data and the forecast
├── data/                 day-ahead prices, one CSV per year, and the SMARD forecasts
├── results/              metrics, sensitivity, hourly price profile, forecast scores
└── figures/              the five charts above
```

## References

Scoring and verification

1. G. W. Brier, Verification of forecasts expressed in terms of probability, Monthly Weather Review 78, 1-3 (1950).
2. A. H. Murphy, A new vector partition of the probability score, Journal of Applied Meteorology 12, 595-600 (1973).
3. T. Gneiting, A. E. Raftery, Strictly proper scoring rules, prediction, and estimation, Journal of the American Statistical Association 102, 359-378 (2007). [doi:10.1198/016214506000001437](https://doi.org/10.1198/016214506000001437)
4. S. J. Mason, On using "climatology" as a reference strategy in the Brier and ranked probability skill scores, Monthly Weather Review 132, 1891-1895 (2004).
5. T. M. Hamill, J. Juras, Measuring forecast skill: is it real skill or is it the varying climatology?, Quarterly Journal of the Royal Meteorological Society 132, 2905-2923 (2006). [doi:10.1256/qj.06.25](https://doi.org/10.1256/qj.06.25)
6. A. A. Bradley, S. S. Schwartz, T. Hashino, Sampling uncertainty and confidence intervals for the Brier score and Brier skill score, Weather and Forecasting 23, 992-1006 (2008). [doi:10.1175/2007WAF2007049.1](https://doi.org/10.1175/2007WAF2007049.1)
7. D. S. Wilks, Sampling distributions of the Brier score and Brier skill score under serial dependence, Quarterly Journal of the Royal Meteorological Society 136, 2109-2118 (2010). [doi:10.1002/qj.709](https://doi.org/10.1002/qj.709)
8. H. R. Künsch, The jackknife and the bootstrap for general stationary observations, The Annals of Statistics 17, 1217-1241 (1989). [doi:10.1214/aos/1176347265](https://doi.org/10.1214/aos/1176347265)
9. J. Bröcker, L. A. Smith, Increasing the reliability of reliability diagrams, Weather and Forecasting 22, 651-661 (2007). [doi:10.1175/WAF993.1](https://doi.org/10.1175/WAF993.1)
10. D. B. Stephenson, C. A. S. Coelho, I. T. Jolliffe, Two extra components in the Brier score decomposition, Weather and Forecasting 23, 752-757 (2008). [doi:10.1175/2007WAF2006116.1](https://doi.org/10.1175/2007WAF2006116.1)
11. T. Dimitriadis, T. Gneiting, A. I. Jordan, Stable reliability diagrams for probabilistic classifiers, Proceedings of the National Academy of Sciences 118, e2016191118 (2021). [doi:10.1073/pnas.2016191118](https://doi.org/10.1073/pnas.2016191118)

Electricity prices and storage

12. J. Lago, G. Marcjasz, B. De Schutter, R. Weron, Forecasting day-ahead electricity prices: A review of state-of-the-art algorithms, best practices and an open-access benchmark, Applied Energy 293, 116983 (2021). [doi:10.1016/j.apenergy.2021.116983](https://doi.org/10.1016/j.apenergy.2021.116983)
13. R. Sioshansi, P. Denholm, T. Jenkin, J. Weiss, Estimating the value of electricity storage in PJM: Arbitrage and some welfare effects, Energy Economics 31, 269-277 (2009). [doi:10.1016/j.eneco.2008.10.005](https://doi.org/10.1016/j.eneco.2008.10.005)
14. N. Zheng, B. Xu, Impact of bidding and dispatch models over energy storage utilization in bulk power systems, [arXiv:2201.03421](https://arxiv.org/abs/2201.03421) (2022).
15. O. Prokhorov, D. Dreisbach, The impact of renewables on the incidents of negative prices in the energy spot markets, Energy Policy 167, 113073 (2022). [doi:10.1016/j.enpol.2022.113073](https://doi.org/10.1016/j.enpol.2022.113073)
16. S. Hirsch, F. Ziel, Probabilistic forecasting for day-ahead electricity prices, battery trading strategies and the economic evaluation of predictive accuracy, [arXiv:2604.19580](https://arxiv.org/abs/2604.19580) (2026).
17. B. Uniejewski, J. W. Taylor, Quantile regression postprocessing with negative electricity price forecasts, [arXiv:2610.35885](https://arxiv.org/abs/2610.35885) (2026).
18. J. B. Wessel, S. Allen, Towards calibrated probabilistic forecasts for events of interest via outcome-conditional recalibration, [arXiv:2610.10076](https://arxiv.org/abs/2610.10076) (2026).
19. A. Lipiecki, N. Kourentzes, R. Weron, Stealing profits: Spread-based temporal hierarchy forecasting for day-ahead electricity markets, [arXiv:2609.23223](https://arxiv.org/abs/2609.23223) (2026).

Data rules

20. Commission Regulation (EU) No 543/2013 on submission and publication of data in electricity markets, Articles 6 and 14. [EUR-Lex](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32013R0543)
21. Bundesnetzagentur, SMARD Benutzerhandbuch, version of November 2026, sections 1.2 and 2.2. [smard.de](https://www.smard.de/home/benutzerhandbuch)

How the references were checked: the bibliographic data of [1] to [13] and [15] against Crossref, and of [14] and [16] to [19] against arXiv, in December 2026. The statement about [13] rests on the full text. The statements about [3] to [7], [9] to [12] and [14] to [19] rest on the abstracts. References [14] and [16] to [19] are preprints. The statements about the model of [12] rest on the full text of its arXiv version (2008.08004), and those about [20] and [21] on the documents themselves.

Published negative-price hours (Bundesnetzagentur press releases on SMARD data)

- 2019 and 2020: [Daten zum Strommarkt 2020](https://www.bundesnetzagentur.de/SharedDocs/Pressemitteilungen/DE/2021/20210102_smard.html)
- 2021: [Daten zum Strommarkt 2021](https://www.bundesnetzagentur.de/SharedDocs/Pressemitteilungen/DE/2022/20220107_smard.html)
- 2022: [Daten zum Strommarkt 2022](https://www.bundesnetzagentur.de/SharedDocs/Pressemitteilungen/DE/2023/20230104_smard.html)
- 2023: [Daten zum Strommarkt 2023](https://www.bundesnetzagentur.de/SharedDocs/Pressemitteilungen/DE/2024/20240103_SMARD.html)
- 2024: [Daten zum Strommarkt 2024](https://www.bundesnetzagentur.de/SharedDocs/Pressemitteilungen/DE/2025/20250103_smard.html)
- 2025: [Daten zum Strommarkt 2025](https://www.bundesnetzagentur.de/SharedDocs/Pressemitteilungen/DE/2026/20260105_Smard.html)

## Data and licence

Price data: Bundesnetzagentur | SMARD.de, CC BY 4.0, retrieved through the Energy-Charts API (Fraunhofer ISE). Load, wind and solar forecasts: Bundesnetzagentur | SMARD.de, CC BY 4.0, retrieved from SMARD directly. Code, text and figures: CC BY-NC 4.0, see [LICENSE](LICENSE).

This is a personal educational project. It is not affiliated with any company and it is not investment advice.
