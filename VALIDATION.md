# StockPilot validation record

Latest recheck: **8 December 2026**. The delivered application, errors, reports and documentation are in English.

## 8 December recheck

- Windows and Linux: **28 tests passed in each environment**, zero failures. See `reports/recheck-pytest.xml` and `reports/recheck-pytest-linux.xml`.
- Native / SQLite and Docker / PostgreSQL: **26 live HTTP checks passed per installation**. See `reports/recheck-http-local.json` and `reports/recheck-http-docker.json`.
- TypeScript checks and the production build passed. Browser verification reproduced the inventory response race before the fix and confirmed it is resolved afterward; the new actuals import message correctly distinguishes new and updated rows.
- Fixed unrelated actuals uploads being accepted when older observations existed, malformed price values being treated as missing, and stale inventory/upload responses crossing selection contexts. Both Docker services now use `unless-stopped` restart policies.
- Existing issued forecasts remain unchanged. Relative to the saved training source, only `app/data.py` (input validation) and `app/main.py` (actuals import) changed. Training and inventory calculation code still matches the saved snapshot. The formal 300-series model was not retrained for this patch; its manifest remains a record of the original training source, not the current application source.
- Details, evidence and remaining scope limits: [8 December recheck](reports/RECHECK-2026-12-08.md).

## Original 7 December release evidence

The sections below record the original release checks. Their dated artifacts are retained separately from the recheck results above.

## Automated tests

- Windows / Python 3.11: **17 passed**, zero failures (`reports/pytest.xml`).
- Linux container / Python 3.11: **17 passed**, zero failures (`reports/pytest-linux.xml`).
- TypeScript checks and the Vite production build passed for the final English frontend.
- Tests cover strict CSV validation, missing-versus-zero handling, future-data perturbation, baselines, ordered daily/cumulative quantiles, calibration behavior, zero-scale metrics, inventory arrivals, in-transit stock, zero lead time, API validation, persistence, exports and actuals matching.
- A regression test verifies successful background training across two application lifespans. The executor is recreated at startup and accepted work is finished during shutdown.
- Three non-failing dependency/test-fixture deprecation warnings remain. They are recorded in the test output; no application test failed.

## Real HTTP services

| Installation | URL | Checks | Evidence |
|---|---|---:|---|
| Native / SQLite | http://127.0.0.1:8765 | 24 passed | `reports/http-local.json` |
| Docker / PostgreSQL | http://127.0.0.1:8766 | 27 passed | `reports/http-docker.json` |

The HTTP checks cover health, the frontend document, metadata, 300-series data overview, 7/14/28-day forecasts, quantile ordering, experiments, difficult cases, four inventory policies, invalid inputs, cross-origin mutation rejection, all six supported artifact exports, invalid artifact rejection, repeated actuals imports and unchanged issued forecasts. The Docker checks also submit a real 300-series background training run and verify concurrent-job rejection and completion.

The native training job was submitted and observed to complete through the English browser interface.

## Browser acceptance

All six English pages were exercised against the running native service:

- Overview: actual metrics and history render from saved experiments.
- Forecasts: item search and selection, horizon changes, held-out view and forecast export.
- Model Lab: baseline comparison, chronological window selection, sales groups and failure cases.
- Inventory: parameter editing and a real four-policy simulation with persisted results.
- Data Center: valid CSV import and invalid CSV feedback. Final English error: `Missing columns: date, item_id, sales, store_id`.
- Monitoring: completed jobs, model selection, actuals import, 8,400 matched rows, report download and forecast stability.

The complete upload/download flow was first verified before the language change. English labels, errors, page rendering, training, forecasts and simulations were then rechecked; automated HTTP checks also passed after translation.

Desktop layout was checked at 1440 x 900, and mobile layout at 390 x 844. The mobile document width was 375 pixels inside the 390-pixel viewport, with no horizontal overflow. Temporary viewport overrides were reset. No browser error or warning logs were recorded during the final English checks. Source and rendered-page checks found no Chinese UI text.

Evidence: `reports/screenshots/01-overview.jpg` through `07-mobile.jpg`. The approximately 43-second silent English walkthrough is `reports/StockPilot-demo.mp4`, captured from successive actual browser frames. Pauses between interactions are shortened; capture details are in `reports/demo-metadata.json`. The three-minute spoken presentation script is in `docs/DEMO.md`.

## Docker and persistence

Docker Desktop 4.102.0 was installed from the official package and its Linux engine started successfully. The multi-stage image was built and the PostgreSQL 17 service ran successfully. Both services are local-only. Version and container details are saved in `reports/docker-version.json` and `reports/docker-containers.json`.

PostgreSQL was queried directly to confirm dataset, run and simulation records. The database and application were restarted. The completed run, 8,400 actuals and forecast hash remained intact. See `reports/release-checks.json`.

Windows and Linux predictions match exactly after joining all 8,400 item-store-date-horizon keys: maximum absolute difference is zero for every prediction column. Their Parquet files are not byte-identical because NumPy uses int32 for the horizon on Windows and int64 on Linux. This distinction is recorded rather than treating file hashes as numerical equivalence.

## Research integrity

- Actual M5 input: 300 series, 300,000 observations; data SHA-256 and source are recorded.
- Five chronological windows, separate daily/cumulative targets, and distinct held-out/production models.
- Final English native run: `run_b5e2639e9e58`; Docker run: `run_6e633e37ffed`.
- At the 7 December release, application source SHA-256 matched the native training snapshot. The 8 December input/API fixes are recorded separately above.
- 300 series x four inventory policies x three cost scenarios were evaluated.
- 8,400 subsequent observed M5 sales were replayed without retraining or changing issued forecasts.
- Held-out median MAE is 0.9689006, 11.913% below the four-week weekday mean in this subset. Daily calibration variants have identical test metrics; no extra benefit is claimed.

## Scope and limits

This completes the local single-user portfolio release. Remote GitHub Actions execution, internet-facing hosting, multi-user authentication, real retailer integrations and performance at the 2,000-series import cap were not part of this verification. Historical replay is not live monitoring. Inventory costs and lead times are assumptions; the simulation does not establish real commercial savings.

The archive contains source, documentation, empirical results, screenshots, video and verification records. It excludes installed dependencies, raw M5 data and runtime model volumes; the README documents reproduction.
