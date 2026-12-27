#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pack several single-seed checkpoints into one ensemble checkpoint.

Input checkpoints are produced by the research ``train_cnn`` (same format as
``train.py``: state_dict, features, x_mean/x_std, y_mean/y_std, targets, window).
The resulting file has ``state_dicts`` (list) instead of a single ``state_dict``;
the predictor averages the outputs of all networks.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import torch

META_KEYS = ("features", "x_mean", "x_std", "y_mean", "y_std", "targets", "window")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    ckpts = [torch.load(p, map_location="cpu", weights_only=False) for p in args.inputs]
    first = ckpts[0]
    out = {"state_dicts": [c["state_dict"] for c in ckpts]}
    for k in META_KEYS:
        out[k] = first[k]
    out["ensemble_sources"] = [Path(p).name for p in args.inputs]
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(out, out_path)
    print(f"Saved ensemble of {len(ckpts)} models to {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
