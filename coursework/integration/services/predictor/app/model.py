"""Neural architectures and checkpoint loader for the predictor service.

Architectures are copied from the research ``models.py`` (DrillingCNN / TCN).
Checkpoints produced by ``train.py`` contain the state dict together with the
feature list, z-score parameters, target names and window length, so the
service can reproduce inference without any extra configuration file.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.nn.utils.parametrizations import weight_norm

from .features import TARGET_INDEX, TARGET_UNIT

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Architectures (identical to research models.py)
# ---------------------------------------------------------------------------
class ConvEncoder(nn.Module):
    def __init__(self, in_channels: int, hidden: int = 32, n_layers: int = 2,
                 kernel_size: int = 3, dropout: float = 0.25):
        super().__init__()
        layers, ch = [], in_channels
        for _ in range(n_layers):
            layers += [
                nn.Conv1d(ch, hidden, kernel_size, padding=kernel_size // 2),
                nn.BatchNorm1d(hidden),
                nn.ReLU(),
                nn.Dropout(dropout),
            ]
            ch = hidden
        self.body = nn.Sequential(*layers)
        self.out_dim = 2 * hidden

    def forward(self, x):
        h = self.body(x)
        pooled = h.mean(dim=2)
        last = h[:, :, -1]
        return torch.cat([pooled, last], 1)


class DrillingCNN(nn.Module):
    def __init__(self, in_channels: int, n_heads: int = 1, hidden: int = 32,
                 n_layers: int = 2, kernel_size: int = 3, dropout: float = 0.0):
        super().__init__()
        self.encoder = ConvEncoder(in_channels, hidden, n_layers, kernel_size, dropout)
        self.heads = nn.ModuleList(
            [nn.Sequential(nn.Dropout(dropout), nn.Linear(self.encoder.out_dim, 1))
             for _ in range(n_heads)]
        )

    def forward(self, x):
        z = self.encoder(x)
        return torch.cat([head(z) for head in self.heads], dim=1)


class TemporalBlock(nn.Module):
    def __init__(self, cin: int, cout: int, k: int, dilation: int, dropout: float):
        super().__init__()
        self.pad = (k - 1) * dilation
        self.conv1 = weight_norm(nn.Conv1d(cin, cout, k, dilation=dilation))
        self.conv2 = weight_norm(nn.Conv1d(cout, cout, k, dilation=dilation))
        self.drop = nn.Dropout(dropout)
        self.down = nn.Conv1d(cin, cout, 1) if cin != cout else None

    def forward(self, x):
        h = self.drop(F.relu(self.conv1(F.pad(x, (self.pad, 0)))))
        h = self.drop(F.relu(self.conv2(F.pad(h, (self.pad, 0)))))
        res = x if self.down is None else self.down(x)
        return F.relu(h + res)


class TCN(nn.Module):
    def __init__(self, in_channels: int, n_heads: int = 1, channels: int = 32,
                 levels: int = 3, kernel_size: int = 3, dropout: float = 0.0):
        super().__init__()
        blocks, ch = [], in_channels
        for i in range(levels):
            blocks.append(TemporalBlock(ch, channels, kernel_size, 2 ** i, dropout))
            ch = channels
        self.body = nn.Sequential(*blocks)
        self.receptive_field = 1 + 2 * (kernel_size - 1) * (2 ** levels - 1)
        self.heads = nn.ModuleList([nn.Linear(channels, 1) for _ in range(n_heads)])

    def forward(self, x):
        z = self.body(x)[:, :, -1]
        return torch.cat([head(z) for head in self.heads], dim=1)


# ---------------------------------------------------------------------------
# Checkpoint loading
# ---------------------------------------------------------------------------
def _infer_cnn(state: dict[str, torch.Tensor]) -> dict[str, int]:
    w0 = state["encoder.body.0.weight"]
    n_heads = len({m.group(1) for k in state for m in [re.match(r"heads\.(\d+)\.", k)] if m})
    n_layers = len({m.group(1) for k in state for m in [re.match(r"encoder\.body\.(\d+)\.weight$", k)]
                    if m and state[k].ndim == 3})
    return {"in_channels": int(w0.shape[1]), "hidden": int(w0.shape[0]),
            "kernel_size": int(w0.shape[2]), "n_layers": n_layers, "n_heads": n_heads}


def _infer_tcn(state: dict[str, torch.Tensor]) -> dict[str, int]:
    weight_keys = [k for k in state if re.search(r"body\.\d+\.conv1\.(weight|parametrizations\.weight\.original0)$", k)]
    first = sorted(weight_keys)[0]
    w0 = state[first]
    levels = len({m.group(1) for k in weight_keys for m in [re.match(r"body\.(\d+)\.conv1\.", k)] if m})
    n_heads = len({m.group(1) for k in state for m in [re.match(r"heads\.(\d+)\.", k)] if m})
    return {"in_channels": int(w0.shape[1]), "channels": int(w0.shape[0]),
            "kernel_size": int(w0.shape[2]), "levels": levels, "n_heads": n_heads}


def build_from_checkpoint(state: dict[str, torch.Tensor]) -> tuple[nn.Module, str]:
    if any(k.startswith("encoder.") for k in state):
        p = _infer_cnn(state)
        model = DrillingCNN(**p)
        arch = "CNN"
    elif any(k.startswith("body.") for k in state):
        p = _infer_tcn(state)
        model = TCN(**p)
        arch = "TCN"
    else:
        raise ValueError("Unknown checkpoint architecture")
    model.load_state_dict(state, strict=True)
    model.eval()
    return model, arch


@dataclass
class LoadedModel:
    model_id: str
    display_name: str
    task: str
    architecture: str
    scenario: str
    features: list[str]
    targets: list[str]
    window: int
    x_mean: np.ndarray
    x_std: np.ndarray
    y_mean: np.ndarray
    y_std: np.ndarray
    nets: list[nn.Module]
    artifact: str
    artifact_size_kb: float
    description: str = ""
    n_params: int = 0
    metrics: dict[str, Any] = field(default_factory=dict)

    @property
    def n_models(self) -> int:
        return len(self.nets)

    def predict_scaled_window(self, x_window: np.ndarray) -> dict[str, float]:
        """Run one window ``[n_features, window]`` and return ensemble mean in physical units.

        For a single checkpoint the list ``nets`` contains one network; tuned
        champions are stored as ensembles of 10 seeds and averaged, exactly as
        in the research report.
        """
        tensor = torch.from_numpy(np.asarray(x_window, dtype=np.float32)).unsqueeze(0)
        with torch.no_grad():
            outs = np.stack([net(tensor).cpu().numpy()[0] for net in self.nets], axis=0)
        out = outs.mean(axis=0)
        result: dict[str, float] = {}
        for j, target in enumerate(self.targets):
            idx = TARGET_INDEX[target]
            value = float(out[j] * self.y_std[idx] + self.y_mean[idx])
            result[target] = value
        return result


class ModelRegistry:
    def __init__(self) -> None:
        self.models: dict[str, LoadedModel] = {}

    def __len__(self) -> int:
        return len(self.models)

    def __contains__(self, model_id: str) -> bool:
        return model_id in self.models

    def get(self, model_id: str) -> LoadedModel:
        if model_id not in self.models:
            raise KeyError(f"Unknown model_id: {model_id}. Available: {sorted(self.models)}")
        return self.models[model_id]

    @classmethod
    def from_dir(cls, models_dir: str | Path) -> "ModelRegistry":
        registry = cls()
        directory = Path(models_dir)
        if not directory.exists():
            log.warning("Models directory %s does not exist", directory)
            return registry
        for path in sorted(directory.glob("*.pt")):
            try:
                ckpt = torch.load(path, map_location="cpu", weights_only=False)
                states = ckpt.get("state_dicts") or [ckpt["state_dict"]]
                nets = []
                arch = ""
                for state in states:
                    net, arch = build_from_checkpoint(state)
                    nets.append(net)
                name = path.stem
                m = re.match(r"^(with_lags|no_lags)_(.+)$", name)
                scenario = m.group(1) if m else "unknown"
                display = m.group(2) if m else name
                targets = list(ckpt["targets"])
                task = "".join(targets)
                model = LoadedModel(
                    model_id=name, display_name=display, task=task, architecture=arch,
                    scenario=scenario, features=list(ckpt["features"]), targets=targets,
                    window=int(ckpt["window"]),
                    x_mean=np.asarray(ckpt["x_mean"], dtype=np.float64),
                    x_std=np.asarray(ckpt["x_std"], dtype=np.float64),
                    y_mean=np.asarray(ckpt["y_mean"], dtype=np.float64),
                    y_std=np.asarray(ckpt["y_std"], dtype=np.float64),
                    nets=nets, artifact=path.name,
                    artifact_size_kb=round(path.stat().st_size / 1024, 1),
                    description=(
                        f"{arch} ({scenario}), targets={','.join(targets)}, "
                        f"window={int(ckpt['window'])} m, features={len(ckpt['features'])}, "
                        f"ensemble={len(nets)}"
                    ),
                    n_params=sum(p.numel() for p in nets[0].parameters()),
                )
                registry.models[name] = model
                log.info("Loaded model %s (%s)", name, model.description)
            except Exception:  # noqa: BLE001
                log.exception("Failed to load model checkpoint %s", path)
        return registry


def target_unit(target: str) -> str:
    return TARGET_UNIT[target]
