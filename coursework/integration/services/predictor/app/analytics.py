"""Analytics/BFF endpoints for the web dashboard.

All endpoints live under ``/api`` and read the canonical PostgreSQL/SQLite
database. They do not change model state (except the existing /predict routes).
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from common.models import LithologyInterval, Measurement, ModelMetric, Prediction, Well

router = APIRouter(prefix="/api", tags=["dashboard"])

MEASUREMENT_COLS = [
    Measurement.depth_m, Measurement.pressure_atm, Measurement.torque_knm,
    Measurement.rop_mh, Measurement.dmk_min_m, Measurement.mud_density_in_g_cm3,
    Measurement.temp_out_c, Measurement.methane_pct, Measurement.ethane_pct,
    Measurement.argillite_pct, Measurement.siltstone_pct, Measurement.sandstone_pct,
    Measurement.dominant_rock, Measurement.quality_flag, Measurement.source,
]
TARGET_COLUMN = {"P": "pressure_atm", "M": "torque_knm"}
TARGET_UNIT = {"P": "atm", "M": "kN*m"}


def _clean(v: Any) -> Any:
    """Convert numpy/pandas scalars and NaN to JSON-friendly values."""
    if v is None:
        return None
    if isinstance(v, (np.floating, float)):
        return None if (np.isnan(v) or np.isinf(v)) else round(float(v), 4)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if pd.isna(v):
        return None
    return v


def _records(df: pd.DataFrame, decimals: int = 4) -> list[dict[str, Any]]:
    out = []
    for row in df.to_dict(orient="records"):
        obj = {}
        for k, v in row.items():
            if isinstance(v, (float, np.floating)):
                obj[k] = None if (np.isnan(v) or np.isinf(v)) else round(float(v), decimals)
            elif isinstance(v, (np.integer,)):
                obj[k] = int(v)
            elif isinstance(v, (np.bool_, bool)):
                obj[k] = bool(v)
            elif v is None or (isinstance(v, float) and pd.isna(v)):
                obj[k] = None
            else:
                obj[k] = v
        out.append(obj)
    return out


def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, Any]:
    if len(y_true) == 0:
        return {"n": 0, "mae": None, "rmse": None, "r2": None, "delta_r2": None,
                "bias": None, "p95_abs_error": None, "max_abs_error": None}
    err = y_pred - y_true
    abs_err = np.abs(err)
    ss_res = float(np.sum(err ** 2))
    ss_tot = float(np.sum((y_true - y_true.mean()) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else None
    delta_r2 = None
    if len(y_true) > 2:
        # R² приращения: прогноз изменения относительно предыдущего факта
        # (pred(t) - actual(t-1)) против фактического изменения (actual(t) - actual(t-1)).
        delta_actual = y_true[1:] - y_true[:-1]
        delta_pred_inc = y_pred[1:] - y_true[:-1]
        dss_tot = float(np.sum((delta_actual - delta_actual.mean()) ** 2))
        if dss_tot > 0:
            delta_r2 = 1.0 - float(np.sum((delta_pred_inc - delta_actual) ** 2)) / dss_tot
    return {
        "n": int(len(y_true)),
        "mae": round(float(np.mean(abs_err)), 4),
        "rmse": round(float(np.sqrt(np.mean(err ** 2))), 4),
        "r2": None if r2 is None else round(r2, 4),
        "delta_r2": None if delta_r2 is None else round(delta_r2, 4),
        "bias": round(float(np.mean(err)), 4),
        "p95_abs_error": round(float(np.percentile(abs_err, 95)), 4),
        "max_abs_error": round(float(np.max(abs_err)), 4),
    }


def _engine(request: Request):
    return request.app.state.engine


def _load_measurements(engine, well_id: str, from_depth: float | None = None,
                       to_depth: float | None = None) -> pd.DataFrame:
    stmt = select(*MEASUREMENT_COLS).where(Measurement.well_id == well_id)
    if from_depth is not None:
        stmt = stmt.where(Measurement.depth_m >= from_depth)
    if to_depth is not None:
        stmt = stmt.where(Measurement.depth_m <= to_depth)
    stmt = stmt.order_by(Measurement.depth_m)
    with engine.connect() as conn:
        return pd.read_sql(stmt, conn)


def _load_predictions(engine, well_id: str, from_depth: float | None = None,
                      to_depth: float | None = None, model_ids: list[str] | None = None) -> pd.DataFrame:
    stmt = select(
        Prediction.depth_m, Prediction.model_id, Prediction.target,
        Prediction.predicted_value, Prediction.unit, Prediction.latency_ms,
        Prediction.created_at,
    ).where(Prediction.well_id == well_id)
    if from_depth is not None:
        stmt = stmt.where(Prediction.depth_m >= from_depth)
    if to_depth is not None:
        stmt = stmt.where(Prediction.depth_m <= to_depth)
    if model_ids:
        stmt = stmt.where(Prediction.model_id.in_(model_ids))
    stmt = stmt.order_by(Prediction.depth_m, Prediction.model_id, Prediction.target)
    with engine.connect() as conn:
        return pd.read_sql(stmt, conn)


def _well_dict(engine, well_id: str) -> dict[str, Any]:
    with Session(engine) as s:
        w = s.get(Well, well_id)
        if w is None:
            raise HTTPException(status_code=404, detail=f"Unknown well_id: {well_id}")
        return {c.name: getattr(w, c.name) for c in Well.__table__.columns}


def _join_errors(meas: pd.DataFrame, preds: pd.DataFrame) -> pd.DataFrame:
    """Return one row per (depth, model) with fact/forecast P and M and errors."""
    if meas.empty or preds.empty:
        return pd.DataFrame(columns=[
            "depth_m", "model_id", "pressure_fact", "torque_fact", "rock",
            "pressure_pred", "torque_pred", "pressure_error", "torque_error",
        ])
    p = preds.pivot_table(index=["depth_m", "model_id"], columns="target",
                          values="predicted_value", aggfunc="last").reset_index()
    p = p.rename(columns={"P": "pressure_pred", "M": "torque_pred"})
    for col in ("pressure_pred", "torque_pred"):
        if col not in p.columns:
            p[col] = np.nan
    base = meas[["depth_m", "pressure_atm", "torque_knm", "dominant_rock"]].rename(
        columns={"pressure_atm": "pressure_fact", "torque_knm": "torque_fact", "dominant_rock": "rock"})
    j = p.merge(base, on="depth_m", how="inner")
    j["pressure_error"] = j["pressure_pred"] - j["pressure_fact"]
    j["torque_error"] = j["torque_pred"] - j["torque_fact"]
    return j.sort_values(["depth_m", "model_id"]).reset_index(drop=True)


def _anomaly_rows(j: pd.DataFrame, torque_threshold: float, pressure_threshold: float,
                  only_anomalies: bool = True) -> tuple[list[dict], dict]:
    rows: list[dict] = []
    counts = {"deviation": 0, "attention": 0, "normal": 0, "total": 0,
              "torque_deviations": 0, "pressure_deviations": 0}
    for r in j.itertuples(index=False):
        dm = abs(r.torque_error) if pd.notna(r.torque_error) else 0.0
        dp = abs(r.pressure_error) if pd.notna(r.pressure_error) else 0.0
        if pd.isna(r.torque_error) and pd.isna(r.pressure_error):
            continue
        counts["total"] += 1
        if dm > torque_threshold or dp > pressure_threshold:
            status = "deviation"
        elif dm > torque_threshold * 0.6 or dp > pressure_threshold * 0.67:
            status = "attention"
        else:
            status = "normal"
        counts[status] += 1
        if dm > torque_threshold:
            counts["torque_deviations"] += 1
        if dp > pressure_threshold:
            counts["pressure_deviations"] += 1
        if only_anomalies and status == "normal":
            continue
        rows.append({
            "depth_m": float(r.depth_m), "model_id": str(r.model_id), "rock": r.rock,
            "torque_fact": _clean(r.torque_fact), "torque_pred": _clean(r.torque_pred),
            "torque_error": _clean(r.torque_error), "torque_abs_error": round(float(dm), 4),
            "pressure_fact": _clean(r.pressure_fact), "pressure_pred": _clean(r.pressure_pred),
            "pressure_error": _clean(r.pressure_error), "pressure_abs_error": round(float(dp), 4),
            "status": status,
        })
    rows.sort(key=lambda x: (-(x["torque_abs_error"] / max(torque_threshold, 1e-9)
                              + x["pressure_abs_error"] / max(pressure_threshold, 1e-9)), x["depth_m"]))
    return rows, counts


# ---------------------------------------------------------------------------
@router.get("/wells")
def list_wells(request: Request) -> dict[str, Any]:
    engine = _engine(request)
    with Session(engine) as s:
        wells = s.execute(select(Well).order_by(Well.well_id)).scalars().all()
        registry = {m.model_id: m for m in request.app.state.registry.models.values()}
        out = []
        for w in wells:
            mcount = s.query(Measurement).filter(Measurement.well_id == w.well_id).count()
            pcount = s.query(Prediction).filter(Prediction.well_id == w.well_id).count()
            models = sorted({r[0] for r in s.execute(
                select(Prediction.model_id).where(Prediction.well_id == w.well_id).distinct()).all()})
            out.append({
                "well_id": w.well_id, "name": w.name, "field": w.field, "cluster": w.cluster,
                "customer": w.customer, "depth_from_m": w.depth_from_m, "depth_to_m": w.depth_to_m,
                "measurements": mcount, "predictions": pcount,
                "models": [{"model_id": mid, "display_name": registry[mid].display_name if mid in registry else mid}
                           for mid in models],
            })
        return {"wells": out}


@router.get("/overview")
def overview(request: Request, well_id: str = "78929GB",
             from_depth: float = Query(5190), to_depth: float = Query(5411),
             torque_threshold: float = 0.5, pressure_threshold: float = 3.0) -> dict[str, Any]:
    engine = _engine(request)
    well = _well_dict(engine, well_id)
    all_meas = _load_measurements(engine, well_id)
    meas = all_meas[(all_meas["depth_m"] >= from_depth) & (all_meas["depth_m"] <= to_depth)]
    preds = _load_predictions(engine, well_id, from_depth, to_depth)
    j = _join_errors(meas, preds)
    anomaly_rows, anomaly_counts = _anomaly_rows(j, torque_threshold, pressure_threshold, only_anomalies=True)

    registry = request.app.state.registry
    live_metrics: list[dict[str, Any]] = []
    for model in registry.models.values():
        for target in model.targets:
            sub = preds[(preds["model_id"] == model.model_id) & (preds["target"] == target)] if not preds.empty else preds
            if sub.empty:
                continue
            col = TARGET_COLUMN[target]
            merged = sub[["depth_m", "predicted_value"]].merge(
                meas[["depth_m", col]], on="depth_m", how="inner").sort_values("depth_m")
            if merged.empty:
                continue
            m = _metrics(merged[col].to_numpy(float), merged["predicted_value"].to_numpy(float))
            live_metrics.append({
                "model_id": model.model_id, "display_name": model.display_name,
                "target": target, "unit": TARGET_UNIT[target], **m,
            })

    with Session(engine) as s:
        research = s.execute(
            select(ModelMetric).where(ModelMetric.source == "final_test.csv",
                                      ModelMetric.scenario == "with_lags", ModelMetric.split == "test")
            .order_by(ModelMetric.target, ModelMetric.mae)
        ).scalars().all()
        research_metrics = [{
            "model": r.model, "target": r.target, "mae": r.mae, "rmse": r.rmse,
            "r2": r.r2, "stage": r.stage, "source": r.source,
        } for r in research]

    models = [{
        "model_id": m.model_id, "display_name": m.display_name, "task": m.task,
        "targets": m.targets, "architecture": m.architecture, "scenario": m.scenario,
        "window": m.window, "n_features": len(m.features), "n_models": m.n_models,
        "n_params": m.n_params, "artifact": m.artifact, "artifact_size_kb": m.artifact_size_kb,
    } for m in registry.models.values()]

    missing_arg = float(meas["argillite_pct"].isna().mean() * 100) if len(meas) else 0.0
    rocks = meas["dominant_rock"].fillna("—").value_counts().to_dict()
    return {
        "well": well,
        "range": {"from_depth_m": from_depth, "to_depth_m": to_depth, "measurements": int(len(meas))},
        "kpis": {
            "measurements_total": int(len(all_meas)),
            "measurements_in_range": int(len(meas)),
            "predictions_in_range": int(len(preds)),
            "argillite_missing_pct": round(missing_arg, 1),
            "rocks": {str(k): int(v) for k, v in rocks.items()},
            "avg_pressure_atm": _clean(meas["pressure_atm"].mean()) if len(meas) else None,
            "avg_torque_knm": _clean(meas["torque_knm"].mean()) if len(meas) else None,
            "avg_rop_mh": _clean(meas["rop_mh"].mean()) if len(meas) else None,
            "anomalies_total": int(anomaly_counts["deviation"]),
            "anomalies_share_pct": round(100.0 * anomaly_counts["deviation"] / anomaly_counts["total"], 1)
            if anomaly_counts["total"] else 0.0,
            "notes_count": int((all_meas["quality_flag"] == "note").sum()),
        },
        "anomaly_thresholds": {"torque_knm": torque_threshold, "pressure_atm": pressure_threshold},
        "anomaly_counts": anomaly_counts,
        "live_metrics": live_metrics,
        "research_metrics": research_metrics,
        "models": models,
        "anomalies_top": anomaly_rows[:6],
    }


@router.get("/series")
def series(request: Request, well_id: str = "78929GB",
           from_depth: float = Query(5190), to_depth: float = Query(5411),
           target: str = Query("M", pattern="^[PM]$"),
           models: str | None = Query(default=None, description="Comma-separated model_id values")) -> dict[str, Any]:
    engine = _engine(request)
    _well_dict(engine, well_id)
    meas = _load_measurements(engine, well_id, from_depth, to_depth)
    model_ids = [m.strip() for m in models.split(",") if m.strip()] if models else None
    preds = _load_predictions(engine, well_id, from_depth, to_depth, model_ids)
    preds = preds[preds["target"] == target] if not preds.empty else preds
    if preds.empty:
        model_ids = [] if model_ids is None else model_ids
    else:
        present = sorted(preds["model_id"].unique().tolist())
        model_ids = [m for m in (model_ids or present) if m in present]
    depths = meas["depth_m"].astype(float).tolist()
    col = TARGET_COLUMN[target]
    predictions: dict[str, Any] = {}
    for mid in model_ids:
        sub = preds[preds["model_id"] == mid].set_index("depth_m")["predicted_value"]
        vals = [None if pd.isna(sub.get(d)) else round(float(sub.get(d)), 4) for d in depths]
        lat = preds.loc[preds["model_id"] == mid, "latency_ms"].mean()
        predictions[mid] = {
            "display_name": request.app.state.registry.models[mid].display_name if mid in request.app.state.registry else mid,
            "values": vals,
            "avg_latency_ms": _clean(lat),
        }
    return {
        "well_id": well_id, "target": target, "unit": TARGET_UNIT[target],
        "from_depth_m": from_depth, "to_depth_m": to_depth,
        "depths": [float(d) for d in depths],
        "actual": [_clean(v) for v in meas[col].tolist()],
        "rocks": [None if pd.isna(v) else str(v) for v in meas["dominant_rock"].tolist()],
        "predictions": predictions,
        "n_measurements": int(len(depths)),
    }


@router.get("/model-metrics")
def model_metrics(request: Request, target: str | None = None, scenario: str | None = None,
                  split: str | None = None, source: str | None = None) -> dict[str, Any]:
    engine = _engine(request)
    stmt = select(ModelMetric)
    if target:
        stmt = stmt.where(ModelMetric.target == target)
    if scenario:
        stmt = stmt.where(ModelMetric.scenario == scenario)
    if split:
        stmt = stmt.where(ModelMetric.split == split)
    if source:
        stmt = stmt.where(ModelMetric.source == source)
    stmt = stmt.order_by(ModelMetric.target, ModelMetric.mae)
    with Session(engine) as s:
        rows = s.execute(stmt).scalars().all()
        out = [{
            "id": r.id, "model": r.model, "target": r.target, "scenario": r.scenario,
            "split": r.split, "r2": r.r2, "mae": r.mae, "rmse": r.rmse, "n": r.n,
            "stage": r.stage, "source": r.source,
        } for r in rows]
    return {"metrics": out, "count": len(out)}


@router.get("/anomalies")
def anomalies(request: Request, well_id: str = "78929GB",
              from_depth: float = Query(5190), to_depth: float = Query(5411),
              model_id: str | None = None, torque_threshold: float = 0.5,
              pressure_threshold: float = 3.0, only_anomalies: bool = False,
              limit: int = Query(500, ge=1, le=5000)) -> dict[str, Any]:
    engine = _engine(request)
    _well_dict(engine, well_id)
    meas = _load_measurements(engine, well_id, from_depth, to_depth)
    preds = _load_predictions(engine, well_id, from_depth, to_depth, [model_id] if model_id else None)
    j = _join_errors(meas, preds)
    rows, counts = _anomaly_rows(j, torque_threshold, pressure_threshold, only_anomalies=only_anomalies)
    return {
        "well_id": well_id, "from_depth_m": from_depth, "to_depth_m": to_depth,
        "thresholds": {"torque_knm": torque_threshold, "pressure_atm": pressure_threshold},
        "counts": counts, "total_returned": len(rows), "items": rows[:limit],
    }


@router.get("/measurements")
def measurements(request: Request, well_id: str = "78929GB",
                 from_depth: float | None = None, to_depth: float | None = None,
                 rock: str | None = None, flag: str | None = None,
                 search: str | None = None, page: int = Query(1, ge=1),
                 page_size: int = Query(25, ge=1, le=200),
                 sort: str = Query("depth_m"), order: str = Query("asc", pattern="^(asc|desc)$")) -> dict[str, Any]:
    engine = _engine(request)
    _well_dict(engine, well_id)
    df = _load_measurements(engine, well_id)
    total_all = int(len(df))
    rocks = sorted(df["dominant_rock"].dropna().astype(str).unique().tolist())
    if from_depth is not None:
        df = df[df["depth_m"] >= from_depth]
    if to_depth is not None:
        df = df[df["depth_m"] <= to_depth]
    if rock:
        df = df[df["dominant_rock"] == rock]
    if flag:
        df = df[df["quality_flag"] == flag]
    if search:
        s = str(search).strip().lower()
        mask = df["dominant_rock"].fillna("").str.lower().str.contains(s, regex=False)
        try:
            num = float(s.replace(",", "."))
            mask = mask | (df["depth_m"] == num) | (abs(df["pressure_atm"] - num) < 0.5) | (abs(df["torque_knm"] - num) < 0.5)
        except ValueError:
            pass
        df = df[mask]
    total = int(len(df))
    allowed_sort = {"depth_m", "pressure_atm", "torque_knm", "rop_mh", "dmk_min_m",
                    "mud_density_in_g_cm3", "temp_out_c", "methane_pct", "argillite_pct"}
    sort_col = sort if sort in allowed_sort else "depth_m"
    df = df.sort_values(sort_col, ascending=(order == "asc"))
    start = (page - 1) * page_size
    page_df = df.iloc[start:start + page_size]
    rows = _records(page_df)
    return {
        "well_id": well_id, "total": total, "total_all": total_all, "page": page,
        "page_size": page_size, "pages": int(np.ceil(total / page_size)) if total else 0,
        "rocks": rocks, "items": rows,
        "range": {"min_depth": _clean(df["depth_m"].min()) if total else None,
                  "max_depth": _clean(df["depth_m"].max()) if total else None},
    }
