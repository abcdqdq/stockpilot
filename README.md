# StockPilot

[![StockPilot checks](https://github.com/abcdqdq/stockpilot/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/abcdqdq/stockpilot/actions/workflows/ci.yml)

**Probabilistic retail forecasting and inventory decisions, from observed sales to a working application.**

StockPilot is an applied machine learning portfolio project that connects data validation, 28-day forecasts, chronological evaluation and inventory simulation. It combines a reproducible M5 study with an English-language dashboard, a FastAPI service and persistent experiment artifacts.

**Python · LightGBM · FastAPI · React · TypeScript · PostgreSQL · Docker**

[Run locally](docs/RUNNING.md) · [Project overview](docs/PROJECT_OVERVIEW.md) · [Results](reports/RESULTS.md) · [Methods](docs/METHODS.md) · [Validation](VALIDATION.md)

![StockPilot forecasts: observed sales, held-out evaluation and forecast intervals](reports/screenshots/02-forecast.jpg)

**[Watch the 43-second English walkthrough](reports/StockPilot-demo.mp4)** — a silent recording assembled from actual browser frames. [Screenshots](reports/screenshots/) and an [English presentation script](docs/DEMO.md) are also included. These are local application demonstrations; no public hosted service is required.

## The problem

A point forecast does not explain uncertainty or specify how much stock to order. StockPilot lets a reviewer follow the full chain: validate sales, compare forecasts against simple baselines, inspect uncertainty, and replay replenishment policies under explicit cost and lead-time assumptions.

The project studies **observed unit sales**. Stockout-censored sales are not treated as a measurement of unconstrained demand.

## What is implemented

| Area | Implementation |
|---|---|
| Data quality | CSV validation, missing-versus-zero handling, duplicate/gap rejection, provenance and dataset SHA-256 |
| Forecasting | Direct LightGBM P10/P50/P90 models for daily and cumulative sales over 1–28 days |
| Evaluation | Two seasonal baselines, five chronological windows, group metrics, difficult cases and feature gain |
| Uncertainty | Pooled and sales-group residual calibration using completed earlier windows |
| Inventory | Four policies with on-hand stock, in-transit orders, lead times and scenario costs |
| Monitoring | Actuals matched to issued forecasts, duplicate-key updates and unchanged forecast artifacts |
| Engineering | Background training, versioned runs, API exports, SQLite/PostgreSQL persistence and Docker Compose |

The six dashboard sections are **Overview, Forecasts, Model Lab, Inventory, Data Center and Monitoring**.

## Measured results

The recorded study uses **300 item-store series**, **300,000 daily observations**, two M5 stores and 1,000 shared days. Series are selected deterministically by identifiers, without selecting for test performance. The final held-out window is **25 April–22 May 2016**.

| Model | MAE ↓ | Mean item-store RMSSE ↓ |
|---|---:|---:|
| Last-week seasonal baseline | 1.2238 | 1.0443 |
| Four-week weekday mean | 1.0999 | 0.8867 |
| LightGBM median | **0.9689** | **0.8666** |

The median model reduces MAE by **11.91%** relative to the four-week weekday mean **on this subset and test window**. Nominal 80% daily intervals have **89.73%** observed coverage. Raw, globally calibrated and group-calibrated daily intervals have identical final-test metrics: this experiment does **not** establish a calibration benefit.

The inventory study compares 300 series across four policies and three cost scenarios. A separate replay matches **8,400 subsequent actuals** without retraining or changing issued forecasts. Inventory outcomes depend on simulation assumptions and do not establish commercial savings.

See [full results and limitations](reports/RESULTS.md), [machine-readable metrics](reports/summary.json), [cost sensitivity](reports/inventory_sensitivity.csv) and the [training manifest](reports/manifest.json). RMSSE here is not the official hierarchy-weighted M5 competition score.

## Quick start with Docker

Prerequisite: Docker with Compose and a running Linux container engine. Run these commands from the extracted or cloned **StockPilot repository root**, containing `compose.yaml`.

```sh
git clone https://github.com/abcdqdq/stockpilot.git
cd stockpilot
```

```sh
docker compose up --build -d
docker compose exec stockpilot python scripts/prepare_m5.py --series 300 --days 1000
docker compose exec stockpilot python scripts/reproduce.py --trees 90
docker compose exec stockpilot python scripts/finalize_research.py
```

Open **http://127.0.0.1:8765**. Interactive API documentation is at **http://127.0.0.1:8765/docs**. Refresh the page after preparation/training finishes.

The first preparation downloads the source M5 archive; check the [data attribution and usage notes](docs/DATA.md). The final command populates the historical actuals replay. It is optional for forecasting. A fresh checkout contains recorded reports and screenshots, but no raw data, installed dependencies or trained model volumes.

Use `docker compose stop` to stop the services while keeping experiments. Both application and database use named volumes and `unless-stopped` restart policies. The database has no host port; the application binds to loopback only.

For **native Windows, Linux/macOS, development mode, custom CSVs, port conflicts and troubleshooting**, see [RUNNING.md](docs/RUNNING.md).

## System design

```mermaid
flowchart LR
    A["M5 preparation / user CSV"] --> B["Schema checks + dataset hash"]
    B --> C["Chronological training + evaluation"]
    C --> D["Versioned models + Parquet + manifest"]
    D --> E["Forecast / inventory / actuals APIs"]
    E --> F["React + TypeScript dashboard"]
    G["SQLite / PostgreSQL registry"] <--> C
    G <--> E
```

FastAPI serves the production frontend and API from one origin. SQLAlchemy stores dataset/run/simulation metadata; files store numerical artifacts. One background training worker and two LightGBM threads keep the local execution model bounded. Distinct held-out and production models separate evaluation from later forecast issuance.

See [engineering decisions and code map](docs/ARCHITECTURE.md) for the reasons behind these choices.

## Verification

The **8 December 2026** application recheck recorded:

- **28 tests passed on Windows and 28 in Linux**, including a miniature training lifecycle and leakage checks.
- **26 live HTTP checks per installation**, covering native SQLite and Docker PostgreSQL.
- Successful TypeScript/production builds and browser checks of the English workflow.
- Verified persistence across a Docker stack restart and unchanged issued forecasts after actuals imports.

These are dated local verification results. The [GitHub Actions workflow](https://github.com/abcdqdq/stockpilot/actions/workflows/ci.yml) runs backend tests on Windows and Ubuntu plus the frontend build; the badge above reports its current status. See [VALIDATION.md](VALIDATION.md) for local evidence and scope, including three non-failing deprecation warnings.

After native installation, use the virtual environment's Python:

```sh
python -m pytest -q
python scripts/check_repository.py
cd frontend
npm ci
npm run build
```

The exported source was also unpacked into an independent checkout: frontend installation/build, all 28 backend tests, full M5 preparation/training, actuals replay and report generation passed. The new run reproduced the recorded evaluation metrics and native forecast bytes. See the [portable-source verification record](reports/GITHUB-READINESS.md) for the reused environment/cache and exact scope.

See [the exact platform commands](docs/RUNNING.md#tests-and-live-service-checks) and [GitHub publishing notes](docs/GITHUB.md).

## Repository map

```text
app/              Validation, features, models, evaluation, inventory and API
frontend/         React / TypeScript / Vite application
scripts/          Data preparation, reproduction, reports and verification
tests/            Data, leakage, model, inventory and API regression tests
docs/             Setup, architecture, research methods and portfolio copy
reports/          Recorded results, screenshots, video and test evidence
.github/          Continuous integration workflow
```

Generated `data/`, `runtime/`, virtual environments and frontend build output are excluded from Git. The portable release contains only source, documentation and recorded results.

## Scope and next steps

This is a **local, single-user portfolio application**. It demonstrates application engineering and experimental discipline. It does not implement authentication, a distributed training queue, live retailer integrations, causal promotion models or large-scale production operations.

Research extensions include more stores and evaluation origins, interval methods that can shrink as well as expand, and stockout-aware demand estimation. These are future work, not shipped features. Existing reports retain the original training manifest; later validation/API fixes are documented separately in [the recheck record](reports/RECHECK-2026-12-08.md).

## Attribution

Data preparation follows the M5 mirror referenced by Nixtla. M5 data and third-party dependencies retain their own terms. Raw sales data is not redistributed here. See [DATA.md](docs/DATA.md) for sources and [NOTICE.md](NOTICE.md) for licensing status.
