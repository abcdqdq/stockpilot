# Architecture and design decisions

## Components and ownership

| Component | Responsibility | Main files |
|---|---|---|
| Input boundary | Validate daily records, preserve missingness and register dataset provenance | `app/data.py`, `scripts/prepare_m5.py` |
| Forecast models | Construct origin-time features and fit daily/cumulative quantile models | `app/model.py` |
| Experiment pipeline | Chronological fits, calibration, held-out evaluation, production refit and saved artifacts | `app/pipeline.py`, `app/metrics.py` |
| Inventory engine | Arrival schedule, in-transit stock, ordering and cost accounting | `app/inventory.py` |
| Service | Dataset/run routes, bounded background training, exports and actuals matching | `app/main.py` |
| Persistence | SQLAlchemy registry and configurable artifact root | `app/store.py`, `app/config.py` |
| Interface | Six analyst workflows and guarded asynchronous state | `frontend/src/main.tsx` |
| Reproduction | M5 study, report generation, live verification and portable packaging | `scripts/` |

## Why these choices

**Direct forecasts for every horizon.** Each training row represents a series, an observed origin and a future horizon. A separate cumulative target supports replenishment decisions without adding marginal daily quantiles as if they were a quantile of total demand.

**Chronological evaluation before production refitting.** Baselines and model variants use fixed historical windows. Earlier completed windows provide calibration residuals. Test models are frozen before the final block; production models subsequently use all available history to issue a separate future forecast.

**A relational registry plus numerical files.** SQLite makes a native demo simple; PostgreSQL exercises a container deployment. Metadata records point to per-run Parquet files, LightGBM models and manifests. This keeps artifacts inspectable without introducing an external tracking server.

**One process and bounded training.** A one-thread executor keeps API-triggered training out of request handling. LightGBM uses two threads. Only one API training job is admitted at a time. This is a deliberate local-workspace design, not a distributed queue or a resumable scheduler; CLI jobs should not be run concurrently with UI training.

**Same-origin frontend and API.** FastAPI serves the compiled frontend. Development mode uses Vite's API proxy. The application also implements input size limits, explicit export allowlists and cross-origin mutation rejection. Those measures do not replace authentication for a public deployment.

## Data and request flows

1. An import validates the CSV, records provenance and writes a versioned dataset.
2. A training request creates a persistent run record, then saves progress, results or failure information.
3. A completed run exposes forecasts, historical comparisons and exports. A manifest records data/source hashes and configuration; a source snapshot preserves the code used for training.
4. An inventory request saves a simulation under the selected model and assumptions. The UI invalidates a pending response when its model, item or parameters change.
5. An actuals upload matches the issued forecast keys before writing. Unmatched files cannot alter previous observations or provenance. Matching keys are updated without modifying the model or forecast.

## Failure boundaries

- Invalid imports are rejected with actionable English messages; missing observations are never silently converted to zeros.
- Service startup marks interrupted API jobs as failed. Graceful shutdown finishes accepted executor work.
- A stale UI response cannot overwrite the current inventory/monitoring context or clear a newer request's busy state.
- Named Docker volumes preserve registry and numerical artifacts across ordinary service restarts.
- The deployment remains single-user. Authentication, quotas, distributed locking, transactional object storage and workload-scale performance testing are future production work.

## Verification map

`tests/test_core.py` covers schema boundaries, future-data perturbation, quantiles, calibration, inventory accounting and API behavior. The suite includes a miniature full training path and repeated application lifespans. `scripts/verify_service.py` exercises actual running services and artifact downloads. Browser evidence and both database deployments are documented in [VALIDATION.md](../VALIDATION.md).

The original model snapshot is retained even when UI or input-handling code changes. See the [8 December recheck](../reports/RECHECK-2026-12-08.md) for the exact distinction between trained artifacts and patched application code.
