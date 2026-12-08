"""Check data-serving handlers directly, without sockets. Not an HTTP/browser test."""
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import main, store
from app.config import ROOT

runs = [r for r in store.listing("run") if r["status"] == "complete"]
run = runs[0]
view = main.overview(run["dataset_id"])
series = view["series"][0]["series_id"]
outputs = {
    "bootstrap": main.bootstrap(),
    "overview": view,
    "forecast_7": main.forecast(run["id"], series, 7),
    "forecast_28": main.forecast(run["id"], series, 28),
    "experiments": main.experiments(run["id"]),
    "failure_cases": main.failures(run["id"]),
    "monitor": main.monitor(run["id"]),
    "inventory": main.inventory(run["id"], main.InventoryRequest(series_id=series))
}
checks = []
for key, output in outputs.items():
    encoded = json.dumps(output, allow_nan=False, ensure_ascii=False)
    checks.append({"handler": key, "valid_json": True, "json_bytes": len(encoded.encode("utf-8"))})
assert len(outputs["forecast_7"]["forecast"]) == 7
assert len(outputs["forecast_28"]["forecast"]) == 28
assert len(outputs["inventory"]["policies"]) == 4
assert outputs["monitor"]["matched_rows"] == 8400
result = {"scope": "Direct Python handler checks, no HTTP transport/browser exercised", "run_id": run["id"], "checks": checks}
(ROOT / "reports/handler-checks.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=2))
