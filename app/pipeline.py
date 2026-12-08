import hashlib
import json
import platform
import time
import shutil
from pathlib import Path
import numpy as np
import pandas as pd
import lightgbm
from . import store
from .config import ROOT, RUNTIME, SEED
from .data import load_dataset, panel
from .model import fit_models, predict, predict_cumulative, baselines, save_models, FEATURES
from .metrics import metrics, demand_groups, calibration_adjustment

LABELS = {"seasonal_naive": "Last-week same day", "seasonal_mean": "4-week weekday mean",
          "lightgbm": "LightGBM · Uncalibrated", "calibrated_global": "LightGBM · Global calibration",
          "calibrated_group": "LightGBM · Group calibration"}


def write_json(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")


def cumulative_adjustment(past, groups):
    return np.concatenate([calibration_adjustment(
        [{key: value[:, h:h + 1] for key, value in p.items()} for p in past], groups, True)
        for h in range(28)], axis=1)


def new_run(dataset_id, trees=90):
    return store.put("run", dict(id=store.uid("run"), dataset_id=dataset_id, status="queued",
                                progress=0, message="Queued for training", trees=trees, created_at=store.now()))


def run_pipeline(run_id):
    record = store.get(run_id)
    started = time.perf_counter()
    try:
        df = load_dataset(record["dataset_id"])
        y, prices, dates, meta = panel(df)
        if y.shape[1] < 365:
            raise ValueError("Backtesting requires at least 365 days of shared history.")
        n = y.shape[1]
        folder = RUNTIME / "runs" / run_id
        folder.mkdir(parents=True, exist_ok=True)
        snapshot = folder / "source_snapshot"
        snapshot.mkdir(exist_ok=True)
        for source in sorted((ROOT / "app").glob("*.py")):
            shutil.copy2(source, snapshot / source.name)
        if (ROOT / "requirements-lock.txt").exists():
            shutil.copy2(ROOT / "requirements-lock.txt", snapshot / "requirements-lock.txt")
        manifest = dict(seed=SEED, dataset_id=record["dataset_id"], dataset_sha256=store.get(record["dataset_id"])["sha256"],
                        source_sha256=hashlib.sha256(b"".join(p.read_bytes() for p in sorted((ROOT / "app").glob("*.py")))).hexdigest(),
                        python=platform.python_version(), lightgbm=lightgbm.__version__,
                        training={"trees": record["trees"], "window_days": 560, "origin_stride": 21, "max_horizon": 28},
                        common_start=str(dates[0].date()), data_cutoff=str(dates[-1].date()),
                        series_ids=meta.index.tolist(), note="Historical M5 benchmark; timestamps are data dates, not live sales.")
        past, past_cum, evaluations, rows = [], [], [], []
        fold_origins = list(range(n - 140, n, 28))
        test_cum_adj = None
        for k, origin in enumerate(fold_origins):
            phase = "warmup" if k == 0 else ("test" if k == 4 else "validation")
            store.patch(run_id, status="running", progress=5 + k * 15,
                        message=f"Training window {k + 1}/5 chronological window · {str(dates[origin].date())}")
            models = fit_models(y, prices, dates, meta, origin, trees=record["trees"])
            lower, point, upper = predict(models, y, prices, dates, meta, origin, range(1, 29))
            groups = demand_groups(y[:, :origin])
            actual = y[:, origin:origin + 28]
            global_adj = calibration_adjustment(past[-3:], groups, False)
            group_adj = calibration_adjustment(past[-3:], groups, True)
            naive, mean = baselines(y, origin)
            variants = {
                "seasonal_naive": (naive, None, None),
                "seasonal_mean": (mean, None, None),
                "lightgbm": (point, lower, upper),
                "calibrated_global": (point, np.maximum(0, lower - global_adj), upper + global_adj),
                "calibrated_group": (point, np.maximum(0, lower - group_adj), upper + group_adj),
            }
            for name, (p, lo, hi) in variants.items():
                evaluation = dict(model=name, label=LABELS[name], fold=k, phase=phase,
                                  origin=str(dates[origin].date()), cutoff=str(dates[origin - 1].date()),
                                  metrics=metrics(actual, p, y[:, :origin], lo, hi), groups={})
                for group in np.unique(groups):
                    mask = groups == group
                    evaluation["groups"][group] = metrics(actual[mask], p[mask], y[mask, :origin],
                                                          lo[mask] if lo is not None else None, hi[mask] if hi is not None else None)
                evaluations.append(evaluation)
                if phase != "warmup":
                    rows.append(pd.DataFrame({
                        "series_id": np.repeat(meta.index, 28), "date": np.tile(dates[origin:origin + 28], len(y)),
                        "fold": k, "phase": phase, "model": name, "actual": actual.reshape(-1),
                        "point": p.reshape(-1), "lower": lo.reshape(-1) if lo is not None else np.nan,
                        "upper": hi.reshape(-1) if hi is not None else np.nan,
                        "group": np.repeat(groups, 28), "origin": str(dates[origin].date())
                    }))
            # Aggregate targets are learned directly, never by adding daily quantiles.
            cum_models = fit_models(y, prices, dates, meta, origin, cumulative=True, trees=record["trees"])
            clo, cp, chi = predict_cumulative(cum_models, y, prices, dates, meta, origin, range(1, 29))
            cadj = cumulative_adjustment(past_cum[-3:], groups)
            if phase == "test":
                save_models(models, folder, "test_daily")
                save_models(cum_models, folder, "test_cumulative")
                test_cum_adj = cadj
                np.save(folder / "test_cumulative_adjustment.npy", cadj)
                manifest["test_origin_index"] = origin
                manifest["test_origin"] = str(dates[origin].date())
                manifest["test_end"] = str(dates[origin + 27].date())
            past.append(dict(lower=lower, upper=upper, actual=actual))
            past_cum.append(dict(lower=clo, upper=chi, actual=np.cumsum(actual, axis=1)))
            write_json(folder / "evaluations.json", evaluations)
        store.patch(run_id, progress=82, message="Refitting on all history and generating future forecasts")
        final_models = fit_models(y, prices, dates, meta, n, trees=record["trees"])
        final_cum = fit_models(y, prices, dates, meta, n, cumulative=True, trees=record["trees"])
        save_models(final_models, folder, "production_daily")
        save_models(final_cum, folder, "production_cumulative")
        lo, p, hi = predict(final_models, y, prices, dates, meta, n, range(1, 29))
        groups = demand_groups(y)
        adj = calibration_adjustment(past[-3:], groups, True)
        clo, cp, chi = predict_cumulative(final_cum, y, prices, dates, meta, n, range(1, 29))
        cadj = cumulative_adjustment(past_cum[-3:], groups)
        future = pd.date_range(dates[-1] + pd.Timedelta(days=1), periods=28)
        forecasts = pd.DataFrame(dict(series_id=np.repeat(meta.index, 28), date=np.tile(future, len(y)),
                                     horizon=np.tile(np.arange(1, 29), len(y)), point=p.reshape(-1),
                                     lower=np.maximum(0, lo - adj).reshape(-1), upper=(hi + adj).reshape(-1),
                                     raw_lower=lo.reshape(-1), raw_upper=hi.reshape(-1),
                                     cumulative_point=cp.reshape(-1), cumulative_lower=np.maximum.accumulate(np.maximum(0, clo - cadj), axis=1).reshape(-1),
                                     cumulative_upper=np.maximum.accumulate(chi + cadj, axis=1).reshape(-1), group=np.repeat(groups, 28)))
        forecasts.to_parquet(folder / "forecasts.parquet", index=False)
        pd.concat(rows, ignore_index=True).to_parquet(folder / "backtest.parquet", index=False)
        write_json(folder / "manifest.json", manifest)
        importance = final_models[0.5].feature_importance(importance_type="gain")
        write_json(folder / "importance.json", sorted([{"feature": f, "gain": float(v)} for f, v in zip(FEATURES, importance)], key=lambda x: -x["gain"]))
        elapsed = round(time.perf_counter() - started, 2)
        summary = dict(evaluations=[x for x in evaluations if x["phase"] == "test"],
                       duration_seconds=elapsed, n_series=len(y), data_cutoff=manifest["data_cutoff"],
                       test_origin=manifest["test_origin"], test_end=manifest["test_end"],
                       production_origin=str(future[0].date()), seed=SEED)
        write_json(folder / "summary.json", summary)
        write_report(folder, manifest, evaluations, elapsed)
        store.patch(run_id, status="complete", progress=100, message="Training, backtesting and forecasting complete", summary=summary, finished_at=store.now())
        return store.get(run_id)
    except Exception as exc:
        store.patch(run_id, status="failed", message=str(exc), finished_at=store.now())
        raise


def write_report(folder, manifest, evaluations, elapsed):
    text = [
        "# StockPilot empirical experiment report",
        "", "This report is generated from the saved model outputs, not hand-entered scores.",
        "", f"- Dataset SHA256: {manifest['dataset_sha256']}",
        f"- Source SHA256 at execution: {manifest['source_sha256']}",
        f"- Seed: {SEED}; Python {manifest['python']}; LightGBM {manifest['lightgbm']}",
        f"- Series: {len(manifest['series_ids'])}; common history: {manifest['common_start']} to {manifest['data_cutoff']}",
        f"- Untouched final test window: {manifest['test_origin']} to {manifest['test_end']}",
        f"- Runtime: {elapsed:.1f} seconds",
        "", "## Final held-out test",
        "", "| Model | MAE | RMSSE | 80% coverage | Width | Pinball | Interval score |",
        "|---|---:|---:|---:|---:|---:|---:|"
    ]
    fmt = lambda value: "—" if value is None else f"{value:.4f}"
    for e in evaluations:
        if e["phase"] == "test":
            m = e["metrics"]
            text.append("| " + e["model"] + " | " + " | ".join(fmt(m.get(key)) for key in ["mae", "rmsse", "coverage", "width", "pinball", "interval_score"]) + " |")
    text += ["", "## Protocol",
             "", "Five nonoverlapping 28-day origins: one warmup, three validation windows, then one held-out test.",
             "Each fold retrains on data strictly before its origin. Calibration uses only earlier completed forecast blocks (at most three).",
             "All three LightGBM variants share the same point forecast. Calibration changes interval endpoints only.",
             "Group membership is recomputed from past 180-day sales. Groups: intermittent (>=50% zeros), fast (mean>=5), steady.",
             "Daily and cumulative targets have separate direct multi-horizon models. Future realized prices are never supplied.",
             "Final production models are refitted after evaluation using all available history; they are distinct from held-out test models.",
             "", "## Limits",
             "", f"This is a deterministic {len(manifest['series_ids'])}-series subset experiment (or the uploaded dataset), not the official full M5 leaderboard protocol.",
             "RMSSE is an unweighted mean over defined item-store scales; it is not the 12-level WRMSSE competition score.",
             "Zero-scale series are excluded from RMSSE and counted explicitly. They remain in MAE/coverage.",
             "Coverage is empirical. Discreteness, temporal dependence, and shared products across stores invalidate a naive independent-sample guarantee.",
             "The groupwise correction falls back to global correction for groups with fewer than five series; corrections only expand intervals.",
             "Inventory experiments treat observed sales as a demand proxy. Costs, initial stock, lead time, and review cadence are assumptions.",
             "Price/feature importance is predictive association, not causal price elasticity. No sales lift or commercial savings are claimed.",
             "", "## Reproduction",
             "", "Run python scripts/reproduce.py --dataset DATASET_ID --trees 90 with the locked dependencies. See README.md.",
             "Full per-row predictions, fold scores, model text files, and manifest are saved beside this report.",
             ""]
    (folder / "REPORT.md").write_text("\n".join(text), encoding="utf-8")
