"""Database access for the predictor service (SQLAlchemy, PostgreSQL or SQLite)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Sequence

import pandas as pd
from sqlalchemy import Engine, and_, select
from sqlalchemy.orm import Session

from common.db import upsert
from common.models import Measurement, ModelMetric, ModelRegistry, Prediction, Well

MEASUREMENT_FIELDS = [
    "well_id", "depth_m", "pressure_atm", "torque_knm",
    "rop_mh", "dmk_min_m", "mud_density_in_g_cm3", "mud_density_out_g_cm3",
    "temp_in_c", "temp_out_c",
    "methane_pct", "ethane_pct", "propane_pct", "butane_pct", "pentane_pct",
    "sum_hc_pct", "gas_total_pct",
    "argillite_pct", "siltstone_pct", "sandstone_pct", "dominant_rock",
    "quality_flag", "source",
]


class Repository:
    def __init__(self, engine: Engine):
        self.engine = engine

    # -- reads -------------------------------------------------------------
    def well_exists(self, well_id: str) -> bool:
        with Session(self.engine) as s:
            return s.get(Well, well_id) is not None

    def load_measurements(self, well_id: str, depth_max: float | None = None) -> pd.DataFrame:
        stmt = select(Measurement).where(Measurement.well_id == well_id)
        if depth_max is not None:
            stmt = stmt.where(Measurement.depth_m <= depth_max)
        stmt = stmt.order_by(Measurement.depth_m)
        with self.engine.connect() as conn:
            df = pd.read_sql(stmt, conn)
        if df.empty:
            return pd.DataFrame(columns=MEASUREMENT_FIELDS)
        # Keep only columns needed by feature building; database row ids are not needed.
        return df[[c for c in MEASUREMENT_FIELDS if c in df.columns]]

    def get_measurement(self, well_id: str, depth_m: float) -> dict[str, Any] | None:
        with Session(self.engine) as s:
            row = s.execute(
                select(Measurement).where(
                    and_(Measurement.well_id == well_id, Measurement.depth_m == depth_m)
                )
            ).scalar_one_or_none()
            if row is None:
                return None
            return {c.name: getattr(row, c.name) for c in Measurement.__table__.columns}

    def get_metrics(self, model: str | None = None) -> list[dict[str, Any]]:
        stmt = select(ModelMetric)
        if model:
            stmt = stmt.where(ModelMetric.model == model)
        stmt = stmt.order_by(ModelMetric.target, ModelMetric.model, ModelMetric.source)
        with Session(self.engine) as s:
            return [
                {c.name: getattr(r, c.name) for c in ModelMetric.__table__.columns}
                for r in s.execute(stmt).scalars().all()
            ]

    # -- writes ------------------------------------------------------------
    def register_models(self, models: Sequence[Any]) -> int:
        rows = []
        for m in models:
            rows.append({
                "model_id": m.model_id, "display_name": m.display_name, "task": m.task,
                "architecture": m.architecture, "scenario": m.scenario, "artifact": m.artifact,
                "version": "1.0", "description": m.description,
                "extra": {
                    "targets": m.targets, "features": m.features, "window": m.window,
                    "n_params": m.n_params, "n_models": m.n_models,
                    "artifact_size_kb": m.artifact_size_kb,
                },
                "is_active": True,
            })
        if not rows:
            return 0
        with self.engine.begin() as conn:
            return upsert(conn, ModelRegistry, rows, ["model_id"])

    def save_predictions(self, rows: Sequence[dict[str, Any]]) -> int:
        if not rows:
            return 0
        payload = []
        now = datetime.now(timezone.utc)
        for r in rows:
            payload.append({
                "well_id": r["well_id"], "depth_m": r["depth_m"], "model_id": r["model_id"],
                "target": r["target"], "predicted_value": r["predicted_value"], "unit": r["unit"],
                "horizon_m": r.get("horizon_m", 1), "latency_ms": r.get("latency_ms"),
                "request_id": r.get("request_id"), "created_at": now,
            })
        with self.engine.begin() as conn:
            upsert(conn, Prediction, payload,
                   ["well_id", "depth_m", "model_id", "target"],
                   ["predicted_value", "unit", "horizon_m", "latency_ms", "request_id", "created_at"])
        return len(payload)
