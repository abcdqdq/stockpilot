"""Download the public Nixtla M5 mirror and deterministically select a manageable panel."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import urllib.request
import zipfile
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import ROOT
from app.data import register_dataset

URL = "https://github.com/Nixtla/m5-forecasts/raw/main/datasets/m5.zip"


def prepare(series_count=120, days=1000):
    raw = ROOT / "data" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    archive = raw / "m5.zip"
    if not archive.exists():
        print("Downloading M5 from the mirror used by Nixtla/datasetsforecast...", flush=True)
        partial = archive.with_suffix(".part")
        urllib.request.urlretrieve(URL, partial)
        partial.replace(archive)
    with zipfile.ZipFile(archive) as z:
        cal = pd.read_csv(z.open("calendar.csv"))
        if "d" not in cal:
            cal["d"] = ["d_" + str(i + 1) for i in range(len(cal))]
        candidates = []
        for chunk in pd.read_csv(z.open("sales_train_evaluation.csv"), chunksize=2000):
            candidates.append(chunk[chunk["store_id"].isin(["CA_1", "TX_1"])])
        wide = pd.concat(candidates, ignore_index=True).sort_values(["cat_id", "item_id", "store_id"])
        # Identifier-only systematic sample: no validation/test outcomes used in selection.
        indices = np.linspace(0, len(wide) - 1, min(series_count, len(wide)), dtype=int)
        wide = wide.iloc[indices]
        day_cols = sorted([x for x in wide if x.startswith("d_")], key=lambda x: int(x[2:]))[-days:]
        long = wide.melt(id_vars=["item_id", "store_id", "cat_id"], value_vars=day_cols, var_name="d", value_name="sales")
        long = long.merge(cal[["d", "date", "wm_yr_wk"]], on="d", validate="many_to_one")
        keys = set(zip(wide["store_id"], wide["item_id"]))
        price_parts = []
        for chunk in pd.read_csv(z.open("sell_prices.csv"), chunksize=200000):
            mask = [(s, i) in keys for s, i in zip(chunk.store_id, chunk.item_id)]
            price_parts.append(chunk[mask])
        prices = pd.concat(price_parts, ignore_index=True)
        long = long.merge(prices, on=["store_id", "item_id", "wm_yr_wk"], how="left", validate="many_to_one")
        long = long.rename(columns={"cat_id": "category", "sell_price": "price"})
        long = long[["date", "store_id", "item_id", "category", "sales", "price"]]
    source = dict(type="real", name="M5 / Walmart", url=URL,
                  original="https://www.kaggle.com/competitions/m5-forecasting-accuracy",
                  mirror_documentation="https://github.com/Nixtla/datasetsforecast/blob/main/datasetsforecast/m5.py",
                  archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
                  sampling="CA_1/TX_1; evenly spaced sorted category/item/store identifiers; no outcome selection",
                  license="M5 competition rules apply. Raw source data excluded from source distribution.",
                  note="Observed unit sales, not uncensored demand; stock/lead-time/cost inputs are simulation assumptions.")
    result = register_dataset(long, f"M5 · {len(wide)} item-store series", source)
    examples = ROOT / "data"
    long[long["item_id"].eq(long.iloc[0]["item_id"])].tail(400).to_csv(examples / "sample_upload.csv", index=False)
    (ROOT / "runtime" / "demo_dataset.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--series", type=int, default=120)
    parser.add_argument("--days", type=int, default=1000)
    args = parser.parse_args()
    prepare(args.series, args.days)
