#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Export ensemble predictions of tuned champions to DrillingMonitorApi seed.

Source: ``experiments/preds/<task_id>/seed*.npz`` from the research archive.
For every champion the predictions of 10 seeds (100..109) are averaged, mapped
to the ``forecasts.csv`` format of DrillingMonitorApi and appended to
``Data/Seed/forecasts.csv`` (existing rows for the same ModelName are replaced).

Models:
  CNN    : P from task 155b4f37ab68411e (CNN-P), M from task 6fc8b7a8f62d07d6 (CNN-M)
  MT-TCN : P from task 4406fdfe8e5dc61d, M from task 163d97536de35471
           (the best multi-task configuration differs between targets)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

CHAMPIONS = {
    "CNN": {
        "P": {"task": "155b4f37ab68411e", "model": "CNN-P"},
        "M": {"task": "6fc8b7a8f62d07d6", "model": "CNN-M"},
    },
    "MT-TCN": {
        "P": {"task": "4406fdfe8e5dc61d", "model": "MT-TCN"},
        "M": {"task": "163d97536de35471", "model": "MT-TCN"},
    },
}
DEFAULT_SEEDS = list(range(100, 110))
SPLITS = ("val", "test")


def load_ensemble(preds_dir: Path, task: str, model: str, target: str, split: str,
                  seeds: list[int], depth_ref: np.ndarray | None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (depth, y_true_PM, mean_prediction) for one task/target/split."""
    accum = None
    depth = None
    y_true = None
    n = 0
    for seed in seeds:
        f = preds_dir / task / f"seed{seed}.npz"
        if not f.exists():
            continue
        z = np.load(f)
        d = z[f"depth_{split}"].astype(float)
        if depth is None:
            depth = d
            y_true = z[f"y_{split}"].astype(float)  # columns [P, M]
        else:
            assert np.array_equal(depth, d), f"Depth grid mismatch in {f}"
        p = z[f"pred_{split}__{model}__{target}"].astype(float)
        accum = p if accum is None else accum + p
        n += 1
    if accum is None:
        raise FileNotFoundError(f"No seed files for task {task} ({model}, {target}) in {preds_dir}")
    return depth, y_true, accum / n


def metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    err = y_pred - y_true
    ss_tot = float(np.sum((y_true - y_true.mean()) ** 2))
    return {
        "n": int(len(y_true)),
        "mae": round(float(np.mean(np.abs(err))), 4),
        "rmse": round(float(np.sqrt(np.mean(err ** 2))), 4),
        "r2": round(1.0 - float(np.sum(err ** 2)) / ss_tot, 4),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preds-dir", required=True, help=".../experiments/preds extracted from research archive")
    ap.add_argument("--monitor-csv", required=True, help="path to DrillingMonitorApi Data/Seed/forecasts.csv")
    ap.add_argument("--summary-json", default="champion_forecasts_summary.json")
    ap.add_argument("--well-id", type=int, default=1)
    args = ap.parse_args()

    preds_dir = Path(args.preds_dir)
    monitor_csv = Path(args.monitor_csv)
    existing = pd.read_csv(monitor_csv)
    existing = existing[~existing["ModelName"].isin(CHAMPIONS.keys())].copy()
    next_id = int(existing["Id"].max()) + 1 if len(existing) else 1

    new_rows: list[dict] = []
    summary: dict = {}
    for model_name, spec in CHAMPIONS.items():
        per_depth: dict[float, dict] = {}
        summary[model_name] = {}
        for target in ("P", "M"):
            task = spec[target]["task"]
            model_file = spec[target]["model"]
            for split in SPLITS:
                depth, y_true, pred = load_ensemble(preds_dir, task, model_file, target, split, DEFAULT_SEEDS, None)
                j = 0 if target == "P" else 1
                summary[model_name].setdefault(f"{split}_{target}", {}).update(metrics(y_true[:, j], pred))
                for d, v in zip(depth, pred):
                    rec = per_depth.setdefault(float(d), {"depth": float(d), "P": None, "M": None, "k": 0})
                    rec[target] = float(v)
                    rec["k"] += 1
        for d in sorted(per_depth):
            rec = per_depth[d]
            if rec["P"] is None or rec["M"] is None:
                raise RuntimeError(f"Incomplete prediction at depth {d} for {model_name}")
            new_rows.append({
                "Id": next_id, "WellId": args.well_id, "Depth": int(round(rec["depth"])),
                "ModelName": model_name,
                "PredictedTorque": round(rec["M"], 6), "PredictedPressure": round(rec["P"], 6),
                "Source": "import",
            })
            next_id += 1

    out = pd.concat([existing, pd.DataFrame(new_rows)], ignore_index=True)
    out.to_csv(monitor_csv, index=False, encoding="utf-8")
    Path(args.summary_json).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Appended {len(new_rows)} rows for {list(CHAMPIONS)} to {monitor_csv}; total rows={len(out)}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
