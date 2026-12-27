"""Tests for the dashboard BFF endpoints (/api/*)."""
from __future__ import annotations


def _ensure_predictions(client):
    r = client.post("/predict/range", json={
        "well_id": "78929GB", "from_depth_m": 5190, "to_depth_m": 5411, "persist": True,
    })
    assert r.status_code == 200


def test_overview_and_series(client):
    _ensure_predictions(client)
    r = client.get("/api/overview", params={"well_id": "78929GB", "from_depth": 5190, "to_depth": 5411})
    assert r.status_code == 200
    data = r.json()
    assert data["well"]["well_id"] == "78929GB"
    assert data["kpis"]["measurements_total"] == 1974
    assert data["kpis"]["measurements_in_range"] == 222
    assert data["kpis"]["predictions_in_range"] == 444
    live = {(m["model_id"], m["target"]): m for m in data["live_metrics"]}
    p = live[("with_lags_CNN-P", "P")]
    m = live[("with_lags_CNN-M", "M")]
    assert abs(p["mae"] - 1.3256) < 3e-2 and abs(p["r2"] - 0.7394) < 2e-2
    assert abs(m["mae"] - 0.2240) < 1e-2 and abs(m["r2"] - 0.6126) < 2e-2
    # R² приращения по методике DrillingMonitorApi: около 0.26 для P и 0.66 для M
    assert abs(p["delta_r2"] - 0.262) < 0.03
    assert abs(m["delta_r2"] - 0.665) < 0.04
    assert len(data["research_metrics"]) == 18
    assert len(data["models"]) == 2

    r = client.get("/api/series", params={"well_id": "78929GB", "from_depth": 5190, "to_depth": 5411, "target": "M"})
    assert r.status_code == 200
    s = r.json()
    assert s["target"] == "M" and len(s["depths"]) == 222 and len(s["actual"]) == 222
    assert "with_lags_CNN-M" in s["predictions"]
    vals = s["predictions"]["with_lags_CNN-M"]["values"]
    assert len(vals) == 222 and vals[0] is not None
    assert len(s["rocks"]) == 222

    r = client.get("/api/series", params={"well_id": "78929GB", "from_depth": 4940, "to_depth": 5149, "target": "M"})
    assert r.status_code == 200
    s2 = r.json()
    assert s2["predictions"] == {} and len(s2["depths"]) == 210


def test_anomalies(client):
    _ensure_predictions(client)
    r = client.get("/api/anomalies", params={
        "well_id": "78929GB", "from_depth": 5190, "to_depth": 5411,
        "model_id": "with_lags_CNN-M", "torque_threshold": 0.5, "pressure_threshold": 3.0,
    })
    assert r.status_code == 200
    data = r.json()
    counts = data["counts"]
    assert counts["total"] == 222
    assert counts["deviation"] > 0
    assert counts["normal"] + counts["attention"] + counts["deviation"] == 222
    assert len(data["items"]) == 222
    assert all(item["model_id"] == "with_lags_CNN-M" for item in data["items"])
    # Сортировка по тяжести отклонения
    assert data["items"][0]["status"] == "deviation"

    r = client.get("/api/anomalies", params={
        "well_id": "78929GB", "from_depth": 5190, "to_depth": 5411,
        "model_id": "with_lags_CNN-M", "torque_threshold": 0.5, "pressure_threshold": 3.0,
        "only_anomalies": True,
    })
    d2 = r.json()
    assert d2["total_returned"] == counts["deviation"] + counts["attention"]
    assert all(i["status"] != "normal" for i in d2["items"])


def test_model_metrics_and_measurements(client):
    r = client.get("/api/model-metrics", params={"source": "final_test.csv"})
    assert r.status_code == 200
    data = r.json()
    assert data["count"] == 18
    cnn_m = next(m for m in data["metrics"] if m["model"] == "CNN-M" and m["target"] == "M")
    assert abs(cnn_m["mae"] - 0.2238) < 2e-3 and abs(cnn_m["r2"] - 0.6079) < 2e-3

    r = client.get("/api/measurements", params={"well_id": "78929GB", "page_size": 5, "page": 2})
    assert r.status_code == 200
    m = r.json()
    assert m["total"] == 1974 and m["total_all"] == 1974 and len(m["items"]) == 5
    assert m["items"][0]["depth_m"] == 3443

    r = client.get("/api/measurements", params={"well_id": "78929GB", "rock": "Песчаник", "page_size": 5})
    assert r.status_code == 200
    assert r.json()["total"] == 1402

    r = client.get("/api/measurements", params={"well_id": "78929GB", "search": "5266"})
    assert r.status_code == 200
    hits = r.json()["items"]
    assert any(row["depth_m"] == 5266 for row in hits)

    r = client.get("/api/measurements", params={"well_id": "78929GB", "sort": "torque_knm", "order": "desc", "page_size": 3})
    assert r.status_code == 200
    vals = [row["torque_knm"] for row in r.json()["items"]]
    assert vals == sorted(vals, reverse=True)
