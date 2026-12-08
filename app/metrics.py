import numpy as np


def metrics(actual, point, train, lower=None, upper=None):
    actual, point = np.asarray(actual), np.asarray(point)
    mae = np.abs(actual - point).mean()
    # RMSSE: first differences after first nonzero, per series; undefined scales excluded.
    scales = []
    for series in train:
        nz = np.flatnonzero(series)
        x = series[nz[0]:] if len(nz) else series
        scales.append(np.mean(np.diff(x) ** 2) if len(x) > 1 else 0.0)
    scales = np.asarray(scales)
    good = scales > 0
    rmsse = np.sqrt(((actual - point) ** 2).mean(axis=1)[good] / scales[good]).mean() if good.any() else None
    result = {"mae": float(mae), "rmsse": float(rmsse) if rmsse is not None else None, "rmsse_defined_series": int(good.sum()), "bias": float((point - actual).mean()), "n": int(actual.size)}
    if lower is not None:
        width = upper - lower
        result.update(coverage=float(((actual >= lower) & (actual <= upper)).mean()), width=float(width.mean()))
        loss = []
        for q, pred in ((0.1, lower), (0.5, point), (0.9, upper)):
            error = actual - pred
            loss.append(np.maximum(q * error, (q - 1) * error).mean())
        result["pinball"] = float(np.mean(loss))
        score = width + 10 * (lower - actual) * (actual < lower) + 10 * (actual - upper) * (actual > upper)
        result["interval_score"] = float(score.mean())
    return result


def demand_groups(train):
    zero = (train[:, -180:] == 0).mean(axis=1)
    avg = train[:, -180:].mean(axis=1)
    return np.where(zero >= 0.5, "intermittent", np.where(avg >= 5, "fast", "steady"))


def calibration_adjustment(past, groups, groupwise):
    """Conservative 80% CQR expansion from strictly earlier completed forecast blocks.

    Scores pooled across series/time are dependent; this is an empirical adjustment,
    not a claim of exchangeable-data finite-sample coverage.
    """
    n = len(groups)
    if not past:
        return np.zeros((n, 1), dtype=float)
    scores = np.concatenate([np.maximum(p["lower"] - p["actual"], p["actual"] - p["upper"]) for p in past], axis=1)
    # No shrinking: preserve useful uncalibrated intervals for count data.
    global_q = max(0.0, float(np.quantile(scores, 0.8, method="higher")))
    out = np.full(n, global_q)
    if groupwise:
        for group in np.unique(groups):
            mask = groups == group
            if mask.sum() >= 5:
                out[mask] = max(0.0, float(np.quantile(scores[mask], 0.8, method="higher")))
    return out[:, None]
