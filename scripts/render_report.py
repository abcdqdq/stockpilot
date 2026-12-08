"""Generate standalone research figures and an offline HTML report from saved results."""
import html
import json
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports"
summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
rows = summary["evaluations"]
labels = ["Last week", "4-week mean", "LightGBM", "Global cal.", "Grouped cal."]
colors = ["#a6b5ad", "#73998c", "#255f4e", "#d1a04b", "#6a859d"]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.edgecolor": "#d6ddd8", "axes.labelcolor": "#51635a",
                     "xtick.color": "#51635a", "ytick.color": "#51635a", "figure.facecolor": "white"})
fig, axes = plt.subplots(1, 3, figsize=(14, 4.3), layout="constrained")
fig.suptitle("StockPilot | 300-series M5 held-out evaluation", fontsize=15, fontweight="bold", color="#234536")
for ax, key, title in zip(axes[:2], ["mae", "rmsse"], ["Mean absolute error (lower is better)", "Mean item-store RMSSE (lower is better)"]):
    vals = [r["metrics"][key] for r in rows]
    ax.barh(labels[::-1], vals[::-1], color=colors[::-1], height=.57)
    for i, v in enumerate(vals[::-1]):
        ax.text(v + .02, i, f"{v:.3f}", va="center", fontsize=9)
    ax.set_xlim(0, max(vals) * 1.22)
    ax.set_title(title, fontsize=10, pad=14)
    ax.grid(axis="x", alpha=.15)
    ax.set_axisbelow(True)
interval_rows = rows[2:]
axes[2].bar(["Raw", "Global", "Grouped"], [r["metrics"]["coverage"] * 100 for r in interval_rows], color=colors[2:], width=.55)
axes[2].axhline(80, linestyle="--", color="#b47d34", linewidth=1.5, label="Nominal 80%")
axes[2].set_ylim(0, 100)
axes[2].set_title("Empirical interval coverage", fontsize=10, pad=14)
axes[2].set_ylabel("%")
axes[2].legend(frameon=False, loc="lower right")
fig.savefig(OUT / "benchmark.png", dpi=180)
plt.close(fig)

inventory = pd.read_csv(OUT / "inventory_sensitivity.csv")
central = inventory[(inventory.holding_cost_per_unit_day == .05) & (inventory.shortage_cost_per_unit == 2)].copy()
fig, axes = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
fig.suptitle("Inventory simulation | identical starting stock and lead time", color="#234536", fontweight="bold")
names = ["Historical mean", "Median", "P90", "Calibrated P90"]
axes[0].bar(names, central.total_cost, color=colors[:4], width=.6)
axes[0].set_ylabel("Scenario cost units")
axes[0].tick_params(axis="x", rotation=12)
axes[1].bar(names, central.fill_rate * 100, color=colors[:4], width=.6)
axes[1].set_ylabel("Fulfilled share of demand proxy (%)")
axes[1].set_ylim(0, 100)
axes[1].tick_params(axis="x", rotation=12)
for ax in axes:
    ax.grid(axis="y", alpha=.15)
    ax.set_axisbelow(True)
fig.savefig(OUT / "inventory.png", dpi=180)
plt.close(fig)
replay = json.loads((OUT / "future_replay.json").read_text(encoding="utf-8"))
table = "".join("<tr><td>" + html.escape(r["model"]) + "</td><td>" + f'{r["metrics"]["mae"]:.4f}' + "</td><td>" + f'{r["metrics"]["rmsse"]:.4f}' + "</td><td>" + (f'{r["metrics"]["coverage"]:.2%}' if "coverage" in r["metrics"] else "—") + "</td></tr>" for r in rows)
doc = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>StockPilot | Research Results</title><style>
body{margin:0;background:#f3f6f2;color:#283f33;font:16px/1.8 "Segoe UI",sans-serif}main{max-width:1120px;margin:40px auto;padding:35px;background:white;border:1px solid #dfe7dc;border-radius:14px}h1{margin:0;font-size:30px}h2{font-size:21px;margin-top:35px}p{color:#62745f}img{width:100%;height:auto}table{border-collapse:collapse;width:100%;font-size:14px}td,th{border-bottom:1px solid #e1e8dc;padding:12px;text-align:left}th{background:#f5f8f1}.tag{display:inline-block;background:#e8f1e2;color:#456d38;padding:5px 11px;border-radius:5px;font-size:13px}.note{border-left:3px solid #b68b40;padding:12px 18px;background:#faf7ef}a{color:#326348}@media(max-width:700px){main{margin:15px;padding:20px}.table{overflow:auto}}
</style><main><span class="tag">Observed M5 data · Reproducible experiments</span><h1>StockPilot: from sales forecasts to inventory decisions</h1><p>300 series · 300,000 observations · Held-out test: 25 April-22 May 2016</p><p>This research summary works offline. Open Start StockPilot.cmd in the project folder to launch the interactive application.</p><h2>Forecast accuracy and uncertainty</h2><img src="benchmark.png" alt="MAE, RMSSE and empirical interval coverage"><div class="table"><table><tr><th>Method</th><th>MAE</th><th>RMSSE</th><th>Coverage</th></tr>"""
doc += table + "</table></div><p class='note'>All three LightGBM interval variants have identical daily test metrics. The raw intervals are already conservative, so expansion-only calibration adds no correction. Calibration is not guaranteed to improve quality.</p>"
doc += "<h2>Inventory cost and fill rate</h2><img src='inventory.png' alt='Inventory costs and fill rates under identical assumptions'><p>Default scenario: 30 units of initial stock per series, 7-day lead time, 7-day review period, holding cost of 0.05 per unit-day and shortage cost of 2 per unit. Ending inventory has no terminal valuation. Observed sales proxy demand; these are not realized business savings.</p>"
doc += f"<h2>Subsequent actuals replay</h2><p>Production forecasts were evaluated against {replay['matched_rows']:,} subsequent actuals from {replay['start']} to {replay['end']}: MAE {replay['mae']:.4f}, coverage {replay['coverage']:.2%}. There was no retraining; the forecast SHA-256 remained unchanged.</p>"
doc += "<p><a href='RESULTS.md'>Detailed research report</a> · <a href='inventory_sensitivity.csv'>Cost sensitivity data</a> · <a href='../VALIDATION.md'>Validation record</a></p></main></html>"
(OUT / "research-summary.html").write_text(doc, encoding="utf-8")
print("Rendered reports/benchmark.png, inventory.png, research-summary.html")
