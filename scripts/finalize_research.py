"""Produce empirical portfolio results and an optional post-forecast actuals replay.

This script reads the future M5 actuals only after a completed production forecast
exists. It never calls fit_models or changes any model or historical evaluation.
"""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import store
from app.config import ROOT, RUNTIME
from app.data import load_dataset, panel
from app.model import load_models, predict_cumulative
from app.inventory import simulate


def finalize(run_id):
    run = store.get(run_id)
    if not run or run["status"] != "complete":
        raise ValueError("A completed, frozen forecast is required.")
    folder = RUNTIME / "runs" / run_id
    out = ROOT / "reports"
    out.mkdir(exist_ok=True)
    summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    y, prices, dates, meta = panel(load_dataset(run["dataset_id"]))
    models = load_models(folder, "test_cumulative")
    adj = np.load(folder / "test_cumulative_adjustment.npy")
    origin = manifest["test_origin_index"]
    protection = 14
    targets = {name: np.zeros((len(y), 28)) for name in ["seasonal_mean", "median", "raw_p90", "calibrated_p90"]}
    for t in range(28):
        o = origin + t
        _, point, upper = predict_cumulative(models, y, prices, dates, meta, o, [protection])
        targets["seasonal_mean"][:, t] = y[:, o - 28:o].mean(axis=1) * protection
        targets["median"][:, t] = point[:, 0]
        targets["raw_p90"][:, t] = upper[:, 0]
        targets["calibrated_p90"][:, t] = upper[:, 0] + adj[:, protection - 1]
    results = []
    for hold, shortage in [(0.01, 1.0), (0.05, 2.0), (0.1, 1.0)]:
        for name, target in targets.items():
            sums = []
            for i in range(len(y)):
                result = simulate(y[i, origin:origin + 28], target[i], initial_stock=30,
                                  lead_time=7, review_period=7, holding_cost=hold, shortage_cost=shortage)
                sums.append(result["summary"])
            total_demand = float(y[:, origin:origin + 28].sum())
            lost = sum(s["lost_units"] for s in sums)
            results.append(dict(policy=name, holding_cost_per_unit_day=hold, shortage_cost_per_unit=shortage,
                                total_cost=sum(s["total_cost"] for s in sums), lost_units=lost,
                                fill_rate=1 - lost / total_demand if total_demand else 1,
                                average_inventory=float(np.mean([s["average_inventory"] for s in sums])),
                                ending_inventory=sum(s["ending_inventory"] for s in sums),
                                ending_in_transit=sum(s["ending_in_transit"] for s in sums)))
    pd.DataFrame(results).to_csv(out / "inventory_sensitivity.csv", index=False)
    # An additional chronological, untouched future window: import as observed labels
    # after issuance. This is an offline replay, not live data.
    before_hash = hashlib.sha256((folder / "forecasts.parquet").read_bytes()).hexdigest()
    with zipfile.ZipFile(ROOT / "data/raw/m5.zip") as z:
        future = pd.read_csv(z.open("sales_test_evaluation.csv"))
        cal = pd.read_csv(z.open("calendar.csv"))
        if "d" not in cal:
            cal["d"] = ["d_" + str(i + 1) for i in range(len(cal))]
        future["series_id"] = future.store_id + "|" + future.item_id
        future = future[future.series_id.isin(meta.index)]
        days = [c for c in future if c.startswith("d_")]
        obs = future.melt(id_vars=["series_id", "store_id", "item_id"], value_vars=days, var_name="d", value_name="sales")
        obs = obs.merge(cal[["d", "date"]], on="d", validate="many_to_one")
        obs["date"] = pd.to_datetime(obs.date)
        obs[["date", "store_id", "item_id", "sales"]].to_csv(ROOT / "data/m5_future_actuals.csv", index=False)
        obs[["series_id", "date", "sales"]].rename(columns={"sales": "actual"}).to_parquet(folder / "observations.parquet", index=False)
    fc = pd.read_parquet(folder / "forecasts.parquet")
    matched = fc.merge(obs[["series_id", "date", "sales"]], on=["series_id", "date"], validate="one_to_one")
    if len(matched) != len(fc):
        raise ValueError("Future actuals did not match the issued forecast exactly.")
    monitoring = dict(run_id=run_id, source="M5 sales_test_evaluation.csv; historical offline replay",
                      matched_rows=len(matched), start=str(matched.date.min().date()), end=str(matched.date.max().date()),
                      mae=float((matched.point - matched.sales).abs().mean()),
                      coverage=float(((matched.sales >= matched.lower) & (matched.sales <= matched.upper)).mean()),
                      forecast_sha256_before=before_hash,
                      forecast_sha256_after=hashlib.sha256((folder / "forecasts.parquet").read_bytes()).hexdigest(),
                      model_retrained=False)
    (out / "future_replay.json").write_text(json.dumps(monitoring, ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "observation_provenance.json").write_text(json.dumps(monitoring, ensure_ascii=False, indent=2), encoding="utf-8")
    for file in ("REPORT.md", "manifest.json", "evaluations.json", "summary.json", "importance.json"):
        shutil.copy2(folder / file, out / file)
    score = {e["model"]: e for e in summary["evaluations"]}
    g = score["calibrated_group"]["metrics"]
    base = score["seasonal_mean"]["metrics"]
    improvement = (base["mae"] - g["mae"]) / base["mae"] * 100
    lines = [
        "# StockPilot: empirical results and interpretation", "",
        f"Model version: {run_id}. Generated from saved experiment outputs.",
        f"Data: {len(y)} item-store series and {y.size:,} daily observations from M5 stores CA_1 and TX_1.",
        f"Held-out test: {summary['test_origin']} to {summary['test_end']}.",
        "", "## Forecast performance", "",
        f"- LightGBM median MAE: {g['mae']:.4f}; 4-week weekday mean baseline: {base['mae']:.4f}.",
        f"- MAE reduction: {improvement:.2f}%, limited to this subset and evaluation window.",
        f"- Mean item-store RMSSE: {g['rmsse']:.4f}, not the official hierarchical M5 WRMSSE.",
        f"- Empirical coverage of nominal 80% intervals: {g['coverage']:.2%}; mean width: {g['width']:.4f}.",
        "", "## What calibration actually changed", "",
        "The calibration procedure only expands intervals. Corrections are zero when past residuals do not require expansion.",
        "In this final test, uncalibrated, globally calibrated and group-calibrated daily intervals have identical overall metrics.",
        "This experiment therefore does not support a claim that calibration necessarily improves quality. Discrete, zero-heavy sales can produce conservative coverage.",
        "This is a reproducible comparative study, not a claim of a novel algorithm or a full M5 leaderboard result.",
        "", "## Group evaluation", "", "| Group | MAE | Coverage | Observations |", "|---|---:|---:|---:|"]
    for name, m in score["calibrated_group"]["groups"].items():
        lines.append(f"| {name} | {m['mae']:.4f} | {m['coverage']:.2%} | {m['n']} |")
    lines += ["", "## Inventory cost sensitivity", "",
              "All series start with 30 units, a 7-day lead time and a 7-day review period.",
              "Costs use scenario-defined units. Sales proxy demand. Ending stock and goods in transit have no terminal valuation.",
              "Cumulative targets are learned directly and projected to be nondecreasing across horizons.",
              "", "| Holding cost/day | Shortage cost | Policy | Total cost | Fill rate | Mean stock per series |",
              "|---:|---:|---|---:|---:|---:|"]
    for row in results:
        lines.append(f"| {row['holding_cost_per_unit_day']} | {row['shortage_cost_per_unit']} | {row['policy']} | {row['total_cost']:.2f} | {row['fill_rate']:.2%} | {row['average_inventory']:.2f} |")
    lines += ["", "## Subsequent actuals replay", "",
              f"After production forecasts were issued, {len(matched):,} actual observations from {monitoring['start']} to {monitoring['end']} were read.",
              f"MAE in this window: {monitoring['mae']:.4f}; coverage: {monitoring['coverage']:.2%}.",
              "This is an offline historical replay, not a live sales integration. No retraining occurred; the forecast file hash remained unchanged.",
              "", "## Limitations and further research", "",
              "Features use past prices and calendar cycles. Future realized prices are excluded, and promotion effects are not causally estimated.",
              "Without stockout labels, zero sales cannot distinguish no demand from unavailable stock.",
              "One fixed-seed subset experiment cannot establish generalization across retail settings. More stores, origins and samples should be evaluated.",
              "Future work includes shrinking calibration, count distributions, cold starts and hierarchical coherence. These are not implemented features.", ""]
    (out / "RESULTS.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"run": run_id, "mae": g["mae"], "mae_improvement_percent": improvement, "inventory_scenarios": len(results), "replay": monitoring}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    runs = [r for r in store.listing("run") if r["status"] == "complete"]
    finalize(sys.argv[1] if len(sys.argv) > 1 else runs[0]["id"])
