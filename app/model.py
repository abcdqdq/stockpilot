"""Direct multi-horizon gradient boosting with origin-safe features."""
from pathlib import Path
import numpy as np
import pandas as pd
import lightgbm as lgb
from .config import SEED

FEATURES = ["series", "store", "category", "horizon", "weekday", "month", "day_of_month",
            "weekend", "day_index", "last_sale", "mean_7", "mean_28", "mean_56",
            "std_28", "zero_56", "same_weekday_4w", "trend", "last_price", "price_missing"]
CATEGORICAL = ["series", "store", "category"]


def features(y, prices, dates, meta, origin, horizons):
    if origin < 56:
        raise ValueError("Features require at least 56 days of history.")
    horizons = np.asarray(horizons)
    n, h = len(y), len(horizons)
    past = y[:, :origin]
    future = dates[origin - 1] + pd.to_timedelta(horizons, unit="D")
    def repeat(a):
        return np.repeat(np.asarray(a), h)
    def tile(a):
        return np.tile(np.asarray(a), n)
    mean7, mean28 = past[:, -7:].mean(axis=1), past[:, -28:].mean(axis=1)
    # Most recent four observations of the target weekday, all strictly before origin.
    weekday_values = np.stack([past[:, origin - 7 + ((int(k) - 1) % 7) - 7 * np.arange(4)].mean(axis=1) for k in horizons], axis=1)
    price = prices[:, origin - 1]
    x = np.column_stack([
        repeat(np.arange(n)), repeat(pd.Categorical(meta.store_id).codes), repeat(pd.Categorical(meta.category).codes),
        tile(horizons), tile(future.dayofweek), tile(future.month), tile(future.day),
        tile(future.dayofweek >= 5), tile((future - dates[0]).days),
        repeat(past[:, -1]), repeat(mean7), repeat(mean28), repeat(past[:, -56:].mean(axis=1)),
        repeat(past[:, -28:].std(axis=1)), repeat((past[:, -56:] == 0).mean(axis=1)),
        weekday_values.reshape(-1), repeat((mean7 + 1) / (mean28 + 1)),
        repeat(np.nan_to_num(price, nan=0)), repeat(np.isnan(price))
    ]).astype(np.float32)
    return x


def training_arrays(y, prices, dates, meta, cutoff, horizons, cumulative=False, window=560, stride=14):
    xs, ys = [], []
    max_h = max(horizons)
    for origin in range(max(56, cutoff - window), cutoff - max_h + 1, stride):
        xs.append(features(y, prices, dates, meta, origin, horizons))
        if cumulative:
            target = np.stack([y[:, origin:origin + h].sum(axis=1) for h in horizons], axis=1)
        else:
            target = y[:, origin + np.asarray(horizons) - 1]
        ys.append(target.reshape(-1))
    if not xs:
        raise ValueError("Insufficient history for training windows.")
    return np.concatenate(xs), np.concatenate(ys)


def fit_models(y, prices, dates, meta, cutoff, cumulative=False, trees=90):
    horizons = list(range(1, 29))
    x, target = training_arrays(y, prices, dates, meta, cutoff, horizons, cumulative, stride=21)
    models = {}
    for q in (0.1, 0.5, 0.9):
        model = lgb.LGBMRegressor(objective="quantile", alpha=q, n_estimators=trees,
                                 learning_rate=0.065, num_leaves=23, max_depth=-1,
                                 min_child_samples=40, reg_lambda=1.0,
                                 n_jobs=2, random_state=SEED, verbosity=-1,
                                 deterministic=True, force_col_wise=True)
        model.fit(x, target, feature_name=FEATURES, categorical_feature=CATEGORICAL)
        models[q] = model.booster_
    return models


def predict(models, y, prices, dates, meta, origin, horizons):
    x = features(y, prices, dates, meta, origin, horizons)
    pred = np.stack([models[q].predict(x, num_threads=2).reshape(len(y), len(horizons)) for q in (0.1, 0.5, 0.9)])
    # Rearrangement resolves quantile crossing; count sales are nonnegative.
    pred = np.sort(np.maximum(pred, 0), axis=0)
    return pred[0], pred[1], pred[2]


def baselines(y, origin, horizon=28):
    offsets = np.arange(horizon) % 7
    naive = y[:, origin - 7 + offsets]
    means = np.stack([y[:, origin - 7 + k - 7 * np.arange(4)].mean(axis=1) for k in offsets], axis=1)
    return naive, means


def predict_cumulative(models, y, prices, dates, meta, origin, horizons):
    """Cumulative nonnegative counts cannot decrease when the horizon grows."""
    horizons = list(horizons)
    raw = predict(models, y, prices, dates, meta, origin, range(1, max(horizons) + 1))
    return tuple(np.maximum.accumulate(x, axis=1)[:, np.asarray(horizons) - 1] for x in raw)


def save_models(models, folder, prefix):
    Path(folder).mkdir(parents=True, exist_ok=True)
    for q, model in models.items():
        model.save_model(str(Path(folder) / f"{prefix}_{int(q * 100)}.txt"))


def load_models(folder, prefix):
    return {q: lgb.Booster(model_file=str(Path(folder) / f"{prefix}_{int(q * 100)}.txt")) for q in (0.1, 0.5, 0.9)}
