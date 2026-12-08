# Portfolio copy

The descriptions below refer to implemented functionality and recorded experiments. Use the CV bullets only for work you can explain and substantiate; adapt personal contribution wording to reflect your actual involvement.

## GitHub repository name

`stockpilot`

## GitHub About description

Probabilistic retail sales forecasting and inventory simulation with LightGBM, FastAPI, React, PostgreSQL and reproducible M5 experiments.

## Repository topics

`machine-learning`, `time-series`, `sales-forecasting`, `lightgbm`, `quantile-regression`, `inventory-management`, `fastapi`, `react`, `typescript`, `postgresql`, `docker`, `m5-forecasting`

## Portfolio project card

**StockPilot — Retail Forecasting & Inventory Decisions**

A machine learning application that connects 28-day probabilistic sales forecasts to inventory decisions. Evaluated LightGBM against seasonal baselines on 300 M5 item-store series, reducing held-out MAE by 11.91% on the selected panel and window. The system includes chronological backtesting, daily and cumulative intervals, inventory simulation, versioned experiments and an English dashboard, with native and Docker deployments.

**Stack:** Python, pandas, LightGBM, FastAPI, SQLAlchemy, React, TypeScript, Recharts, PostgreSQL, Docker.

## CV bullets

- Developed a retail forecasting application with FastAPI and React/TypeScript, connecting validated CSV data, background training, versioned model artifacts, forecasts and inventory simulations.
- Evaluated direct LightGBM quantile models on 300 M5 item-store series and 300,000 observations using chronological holdouts; reduced median MAE by 11.91% versus a four-week weekday baseline on the selected test window.
- Implemented four replenishment policies, actuals matching and SQLite/PostgreSQL persistence; verified the application with 28 automated tests on each of Windows and Linux and 52 live HTTP checks across two local installations.

## Interview introduction

StockPilot connects a forecasting experiment to the decisions a retail analyst would inspect. The core model predicts both daily sales and cumulative sales over a replenishment horizon. The evaluation compares it with simple seasonal baselines using chronological windows, then exposes the results through an application that makes the data, model version and inventory assumptions visible. The study improved median MAE on the selected M5 panel, while the interval-calibration experiment did not improve daily test metrics. That distinction is retained in the report. The implementation also covers input validation, asynchronous job states, persistence, exports and regression tests.

## Evidence behind the claims

The metric comparison is in [RESULTS.md](../reports/RESULTS.md); the execution evidence is in [VALIDATION.md](../VALIDATION.md). This project does not claim a full M5 leaderboard result, a novel algorithm, a live sales integration or realized commercial savings.
