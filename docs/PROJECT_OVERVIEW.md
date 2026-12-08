# StockPilot: project overview

## Summary

StockPilot is an applied machine learning system for retail sales forecasting and inventory decisions. It turns historical item-store sales into 28-day probabilistic forecasts, evaluates them on chronological holdouts, and compares replenishment policies under explicit operating assumptions. An English dashboard connects the experiment lifecycle to usable forecasting, inventory and monitoring workflows.

The project combines a reproducible empirical study with a complete local application. Its contribution is the integration and verification of these components, rather than a new forecasting algorithm.

## Problem and intended users

A retail analyst needs to assess both forecast quality and the consequences of a replenishment decision. A single error metric cannot explain whether a model works for intermittent items, whether its intervals are conservative, or how a different shortage penalty changes a policy comparison.

StockPilot supports an analyst or technical reviewer working with daily item-store sales. The application exposes the data contract, model version, evaluation window and operating assumptions alongside each result.

## Main engineering work

- Implemented strict data validation and persistent dataset provenance, including explicit missing-versus-zero behavior.
- Built separate daily and cumulative quantile models, chronological backtests, seasonal baselines and grouped evaluation.
- Connected forecasts to a lost-sales inventory simulator with lead times and in-transit stock accounting.
- Exposed the workflow through FastAPI and a React/TypeScript dashboard, with persistent jobs and versioned artifacts.
- Supported both native SQLite and containerized PostgreSQL installations, using the same application code.
- Added regression coverage for future-data leakage, inventory arrival timing, application restarts and actuals upserts; repaired stale asynchronous UI responses and malformed-input handling.

## Research design and findings

The M5 study uses 300 series and 300,000 observations across two stores. Five 28-day windows provide a warmup block, three validation blocks and one held-out test. Production models are fitted separately after evaluation.

Held-out median MAE is **0.9689**, compared with **1.0999** for the four-week weekday baseline: an **11.91% reduction** for this specific panel and window. Nominal 80% intervals cover **89.73%** of observations. Daily calibration variants do not improve the reported test metrics, a negative result retained in the analysis.

The inventory experiment covers four policies and three cost settings. Policy rankings vary with costs. Subsequent replay matches 8,400 actual outcomes without modifying issued forecasts. These results are historical simulations, not a live retailer deployment or measured business savings.

## What a reviewer can inspect

| Question | Evidence |
|---|---|
| Does the application work? | [Walkthrough](../reports/StockPilot-demo.mp4), [screenshots](../reports/screenshots/) and [setup guide](RUNNING.md) |
| Is the evaluation temporally valid? | [Methods](METHODS.md), `app/model.py`, `app/pipeline.py` and leakage regression tests |
| Are improvements supported? | [Results](../reports/RESULTS.md), `reports/summary.json` and `reports/evaluations.json` |
| Are business assumptions explicit? | [Inventory protocol](METHODS.md#inventory-experiment) and `app/inventory.py` |
| Can a run be traced? | Data/source hashes, saved source snapshots and per-run models/forecasts/manifests |
| What was actually tested? | [Validation record](../VALIDATION.md) and [December recheck](../reports/RECHECK-2026-12-08.md) |

## Boundaries

The supported deployment is local and single-user. Sales may be censored by unavailable stock. The study uses one selected panel and fixed hyperparameters, and its RMSSE is not official M5 WRMSSE. Exact model guarantees, multi-user authorization, distributed jobs and real commercial impact are not claimed.

Further work would expand the empirical study and address these boundaries before introducing operational complexity.
