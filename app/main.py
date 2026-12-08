from contextlib import asynccontextmanager
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import io
import json
import threading
from urllib.parse import urlsplit
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, UploadFile, File, Query, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict
from . import store
from .config import ROOT, RUNTIME
from .data import validate_frame, register_dataset, load_dataset
from .pipeline import new_run, run_pipeline
from .inventory import run_inventory

train_lock = threading.Lock()


@asynccontextmanager
async def lifespan(app):
    app.state.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="stockpilot-training")
    for run in store.listing("run"):
        if run.get("created_via") == "api" and run["status"] in ("queued", "running"):
            store.patch(run["id"], status="failed", message="Service restart interrupted this job. Start a new run.")
    try:
        yield
    finally:
        # Finish accepted work before shutdown; a new lifespan gets a fresh pool.
        app.state.executor.shutdown(wait=True, cancel_futures=False)


app = FastAPI(title="StockPilot", version="1.0.0", description="Retail forecasting, empirical calibration and inventory simulation.", lifespan=lifespan)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    origin = request.headers.get("origin")
    if request.method in ("POST", "PUT", "DELETE") and origin:
        if urlsplit(origin).netloc != request.headers.get("host"):
            from fastapi.responses import JSONResponse
            return JSONResponse({"detail": "Cross-origin mutation is not allowed."}, status_code=403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["X-Frame-Options"] = "DENY"
    return response


def require_run(run_id):
    run = store.get(run_id)
    if not run or "dataset_id" not in run:
        raise HTTPException(404, "Run not found.")
    if run["status"] != "complete":
        raise HTTPException(409, "This training run is not complete yet.")
    return run, RUNTIME / "runs" / run["id"]


def records(df):
    return json.loads(df.to_json(orient="records", date_format="iso"))


@app.get("/api/health")
def health():
    return {"status": "ok", "version": "1.0.0"}


@app.get("/api/bootstrap")
def bootstrap():
    return {"datasets": store.listing("dataset"), "runs": store.listing("run"), "version": "1.0.0"}


@app.get("/api/datasets/{dataset_id}/overview")
def overview(dataset_id: str):
    try:
        df = load_dataset(dataset_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc))
    cutoff = df["date"].max() - pd.Timedelta(days=27)
    recent = df[df["date"] >= cutoff]
    series = df.groupby("series_id").agg(store_id=("store_id", "first"), item_id=("item_id", "first"),
                                        category=("category", "first"), mean_daily=("sales", "mean"),
                                        zero_share=("sales", lambda x: float(x.eq(0).mean())))
    series["recent_units"] = recent.groupby("series_id")["sales"].sum()
    series = series.reset_index().sort_values("recent_units", ascending=False)
    daily = df.groupby("date", as_index=False)["sales"].sum().tail(180)
    weekly = df.assign(weekday=df["date"].dt.dayofweek).groupby("weekday", as_index=False)["sales"].mean()
    categories = recent.groupby("category", as_index=False)["sales"].sum()
    return {"dataset": store.get(dataset_id), "series": records(series), "daily": records(daily), "weekly": records(weekly), "categories": records(categories)}


@app.post("/api/datasets/import")
async def import_dataset(file: UploadFile = File(...)):
    payload = await file.read(30 * 1024 * 1024 + 1)
    if len(payload) > 30 * 1024 * 1024:
        raise HTTPException(413, "CSV files must not exceed 30 MB.")
    try:
        raw = pd.read_csv(io.BytesIO(payload), encoding="utf-8-sig", dtype={"store_id": str, "item_id": str})
        df, report = validate_frame(raw)
    except Exception as exc:
        raise HTTPException(400, f"Unable to read UTF-8 CSV: {exc}")
    if df is None:
        raise HTTPException(422, report)
    return register_dataset(df, Path(file.filename or "uploaded.csv").name, {"type": "uploaded", "name": "User upload", "note": "Dataset supplied by user. No source authenticity claim."})


@app.get("/api/template")
def template():
    # Clearly labelled synthetic schema example; never used as experiment data.
    data = "date,store_id,item_id,sales,price,category\n2026-01-01,STORE_01,SKU_01,4,12.5,FOODS\n2026-01-02,STORE_01,SKU_01,0,12.5,FOODS\n"
    return StreamingResponse(iter([data]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=stockpilot_schema_example.csv"})


class TrainRequest(BaseModel):
    dataset_id: str
    trees: int = Field(90, ge=40, le=250)


def worker(run_id):
    try:
        run_pipeline(run_id)
    except Exception:
        # run_pipeline persists a visible failure state and error message.
        pass
    finally:
        train_lock.release()


@app.post("/api/runs", status_code=202)
def train(request: TrainRequest):
    ds = store.get(request.dataset_id)
    if not ds or "quality" not in ds:
        raise HTTPException(404, "Dataset not found.")
    if ds["quality"]["common_days"] < 365:
        raise HTTPException(422, "Training requires at least 365 days of shared history.")
    if not train_lock.acquire(blocking=False):
        raise HTTPException(409, "A training job is already running. Wait for it to finish.")
    try:
        run = new_run(request.dataset_id, request.trees)
        run = store.patch(run["id"], created_via="api")
        app.state.executor.submit(worker, run["id"])
    except Exception:
        train_lock.release()
        raise
    return run


@app.get("/api/runs/{run_id}")
def run_status(run_id: str):
    run = store.get(run_id)
    if not run or "dataset_id" not in run:
        raise HTTPException(404, "Job not found.")
    return run


@app.get("/api/runs/{run_id}/experiments")
def experiments(run_id: str):
    run, folder = require_run(run_id)
    return {"run": run, "evaluations": json.loads((folder / "evaluations.json").read_text(encoding="utf-8")),
            "manifest": json.loads((folder / "manifest.json").read_text(encoding="utf-8")),
            "importance": json.loads((folder / "importance.json").read_text(encoding="utf-8"))}


@app.get("/api/runs/{run_id}/forecast")
def forecast(run_id: str, series_id: str, horizon: int = Query(28, ge=1, le=28)):
    run, folder = require_run(run_id)
    df = load_dataset(run["dataset_id"])
    hist = df[df["series_id"] == series_id].tail(84)
    if hist.empty:
        raise HTTPException(404, "Item-store series not found.")
    fc = pd.read_parquet(folder / "forecasts.parquet")
    fc = fc[(fc["series_id"] == series_id) & (fc["horizon"] <= horizon)]
    test = pd.read_parquet(folder / "backtest.parquet")
    test = test[(test["series_id"] == series_id) & (test["phase"] == "test") & (test["model"] == "calibrated_group")]
    return {"history": records(hist[["date", "sales"]]), "forecast": records(fc), "test": records(test),
            "series": hist.iloc[-1][["series_id", "store_id", "item_id", "category"]].to_dict(),
            "run_id": run_id, "data_cutoff": run["summary"]["data_cutoff"]}


@app.get("/api/runs/{run_id}/failures")
def failures(run_id: str):
    _, folder = require_run(run_id)
    df = pd.read_parquet(folder / "backtest.parquet")
    df = df[(df["phase"] == "test") & (df["model"] == "calibrated_group")].copy()
    df["error"] = (df["point"] - df["actual"]).abs()
    df["covered"] = (df["actual"] >= df["lower"]) & (df["actual"] <= df["upper"])
    out = df.groupby(["series_id", "group"], as_index=False).agg(mae=("error", "mean"), coverage=("covered", "mean"), actual_units=("actual", "sum"))
    return records(out.sort_values("mae", ascending=False).head(12))


class InventoryRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    series_id: str
    initial_stock: float = Field(30, ge=0, le=1_000_000)
    lead_time: int = Field(7, ge=0, le=21)
    review_period: int = Field(7, ge=1, le=14)
    holding_cost: float = Field(0.05, ge=0, le=10000)
    shortage_cost: float = Field(2, ge=0, le=10000)
    order_cost: float = Field(0, ge=0, le=10000)


@app.post("/api/runs/{run_id}/inventory")
def inventory(run_id: str, request: InventoryRequest):
    run, _ = require_run(run_id)
    params = request.model_dump(exclude={"series_id"})
    try:
        result = run_inventory(run, request.series_id, params)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    simulation = store.put("simulation", dict(id=store.uid("sim"), **result, created_at=store.now()))
    return simulation


class ObservationRequest(BaseModel):
    run_id: str


@app.post("/api/runs/{run_id}/observations")
async def observations(run_id: str, file: UploadFile = File(...)):
    """Match incoming actuals to the already-issued forecast, without retraining it."""
    run, folder = require_run(run_id)
    raw = await file.read(10 * 1024 * 1024 + 1)
    if len(raw) > 10 * 1024 * 1024:
        raise HTTPException(413, "Actuals files must not exceed 10 MB.")
    try:
        df, quality = validate_frame(pd.read_csv(io.BytesIO(raw), dtype={"store_id": str, "item_id": str}))
    except Exception as exc:
        raise HTTPException(400, str(exc))
    if df is None:
        raise HTTPException(422, quality)
    fc = pd.read_parquet(folder / "forecasts.parquet")
    keys = ["series_id", "date"]
    incoming = df[["series_id", "date", "sales"]].rename(columns={"sales": "actual"})
    submitted_rows = len(incoming)
    incoming = fc[keys].merge(incoming, on=keys, how="inner", validate="one_to_one")
    if incoming.empty:
        raise HTTPException(422, "No records match the 28-day forecast issued by this model.")
    ignored_rows = submitted_rows - len(incoming)
    path = folder / "observations.parquet"
    with observation_lock:
        previous = pd.read_parquet(path) if path.exists() else incoming.iloc[:0]
        # Also remove unmatched keys left by earlier application versions.
        previous = fc[keys].merge(previous, on=keys, how="inner", validate="one_to_one")
        updated_rows = len(previous[keys].merge(incoming[keys], on=keys, validate="one_to_one"))
        combined = pd.concat([previous, incoming], ignore_index=True) if not previous.empty else incoming
        combined = combined.drop_duplicates(keys, keep="last")
        combined.to_parquet(path, index=False)
        provenance = {"source": "User-imported actuals (upserted by key; may include earlier historical replay)",
                      "imported_at": store.now(), "filename": Path(file.filename or "actuals.csv").name,
                      "model_retrained": False}
        (folder / "observation_provenance.json").write_text(json.dumps(provenance, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"matched_rows": len(combined), "matched_input_rows": len(incoming),
            "new_matched_rows": len(incoming) - updated_rows, "updated_rows": updated_rows,
            "ignored_rows": ignored_rows, "run_id": run_id}


observation_lock = threading.Lock()


@app.get("/api/runs/{run_id}/monitor")
def monitor(run_id: str):
    run, folder = require_run(run_id)
    path = folder / "observations.parquet"
    if not path.exists():
        return {"status": "awaiting_actuals", "matched_rows": 0, "daily": [], "note": "Awaiting actuals after forecast issuance. See Model Lab for historical evaluation."}
    joined = pd.read_parquet(folder / "forecasts.parquet").merge(pd.read_parquet(path), on=["series_id", "date"])
    joined["error"] = (joined["point"] - joined["actual"]).abs()
    joined["covered"] = (joined["actual"] >= joined["lower"]) & (joined["actual"] <= joined["upper"])
    daily = joined.groupby("date", as_index=False).agg(mae=("error", "mean"), coverage=("covered", "mean"), observations=("actual", "size"))
    provenance = folder / "observation_provenance.json"
    return {"status": "observed", "matched_rows": len(joined), "mae": float(joined["error"].mean()),
            "coverage": float(joined["covered"].mean()), "daily": records(daily),
            "provenance": json.loads(provenance.read_text(encoding="utf-8")) if provenance.exists() else None,
            "note": "Metrics cover matched actuals only. Unobserved outcomes are excluded."}


@app.get("/api/runs/{run_id}/download/{artifact}")
def download(run_id: str, artifact: str):
    _, folder = require_run(run_id)
    files = {"report": "REPORT.md", "manifest": "manifest.json", "evaluations": "evaluations.json",
             "forecasts": "forecasts.parquet", "backtest": "backtest.parquet"}
    if artifact == "csv":
        csv = pd.read_parquet(folder / "forecasts.parquet").to_csv(index=False)
        return StreamingResponse(iter([csv]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=stockpilot_forecasts.csv"})
    if artifact not in files:
        raise HTTPException(404, "File not found.")
    return FileResponse(folder / files[artifact], filename=files[artifact])


dist = ROOT / "frontend" / "dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
