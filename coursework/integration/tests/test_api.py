"""REST API tests (FastAPI TestClient + SQLite copy of the canonical DB)."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from common.models import Prediction


def test_health_and_models(client):
    r = client.get("/health")
    assert r.status_code == 200
    h = r.json()
    assert h["status"] == "ok" and h["database"] == "up"
    assert h["models_loaded"] == 2
    assert h["measurements_in_db"] == 1974

    r = client.get("/models")
    assert r.status_code == 200
    data = r.json()
    assert data["default_model_ids"] == ["with_lags_CNN-P", "with_lags_CNN-M"]
    ids = {m["model_id"] for m in data["models"]}
    assert ids == {"with_lags_CNN-P", "with_lags_CNN-M"}
    cnn_p = next(m for m in data["models"] if m["model_id"] == "with_lags_CNN-P")
    assert cnn_p["targets"] == ["P"] and cnn_p["window"] == 6 and cnn_p["n_features"] == 15
    assert cnn_p["n_models"] == 10 and cnn_p["artifact_size_kb"] > 200
    cnn_m = next(m for m in data["models"] if m["model_id"] == "with_lags_CNN-M")
    assert cnn_m["targets"] == ["M"] and cnn_m["n_features"] == 18 and cnn_m["n_models"] == 10
    research = {m["target"]: m for m in cnn_p["reference_metrics"]}
    assert research["P"]["source"] == "final_test.csv"
    assert abs(research["P"]["r2"] - 0.7391) < 2e-3 and abs(research["P"]["mae"] - 1.3236) < 2e-3


def test_predict_single_point(client):
    r = client.post("/predict", json={"well_id": "78929GB", "depth_m": 5266})
    assert r.status_code == 200
    body = r.json()
    assert body["well_id"] == "78929GB" and body["depth_m"] == 5266.0 and body["horizon_m"] == 1
    by_target = {p["target"]: p for p in body["predictions"]}
    assert set(by_target) == {"P", "M"}
    assert by_target["P"]["unit"] == "atm" and by_target["M"]["unit"] == "kN*m"
    assert 260 < by_target["P"]["value"] < 275
    assert 15 < by_target["M"]["value"] < 23
    assert body["total_latency_ms"] > 0


def test_predict_errors(client):
    r = client.post("/predict", json={"well_id": "78929GB", "depth_m": 3438})
    assert r.status_code == 422 and "Need 6 points" in r.json()["detail"]

    r = client.post("/predict", json={"well_id": "78929GB", "depth_m": 9999})
    assert r.status_code == 404

    r = client.post("/predict", json={"well_id": "nope", "depth_m": 5266})
    assert r.status_code == 404

    r = client.post("/predict", json={"well_id": "78929GB", "depth_m": 5266, "model_ids": ["no_such_model"]})
    assert r.status_code == 400 and "Unknown model_id" in r.json()["detail"]


def test_predict_range_persists_and_scores(client, engine):
    r = client.post("/predict/range", json={
        "well_id": "78929GB", "from_depth_m": 5190, "to_depth_m": 5411, "persist": True,
    })
    assert r.status_code == 200
    body = r.json()
    assert body["depths_total"] == 222 and body["depths_predicted"] == 222
    assert body["depths_skipped"] == 0 and body["predictions_written"] == 444
    metrics = {(m["model_id"], m["target"]): m for m in body["metrics"]}
    p = metrics[("with_lags_CNN-P", "P")]
    m = metrics[("with_lags_CNN-M", "M")]
    # Tuned 10-seed ensembles (retrained from champion configs) on 222 test points
    assert p["n"] == 222 and abs(p["mae"] - 1.3256) < 3e-2 and abs(p["r2"] - 0.7394) < 2e-2
    assert m["n"] == 222 and abs(m["mae"] - 0.2240) < 1e-2 and abs(m["r2"] - 0.6126) < 2e-2

    with Session(engine) as s:
        n = s.execute(select(func.count()).select_from(Prediction)).scalar()
        assert n == 444

    # Second run is idempotent (upsert by well, depth, model, target)
    r2 = client.post("/predict/range", json={
        "well_id": "78929GB", "from_depth_m": 5190, "to_depth_m": 5411, "persist": True,
    })
    assert r2.status_code == 200
    with Session(engine) as s:
        assert s.execute(select(func.count()).select_from(Prediction)).scalar() == 444
