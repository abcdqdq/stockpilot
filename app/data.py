from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
from .config import RUNTIME
from . import store

REQUIRED = {"date", "store_id", "item_id", "sales"}


def validate_frame(frame):
    """Strict daily schema: a missing observation is never silently a zero."""
    errors, warnings = [], []
    missing = REQUIRED - set(frame.columns)
    if missing:
        return None, {"valid": False, "errors": ["Missing columns: " + ", ".join(sorted(missing))], "warnings": []}
    df = frame.copy()
    if len(df) > 3_000_000 or len(df) == 0:
        errors.append("Data must contain between 1 and 3,000,000 rows.")
    dates = pd.to_datetime(df["date"], errors="coerce", utc=True)
    if dates.isna().any():
        errors.append("date contains invalid dates.")
    if (dates.dropna() != dates.dropna().dt.normalize()).any():
        errors.append("date must be daily, without intraday timestamps.")
    df["date"] = dates.dt.tz_localize(None).dt.normalize()
    for col in ("store_id", "item_id"):
        if df[col].isna().any():
            errors.append(col + " must not be missing.")
        df[col] = df[col].fillna("").astype(str).str.strip()
        if (df[col].str.len().eq(0) | df[col].str.len().gt(100) | df[col].str.contains(r"[|\r\n]", regex=True)).any():
            errors.append(col + " must not be empty, too long, or contain pipes or line breaks.")
    df["sales"] = pd.to_numeric(df["sales"], errors="coerce")
    if (~np.isfinite(df["sales"]) | (df["sales"] < 0)).any():
        errors.append("sales must be finite and nonnegative. Resolve returns and missing values first.")
    if df.duplicated(["date", "store_id", "item_id"]).any():
        errors.append("Duplicate date-store-item records. Apply an explicit aggregation rule first.")
    if errors:
        return None, {"valid": False, "errors": errors, "warnings": warnings}
    df["series_id"] = df["store_id"] + "|" + df["item_id"]
    if df["series_id"].nunique() > 2000:
        errors.append("This version accepts at most 2,000 item-store series.")
    df["category"] = df.get("category", pd.Series("OTHER", index=df.index)).fillna("OTHER").astype(str)
    raw_price = df.get("price", pd.Series(np.nan, index=df.index))
    missing_price = raw_price.isna() | raw_price.astype(str).str.strip().eq("")
    df["price"] = pd.to_numeric(raw_price, errors="coerce")
    malformed_price = ~missing_price & df["price"].isna()
    if (malformed_price | (df["price"].notna() & (~np.isfinite(df["price"]) | (df["price"] < 0)))).any():
        errors.append("price must be finite and nonnegative, or empty.")
    stats = df.groupby("series_id")["date"].agg(["min", "max", "count"])
    gaps = ((stats["max"] - stats["min"]).dt.days + 1 - stats["count"]).clip(lower=0)
    if gaps.sum():
        errors.append(f"Internal gaps: {int(gaps.sum())} dates. Missing records must not be treated as zero sales.")
    if stats["max"].nunique() > 1:
        errors.append("All series must share the same final observation date.")
    if df.groupby("series_id")["category"].nunique().max() > 1:
        errors.append("category must be consistent within an item-store series.")
    if df["price"].isna().any():
        warnings.append("Some prices are missing. Only past prices are used, with a missing-price indicator when unavailable.")
    if stats["min"].nunique() > 1:
        warnings.append("Series start dates differ. Training uses their shared date range.")
    common_days = int((stats["max"].min() - stats["min"].max()).days + 1)
    if common_days < 365:
        warnings.append("Shared history is shorter than 365 days. Full training and held-out evaluation are unavailable.")
    report = {
        "valid": not errors, "errors": errors, "warnings": warnings,
        "rows": int(len(df)), "series": int(len(stats)), "stores": int(df["store_id"].nunique()),
        "items": int(df["item_id"].nunique()), "start": df["date"].min().strftime("%Y-%m-%d"),
        "end": df["date"].max().strftime("%Y-%m-%d"), "common_days": common_days,
        "zero_share": float(df["sales"].eq(0).mean()), "missing_dates": int(gaps.sum()),
        "missing_price_share": float(df["price"].isna().mean()),
        "total_units": float(df["sales"].sum()),
    }
    return (None if errors else df.sort_values(["series_id", "date"]).reset_index(drop=True)), report


def register_dataset(frame, name, source):
    df, quality = validate_frame(frame)
    if df is None:
        raise ValueError(json.dumps(quality, ensure_ascii=False))
    dataset_id = store.uid("ds")
    path = RUNTIME / "datasets" / (dataset_id + ".parquet")
    df.to_parquet(path, index=False)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return store.put("dataset", dict(id=dataset_id, name=name, source=source, quality=quality, sha256=digest, created_at=store.now()))


def load_dataset(dataset_id):
    record = store.get(dataset_id)
    if not record or "quality" not in record:
        raise ValueError("Dataset not found.")
    return pd.read_parquet(RUNTIME / "datasets" / (record["id"] + ".parquet"))


def panel(df):
    start = df.groupby("series_id")["date"].min().max()
    dates = pd.date_range(start, df["date"].max(), freq="D")
    meta = df.drop_duplicates("series_id").set_index("series_id")[["store_id", "item_id", "category"]].sort_index()
    y = df.pivot(index="series_id", columns="date", values="sales").reindex(index=meta.index, columns=dates).to_numpy(dtype=np.float32)
    prices = df.pivot(index="series_id", columns="date", values="price").reindex(index=meta.index, columns=dates).ffill(axis=1).to_numpy(dtype=np.float32)
    if np.isnan(y).any():
        raise ValueError("Sales are missing within the shared date range.")
    return y, prices, dates, meta
