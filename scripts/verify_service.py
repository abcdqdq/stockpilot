"""Exercise the running HTTP service with real prepared M5 data.

This creates a simulation and updates actuals, and optionally trains a new run.
It never deletes registry entries. Use only a local research instance.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import time
from datetime import datetime, timezone
import httpx
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def verify(base_url, output, train=False):
    checks = []
    with httpx.Client(base_url=base_url, timeout=120, trust_env=False) as client:
        def request(method, path, expected=200, **kwargs):
            response = client.request(method, path, **kwargs)
            assert response.status_code == expected, (path, response.status_code, response.text[:500])
            checks.append({"method": method, "path": path, "status": response.status_code})
            return response

        assert request("GET", "/api/health").json()["status"] == "ok"
        assert "StockPilot" in request("GET", "/").text
        boot = request("GET", "/api/bootstrap").json()
        ds = next(d for d in boot["datasets"] if d["quality"]["series"] == 300)
        overview = request("GET", f"/api/datasets/{ds['id']}/overview").json()
        assert len(overview["series"]) == 300
        series = overview["series"][0]["series_id"]
        if train:
            started = request("POST", "/api/runs", 202, json={"dataset_id": ds["id"], "trees": 90}).json()
            request("POST", "/api/runs", 409, json={"dataset_id": ds["id"]})
            deadline = time.monotonic() + 600
            while time.monotonic() < deadline:
                response = client.get("/api/runs/" + started["id"])
                response.raise_for_status()
                run = response.json()
                if run["status"] in ("complete", "failed"):
                    break
                time.sleep(1)
            assert run["status"] == "complete", run
            checks.append({"check": "HTTP background training", "status": "complete", "seconds": run["summary"]["duration_seconds"]})
        else:
            run = next(r for r in boot["runs"] if r["dataset_id"] == ds["id"] and r["status"] == "complete")
        prefix = "/api/runs/" + run["id"]
        for horizon in (7, 14, 28):
            forecast = request("GET", prefix + "/forecast", params={"series_id": series, "horizon": horizon}).json()
            assert len(forecast["forecast"]) == horizon
            assert all(row["lower"] <= row["point"] <= row["upper"] for row in forecast["forecast"])
        experiments = request("GET", prefix + "/experiments").json()
        assert experiments["manifest"]["dataset_sha256"] == ds["sha256"]
        assert request("GET", prefix + "/failures").json()
        simulation = request("POST", prefix + "/inventory", json={"series_id": series, "initial_stock": 45}).json()
        assert len(simulation["policies"]) == 4
        request("POST", prefix + "/inventory", 422, json={"series_id": series, "lead_time": 21, "review_period": 14})
        request("POST", "/api/datasets/import", 422, files={"file": ("invalid.csv", b"x,y\n1,2", "text/csv")})
        request("POST", "/api/runs", 403, json={"dataset_id": ds["id"]}, headers={"Origin": "https://untrusted.example"})
        exported = {}
        for artifact in ("report", "manifest", "evaluations", "forecasts", "backtest", "csv"):
            response = request("GET", prefix + "/download/" + artifact)
            assert "attachment" in response.headers["content-disposition"]
            exported[artifact] = hashlib.sha256(response.content).hexdigest()
            if artifact == "csv":
                assert len(pd.read_csv(io.BytesIO(response.content))) == 8400
        request("GET", prefix + "/download/registry.db", 404)
        for _ in range(2):
            payload = (ROOT / "data/m5_future_actuals.csv").read_bytes()
            response = request("POST", prefix + "/observations", files={"file": ("m5_future_actuals.csv", payload, "text/csv")})
            assert response.json()["matched_rows"] == 8400
        monitor = request("GET", prefix + "/monitor").json()
        assert monitor["matched_rows"] == 8400
        unrelated = pd.read_csv(io.BytesIO(payload)).head(1).copy()
        unrelated["store_id"] = "UNMATCHED_STORE"
        unrelated["item_id"] = "UNMATCHED_ITEM"
        request("POST", prefix + "/observations", 422,
                files={"file": ("unrelated.csv", unrelated.to_csv(index=False).encode(), "text/csv")})
        assert request("GET", prefix + "/monitor").json() == monitor
        after = hashlib.sha256(request("GET", prefix + "/download/forecasts").content).hexdigest()
        assert after == exported["forecasts"]
        report = dict(verified_at=datetime.now(timezone.utc).isoformat(), base_url=base_url,
                      dataset_id=ds["id"], run_id=run["id"], dataset_sha256=ds["sha256"],
                      check_count=len(checks), checks=checks, exports_sha256=exported,
                      actuals_rows=monitor["matched_rows"], actuals_mae=monitor["mae"],
                      forecast_unchanged_after_actuals=True, summary=run["summary"])
        Path(output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"report": output, "checks": len(checks), "run_id": run["id"], "status": "passed"}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8765")
    parser.add_argument("--output", default=str(ROOT / "reports/http-local.json"))
    parser.add_argument("--train", action="store_true")
    args = parser.parse_args()
    verify(args.url, args.output, args.train)
