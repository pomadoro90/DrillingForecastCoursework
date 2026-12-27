#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Local benchmark of the integrated contour (SQLite + CPU, no Docker required).

Measures:
  * ETL duration and row counts (if the DB is built from scratch);
  * single-point forecast latency (direct service call, no HTTP overhead);
  * batch forecast over the 222-point test interval: duration, throughput, metrics;
  * model artifact sizes and parameter counts.

Results are written to JSON and used in section 3.3 of the report.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COURSEWORK = ROOT.parent
for p in (str(ROOT), str(ROOT / "services" / "predictor"), str(ROOT / "services" / "etl")):
    if p not in sys.path:
        sys.path.insert(0, p)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from app.model import ModelRegistry  # noqa: E402
from app.repository import Repository  # noqa: E402
from app.service import ForecastService  # noqa: E402
from common.db import make_engine  # noqa: E402
from common.models import Base  # noqa: E402
from common.settings import Settings  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db-url", default=None, help="SQLite URL; if omitted a temporary DB is created by ETL")
    ap.add_argument("--models-dir", default=str(COURSEWORK / "models"))
    ap.add_argument("--out", default=str(COURSEWORK / "data" / "metrics" / "integration_benchmark.json"))
    ap.add_argument("--repeats", type=int, default=20)
    args = ap.parse_args()

    tmp_dir = None
    db_url = args.db_url
    etl_time = None
    if not db_url:
        tmp_dir = tempfile.TemporaryDirectory(prefix="cw_bench_")
        db_file = Path(tmp_dir.name) / "bench.db"
        db_url = f"sqlite:///{db_file.as_posix()}"
        from etl import run_etl
        t0 = time.perf_counter()
        res = run_etl(str(COURSEWORK / "data" / "raw" / "data.xlsx"), db_url, None,
                      str(COURSEWORK / "data" / "metrics"), load_db=True)
        etl_time = round(time.perf_counter() - t0, 2)
    else:
        res = {"rows_measurements": None, "rows_lithology": None, "rows_metrics": None}

    engine = make_engine(db_url)
    Base.metadata.create_all(engine)
    registry = ModelRegistry.from_dir(args.models_dir)
    repo = Repository(engine)
    repo.register_models(list(registry.models.values()))
    default_ids = ["with_lags_CNN-P", "with_lags_CNN-M"]
    service = ForecastService(repo, registry, default_ids)

    # --- single point latency ------------------------------------------------
    probe_depths = [5190.0, 5220.0, 5266.0, 5300.0, 5365.0, 5400.0, 5411.0]
    latencies: list[float] = []
    for _ in range(args.repeats):
        for d in probe_depths:
            r = service.predict("78929GB", d, persist=False)
            latencies.append(r["total_latency_ms"])
    arr = np.array(latencies)
    single = {
        "repeats_per_depth": args.repeats,
        "probe_depths": probe_depths,
        "calls": int(len(arr)),
        "mean_ms": round(float(arr.mean()), 2),
        "median_ms": round(float(statistics.median(arr)), 2),
        "p95_ms": round(float(np.percentile(arr, 95)), 2),
        "max_ms": round(float(arr.max()), 2),
        "throughput_points_per_s_single_worker": round(1000.0 / float(arr.mean()), 1),
        "note": "2 models (CNN-P for P, CNN-M for M), full feature building from SQLite history",
    }

    # --- batch over test interval --------------------------------------------
    t0 = time.perf_counter()
    batch = service.predict_range("78929GB", 5190.0, 5411.0, persist=True)
    batch_time = time.perf_counter() - t0
    batch_summary = {
        "depths": batch["depths_total"],
        "predictions": batch["predictions_written"],
        "duration_s": round(batch_time, 2),
        "throughput_predictions_per_s": round(batch["predictions_written"] / batch_time, 1),
        "duration_ms_reported": batch["duration_ms"],
        "metrics": batch["metrics"],
    }

    models = [{
        "model_id": m.model_id, "targets": m.targets, "window": m.window,
        "n_features": len(m.features), "n_params": m.n_params, "n_models": m.n_models,
        "artifact_size_kb": m.artifact_size_kb,
    } for m in registry.models.values()]

    out = {
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "environment": {
            "os": os.name, "python": sys.version.split()[0], "platform": sys.platform,
            "device": "cpu", "database": "sqlite (local benchmark)",
        },
        "etl": {
            "duration_s": etl_time,
            "rows_measurements": res.get("rows_measurements"),
            "rows_lithology": res.get("rows_lithology"),
            "rows_metrics": res.get("rows_metrics"),
        },
        "single_point": single,
        "batch_test_interval": batch_summary,
        "models": models,
    }
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    engine.dispose()
    if tmp_dir:
        tmp_dir.cleanup()


if __name__ == "__main__":
    main()
