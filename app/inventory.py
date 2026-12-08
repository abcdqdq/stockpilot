"""Lost-sales periodic review simulator: order before demand, arrivals after lead_time days."""
from pathlib import Path
import math
import numpy as np
from .config import RUNTIME
from .data import load_dataset, panel
from .model import load_models, predict_cumulative
import json


def simulate(actual, targets, initial_stock=30, lead_time=7, review_period=7, holding_cost=0.05, shortage_cost=2.0, order_cost=0.0):
    if lead_time < 0 or review_period < 1 or initial_stock < 0:
        raise ValueError("Invalid inventory or replenishment parameters.")
    stock, pending, records = float(initial_stock), [], []
    total_shortage = total_holding = total_orders = 0.0
    for t, demand in enumerate(actual):
        arrivals = sum(q for due, q in pending if due == t)
        pending = [(due, q) for due, q in pending if due != t]
        stock += arrivals
        order = 0
        if t % review_period == 0:
            position = stock + sum(q for _, q in pending)
            order = max(0, math.ceil(float(targets[t]) - position))
            if order:
                total_orders += order_cost
                if lead_time == 0:
                    stock += order
                    arrivals += order
                else:
                    pending.append((t + lead_time, order))
        served = min(stock, float(demand))
        shortage = float(demand) - served
        stock -= served
        holding = stock * holding_cost
        total_holding += holding
        total_shortage += shortage * shortage_cost
        records.append(dict(day=t, demand=float(demand), served=served, shortage=shortage,
                            inventory=stock, ordered=order, arrived=arrivals,
                            in_transit=sum(q for _, q in pending), target=float(targets[t])))
    demand_sum = float(np.sum(actual))
    lost = sum(r["shortage"] for r in records)
    return dict(records=records, summary=dict(
        total_cost=total_holding + total_shortage + total_orders,
        holding_cost=total_holding, shortage_cost=total_shortage, ordering_cost=total_orders,
        lost_units=lost, fill_rate=1 - lost / demand_sum if demand_sum else 1.0,
        average_inventory=float(np.mean([r["inventory"] for r in records])),
        ordered_units=sum(r["ordered"] for r in records), ending_inventory=stock,
        ending_in_transit=sum(q for _, q in pending)))


def run_inventory(run, series_id, params):
    folder = RUNTIME / "runs" / run["id"]
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    y, prices, dates, meta = panel(load_dataset(run["dataset_id"]))
    if series_id not in meta.index:
        raise ValueError("Item-store series not found.")
    index = meta.index.get_loc(series_id)
    origin = manifest["test_origin_index"]
    protection = params["lead_time"] + params["review_period"]
    if not 1 <= protection <= 28:
        raise ValueError("Lead time plus review period must be between 1 and 28 days.")
    models = load_models(folder, "test_cumulative")
    adjustment = np.load(folder / "test_cumulative_adjustment.npy")
    targets = {key: [] for key in ("seasonal_mean", "median", "raw_p90", "calibrated_p90")}
    for t in range(28):
        o = origin + t
        lo, p, hi = predict_cumulative(models, y, prices, dates, meta, o, [protection])
        targets["seasonal_mean"].append(float(y[index, o - 28:o].mean() * protection))
        targets["median"].append(float(p[index, 0]))
        targets["raw_p90"].append(float(hi[index, 0]))
        targets["calibrated_p90"].append(float(hi[index, 0] + adjustment[index, protection - 1]))
    policies = []
    for name, values in targets.items():
        result = simulate(y[index, origin:origin + 28], values, **params)
        for row in result["records"]:
            row["date"] = str(dates[origin + row["day"]].date())
        policies.append(dict(policy=name, **result))
    return dict(series_id=series_id, run_id=run["id"], parameters=params, policies=policies,
                note="Historical sales proxy demand. Policies share initial stock and costs. Models are frozen before testing; features use only observations before each decision. Ending goods in transit are reported separately, without terminal valuation.")
