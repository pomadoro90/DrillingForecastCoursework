"""Forecast application service shared by the REST API and the RabbitMQ consumer."""
from __future__ import annotations

import time
import uuid
from typing import Any, Iterable

import numpy as np
import pandas as pd

from .features import (
    InsufficientHistoryError,
    block_start_for_depth,
    build_window,
)
from .model import LoadedModel, ModelRegistry, target_unit
from .repository import Repository


class MeasurementNotFoundError(LookupError):
    pass


class UnknownModelError(KeyError):
    pass


def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    err = y_pred - y_true
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    ss_res = float(np.sum(err ** 2))
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    return {"mae": round(mae, 4), "rmse": round(rmse, 4), "r2": round(r2, 4)}


class ForecastService:
    def __init__(self, repo: Repository, registry: ModelRegistry,
                 default_model_ids: Iterable[str]):
        self.repo = repo
        self.registry = registry
        self.default_model_ids = list(default_model_ids)

    # -- helpers -----------------------------------------------------------
    def _resolve_models(self, model_ids: list[str] | None) -> list[LoadedModel]:
        ids = list(model_ids) if model_ids else list(self.default_model_ids)
        if not ids:
            raise UnknownModelError("No models configured")
        out = []
        for mid in ids:
            try:
                out.append(self.registry.get(mid))
            except KeyError as exc:
                raise UnknownModelError(str(exc)) from exc
        return out

    def _predict_with(
        self,
        well_id: str,
        depth_m: float,
        models: list[LoadedModel],
        all_df: pd.DataFrame,
        request_id: str | None,
        persist: bool,
    ) -> tuple[list[dict[str, Any]], float]:
        """Compute predictions at one existing depth; returns (rows, total_latency_ms)."""
        block_start = block_start_for_depth(depth_m)
        history = all_df[(all_df["depth_m"] >= block_start) & (all_df["depth_m"] <= depth_m)]
        if history.empty or abs(float(history["depth_m"].iloc[-1]) - depth_m) > 1e-9:
            raise MeasurementNotFoundError(f"No measurement at depth {depth_m} m")

        rows: list[dict[str, Any]] = []
        total_ms = 0.0
        for model in models:
            t0 = time.perf_counter()
            x = build_window(history, all_df, model.features, model.x_mean, model.x_std, model.window)
            values = model.predict_scaled_window(x)
            latency_ms = (time.perf_counter() - t0) * 1000.0
            total_ms += latency_ms
            for target, value in values.items():
                rows.append({
                    "well_id": well_id, "depth_m": float(depth_m), "model_id": model.model_id,
                    "display_name": model.display_name, "target": target,
                    "predicted_value": float(value), "unit": target_unit(target),
                    "latency_ms": round(latency_ms, 3), "request_id": request_id,
                    "horizon_m": 1,
                })
        if persist:
            self.repo.save_predictions(rows)
        return rows, total_ms

    # -- public API --------------------------------------------------------
    def predict(self, well_id: str, depth_m: float, model_ids: list[str] | None = None,
                request_id: str | None = None, persist: bool = True) -> dict[str, Any]:
        request_id = request_id or uuid.uuid4().hex[:16]
        models = self._resolve_models(model_ids)
        if not self.repo.well_exists(well_id):
            raise MeasurementNotFoundError(f"Unknown well_id: {well_id}")
        if self.repo.get_measurement(well_id, depth_m) is None:
            raise MeasurementNotFoundError(f"No measurement for well {well_id} at depth {depth_m} m")
        all_df = self.repo.load_measurements(well_id)
        rows, total_ms = self._predict_with(well_id, depth_m, models, all_df, request_id, persist)
        items = [{
            "model_id": r["model_id"], "display_name": r["display_name"], "target": r["target"],
            "value": round(r["predicted_value"], 4), "unit": r["unit"], "latency_ms": r["latency_ms"],
        } for r in rows]
        return {
            "well_id": well_id, "depth_m": float(depth_m), "horizon_m": 1,
            "request_id": request_id, "predictions": items,
            "total_latency_ms": round(total_ms, 3),
        }

    def predict_range(self, well_id: str, from_depth_m: float, to_depth_m: float,
                      model_ids: list[str] | None = None, request_id: str | None = None,
                      persist: bool = True) -> dict[str, Any]:
        request_id = request_id or uuid.uuid4().hex[:16]
        t_start = time.perf_counter()
        models = self._resolve_models(model_ids)
        if not self.repo.well_exists(well_id):
            raise MeasurementNotFoundError(f"Unknown well_id: {well_id}")
        all_df = self.repo.load_measurements(well_id)
        in_range = all_df[(all_df["depth_m"] >= from_depth_m) & (all_df["depth_m"] <= to_depth_m)]
        depths = in_range["depth_m"].astype(float).tolist()
        if not depths:
            raise MeasurementNotFoundError(
                f"No measurements for well {well_id} in [{from_depth_m}, {to_depth_m}]"
            )
        actual = {(float(r.depth_m)): {"P": float(r.pressure_atm), "M": float(r.torque_knm)}
                  for r in in_range.itertuples()}

        all_rows: list[dict[str, Any]] = []
        skipped: list[dict[str, Any]] = []
        predicted_depths = 0
        for d in depths:
            try:
                rows, _ = self._predict_with(well_id, d, models, all_df, request_id, persist=False)
            except InsufficientHistoryError as exc:
                if len(skipped) < 10:
                    skipped.append({"depth_m": d, "reason": str(exc)})
                continue
            predicted_depths += 1
            all_rows.extend(rows)
        if persist and all_rows:
            self.repo.save_predictions(all_rows)

        # Quality on the processed range (actual values are known for historical replay)
        metrics_out: list[dict[str, Any]] = []
        if all_rows:
            df = pd.DataFrame(all_rows)
            for (model_id, target), g in df.groupby(["model_id", "target"]):
                y_true = np.array([actual[float(d)][target] for d in g["depth_m"]], dtype=float)
                y_pred = g["predicted_value"].to_numpy(dtype=float)
                m = _metrics(y_true, y_pred)
                metrics_out.append({"model_id": model_id, "target": target,
                                    "n": int(len(g)), **m})
        duration_ms = (time.perf_counter() - t_start) * 1000.0
        return {
            "well_id": well_id, "from_depth_m": float(from_depth_m), "to_depth_m": float(to_depth_m),
            "model_ids": [m.model_id for m in models],
            "depths_total": len(depths), "depths_predicted": predicted_depths,
            "depths_skipped": len(depths) - predicted_depths,
            "predictions_written": len(all_rows) if persist else 0,
            "skipped_examples": skipped, "duration_ms": round(duration_ms, 2),
            "metrics": metrics_out,
        }
