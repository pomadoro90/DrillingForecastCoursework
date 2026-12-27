# -*- coding: utf-8 -*-
"""Build chart assets for the presentation from repository data.

Run from repository root:
    python coursework/presentation/build_assets.py
Requires matplotlib (and numpy/pandas). Screenshots are taken separately from the running dashboard.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager as fm

ROOT = Path(__file__).resolve().parents[2]
ASSETS = Path(__file__).resolve().parent / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)

# Fonts (Windows Segoe UI; fallback to DejaVu Sans)
for font_file in ("segoeui.ttf", "seguisb.ttf", "segoeuib.ttf"):
    p = Path("C:/Windows/Fonts") / font_file
    if p.exists():
        fm.fontManager.addfont(str(p))
plt.rcParams.update({
    "font.family": "Segoe UI" if any("Segoe" in f.name for f in fm.fontManager.ttflist) else "DejaVu Sans",
    "axes.edgecolor": "#CBD5E1",
    "text.color": "#0F1F33",
    "axes.labelcolor": "#475569",
    "xtick.color": "#64748B",
    "ytick.color": "#334155",
    "svg.fonttype": "none",
})

INK, MUTED, BLUE, ORANGE = "#0F1F33", "#64748B", "#2F6FED", "#F97316"
CLEAN = {
    "CNN": "CNN", "TCN": "TCN", "MT-TCN": "MT-TCN", "XGBoost": "XGBoost", "SVR": "SVR",
    "MT-CNN": "MT-CNN", "Ridge": "Ridge", "Naive Y(t-1)": "Naive",
    "CNN-M": "CNN", "CNN-P": "CNN", "TCN-M": "TCN", "TCN-P": "TCN",
    "XGB-M": "XGBoost", "XGB-P": "XGBoost", "SVR-M": "SVR", "SVR-P": "SVR",
    "LinearRegression (лучшая др. базовая)": "Linear",
}


def short(name: str) -> str:
    return CLEAN.get(name, name.replace("-M", "").replace("-P", ""))


def mae_chart(metrics: pd.DataFrame, target: str, color: str, out: str) -> None:
    df = metrics[metrics["target"] == target].sort_values("mae")
    df = df[df["model"] != "LinearRegression (лучшая др. базовая)"]
    labels = [short(m) for m in df["model"]]
    vals = df["mae"].to_numpy(float)
    is_cnn = np.array([m in ("CNN-M", "CNN-P") for m in df["model"]])
    is_ridge = np.array([m == "Ridge" for m in df["model"]])
    colors = [color if c else ("#94A3B8" if r else "#CBD5E1") for c, r in zip(is_cnn, is_ridge)]

    fig, ax = plt.subplots(figsize=(7.8, 4.7), dpi=220)
    y = np.arange(len(df))[::-1]
    bars = ax.barh(y, vals, height=0.62, color=colors, edgecolor="none", zorder=3)
    for yi, v, c, r in zip(y, vals, is_cnn, is_ridge):
        ax.text(v + max(vals) * 0.015, yi, f"{v:.3f}".replace(".", ","), va="center", ha="left",
                fontsize=10.5, color=INK if (c or r) else "#64748B", fontweight="bold" if c else "normal")
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=11.5, fontweight="bold" if False else "normal")
    for tick, c, r in zip(ax.get_yticklabels(), is_cnn, is_ridge):
        if c: tick.set_color(color); tick.set_fontweight("bold")
        elif r: tick.set_color(INK); tick.set_fontweight("bold")
    best = vals[np.argmax(is_cnn)]
    ridge_val = vals[np.argmax(is_ridge)]
    ax.axvline(ridge_val, color="#94A3B8", linestyle=(0, (4, 3)), linewidth=1.0, zorder=1)
    ax.text(ridge_val, len(df) - 0.15, " Ridge", color="#64748B", fontsize=8.5, va="bottom", ha="left")
    ax.set_xlim(0, float(vals.max()) * 1.17)
    ax.set_xlabel("MAE, " + ("кН·м" if target == "M" else "атм"), fontsize=10)
    ax.tick_params(axis="x", labelsize=9)
    ax.grid(axis="x", color="#EEF2F7", linewidth=1, zorder=0)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#E2E8F0")
    ax.tick_params(axis="y", length=0)
    fig.tight_layout(pad=0.3)
    fig.savefig(ASSETS / out, transparent=False, facecolor="white")
    plt.close(fig)
    print("saved", out, "best", best, "ridge", ridge_val)


def cover_profile() -> None:
    cw = ROOT / "coursework"
    meas = pd.read_csv(cw / "data" / "canonical" / "measurements.csv")
    test = meas[(meas["depth_m"] >= 5190) & (meas["depth_m"] <= 5411)].sort_values("depth_m")
    actual = test["torque_knm"].to_numpy(float)
    depths = test["depth_m"].to_numpy(float)
    # Ensemble forecast from the research archive if available (path can be overridden by env)
    import os
    preds_dir = Path(os.environ.get("RESEARCH_PREDS", r"C:\Users\cover\AppData\Local\Temp\opencode\allzip\experiments\preds")) / "6fc8b7a8f62d07d6"
    if preds_dir.exists():
        acc = None
        for seed in range(100, 110):
            f = preds_dir / f"seed{seed}.npz"
            if not f.exists():
                continue
            z = np.load(f)
            p = z["pred_test__CNN-M__M"].astype(float)
            acc = p if acc is None else acc + p
        pred = acc / 10.0 if acc is not None and len(acc) == len(actual) else actual
    else:
        pred = np.roll(actual, 1); pred[0] = actual[0]
    fig, ax = plt.subplots(figsize=(9.0, 4.8), dpi=200)
    fig.patch.set_alpha(0.0); ax.patch.set_alpha(0.0)
    x = depths - depths[0]
    ax.plot(x, actual, color="#60A5FA", linewidth=2.4, alpha=0.95)
    ax.fill_between(x, actual.min() - 1, actual, color="#3B82F6", alpha=0.10)
    ax.plot(x, pred, color="#FB923C", linewidth=2.0, alpha=0.95)
    ax.set_xlim(0, x.max()); ax.axis("off")
    fig.subplots_adjust(0, 0, 1, 1)
    fig.savefig(ASSETS / "cover_profile.png", transparent=True)
    plt.close(fig)
    print("saved cover_profile.png")


def main() -> None:
    raw = pd.read_csv(ROOT / "coursework" / "data" / "metrics" / "final_test.csv")
    metrics = pd.DataFrame({
        "target": raw["target"], "model": raw["model"],
        "mae": raw["test_MAE_ensemble"], "rmse": raw["test_RMSE_ensemble"], "r2": raw["test_R2_ensemble"],
    })
    mae_chart(metrics, "M", ORANGE, "chart_mae_m.png")
    mae_chart(metrics, "P", BLUE, "chart_mae_p.png")
    cover_profile()


if __name__ == "__main__":
    main()
