"""FastAPI predictor service: wraps trained CNN checkpoints as REST API.

Endpoints
---------
GET  /                 service card
GET  /health           liveness/readiness (DB + loaded models)
GET  /models           registry of loaded models + reference metrics
POST /predict          forecast P and M at a given depth (1 m step)
POST /predict/range    batch forecast over a depth interval + quality metrics
"""
from __future__ import annotations

import logging
import os
import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from common.db import make_engine, ping
from common.models import Base, Measurement, Well
from common.settings import Settings, get_settings

from .analytics import router as analytics_router
from .features import InsufficientHistoryError
from .model import ModelRegistry
from .repository import Repository
from .schemas import (
    MetricsItem,
    ModelInfo,
    ModelsResponse,
    PredictRequest,
    PredictResponse,
    RangeRequest,
    RangeResponse,
)
from .service import ForecastService, MeasurementNotFoundError, UnknownModelError

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"),
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("predictor")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = make_engine(settings.database_url)
        Base.metadata.create_all(engine)
        registry = ModelRegistry.from_dir(settings.models_dir)
        repo = Repository(engine)
        if registry.models:
            repo.register_models(list(registry.models.values()))
            for model in registry.models.values():
                metrics = repo.get_metrics(model.display_name)
                base = [m for m in metrics if m["split"] == "test" and m["scenario"] == model.scenario
                        and m["target"] in model.targets]
                tuned = [m for m in base if m["source"] == "final_test.csv"]
                selected = tuned or [m for m in base if m["source"] == "reference_metrics_summary.csv"]
                model.metrics = {
                    "research_test": [
                        {k: m[k] for k in ("target", "scenario", "r2", "mae", "rmse", "n", "stage", "source")}
                        for m in selected
                    ]
                }
        service = ForecastService(repo, registry, settings.default_model_ids)
        app.state.settings = settings
        app.state.engine = engine
        app.state.repo = repo
        app.state.registry = registry
        app.state.service = service
        log.info("Predictor started: %d model(s), DB=%s", len(registry), settings.database_url)
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title="Drilling Forecast API",
        version="1.0.0",
        description=(
            "Интегрированная компьютерная модель прогнозирования режимных параметров бурения "
            "(P — давление нагнетания, M — момент на роторе) по данным ГТИ и шлама."
        ),
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
    )

    @app.exception_handler(MeasurementNotFoundError)
    async def _not_found(_: Request, exc: MeasurementNotFoundError):
        return _json_error(404, str(exc))

    @app.exception_handler(UnknownModelError)
    async def _bad_model(_: Request, exc: UnknownModelError):
        return _json_error(400, str(exc))

    @app.exception_handler(InsufficientHistoryError)
    async def _insufficient(_: Request, exc: InsufficientHistoryError):
        return _json_error(422, str(exc))

    @app.get("/", tags=["service"])
    def root() -> dict[str, Any]:
        return {
            "service": "drilling-forecast-predictor",
            "version": "1.0.0",
            "docs": "/docs",
            "endpoints": ["/health", "/models", "/predict", "/predict/range"],
        }

    @app.get("/health", tags=["service"])
    def health(request: Request) -> dict[str, Any]:
        engine = request.app.state.engine
        registry: ModelRegistry = request.app.state.registry
        well_id = request.app.state.settings.well_id
        measurements = None
        try:
            with Session(engine) as s:
                measurements = s.execute(
                    select(func.count()).select_from(Measurement).where(Measurement.well_id == well_id)
                ).scalar()
        except Exception:  # noqa: BLE001
            pass
        return {
            "status": "ok" if ping(engine) else "degraded",
            "database": "up" if ping(engine) else "down",
            "models_loaded": len(registry),
            "default_model_ids": request.app.state.settings.default_model_ids,
            "well_id": well_id,
            "measurements_in_db": measurements,
        }

    @app.get("/models", response_model=ModelsResponse, tags=["models"])
    def models(request: Request) -> ModelsResponse:
        registry: ModelRegistry = request.app.state.registry
        items: list[ModelInfo] = []
        for m in registry.models.values():
            items.append(ModelInfo(
                model_id=m.model_id, display_name=m.display_name, task=m.task,
                architecture=m.architecture, scenario=m.scenario, targets=m.targets,
                window=m.window, n_features=len(m.features), n_params=m.n_params,
                n_models=m.n_models, artifact=m.artifact, artifact_size_kb=m.artifact_size_kb,
                description=m.description,
                reference_metrics=m.metrics.get("research_test", []),
            ))
        return ModelsResponse(models=items, default_model_ids=list(request.app.state.settings.default_model_ids))

    @app.post("/predict", response_model=PredictResponse, tags=["forecast"])
    def predict(req: PredictRequest, request: Request) -> PredictResponse:
        svc: ForecastService = request.app.state.service
        res = svc.predict(req.well_id, req.depth_m, req.model_ids, req.request_id, req.persist)
        return PredictResponse(**res)

    @app.post("/predict/range", response_model=RangeResponse, tags=["forecast"])
    def predict_range(req: RangeRequest, request: Request) -> RangeResponse:
        svc: ForecastService = request.app.state.service
        res = svc.predict_range(req.well_id, req.from_depth_m, req.to_depth_m,
                                req.model_ids, req.request_id, req.persist)
        res["metrics"] = [MetricsItem(**m) for m in res["metrics"]]
        return RangeResponse(**res)

    app.include_router(analytics_router)

    # Make TestClient startup fast/consistent even without async context managers in callers
    return app


def _json_error(status_code: int, detail: str):
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=status_code, content={"detail": detail})


app = create_app()
