"""Worker (MQTT -> DB -> RabbitMQ) and consumer (request -> predictions) tests."""
from __future__ import annotations

import json

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from common.models import Measurement, Prediction
from worker import ingest_message


class FakePublisher:
    def __init__(self):
        self.messages: list[dict] = []

    def publish(self, payload: dict) -> None:
        self.messages.append(payload)


def _payload(depth: float = 5360) -> dict:
    return {
        "well_id": "78929GB", "depth_m": depth, "pressure_atm": 261.4, "torque_knm": 22.54,
        "rop_mh": 39.4, "dmk_min_m": 1.52, "mud_density_in_g_cm3": 1.37, "temp_out_c": 43.7,
        "methane_pct": 0.09, "ethane_pct": 0.03, "argillite_pct": 5.0,
        "dominant_rock": "Песчаник", "source": "test",
    }


def test_worker_ingests_and_enqueues(engine):
    pub = FakePublisher()
    req = ingest_message(engine, pub, _payload(), well_exists=True)
    assert req["well_id"] == "78929GB" and req["depth_m"] == 5360.0 and req["request_id"]
    assert len(pub.messages) == 1 and pub.messages[0]["depth_m"] == 5360.0
    with Session(engine) as s:
        m = s.get(Measurement, ("78929GB", 5360.0))
        assert m is not None and m.quality_flag == "stream" and m.source == "test"
        assert abs(m.pressure_atm - 261.4) < 1e-9
    # replay is idempotent: no duplicate row, second request still enqueued
    ingest_message(engine, pub, _payload(), well_exists=True)
    with Session(engine) as s:
        n = s.execute(select(func.count()).select_from(Measurement)
                      .where(Measurement.depth_m == 5360.0)).scalar()
        assert n == 1
    assert len(pub.messages) == 2


def test_worker_rejects_invalid_messages(engine):
    pub = FakePublisher()
    bad = _payload()
    bad["pressure_atm"] = -5
    with pytest.raises(ValidationError):
        ingest_message(engine, pub, bad, well_exists=True)
    bad2 = _payload()
    bad2["depth_m"] = 5360.5
    with pytest.raises(ValidationError):
        ingest_message(engine, pub, bad2, well_exists=True)
    with pytest.raises(ValueError):
        ingest_message(engine, pub, _payload(), well_exists=False)
    assert pub.messages == []


def test_consumer_message_creates_predictions(engine):
    from app.consumer import process_message
    from app.model import ModelRegistry
    from app.repository import Repository
    from app.service import ForecastService
    from conftest import MODELS_DIR

    registry = ModelRegistry.from_dir(MODELS_DIR)
    repo = Repository(engine)
    repo.register_models(list(registry.models.values()))
    service = ForecastService(repo, registry, ["with_lags_CNN-P", "with_lags_CNN-M"])
    result = process_message(service, json.dumps({"well_id": "78929GB", "depth_m": 5266,
                                                  "request_id": "test-req"}).encode())
    assert result["status"] == "ok"
    by_model_target = {(p["model_id"], p["target"]): p["value"] for p in result["predictions"]}
    assert by_model_target[("with_lags_CNN-P", "P")] > 200
    assert by_model_target[("with_lags_CNN-M", "M")] > 10
    with Session(engine) as s:
        n = s.execute(select(func.count()).select_from(Prediction)
                      .where(Prediction.request_id == "test-req")).scalar()
        assert n == 2
