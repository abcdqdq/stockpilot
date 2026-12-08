# StockPilot: three-minute presentation

The application and this presentation are in English. The accompanying browser walkthrough is saved as `reports/StockPilot-demo.mp4`.

## 0:00-0:30 | The problem and the data

"StockPilot connects retail sales forecasts to inventory decisions. It uses observed historical M5 sales, rather than a simulated performance dashboard."

Open Overview, then Data Center. Show the 300 item-store series, 300,000 observations, historical date range, source and SHA-256. Explain that missing dates are rejected rather than silently filled with zero sales.

## 0:30-1:10 | Forecasts and uncertainty

Open Forecasts. Select an item and switch between 7, 14 and 28 days. Point out observed sales, the median and the daily interval, then select Held-out test.

"The cumulative interval is learned directly from cumulative targets. Adding daily P90 values would not give the P90 of total sales."

## 1:10-1:50 | Evaluation and failure analysis

Open Model Lab. Compare simple baselines with the LightGBM variants and switch evaluation windows.

"On this 300-series subset and held-out window, median MAE is 0.969, 11.9% below the 4-week weekday mean. Daily interval calibration added no improvement in this test. We report that result rather than assuming the more complex method must win."

Show group-level coverage and difficult cases. Explain that the item-store RMSSE is not the official full hierarchical M5 competition metric.

## 1:50-2:30 | Inventory simulation

Open Inventory. Run the default assumptions, then change a cost or initial stock. Compare cost, fill rate, lost units and goods still in transit at the horizon.

"These are historical scenarios with explicit assumptions. Sales proxy demand, and actual stockout labels are unavailable. The output is a policy comparison, not a claim of realized business savings."

## 2:30-3:00 | Engineering and traceability

Open Monitoring. Show version history, subsequent actuals, and report exports. Mention background training, immutable issued forecasts, source snapshots, the FastAPI API, SQLite/PostgreSQL, Docker and the regression tests.

Import `data/m5_future_actuals.csv` to demonstrate actuals matching. It contains subsequent observed M5 sales. Reimporting the same keys updates them without double counting.

## Portfolio wording

Built a probabilistic retail forecasting and inventory simulation platform using a real M5 subset, cross-series LightGBM quantile models, chronological backtesting, empirical interval calibration and cost sensitivity analysis. Delivered a React/FastAPI application, versioned research artifacts, Docker/PostgreSQL deployment and tests for information leakage and inventory accounting.

Any numerical improvement must name the subset, baseline and evaluation window. Do not describe this project as a full M5 leaderboard result, a proven novel algorithm or realized commercial savings.
