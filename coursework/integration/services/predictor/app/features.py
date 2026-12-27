"""Feature builder reproducing data_prep.py for online inference.

All rolling statistics and lags use only the current and previous depths inside
the current evaluation block (the same block boundaries as in the research
pipeline: train 3438-4900, val 4900-5150, test >= 5150).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
import pandas as pd

# Canonical DB column -> short feature name used during training
CANONICAL_TO_FEATURE = {
    "depth_m": "depth",
    "mud_density_in_g_cm3": "rho_in",
    "temp_out_c": "t_out",
    "methane_pct": "C1",
    "ethane_pct": "C2",
    "argillite_pct": "argillite",
    "rop_mh": "rop",
    "dmk_min_m": "dmk",
    "pressure_atm": "P",
    "torque_knm": "M",
}

# Target name -> index in y_mean / y_std (the arrays are always [P, M])
TARGET_INDEX = {"P": 0, "M": 1}
TARGET_UNIT = {"P": "atm", "M": "kN*m"}

DEFAULT_ROLL = 5
DEFAULT_N_LAGS = 3


class InsufficientHistoryError(ValueError):
    """Not enough valid previous points to build the model window."""


def block_start_for_depth(depth_m: float) -> float:
    """Left boundary of the depth block the point belongs to (as in data_prep)."""
    if depth_m < 4900:
        return 3438.0
    if depth_m < 5150:
        return 4900.0
    return 5150.0


def train_statistics(all_measurements: pd.DataFrame) -> tuple[float, list[str], str]:
    """Median of argillite and rock categories computed on the train block only."""
    train = all_measurements[
        (all_measurements["depth_m"] >= 3438) & (all_measurements["depth_m"] < 4900)
    ]
    arg_median = float(train["argillite_pct"].median())
    rock_cats = sorted(train["dominant_rock"].dropna().astype(str).unique().tolist())
    fill_rock = rock_cats[0] if rock_cats else "Алевролит"
    return arg_median, rock_cats, fill_rock


@dataclass
class FeatureMeta:
    features: list[str]
    roll: int
    n_lags: int
    lag_targets: list[str]
    rock_cats: list[str]
    arg_median: float
    fill_rock: str


def infer_meta(features: list[str], all_measurements: pd.DataFrame) -> FeatureMeta:
    """Infer window/lag settings from the saved feature list (no extra config)."""
    roll = DEFAULT_ROLL
    for f in features:
        m = re.search(r"_roll(?:mean|std)(\d+)$", f)
        if m:
            roll = int(m.group(1))
            break
    n_lags = 0
    lag_targets: list[str] = []
    for f in features:
        m = re.match(r"^(P|M)_lag(\d+)$", f)
        if m:
            n_lags = max(n_lags, int(m.group(2)))
            if m.group(1) not in lag_targets:
                lag_targets.append(m.group(1))
    arg_median, rock_cats, fill_rock = train_statistics(all_measurements)
    return FeatureMeta(features=list(features), roll=roll, n_lags=n_lags,
                       lag_targets=lag_targets, rock_cats=rock_cats,
                       arg_median=arg_median, fill_rock=fill_rock)


def build_raw_features(history: pd.DataFrame, meta: FeatureMeta) -> pd.DataFrame:
    """Compute raw (unscaled) feature columns for every row of `history`.

    Parameters
    ----------
    history : rows of one well within one depth block, sorted by depth_m.
    """
    h = history.sort_values("depth_m").reset_index(drop=True).copy()
    w = meta.roll
    out: dict[str, pd.Series] = {}

    # Base columns and current-point rolling statistics
    for canonical, short in CANONICAL_TO_FEATURE.items():
        if canonical not in h.columns:
            h[canonical] = np.nan

    arg_missing = h["argillite_pct"].isna()
    arg_filled = h["argillite_pct"].fillna(meta.arg_median)
    rock = h["dominant_rock"].fillna(meta.fill_rock).astype(str)

    def base_series(f: str) -> pd.Series | None:
        if f == "argillite_missing":
            return arg_missing.astype(float)
        if f.startswith("rock_"):
            name = f[len("rock_"):]
            return (rock == name).astype(float)
        if f == "argillite":
            return arg_filled
        for canonical, short in CANONICAL_TO_FEATURE.items():
            if f == short:
                return h[canonical].astype(float)
        return None

    # Pre-compute rolling stats for all needed windows.
    rop_means: dict[int, pd.Series] = {}
    c1_means: dict[int, pd.Series] = {}

    for f in meta.features:
        s = base_series(f)
        if s is not None:
            out[f] = s
            continue
        # target lags / rolling statistics (strictly past values: shift(1))
        m = re.match(r"^(P|M)_(lag|rollmean|rollstd)(\d+)$", f)
        if m:
            target, kind, num = m.group(1), m.group(2), int(m.group(3))
            col = "pressure_atm" if target == "P" else "torque_knm"
            y = h[col].astype(float)
            if kind == "lag":
                out[f] = y.shift(num)
            elif kind == "rollmean":
                out[f] = y.shift(1).rolling(num).mean()
            else:  # rollstd
                out[f] = y.shift(1).rolling(num).std()
            continue
        m = re.match(r"^(rop|C1)_rollmean(\d+)$", f)
        if m:
            kind, num = m.group(1), int(m.group(2))
            if kind == "rop":
                if num not in rop_means:
                    rop_means[num] = h["rop_mh"].astype(float).rolling(num).mean()
                out[f] = rop_means[num]
            else:
                if num not in c1_means:
                    c1_means[num] = h["methane_pct"].astype(float).rolling(num).mean()
                out[f] = c1_means[num]
            continue
        raise KeyError(f"Unsupported feature in checkpoint: {f}")

    return pd.DataFrame({f: out[f].to_numpy(dtype=np.float64) for f in meta.features})


def build_window(
    history: pd.DataFrame,
    all_measurements: pd.DataFrame,
    features: list[str],
    x_mean: np.ndarray,
    x_std: np.ndarray,
    window: int,
) -> np.ndarray:
    """Return scaled window ``[n_features, window]`` ending at the last history row.

    Raises ``InsufficientHistoryError`` if the window contains NaN or is shorter
    than required. The caller must pass history starting at the block boundary.
    """
    if len(history) < window:
        raise InsufficientHistoryError(
            f"Need {window} points in the block, got {len(history)}"
        )
    meta = infer_meta(features, all_measurements)
    raw = build_raw_features(history, meta)
    raw = raw.iloc[-window:]
    arr = raw.to_numpy(dtype=np.float64)
    if not np.isfinite(arr).all():
        bad_rows = np.where(~np.isfinite(arr).all(axis=1))[0]
        raise InsufficientHistoryError(
            f"Not enough valid history for window of {window} m "
            f"(non-finite features in {len(bad_rows)} rows, e.g. row -{window - bad_rows[0]})"
        )
    x = (arr - np.asarray(x_mean, dtype=np.float64)) / np.asarray(x_std, dtype=np.float64)
    return np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0).T.astype(np.float32)
