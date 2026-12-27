"""Pydantic request/response schemas of the predictor REST API."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class PredictRequest(BaseModel):
    well_id: str = Field(default="78929GB", examples=["78929GB"])
    depth_m: float = Field(..., examples=[5266])
    model_ids: list[str] | None = Field(default=None, description="If omitted, DEFAULT_MODEL_IDS are used")
    request_id: str | None = None
    persist: bool = True


class PredictionItem(BaseModel):
    model_id: str
    display_name: str
    target: str
    value: float
    unit: str
    latency_ms: float


class PredictResponse(BaseModel):
    well_id: str
    depth_m: float
    horizon_m: int = 1
    request_id: str | None = None
    predictions: list[PredictionItem]
    total_latency_ms: float


class RangeRequest(BaseModel):
    well_id: str = Field(default="78929GB")
    from_depth_m: float = Field(..., examples=[5190])
    to_depth_m: float = Field(..., examples=[5411])
    model_ids: list[str] | None = None
    request_id: str | None = None
    persist: bool = True


class MetricsItem(BaseModel):
    model_id: str
    target: str
    n: int
    mae: float
    rmse: float
    r2: float


class RangeResponse(BaseModel):
    well_id: str
    from_depth_m: float
    to_depth_m: float
    model_ids: list[str]
    depths_total: int
    depths_predicted: int
    depths_skipped: int
    predictions_written: int
    skipped_examples: list[dict[str, Any]] = []
    duration_ms: float
    metrics: list[MetricsItem] = []


class ModelInfo(BaseModel):
    model_id: str
    display_name: str
    task: str
    architecture: str
    scenario: str
    targets: list[str]
    window: int
    n_features: int
    n_params: int
    n_models: int
    artifact: str
    artifact_size_kb: float
    description: str
    reference_metrics: list[dict[str, Any]] = []


class ModelsResponse(BaseModel):
    models: list[ModelInfo]
    default_model_ids: list[str]
