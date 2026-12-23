"""train.py CACHE UNTIL OUT [SET] : trains on what was known by UNTIL. Without SET, all the sets of trees."""

from __future__ import annotations

import gzip
import json
import pickle
import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from riopiracicaba.clean import Hours
from riopiracicaba.inputs import tree_inputs
from riopiracicaba.model import SETS, TARGETS, without
from riopiracicaba.stations import MAIN

SEEDS = 3
GENERATION = "v2"
"""v1 was live on 22 December 2026 only: 7 river gauges, and trees averaged with a neural network."""
SHARED = {"n_estimators": 250, "learning_rate": 0.05, "num_leaves": 16, "subsample": 0.7, "subsample_freq": 1}
SHARED |= {"colsample_bytree": 0.4, "n_jobs": 2, "verbose": -1}
LEVEL = {"objective": "huber", "alpha": 0.3, "min_child_samples": 80, "reg_lambda": 10}
HIGHEST = {"objective": "quantile", "alpha": 0.9, "min_child_samples": 60, "reg_lambda": 5}


def lesson(hours: Hours, truth: pd.Series, target: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """What to learn (change from now, m), the weight of each hour, and the hours that are used.

    High water, floods and fast changes weigh more; of the quiet hours, one in four is enough."""
    now = hours.level[MAIN].to_numpy()
    quarter = np.arange(len(now)) % 4 == 0
    if target == "high12":
        whole = truth.shift(-12).notna() | truth.shift(-11).notna()
        steps = pd.concat([truth.shift(-k) for k in range(1, 13)], axis=1)
        highest = steps.max(axis=1).where(whole).to_numpy()
        change, top = np.maximum(highest - now, -0.5), np.fmax(now, highest)
        weight = 1.0 + 5 * (top >= 3) + 6 * (change > 0.4) + 5 * (top >= 4)
        quiet = weight == 1
    else:
        after = truth.shift(-TARGETS[target]).to_numpy()
        change, top = after - now, np.fmax(now, after)
        quiet = (top < 3) & (np.abs(change) <= 0.4)
        weight = 1.0 + 4 * (top >= 3) + 6 * (np.abs(change) > 0.4) + 4 * (top >= 4)
    return change, np.where(quiet, 4 * weight, weight), np.isfinite(change) & (~quiet | quarter)


def fit(
    x: pd.DataFrame, change: np.ndarray, weight: np.ndarray, rows: np.ndarray, target: str, seed: int
) -> lgb.Booster:
    model = lgb.LGBMRegressor(random_state=seed, **SHARED, **(HIGHEST if target == "high12" else LEVEL))
    model.fit(x[rows], change[rows], sample_weight=weight[rows])
    return model.booster_


def main() -> None:
    cache, until, out = Path(sys.argv[1]), pd.Timestamp(sys.argv[2]), Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    data = pickle.loads((cache / "dataset.pkl").read_bytes())
    hours, truth = data["hours"], data["target"]
    for name in sys.argv[4:] or SETS:
        seen = without(hours, SETS[name])
        for target, horizon in TARGETS.items():
            x = tree_inputs(seen, horizon)
            change, weight, rows = lesson(hours, truth, target)
            rows &= np.asarray(x.index + pd.Timedelta(hours=horizon) <= until)
            for seed in range(SEEDS):
                text = fit(x, change, weight, rows, target, seed).model_to_string()
                (out / f"{name}-{target}-{seed}.txt.gz").write_bytes(gzip.compress(text.encode(), mtime=0))
        print(name, "done", flush=True)
    meta = {"version": f"{until:%Y-%m-%d}-{GENERATION}", "trained_until": str(until), "seeds": SEEDS}
    (out / "meta.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
