import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from app.data import validate_frame, panel, register_dataset
from app.model import features, training_arrays, fit_models, predict, predict_cumulative, baselines
from app.metrics import calibration_adjustment, metrics
from app.inventory import simulate
from app.main import app


def frame(n=120, series=2):
    dates = pd.date_range("2023-01-01", periods=n)
    return pd.DataFrame([{"date": d, "store_id": "S1", "item_id": str(i), "sales": (j + i) % 7, "price": 5 + i}
                         for i in range(series) for j, d in enumerate(dates)])


def test_missing_is_not_zero():
    df = frame()
    _, quality = validate_frame(df.drop(index=12))
    assert not quality["valid"]
    assert quality["missing_dates"] == 1
    normalized, quality = validate_frame(df)
    assert quality["valid"] and (normalized.sales == 0).any()


@pytest.mark.parametrize("bad", [-1, float("nan"), float("inf")])
def test_invalid_sales_rejected(bad):
    df = frame()
    df.loc[0, "sales"] = bad
    assert validate_frame(df)[0] is None


@pytest.mark.parametrize("price", ["not-a-price", float("inf"), float("-inf"), -0.1])
def test_nonempty_invalid_price_rejected(price):
    df = frame()
    df["price"] = df["price"].astype(object)
    df.loc[0, "price"] = price
    normalized, quality = validate_frame(df)
    assert normalized is None
    assert "price must be finite and nonnegative, or empty." in quality["errors"]


@pytest.mark.parametrize("price, expected", [(None, None), (float("nan"), None), ("", None), ("   ", None), (0, 0), ("12.5", 12.5)])
def test_optional_missing_and_numeric_price_accepted(price, expected):
    df = frame()
    df["price"] = df["price"].astype(object)
    df.loc[0, "price"] = price
    normalized, quality = validate_frame(df)
    assert quality["valid"] and normalized is not None
    if expected is None:
        assert pd.isna(normalized.price.iloc[0])
        assert quality["missing_price_share"] == 1 / len(df)
    else:
        assert normalized.price.iloc[0] == expected


def test_duplicate_rejected():
    df = frame()
    assert validate_frame(pd.concat([df, df.iloc[:1]]))[0] is None


def test_future_sales_and_prices_cannot_change_features_or_training():
    df, _ = validate_frame(frame(160))
    y, p, d, meta = panel(df)
    origin = 110
    old = features(y, p, d, meta, origin, range(1, 29))
    old_x, old_y = training_arrays(y, p, d, meta, origin, range(1, 29))
    y[:, origin:] = 999999
    p[:, origin:] = 888888
    np.testing.assert_array_equal(features(y, p, d, meta, origin, range(1, 29)), old)
    new_x, new_y = training_arrays(y, p, d, meta, origin, range(1, 29))
    np.testing.assert_array_equal(new_x, old_x)
    np.testing.assert_array_equal(new_y, old_y)


def test_periodic_baseline_exact():
    df, _ = validate_frame(frame(100))
    y, p, d, meta = panel(df)
    a, b = baselines(y, 70)
    np.testing.assert_allclose(a, y[:, 70:98])
    np.testing.assert_allclose(b, y[:, 70:98])


def test_quantiles_and_cumulative_order():
    df, _ = validate_frame(frame(150))
    y, p, d, meta = panel(df)
    models = fit_models(y, p, d, meta, 120, cumulative=True, trees=10)
    lo, med, hi = predict_cumulative(models, y, p, d, meta, 120, range(1, 29))
    assert (lo >= 0).all() and (lo <= med).all() and (med <= hi).all()
    assert (np.diff(med, axis=1) >= 0).all()


def test_calibration_expands_only_and_empty_is_identity():
    groups = np.array(["fast"] * 5 + ["steady"] * 5)
    assert np.all(calibration_adjustment([], groups, True) == 0)
    previous = [{"lower": np.zeros((10, 28)), "upper": np.ones((10, 28)), "actual": np.full((10, 28), 4.0)}]
    np.testing.assert_allclose(calibration_adjustment(previous, groups, True), 3)


def test_metrics_zero_scale_not_infinite():
    result = metrics(np.zeros((2, 28)), np.zeros((2, 28)), np.zeros((2, 100)), np.zeros((2, 28)), np.ones((2, 28)))
    assert result["rmsse"] is None and result["rmsse_defined_series"] == 0
    assert result["coverage"] == 1 and result["mae"] == 0


def test_inventory_arrives_exactly_on_due_day():
    result = simulate([5, 5, 5], [15, 15, 15], initial_stock=0, lead_time=2, review_period=7)
    assert [r["arrived"] for r in result["records"]] == [0, 0, 15]
    assert result["summary"]["lost_units"] == 10
    assert result["summary"]["ending_inventory"] == 10


def test_inventory_tracks_intransit_to_avoid_duplicate_order():
    result = simulate([0, 0, 0], [10, 10, 10], initial_stock=0, lead_time=7, review_period=1)
    assert [r["ordered"] for r in result["records"]] == [10, 0, 0]
    assert result["summary"]["ending_in_transit"] == 10


def test_zero_lead_time_order_serves_today():
    result = simulate([5], [10], initial_stock=0, lead_time=0)
    assert result["summary"]["lost_units"] == 0 and result["summary"]["ending_inventory"] == 5


def test_api_import_and_invalid_data_and_download_whitelist():
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        response = client.post("/api/datasets/import", files={"file": ("sample.csv", frame().to_csv(index=False).encode(), "text/csv")})
        assert response.status_code == 200
        ds = response.json()
        assert ds["quality"]["rows"] == 240
        assert client.get("/api/datasets/" + ds["id"] + "/overview").status_code == 200
        assert client.post("/api/runs", json={"dataset_id": ds["id"]}).status_code == 422
        assert client.post("/api/datasets/import", files={"file": ("bad.csv", b"x,y\n1,2")}).status_code == 422
        assert client.get("/api/runs/unknown/download/secret").status_code == 404
        assert client.post("/api/runs", json={"dataset_id": ds["id"]}, headers={"Origin": "https://untrusted.example"}).status_code == 403


def make_test_run():
    from app.pipeline import new_run, run_pipeline
    from app.config import RUNTIME
    df = frame(365, 3)
    ds = register_dataset(df, "Synthetic unit-test fixture", {"type": "synthetic_test"})
    run = run_pipeline(new_run(ds["id"], trees=8)["id"])
    return df, run, RUNTIME / "runs" / run["id"]


def test_background_training_survives_application_lifespan_restart():
    import time
    ds = register_dataset(frame(365, 2), "Background training fixture", {"type": "synthetic_test"})
    for _ in range(2):
        with TestClient(app) as client:
            response = client.post("/api/runs", json={"dataset_id": ds["id"], "trees": 40})
            assert response.status_code == 202
            run_id = response.json()["id"]
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                status = client.get("/api/runs/" + run_id).json()
                if status["status"] in ("complete", "failed"):
                    break
                time.sleep(0.05)
            assert status["status"] == "complete", status


def test_pipeline_persists_real_evaluation_and_production_boundary():
    df, run, folder = make_test_run()
    assert run["status"] == "complete"
    fc = pd.read_parquet(folder / "forecasts.parquet")
    bt = pd.read_parquet(folder / "backtest.parquet")
    assert fc.date.min() > df.date.max()
    assert bt.date.max() == df.date.max()
    assert bt[bt.phase == "test"].date.nunique() == 28
    assert len(run["summary"]["evaluations"]) == 5
    # Daily test predictions never get overwritten by the production refit.
    assert (folder / "test_daily_50.txt").exists() and (folder / "production_daily_50.txt").exists()


def test_api_forecasts_inventory_exports_and_monitoring():
    df, run, folder = make_test_run()
    fc = pd.read_parquet(folder / "forecasts.parquet")
    # Exercise forecast exports, inventory validation, and genuinely matched monitoring.
    with TestClient(app) as client:
        assert client.get("/api/runs/" + run["id"] + "/forecast", params={"series_id": "S1|0"}).status_code == 200
        assert client.get("/api/runs/" + run["id"] + "/download/csv").status_code == 200
        assert client.get("/api/runs/" + run["id"] + "/download/registry.db").status_code == 404
        assert client.post("/api/runs/" + run["id"] + "/inventory", json={"series_id": "S1|0", "lead_time": 21, "review_period": 14}).status_code == 422
        obs = pd.DataFrame({"date": [fc.date.min()], "store_id": ["S1"], "item_id": ["0"], "sales": [2]})
        response = client.post("/api/runs/" + run["id"] + "/observations", files={"file": ("actual.csv", obs.to_csv(index=False).encode())})
        assert response.status_code == 200 and response.json()["matched_rows"] == 1
        assert client.get("/api/runs/" + run["id"] + "/monitor").json()["matched_rows"] == 1


def test_observations_reject_unmatched_upload_and_upsert_only_forecast_keys():
    _, run, folder = make_test_run()
    forecast_bytes = (folder / "forecasts.parquet").read_bytes()
    forecast = pd.read_parquet(folder / "forecasts.parquet")
    date = forecast.date.min()
    path = folder / "observations.parquet"
    provenance = folder / "observation_provenance.json"

    with TestClient(app) as client:
        def upload(rows):
            frame = pd.DataFrame(rows, columns=["date", "store_id", "item_id", "sales"])
            return client.post("/api/runs/" + run["id"] + "/observations",
                               files={"file": ("actuals.csv", frame.to_csv(index=False).encode(), "text/csv")})

        first = upload([(date, "S1", "0", 2)])
        assert first.status_code == 200
        assert first.json()["new_matched_rows"] == 1
        previous_bytes, previous_provenance = path.read_bytes(), provenance.read_bytes()

        # Existing matched observations must not make an unrelated upload succeed.
        unrelated = upload([(date, "OTHER", "UNKNOWN", 5)])
        assert unrelated.status_code == 422
        assert unrelated.json()["detail"] == "No records match the 28-day forecast issued by this model."
        assert path.read_bytes() == previous_bytes
        assert provenance.read_bytes() == previous_provenance

        mixed = [(date, "S1", "0", 7), (date, "S1", "1", 3), (date, "OTHER", "UNKNOWN", 5)]
        accepted = upload(mixed)
        assert accepted.status_code == 200
        assert accepted.json() == {"matched_rows": 2, "matched_input_rows": 2,
                                   "new_matched_rows": 1, "updated_rows": 1,
                                   "ignored_rows": 1, "run_id": run["id"]}
        saved = pd.read_parquet(path).sort_values("series_id").reset_index(drop=True)
        assert saved.series_id.tolist() == ["S1|0", "S1|1"]
        assert saved.actual.tolist() == [7, 3]

        repeated = upload(mixed)
        assert repeated.status_code == 200
        assert repeated.json()["matched_rows"] == 2
        assert repeated.json()["new_matched_rows"] == 0
        assert repeated.json()["updated_rows"] == 2
        assert repeated.json()["ignored_rows"] == 1
        pd.testing.assert_frame_equal(pd.read_parquet(path).sort_values("series_id").reset_index(drop=True), saved)
        assert client.get("/api/runs/" + run["id"] + "/monitor").json()["matched_rows"] == 2
        assert (folder / "forecasts.parquet").read_bytes() == forecast_bytes
