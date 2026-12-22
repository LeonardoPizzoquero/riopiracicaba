"""train.py CACHE UNTIL OUT PART : trains on what was known by UNTIL. PART: trees, net-0, net-1, net-2, meta.

The parts are independent, so they can run at the same time. `net-*` needs PyTorch and is faster on a GPU.
"""

from __future__ import annotations

import gzip
import json
import pickle
import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from riopiracicaba.inputs import AHEAD, PAST, network_tables, scale, tree_inputs
from riopiracicaba.stations import MAIN

SEEDS = 3
NETWORK_SHARE = 0.4
STEPS = 1800
SHARED = {"n_estimators": 250, "learning_rate": 0.05, "num_leaves": 16, "subsample": 0.7, "subsample_freq": 1}
SHARED |= {"colsample_bytree": 0.4, "n_jobs": 2, "verbose": -1}


def scaling(past: pd.DataFrame, ahead: pd.DataFrame, until: pd.Timestamp) -> dict[str, dict[str, float]]:
    past, ahead = past[:until], ahead[:until]
    spread = {"mean": past.mean(), "std": past.std() + 1e-3, "ahead": ahead.std()}
    return {name: {k: float(v) for k, v in values.items()} for name, values in spread.items()}


def fit(x, change, weight, rows, out: Path, name: str, **settings) -> None:
    for seed in range(SEEDS):
        model = lgb.LGBMRegressor(random_state=seed, **SHARED, **settings)
        model.fit(x[rows], change[rows], sample_weight=weight[rows])
        text = model.booster_.model_to_string()
        (out / f"{name}-{seed}.txt.gz").write_bytes(gzip.compress(text.encode(), mtime=0))


def train_trees(hours, truth: pd.Series, until: pd.Timestamp, out: Path) -> None:
    """High water, floods and fast changes weigh more; of the quiet hours, one in four is enough."""
    now = hours.level[MAIN].to_numpy()
    index = truth.index
    quarter = np.arange(len(index)) % 4 == 0
    for horizon in (6, 12):
        x = tree_inputs(hours, horizon)
        known = np.asarray(index + pd.Timedelta(hours=horizon) <= until)
        after = truth.shift(-horizon).to_numpy()
        change, top = after - now, np.fmax(now, after)
        quiet = (top < 3) & (np.abs(change) <= 0.4)
        weight = 1 + 4.0 * (top >= 3) + 6.0 * (np.abs(change) > 0.4) + 4.0 * (top >= 4)
        weight = np.where(quiet, 4 * weight, weight)
        rows = np.isfinite(change) & known & (~quiet | quarter)
        settings = {"objective": "huber", "alpha": 0.3, "min_child_samples": 80, "reg_lambda": 10}
        fit(x, change, weight, rows, out, f"level{horizon}", **settings)
        if horizon == 12:
            whole = truth.shift(-12).notna() | truth.shift(-11).notna()
            steps = pd.concat([truth.shift(-k) for k in range(1, 13)], axis=1)
            highest = steps.max(axis=1).where(whole).to_numpy()
            rise, top = np.maximum(highest - now, -0.5), np.fmax(now, highest)
            weight = 1 + 5 * (top >= 3) + 6 * (rise > 0.4) + 5 * (top >= 4)
            rows = np.isfinite(rise) & known & ((weight > 1) | quarter)
            weight = np.where(weight > 1, weight, 4)
            settings = {"objective": "quantile", "alpha": 0.9, "min_child_samples": 60, "reg_lambda": 5}
            fit(x, rise, weight, rows, out, "high12", **settings)


def train_network(hours, truth: pd.Series, until: pd.Timestamp, out: Path, seed: int) -> None:
    import torch
    from network import Network

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tables = network_tables(hours)
    past, ahead = scale(*tables, scaling(*tables, until))
    ahead = np.concatenate([ahead, np.zeros((AHEAD, ahead.shape[1]), np.float32)])
    index, river = truth.index, hours.level[MAIN].to_numpy(np.float32)
    levels = np.stack([truth.shift(-k).to_numpy() for k in range(1, AHEAD + 1)], 1)
    change = (levels - hours.level[MAIN].to_numpy()[:, None]).astype(np.float32)
    late = np.stack([np.asarray(index + pd.Timedelta(hours=k) > until) for k in range(1, AHEAD + 1)], 1)
    change = np.where(late, np.nan, change)
    rows = np.flatnonzero(np.isfinite(river) & np.isfinite(change).any(1) & np.asarray(index < until))
    rows = rows[rows >= PAST]
    top = np.maximum(river[rows], river[rows] + np.nanmax(change[rows], 1))
    chance = 1 + 5 * (top >= 3) + 8 * (np.nanmax(np.abs(change[rows]), 1) > 0.4) + 6 * (top >= 4)
    chance = chance / chance.sum()
    data = [torch.tensor(a, device=device) for a in (past, ahead, change)]
    before = torch.arange(-PAST + 1, 1, device=device)
    after = torch.arange(1, AHEAD + 1, device=device)
    torch.manual_seed(seed)
    draw = np.random.default_rng(seed)
    net = Network(past.shape[1], ahead.shape[1]).to(device)
    optimizer = torch.optim.AdamW(net.parameters(), 2e-3, weight_decay=0.02)
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimizer, 2e-3, STEPS)
    average = None
    net.train()
    for step in range(STEPS):
        i = torch.as_tensor(draw.choice(rows, 256, p=chance), device=device)
        x, rain, y = data[0][i[:, None] + before], data[1][i[:, None] + after], data[2][i]
        rain = rain * torch.exp(0.25 * torch.randn(len(rain), 1, 1, device=device))
        x = x * (torch.rand(len(x), 1, x.shape[2], device=device) > 0.05)
        known = torch.isfinite(y)
        error = torch.nn.functional.huber_loss(
            net(x, rain), torch.nan_to_num(y), delta=0.15, reduction="none"
        )
        loss = (error * known).sum() / known.sum()
        optimizer.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        optimizer.step()
        schedule.step()
        if step >= STEPS * 0.7:
            state = net.state_dict()
            average = {
                k: v.detach() * (0.01 if average else 1) + (average[k] * 0.99 if average else 0)
                for k, v in state.items()
            }
    net.load_state_dict(average)
    net.cpu().eval()
    example = (torch.zeros(2, PAST, past.shape[1]), torch.zeros(2, AHEAD, ahead.shape[1]))
    names = {"past": {0: "batch"}, "ahead": {0: "batch"}, "change": {0: "batch"}}
    torch.onnx.export(
        net,
        example,
        str(out / f"net-{seed}.onnx"),
        input_names=["past", "ahead"],
        output_names=["change"],
        dynamic_axes=names,
        dynamo=False,
    )


def main() -> None:
    cache, until, out, part = Path(sys.argv[1]), pd.Timestamp(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
    out.mkdir(parents=True, exist_ok=True)
    data = pickle.loads((cache / "dataset.pkl").read_bytes())
    hours, truth = data["hours"], data["target"]
    if part == "trees":
        train_trees(hours, truth, until, out)
    elif part == "meta":
        meta = {
            "version": f"{until:%Y-%m-%d}",
            "trained_until": str(until),
            "seeds": SEEDS,
            "network_share": NETWORK_SHARE,
            "scaling": scaling(*network_tables(hours), until),
        }
        (out / "meta.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    else:
        train_network(hours, truth, until, out, int(part.removeprefix("net-")))
    print(part, "done", flush=True)


if __name__ == "__main__":
    main()
