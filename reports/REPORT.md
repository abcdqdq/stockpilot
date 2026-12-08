# StockPilot empirical experiment report

This report is generated from the saved model outputs, not hand-entered scores.

- Dataset SHA256: b704aa371666ebd76097c1b1790adade509bd9ec44f6d0770d351562e708d4eb
- Source SHA256 at execution: 241b161b21e29bd3adb0322fd32896f2ac7cdb4c1f62c619f5cd61013285007e
- Seed: 20261205; Python 3.11.4; LightGBM 4.7.0
- Series: 300; common history: 2013-08-27 to 2016-05-22
- Untouched final test window: 2016-04-25 to 2016-05-22
- Runtime: 25.5 seconds

## Final held-out test

| Model | MAE | RMSSE | 80% coverage | Width | Pinball | Interval score |
|---|---:|---:|---:|---:|---:|---:|
| seasonal_naive | 1.2238 | 1.0443 | — | — | — | — |
| seasonal_mean | 1.0999 | 0.8867 | — | — | — | — |
| lightgbm | 0.9689 | 0.8666 | 0.8973 | 3.1417 | 0.3093 | 4.4338 |
| calibrated_global | 0.9689 | 0.8666 | 0.8973 | 3.1417 | 0.3093 | 4.4338 |
| calibrated_group | 0.9689 | 0.8666 | 0.8973 | 3.1417 | 0.3093 | 4.4338 |

## Protocol

Five nonoverlapping 28-day origins: one warmup, three validation windows, then one held-out test.
Each fold retrains on data strictly before its origin. Calibration uses only earlier completed forecast blocks (at most three).
All three LightGBM variants share the same point forecast. Calibration changes interval endpoints only.
Group membership is recomputed from past 180-day sales. Groups: intermittent (>=50% zeros), fast (mean>=5), steady.
Daily and cumulative targets have separate direct multi-horizon models. Future realized prices are never supplied.
Final production models are refitted after evaluation using all available history; they are distinct from held-out test models.

## Limits

This is a deterministic 300-series subset experiment (or the uploaded dataset), not the official full M5 leaderboard protocol.
RMSSE is an unweighted mean over defined item-store scales; it is not the 12-level WRMSSE competition score.
Zero-scale series are excluded from RMSSE and counted explicitly. They remain in MAE/coverage.
Coverage is empirical. Discreteness, temporal dependence, and shared products across stores invalidate a naive independent-sample guarantee.
The groupwise correction falls back to global correction for groups with fewer than five series; corrections only expand intervals.
Inventory experiments treat observed sales as a demand proxy. Costs, initial stock, lead time, and review cadence are assumptions.
Price/feature importance is predictive association, not causal price elasticity. No sales lift or commercial savings are claimed.

## Reproduction

Run python scripts/reproduce.py --dataset DATASET_ID --trees 90 with the locked dependencies. See README.md.
Full per-row predictions, fold scores, model text files, and manifest are saved beside this report.
