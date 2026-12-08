# StockPilot: empirical results and interpretation

Model version: run_b5e2639e9e58. Generated from saved experiment outputs.
Data: 300 item-store series and 300,000 daily observations from M5 stores CA_1 and TX_1.
Held-out test: 2016-04-25 to 2016-05-22.

## Forecast performance

- LightGBM median MAE: 0.9689; 4-week weekday mean baseline: 1.0999.
- MAE reduction: 11.91%, limited to this subset and evaluation window.
- Mean item-store RMSSE: 0.8666, not the official hierarchical M5 WRMSSE.
- Empirical coverage of nominal 80% intervals: 89.73%; mean width: 3.1417.

## What calibration actually changed

The calibration procedure only expands intervals. Corrections are zero when past residuals do not require expansion.
In this final test, uncalibrated, globally calibrated and group-calibrated daily intervals have identical overall metrics.
This experiment therefore does not support a claim that calibration necessarily improves quality. Discrete, zero-heavy sales can produce conservative coverage.
This is a reproducible comparative study, not a claim of a novel algorithm or a full M5 leaderboard result.

## Group evaluation

| Group | MAE | Coverage | Observations |
|---|---:|---:|---:|
| fast | 4.5241 | 83.93% | 392 |
| intermittent | 0.4998 | 90.25% | 5488 |
| steady | 1.4375 | 89.48% | 2520 |

## Inventory cost sensitivity

All series start with 30 units, a 7-day lead time and a 7-day review period.
Costs use scenario-defined units. Sales proxy demand. Ending stock and goods in transit have no terminal valuation.
Cumulative targets are learned directly and projected to be nondecreasing across horizons.

| Holding cost/day | Shortage cost | Policy | Total cost | Fill rate | Mean stock per series |
|---:|---:|---|---:|---:|---:|
| 0.01 | 1.0 | seasonal_mean | 3735.83 | 84.65% | 22.15 |
| 0.01 | 1.0 | median | 3722.91 | 84.58% | 21.90 |
| 0.01 | 1.0 | raw_p90 | 3115.28 | 92.22% | 25.78 |
| 0.01 | 1.0 | calibrated_p90 | 3118.74 | 92.37% | 26.03 |
| 0.05 | 2.0 | seasonal_mean | 13054.15 | 84.65% | 22.15 |
| 0.05 | 2.0 | median | 12965.55 | 84.58% | 21.90 |
| 0.05 | 2.0 | raw_p90 | 12726.40 | 92.22% | 25.78 |
| 0.05 | 2.0 | calibrated_p90 | 12797.70 | 92.37% | 26.03 |
| 0.1 | 1.0 | seasonal_mean | 20483.30 | 84.65% | 22.15 |
| 0.1 | 1.0 | median | 20282.10 | 84.58% | 21.90 |
| 0.1 | 1.0 | raw_p90 | 22602.80 | 92.22% | 25.78 |
| 0.1 | 1.0 | calibrated_p90 | 22799.40 | 92.37% | 26.03 |

## Subsequent actuals replay

After production forecasts were issued, 8,400 actual observations from 2016-05-23 to 2016-06-19 were read.
MAE in this window: 1.0261; coverage: 89.07%.
This is an offline historical replay, not a live sales integration. No retraining occurred; the forecast file hash remained unchanged.

## Limitations and further research

Features use past prices and calendar cycles. Future realized prices are excluded, and promotion effects are not causally estimated.
Without stockout labels, zero sales cannot distinguish no demand from unavailable stock.
One fixed-seed subset experiment cannot establish generalization across retail settings. More stores, origins and samples should be evaluated.
Future work includes shrinking calibration, count distributions, cold starts and hierarchical coherence. These are not implemented features.
