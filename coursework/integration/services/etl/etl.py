#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ETL: raw Excel workbook (two legacy sheets) -> canonical schema -> PostgreSQL.

Stages
------
1. Extract: Табл.1 «Оперативный анализ» (1 m log) and Табл.2 «Описание шлама»
   (~5 m intervals).
2. Validate: types, duplicates, depth continuity, missing values, ranges.
3. Transform: decimal comma -> dot, multi-row headers, text lithology ->
   dominant rock, join cuttings intervals to every metre by depth, canonical
   column names and units.
4. Load: wells, lithology_intervals, measurements, model_metrics, etl_runs.
5. Report: data quality JSON + Markdown, optional canonical CSV export.

The transformation mirrors ``data_prep.py`` from the research archive so that
the service feature builder reproduces the offline training pipeline exactly.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import select

# Make ``common`` importable both in the repo layout and in the Docker image (/app).
_HERE = Path(__file__).resolve()
ROOT = _HERE.parent if (_HERE.parent / "common").exists() else _HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.db import make_engine, upsert  # noqa: E402
from common.models import (  # noqa: E402
    Base,
    EtlRun,
    LithologyInterval,
    Measurement,
    ModelMetric,
    Well,
)

SHEET_LOG = "Табл.1 Оперативный анализ"
SHEET_CUTTINGS = "Табл.2 Описание шлама"

LOG_COLUMNS = [
    "depth", "sum_hc", "C1", "C2", "C3", "C4", "C5", "gas_total",
    "rho_in", "rho_out", "rop", "dmk", "t_in", "t_out", "P", "M",
]

ROCKS = ["Алевролит", "Песчаник", "Аргиллит", "Глина", "Известняк", "Уголь"]
DEFAULT_WELL_ID = "78929GB"
DEFAULT_WELL_NAME = "78929ГБ"

# Canonical column names (tag dictionary). Keep units in the names to make
# semantic mismatches visible at the schema level.
MEASUREMENT_RENAME = {
    "depth": "depth_m",
    "sum_hc": "sum_hc_pct",
    "C1": "methane_pct",
    "C2": "ethane_pct",
    "C3": "propane_pct",
    "C4": "butane_pct",
    "C5": "pentane_pct",
    "gas_total": "gas_total_pct",
    "rho_in": "mud_density_in_g_cm3",
    "rho_out": "mud_density_out_g_cm3",
    "rop": "rop_mh",
    "dmk": "dmk_min_m",
    "t_in": "temp_in_c",
    "t_out": "temp_out_c",
    "P": "pressure_atm",
    "M": "torque_knm",
    "argillite": "argillite_pct",
    "siltstone": "siltstone_pct",
    "sandstone": "sandstone_pct",
}

MEASUREMENT_COLUMNS = [
    "well_id", "depth_m", "pressure_atm", "torque_knm",
    "rop_mh", "dmk_min_m", "mud_density_in_g_cm3", "mud_density_out_g_cm3",
    "temp_in_c", "temp_out_c",
    "methane_pct", "ethane_pct", "propane_pct", "butane_pct", "pentane_pct",
    "sum_hc_pct", "gas_total_pct",
    "argillite_pct", "siltstone_pct", "sandstone_pct", "dominant_rock",
    "quality_flag", "source",
]


# ---------------------------------------------------------------------------
# Extract
# ---------------------------------------------------------------------------
def _to_float(s: pd.Series) -> pd.Series:
    """'1,37' -> 1.37; empty / text -> NaN."""
    return pd.to_numeric(
        s.astype(str).str.replace(",", ".", regex=False).str.strip(),
        errors="coerce",
    )


def _dominant_rock(text: Any) -> Any:
    """First rock mentioned in the lithological description."""
    if not isinstance(text, str):
        return np.nan
    best, pos = np.nan, 10**9
    for rock in ROCKS:
        m = re.search(rock, text, flags=re.IGNORECASE)
        if m and m.start() < pos:
            best, pos = rock, m.start()
    return best


def read_metadata(xlsx_path: str) -> dict[str, Any]:
    """Read well header cells from Табл.2 (well, field, cluster, customer)."""
    raw = pd.read_excel(xlsx_path, sheet_name=SHEET_CUTTINGS, header=None, nrows=2)
    def cell(r: int, c: int) -> Any:
        try:
            v = raw.iat[r, c]
            return None if pd.isna(v) else str(v).strip()
        except Exception:
            return None
    def clean(v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip().strip('"').strip()
        if re.fullmatch(r"\d+\.0", v):
            v = v[:-2]
        return v

    well_name = clean(cell(0, 4)) or DEFAULT_WELL_NAME
    field = clean(cell(1, 4))
    cluster = clean(cell(0, 10))
    customer = clean(cell(0, 14))
    return {
        "well_id": DEFAULT_WELL_ID,
        "name": well_name,
        "field": field,
        "cluster": cluster,
        "customer": customer,
    }


def extract_cuttings(xlsx_path: str) -> pd.DataFrame:
    cut = pd.read_excel(xlsx_path, sheet_name=SHEET_CUTTINGS, header=None, skiprows=7)
    cut = cut.rename(columns={
        1: "from", 2: "to", 4: "argillite", 6: "siltstone", 7: "sandstone",
        20: "description",
    })
    cut = cut[cut["from"].notna()].copy()
    for c in ["from", "to", "argillite", "siltstone", "sandstone"]:
        cut[c] = _to_float(cut[c])
    # Description is filled only in the first row of a "pack" -> forward fill
    cut["description"] = cut["description"].ffill()
    cut["dominant_rock"] = cut["description"].map(_dominant_rock)
    cut = cut.sort_values("from").reset_index(drop=True)
    return cut[["from", "to", "argillite", "siltstone", "sandstone", "dominant_rock", "description"]]


def extract_log(xlsx_path: str) -> tuple[pd.DataFrame, int]:
    log = pd.read_excel(xlsx_path, sheet_name=SHEET_LOG, header=None, skiprows=5)
    notes = log.iloc[:, 16].copy() if log.shape[1] > 16 else pd.Series([None] * len(log))
    log = log.iloc[:, : len(LOG_COLUMNS)].copy()
    log.columns = LOG_COLUMNS
    log = log.apply(_to_float)
    raw_rows = len(log)
    log = log.dropna(subset=["depth"]).copy()
    log["_note"] = notes.loc[log.index].fillna("").astype(str).str.strip()
    log["depth"] = log["depth"].round().astype(int)
    log = log.sort_values("depth").reset_index(drop=True)
    return log, raw_rows


# ---------------------------------------------------------------------------
# Transform
# ---------------------------------------------------------------------------
def join_lithology(log: pd.DataFrame, cut: pd.DataFrame) -> pd.DataFrame:
    """Attach the last cuttings interval whose 'from' <= depth (as in data_prep)."""
    out = log.copy()
    idx = np.searchsorted(cut["from"].values, out["depth"].values, side="right") - 1
    idx = np.clip(idx, 0, len(cut) - 1)
    for c in ["argillite", "siltstone", "sandstone", "dominant_rock"]:
        out[c] = cut[c].values[idx]
    return out


def build_measurements(merged: pd.DataFrame, well_id: str, source: str) -> pd.DataFrame:
    df = merged.rename(columns=MEASUREMENT_RENAME).copy()
    df["well_id"] = well_id
    df["quality_flag"] = np.where(df["_note"].fillna("").astype(str).str.strip().ne(""), "note", "ok")
    df["source"] = source
    return df[MEASUREMENT_COLUMNS]


def build_lithology(cut: pd.DataFrame, well_id: str) -> pd.DataFrame:
    df = pd.DataFrame({
        "well_id": well_id,
        "depth_from_m": cut["from"].astype(float),
        "depth_to_m": cut["to"].astype(float),
        "argillite_pct": cut["argillite"].astype(float),
        "siltstone_pct": cut["siltstone"].astype(float),
        "sandstone_pct": cut["sandstone"].astype(float),
        "dominant_rock": cut["dominant_rock"],
        "description": cut["description"].astype(str).str.replace(r"\s+", " ", regex=True).str.strip(),
    })
    return df


def quality_report(merged: pd.DataFrame, measurements: pd.DataFrame, lith: pd.DataFrame,
                   raw_rows: int, notes: pd.Series) -> dict[str, Any]:
    depth = measurements["depth_m"].astype(float)
    gaps: list[dict[str, float]] = []
    diffs = np.diff(depth.values)
    for i in np.where(diffs != 1)[0]:
        gaps.append({"after_m": float(depth.iloc[i]), "before_m": float(depth.iloc[i + 1]),
                     "gap_m": float(diffs[i] - 1)})
    missing = {c: int(measurements[c].isna().sum()) for c in measurements.columns}
    rock_counts = measurements["dominant_rock"].fillna("—").value_counts().to_dict()
    return {
        "source_rows_log": int(raw_rows),
        "rows_after_dropna_depth": int(len(merged)),
        "rows_canonical": int(len(measurements)),
        "depth_from_m": float(depth.min()),
        "depth_to_m": float(depth.max()),
        "depth_step_m": 1,
        "depth_duplicates": int(depth.duplicated().sum()),
        "depth_gaps": gaps,
        "lithology_intervals": int(len(lith)),
        "lithology_missing_argillite_pct": float(lith["argillite_pct"].isna().mean() * 100),
        "measurements_missing_argillite_pct": float(measurements["argillite_pct"].isna().mean() * 100),
        "missing_by_column": missing,
        "non_null_notes": int((notes.fillna("").astype(str).str.strip() != "").sum()),
        "dominant_rock_counts": rock_counts,
        "targets": {
            "pressure_atm": {"min": float(measurements["pressure_atm"].min()),
                             "max": float(measurements["pressure_atm"].max()),
                             "mean": round(float(measurements["pressure_atm"].mean()), 3)},
            "torque_knm": {"min": float(measurements["torque_knm"].min()),
                           "max": float(measurements["torque_knm"].max()),
                           "mean": round(float(measurements["torque_knm"].mean()), 3)},
        },
        "constant_columns": [c for c in measurements.columns
                             if measurements[c].dtype != object and measurements[c].nunique(dropna=False) == 1],
    }


def render_quality_md(q: dict[str, Any], meta: dict[str, Any]) -> str:
    lines = [
        "# Отчёт о качестве данных ETL",
        "",
        f"- Скважина: **{meta['name']}** ({meta['field']}, куст {meta['cluster']}, заказчик: {meta['customer']})",
        f"- Канонический идентификатор: `{meta['well_id']}`",
        f"- Строк в исходном листе Табл.1: {q['source_rows_log']}; после удаления пустых глубин: {q['rows_after_dropna_depth']}; в канонической таблице: {q['rows_canonical']}",
        f"- Диапазон глубин: {q['depth_from_m']:.0f}–{q['depth_to_m']:.0f} м, шаг {q['depth_step_m']} м",
        f"- Пропусков глубины: {len(q['depth_gaps'])}; дубликатов глубины: {q['depth_duplicates']}",
        f"- Интервалов литологии: {q['lithology_intervals']}; доля пропусков argillite в интервалах: {q['lithology_missing_argillite_pct']:.1f}%; после присоединения к метрам: {q['measurements_missing_argillite_pct']:.1f}%",
        f"- Строк с примечаниями: {q['non_null_notes']}",
        "",
        "## Целевые параметры",
        "",
        "| Параметр | Мин | Макс | Среднее |",
        "|---|---:|---:|---:|",
        f"| Давление нагнетания P, атм | {q['targets']['pressure_atm']['min']:.2f} | {q['targets']['pressure_atm']['max']:.2f} | {q['targets']['pressure_atm']['mean']:.2f} |",
        f"| Момент на роторе M, кН·м | {q['targets']['torque_knm']['min']:.2f} | {q['targets']['torque_knm']['max']:.2f} | {q['targets']['torque_knm']['mean']:.2f} |",
        "",
        "## Преобладающая порода",
        "",
        "| Порода | Точек |",
        "|---|---:|",
    ]
    for rock, n in q["dominant_rock_counts"].items():
        lines.append(f"| {rock} | {n} |")
    lines += [
        "",
        "## Пропуски по столбцам канонической таблицы",
        "",
        "| Столбец | Пропусков |",
        "|---|---:|",
    ]
    for c, n in q["missing_by_column"].items():
        if n:
            lines.append(f"| `{c}` | {n} |")
    lines += [
        "",
        "> Пропуски `argillite_pct` не устраняются в ETL: они сохраняются в канонической таблице,",
        "> а модель-потребитель заполняет их медианой обучающего интервала и добавляет индикатор",
        "> `argillite_missing` (см. `data_prep.py` и `app/features.py`).",
        "",
        f"Постоянные/вырожденные столбцы: {', '.join(q['constant_columns']) or 'нет'}.",
    ]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Metrics (research results -> DB)
# ---------------------------------------------------------------------------
def load_metrics(metrics_dir: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    final_csv = metrics_dir / "final_test.csv"
    if final_csv.exists():
        df = pd.read_csv(final_csv)
        for _, r in df.iterrows():
            model = str(r["model"]).strip()
            rows.append({
                "model": model, "target": str(r["target"]).strip(), "scenario": str(r["scenario"]).strip(),
                "split": "test", "r2": float(r["test_R2_ensemble"]), "mae": float(r["test_MAE_ensemble"]),
                "rmse": float(r["test_RMSE_ensemble"]), "n": 222,
                "stage": f"tuned_{r['stage']}", "source": "final_test.csv",
            })
    ref_csv = metrics_dir / "reference_metrics_summary.csv"
    if ref_csv.exists():
        df = pd.read_csv(ref_csv)
        for _, r in df.iterrows():
            rows.append({
                "model": str(r["model"]).strip(), "target": str(r["target"]).strip(),
                "scenario": str(r["scenario"]).strip(), "split": str(r["split"]).strip(),
                "r2": float(r["R2_mean"]), "mae": float(r["MAE_mean"]), "rmse": float(r["RMSE_mean"]),
                "n": None, "stage": "reference", "source": "reference_metrics_summary.csv",
            })
    return rows


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def run_etl(xlsx_path: str, database_url: str | None, export_dir: str | None,
            metrics_dir: str | None, load_db: bool = True) -> dict[str, Any]:
    started = datetime.now(timezone.utc)
    meta = read_metadata(xlsx_path)
    log, raw_rows = extract_log(xlsx_path)
    cut = extract_cuttings(xlsx_path)
    merged = join_lithology(log, cut)
    meas = build_measurements(merged, meta["well_id"], source=Path(xlsx_path).name)
    lith = build_lithology(cut, meta["well_id"])
    q = quality_report(merged, meas, lith, raw_rows, log["_note"])

    # Depth range for well header
    meta["depth_from_m"] = float(meas["depth_m"].min())
    meta["depth_to_m"] = float(meas["depth_m"].max())
    meta["source"] = Path(xlsx_path).name

    if export_dir:
        out = Path(export_dir)
        out.mkdir(parents=True, exist_ok=True)
        meas.to_csv(out / "measurements.csv", index=False, encoding="utf-8")
        lith.to_csv(out / "lithology_intervals.csv", index=False, encoding="utf-8")
        (out / "data_quality_report.json").write_text(json.dumps(q, ensure_ascii=False, indent=2), encoding="utf-8")
        (out / "etl_report.md").write_text(render_quality_md(q, meta), encoding="utf-8")

    rows_metrics: list[dict[str, Any]] = []
    if metrics_dir and Path(metrics_dir).exists():
        rows_metrics = load_metrics(Path(metrics_dir))

    result = {
        "meta": meta, "quality": q, "rows_measurements": len(meas),
        "rows_lithology": len(lith), "rows_metrics": len(rows_metrics),
    }

    if load_db and database_url:
        engine = make_engine(database_url)
        Base.metadata.create_all(engine)
        with engine.begin() as conn:
            upsert(conn, Well, [{
                "well_id": meta["well_id"], "name": meta["name"], "field": meta["field"],
                "cluster": meta["cluster"], "customer": meta["customer"],
                "depth_from_m": meta["depth_from_m"], "depth_to_m": meta["depth_to_m"],
                "source": meta["source"],
            }], ["well_id"], ["name", "field", "cluster", "customer", "depth_from_m", "depth_to_m", "source"])
            upsert(conn, LithologyInterval, lith.to_dict(orient="records"),
                   ["well_id", "depth_from_m", "depth_to_m"],
                   ["argillite_pct", "siltstone_pct", "sandstone_pct", "dominant_rock", "description"])
            # NaN -> None for JSON/SQL NULL consistency
            meas_rows = meas.astype(object).where(pd.notna(meas), None).to_dict(orient="records")
            upsert(conn, Measurement, meas_rows, ["well_id", "depth_m"])
            if rows_metrics:
                upsert(conn, ModelMetric, rows_metrics,
                       ["model", "target", "scenario", "split", "source"],
                       ["r2", "mae", "rmse", "n", "stage"])
            finished = datetime.now(timezone.utc)
            conn.execute(EtlRun.__table__.insert().values(
                started_at=started, finished_at=finished, status="ok",
                rows_measurements=len(meas), rows_lithology=len(lith),
                rows_metrics=len(rows_metrics),
                details={"well_id": meta["well_id"], "quality": q},
            ))
        engine.dispose()
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="ETL raw drilling workbook -> canonical DB")
    parser.add_argument("--xlsx", default=os.getenv("XLSX_PATH", "/data/raw/data.xlsx"))
    parser.add_argument("--database-url", default=os.getenv("DATABASE_URL"))
    parser.add_argument("--export-csv", default=os.getenv("EXPORT_CSV_DIR"))
    parser.add_argument("--metrics-dir", default=os.getenv("METRICS_DIR"))
    parser.add_argument("--skip-db", action="store_true")
    args = parser.parse_args()

    database_url = args.database_url
    if database_url and database_url.startswith("postgresql://"):
        database_url = "postgresql+psycopg://" + database_url[len("postgresql://"):]
    res = run_etl(args.xlsx, database_url, args.export_csv, args.metrics_dir, load_db=not args.skip_db)
    q = res["quality"]
    print(f"ETL OK: well={res['meta']['well_id']} measurements={res['rows_measurements']} "
          f"lithology={res['rows_lithology']} metrics={res['rows_metrics']} "
          f"depth={q['depth_from_m']:.0f}-{q['depth_to_m']:.0f} m")


if __name__ == "__main__":
    main()
