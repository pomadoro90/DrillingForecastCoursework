"""Feature-builder tests: exact reproduction of the research inference pipeline."""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.features import block_start_for_depth, build_window
from app.model import ModelRegistry


def test_block_boundaries():
    assert block_start_for_depth(3438) == 3438
    assert block_start_for_depth(4899) == 3438
    assert block_start_for_depth(4900) == 4900
    assert block_start_for_depth(5149) == 4900
    assert block_start_for_depth(5150) == 5150
    assert block_start_for_depth(6000) == 5150


def test_reference_seed0_metrics_reproduced():
    """The saved reference checkpoints must reproduce train.py seed 0 metrics.

    Reference run evaluated on test depths 5170..5411 (242 points). Values below
    are from experiments/reference/metrics_all_runs.csv for seed 0.
    """
    from conftest import DATA_CANONICAL, MODELS_DIR

    df = pd.read_csv(DATA_CANONICAL / "measurements.csv")
    reg = ModelRegistry.from_dir(MODELS_DIR / "reference")
    expected = {
        ("with_lags_CNN-P", "P"): {"mae": 1.768926, "r2": 0.562930},
        ("with_lags_CNN-M", "M"): {"mae": 0.576535, "r2": -0.801042},
        ("with_lags_MT-CNN", "P"): {"mae": 1.683465, "r2": 0.597100},
        ("with_lags_MT-CNN", "M"): {"mae": 0.317654, "r2": 0.320372},
    }
    depths = df.loc[(df.depth_m >= 5170) & (df.depth_m <= 5411), "depth_m"].tolist()
    assert len(depths) == 242
    for (model_id, target), exp in expected.items():
        model = reg.get(model_id)
        preds = []
        for d in depths:
            hist = df[(df.depth_m >= block_start_for_depth(d)) & (df.depth_m <= d)]
            x = build_window(hist, df, model.features, model.x_mean, model.x_std, model.window)
            preds.append(model.predict_scaled_window(x)[target])
        actual = df.loc[(df.depth_m >= 5170) & (df.depth_m <= 5411),
                        "pressure_atm" if target == "P" else "torque_knm"].to_numpy(float)
        preds = np.array(preds)
        mae = float(np.mean(np.abs(preds - actual)))
        r2 = 1 - float(np.sum((preds - actual) ** 2)) / float(np.sum((actual - actual.mean()) ** 2))
        assert abs(mae - exp["mae"]) < 2e-3, (model_id, target, mae, exp["mae"])
        assert abs(r2 - exp["r2"]) < 2e-3, (model_id, target, r2, exp["r2"])


def test_tuned_ensembles_reproduce_champion_quality():
    """Deployed tuned ensembles (10 seeds) on the 222-point test interval 5190..5411.

    Article / final_test.csv: CNN-P MAE 1.324, R2 0.739; CNN-M MAE 0.224, R2 0.608.
    Retrained checkpoints may differ in the third decimal due to library versions.
    """
    from conftest import DATA_CANONICAL, MODELS_DIR

    df = pd.read_csv(DATA_CANONICAL / "measurements.csv")
    reg = ModelRegistry.from_dir(MODELS_DIR)
    assert set(reg.models) == {"with_lags_CNN-P", "with_lags_CNN-M"}
    test = df[(df.depth_m >= 5190) & (df.depth_m <= 5411)]
    depths = test["depth_m"].tolist()
    expected = {
        ("with_lags_CNN-P", "P"): {"mae": 1.3256, "r2": 0.7394, "column": "pressure_atm"},
        ("with_lags_CNN-M", "M"): {"mae": 0.2240, "r2": 0.6126, "column": "torque_knm"},
    }
    for (model_id, target), exp in expected.items():
        model = reg.get(model_id)
        assert model.n_models == 10 and model.window == 6
        preds = []
        for d in depths:
            hist = df[(df.depth_m >= block_start_for_depth(d)) & (df.depth_m <= d)]
            x = build_window(hist, df, model.features, model.x_mean, model.x_std, model.window)
            preds.append(model.predict_scaled_window(x)[target])
        actual = test[exp["column"]].to_numpy(float)
        preds = np.array(preds)
        mae = float(np.mean(np.abs(preds - actual)))
        r2 = 1 - float(np.sum((preds - actual) ** 2)) / float(np.sum((actual - actual.mean()) ** 2))
        assert abs(mae - exp["mae"]) < 3e-2, (model_id, mae, exp["mae"])
        assert abs(r2 - exp["r2"]) < 2e-2, (model_id, r2, exp["r2"])
