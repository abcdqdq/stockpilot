# Running StockPilot

All commands start in the StockPilot repository root, containing `app/`, `frontend/` and `compose.yaml`. Choose Docker or native setup; they maintain independent experiment stores.

## Requirements

| Setup | Requirements |
|---|---|
| Docker | Docker with Compose and a running Linux container engine |
| Native | Python 3.11, Node.js 24 and npm |
| M5 study | Network access for the initial source-archive download and dependency installation |

A CPU is sufficient. Preparation downloads the full source archive before selecting a subset, so the first run is larger than the 300-series result. Timings depend on hardware and network conditions. Windows and Linux were exercised; the macOS shell instructions have not been independently executed.

## Docker and PostgreSQL

```sh
docker compose up --build -d
docker compose ps
docker compose exec stockpilot python scripts/prepare_m5.py --series 300 --days 1000
docker compose exec stockpilot python scripts/reproduce.py --trees 90
docker compose exec stockpilot python scripts/finalize_research.py
```

Open http://127.0.0.1:8765 and refresh after the commands finish. You should see a 300-series dataset and a completed model. The final command creates the historical actuals replay and experiment report. It selects the latest completed run; use it with the M5 experiment from the preceding steps, not with an unrelated custom dataset.

The application and PostgreSQL use named volumes. Generated reports live inside the application container. To copy them to a separate local directory:

```sh
docker compose cp stockpilot:/app/reports ./docker-reports
```

Useful operations:

```sh
docker compose logs --tail 100 stockpilot
docker compose stop
docker compose up -d
```

Stopping keeps data. Removing named volumes deletes the persisted experiments. Do not run `down --volumes` if you want to keep them. Run one training path at a time; do not invoke CLI training alongside a UI training job.

### A different Docker port

If port 8765 is occupied, use 8766. Keep this variable set for subsequent Compose commands in the same terminal.

PowerShell:

```powershell
$env:STOCKPILOT_PORT = '8766'
docker compose up --build -d
```

Linux/macOS shell:

```sh
export STOCKPILOT_PORT=8766
docker compose up --build -d
```

Then open http://127.0.0.1:8766. Native SQLite data is not automatically copied into Docker PostgreSQL.

## Native Windows setup

Use PowerShell. Calling the virtual environment's interpreter directly avoids an activation-script requirement.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
cd frontend
npm ci
npm run build
cd ..
.\.venv\Scripts\python.exe scripts\prepare_m5.py --series 300 --days 1000
.\.venv\Scripts\python.exe scripts\reproduce.py --trees 90
.\.venv\Scripts\python.exe scripts\finalize_research.py
.\.venv\Scripts\python.exe scripts\launch.py
```

If `py` is unavailable, use `python -m venv .venv` after confirming `python --version` is 3.11. The launcher opens the browser and serves http://127.0.0.1:8765. Keep the terminal open; Ctrl+C stops the service. Subsequent launches can use `Start StockPilot.cmd` without retraining.

## Native Linux or macOS setup

On Debian/Ubuntu, Python virtual-environment support and the OpenMP runtime may require `python3-venv` and `libgomp1`. On macOS, a missing LightGBM OpenMP runtime can require `libomp`. Use your platform's package manager if the corresponding import fails.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-lock.txt
cd frontend
npm ci
npm run build
cd ..
.venv/bin/python scripts/prepare_m5.py --series 300 --days 1000
.venv/bin/python scripts/reproduce.py --trees 90
.venv/bin/python scripts/finalize_research.py
.venv/bin/python scripts/launch.py --no-browser
```

Open http://127.0.0.1:8765 manually. Use Ctrl+C to stop. Docker is the separately tested Linux installation path.

## An empty workspace or your own CSV

After installing dependencies and building the frontend, skip the three M5 commands and start `scripts/launch.py`. Import a UTF-8 CSV through **Data Center**, then select **Run experiment**. Full training requires at least 365 shared daily observations per series. A two-row schema example is available from the interface; it is not sufficient for training.

```csv
date,store_id,item_id,sales,price,category
2026-01-01,STORE_01,SKU_01,4,12.5,FOODS
2026-01-02,STORE_01,SKU_01,0,12.5,FOODS
```

These rows are synthetic examples. The first four columns are required; `price` and `category` are optional.

- Sales must be finite and nonnegative. Resolve returns and missing values explicitly.
- Each date-store-item key must be unique, internal dates must be continuous, and all series must end on the same date.
- Store/item identifiers must not be empty or contain pipes or line breaks. Category must be constant within a series.
- Prices must be finite and nonnegative, or empty. Invalid nonempty values are rejected. Only historical prices are used.
- Different starting dates are aligned to shared history. Training uses that shared range.
- Dataset imports are limited to 30 MB and 2,000 series. Performance at those limits has not been benchmarked.

After a model completes, import subsequent actuals in **Monitoring** using the required columns. Files are limited to 10 MB and must follow the same daily schema. Only keys in that model's issued forecast are stored. A file with zero matching keys is rejected without changing prior observations. Mixed files report ignored rows; duplicate keys update observations without changing the forecast or retraining.

Do not use `finalize_research.py` on a custom dataset: it is specific to the M5 study and its subsequent actuals archive.

## Development mode

After native setup, start the backend in one terminal:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8765
```

On Linux/macOS replace the interpreter with `.venv/bin/python`. In a second terminal:

```sh
cd frontend
npm run dev
```

Open the URL printed by Vite. Its `/api` proxy points to port 8765, keeping browser requests on the frontend origin. Use one backend worker because the training executor and locks are process-local. Rebuild with `npm run build` before using the production launcher again.

## Tests and live-service checks

Windows, from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts\check_repository.py
cd frontend
npm ci
npm run build
cd ..
```

Linux/macOS uses `.venv/bin/python` for the same Python commands. Tests use synthetic fixtures in a temporary registry; they do not require downloading M5 or starting a separate server.

For the optional live HTTP suite, first run M5 preparation, reproduction and finalization, and start the service:

```powershell
.\.venv\Scripts\python.exe scripts\verify_service.py --url http://127.0.0.1:8765 --output runtime\http-verification.json
```

This creates a simulation and imports the prepared `data/m5_future_actuals.csv` twice, then checks rejection of unrelated actuals. Add `--train` to submit and observe a new background training job. Do not use this verifier against someone else's service. To verify Docker from the host, use its port and a host copy of `data/m5_future_actuals.csv` (prepared natively or copied from `/app/data/` in the container).

The CI workflow runs unit/API tests, repository checks and frontend builds without external dataset downloads. Remote CI results are available only after a push to GitHub.

## Reproduce reports and trace a run

`reproduce.py` prints the new run ID and selects the most recently updated dataset unless `--dataset DATASET_ID` is supplied. IDs are available in Data Center, Monitoring or `/api/bootstrap`. Use `finalize_research.py RUN_ID` to choose a specific completed M5 run; `RUN_ID` and `DATASET_ID` represent actual IDs from your installation.

After M5 finalization, run `python scripts/render_report.py` with the virtual environment's Python to regenerate charts and the standalone `reports/research-summary.html`. Open that HTML locally. Finalization replaces the research result files under `reports/`; keep a copy if you want to retain a previous run's report set.

Each `runtime/runs/RUN_ID/` includes separate test/production models, Parquet forecasts and backtests, a source snapshot, a manifest and metrics. Dataset and source hashes identify the actual inputs at execution. Run IDs and timings vary between executions. File hashes can differ between Windows and Linux even when joined numerical predictions agree, because serialized integer dtypes can differ.

## Configuration and troubleshooting

| Setting or symptom | Behavior or resolution |
|---|---|
| `STOCKPILOT_HOME` | Artifact and registry directory; defaults to `runtime/`. Source downloads still use `data/raw/`. |
| `DATABASE_URL` | Defaults to SQLite under the runtime directory. Compose supplies its PostgreSQL connection. |
| `.env` files | The Python launcher does not load them automatically. Export native environment variables in your shell. Compose may use its own `.env` for interpolation. |
| Port already in use | Use `scripts/launch.py --port 8767` for native production, or the Compose port setting above. |
| Empty dashboard | A clean checkout has no dataset or model volumes. Prepare M5 or import a CSV and complete a training run. |
| Missing frontend / blank root page | Run `npm ci` and `npm run build` inside `frontend/`, then restart the backend. |
| Docker engine unavailable | Start Docker's Linux container engine before running Compose. |
| M5 download fails | Check network access to the documented mirror. A valid cached archive at `data/raw/m5.zip` is reused. |
| Actuals rejected | Check the selected model, dates and exact item/store IDs; also check continuity and duplicate keys. |
| Job interrupted by restart | API-owned incomplete jobs are marked failed. Submit a new run; resumable jobs are not implemented. |

The supported service is local-only. It has no authentication or multi-user access controls. Compose's database password is an explicit local demonstration value, not a production credential.
