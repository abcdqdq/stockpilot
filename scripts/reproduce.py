import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import store
from app.pipeline import new_run, run_pipeline

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset")
    parser.add_argument("--trees", type=int, default=90)
    args = parser.parse_args()
    datasets = store.listing("dataset")
    dataset = args.dataset or (datasets[0]["id"] if datasets else None)
    if not dataset:
        raise SystemExit("Run scripts/prepare_m5.py or import a dataset first.")
    run = new_run(dataset, args.trees)
    print("Run: " + run["id"], flush=True)
    print(json.dumps(run_pipeline(run["id"]), ensure_ascii=False, indent=2), flush=True)
