# Methods and engineering decisions

## Task and unit of analysis

One observation is a date × store × item unit-sale quantity. The primary task predicts the next 28 daily outcomes at a fixed origin. A second model directly predicts cumulative sales over 1–28 days. Predictions are medians and P10/P90 bounds, not expected values.

The M5 panel contains identifiers selected deterministically, independent of outcome values. It is a research subset. Observed sales can be censored by stockouts; no unconstrained-demand identification is claimed.

## Features and fit

Each training row is a series, historical origin and horizon. Training origins are spaced 21 days apart within the previous 560 days, and every target must be known before the fold cutoff.

Features: series/store/category codes, horizon, target weekday/month/day/weekend/date index, last sale, 7/28/56-day mean, 28-day standard deviation, 56-day zero fraction, last four observations of the target weekday, recent trend, latest observed price, and price-missing indicator. Prices are forward-filled only; future actual prices are not used. Future calendar dates are deterministic. Promotions, event-specific holiday effects, and causal price responses are not implemented.

Separate LightGBM quantile models use alpha=0.1/0.5/0.9, 90 trees by default, learning_rate=0.065, 23 leaves, min_child_samples=40, L2=1, seed=20261205, deterministic mode, and two CPU threads. Series/store/category codes are categorical.

Negative predictions are clipped to zero and quantile crossing is resolved by sorting. Cumulative predictions are projected to a nondecreasing sequence along the horizon by cumulative maxima.

## Chronological evaluation

For n days of common history, origins are n−140, n−112, n−84, n−56, n−28. Each is a 28-day block: warmup, three validation windows, then one final held-out block.

All models are retrained from scratch at each origin with only earlier outcomes. No randomized row split is used. Hyperparameters are fixed; no automatic selection based on final test results occurs.

Production models are fitted after evaluation, using all n observed days. Their future labels are loaded separately by finalize_research.py for a historical monitoring replay. Forecast hashes are recorded before and after that replay.

## Calibration

For an observed outcome y and uncalibrated interval [l,u], the conformity error is max(l−y,y−u). The empirical 80th percentile of earlier completed-block errors, clipped below at zero, is subtracted from the lower endpoint and added to the upper endpoint.

The reference method pools all series. The grouped method uses groups based on past 180-day sales: intermittent if >=50% zeros, otherwise fast if mean>=5, otherwise steady. Groups with fewer than five series fall back to the pooled correction. Daily corrections pool horizons; cumulative corrections are computed separately for each horizon.

This implementation only expands intervals. It does not claim exact 80% conditional coverage. Dependence, count discreteness and changing sales distributions complicate theoretical guarantees. On the shipped test, all three daily interval variants coincide, so the calibration-improvement hypothesis is not supported for this panel/window.

## Metrics

- MAE: mean absolute error over all series and horizons.
- RMSSE: compute each series' first-difference MSE scale after its first nonzero observation; average scaled root squared test error across defined scales. Zero-scale series are excluded and counted. This is not the official hierarchy-weighted WRMSSE.
- Coverage: fraction inside the P10/P90 interval.
- Width: average upper minus lower.
- Pinball: mean loss at the three quantile levels.
- Interval score: width + 10×lower miss + 10×upper miss, for alpha=0.2.

Metrics are shown overall and by sales group. Feature gain explains model usage, not causal importance.

## Inventory experiment

Periodic review, deterministic lead time, lost sales. Each simulated day:

1. Receive orders due today.
2. On a review day, order max(0, ceil(target − on-hand − in-transit)).
3. Zero-lead-time orders arrive immediately.
4. Fulfil demand from stock and record lost units.
5. Charge end-of-day holding cost, lost-sales penalty and any per-order cost.

Protection horizon is lead_time + review_period, at most 28 days. Compare historical 28-day mean × protection horizon, direct cumulative median, direct cumulative P90, and calibrated cumulative P90.

Models and corrections are frozen before the test; features at later decision days may use previously observed sales. The engine never uses the same day's or future day's actual demand to place its order. Ending stock and in-transit stock are reported but have no terminal valuation, which limits economic comparisons.

## Architecture

React/TypeScript is built to static assets, served by the same FastAPI process as the API. SQLAlchemy stores dataset/run/simulation metadata in SQLite or PostgreSQL. Parquet and LightGBM text files store numerical artifacts. A bounded one-thread executor runs training; each LightGBM model uses two CPU threads.

The server uses one ASGI worker. Restarted API-owned jobs are marked failed, never silently claimed complete. A new run can be submitted. This is not a distributed or resumable production training queue.

Upload limits, schema validation, unique artifact names, download allowlists and same-origin mutation checks are implemented. The supported deployment is local single-user; authentication and internet-facing operations are outside this version.

## Verification

Unit tests perturb future outcomes and prices to assert identical origin-time features and training data; check date gaps versus zeros; enforce quantile/cumulative ordering; verify due-day arrivals and in-transit accounting; and run a miniature full training pipeline.

API tests cover upload errors, exports, cross-origin rejection, inventory validation and observed-label matching. They also reject unrelated actuals without changing existing observations or provenance. See [VALIDATION.md](../VALIDATION.md) for the executed Windows, Linux and live-service checks.
