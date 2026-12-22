"""The trained model: gradient-boosted trees and a small neural network, averaged."""

from __future__ import annotations

import gzip
import json
from functools import cached_property
from importlib.resources import files
from typing import Any

import lightgbm as lgb
import numpy as np
import onnxruntime as ort
import pandas as pd

from riopiracicaba.clean import Hours
from riopiracicaba.inputs import AHEAD, PAST, Floats, network_tables, scale, tree_inputs
from riopiracicaba.stations import MAIN

HORIZONS = (6, 12)
BATCH = 512


class Model:
    """Loads the weights of a folder with `meta.json`, `*.txt.gz` (LightGBM) and `net-*.onnx`."""

    def __init__(self, folder: Any = None) -> None:
        self.folder = files("riopiracicaba") / "weights" if folder is None else folder
        self.meta: dict[str, Any] = json.loads((self.folder / "meta.json").read_text(encoding="utf-8"))
        self.seeds = range(self.meta["seeds"])

    @property
    def version(self) -> str:
        return str(self.meta["version"])

    @cached_property
    def _networks(self) -> list[ort.InferenceSession]:
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        return [
            ort.InferenceSession((self.folder / f"net-{seed}.onnx").read_bytes(), options)
            for seed in self.seeds
        ]

    @cached_property
    def _trees(self) -> dict[str, list[lgb.Booster]]:
        return {
            name: [
                lgb.Booster(
                    model_str=gzip.decompress((self.folder / f"{name}-{seed}.txt.gz").read_bytes()).decode()
                )
                for seed in self.seeds
            ]
            for name in ("level6", "level12", "high12")
        }

    def predict(self, hours: Hours, at: pd.DatetimeIndex) -> pd.DataFrame:
        """One row for each hour of `at`: the level now, in 6 h and in 12 h, and `high12`, a level that the
        river should stay under in the next 12 hours about 9 times out of 10. Metres."""
        now = hours.level[MAIN].reindex(at)
        network = self._network(hours, at)
        share = float(self.meta["network_share"])
        out = pd.DataFrame({"level": now})
        for horizon in HORIZONS:
            x = tree_inputs(hours, horizon).loc[at]
            trees = self._mean(f"level{horizon}", x)
            out[f"level{horizon}"] = now + (1 - share) * trees + share * network[:, horizon - 1]
            if horizon == 12:
                out["high12"] = now + self._mean("high12", x)
        return out.where(now.notna())

    def _mean(self, name: str, x: pd.DataFrame) -> Floats:
        return np.asarray(np.mean([tree.predict(x) for tree in self._trees[name]], axis=0))

    def _network(self, hours: Hours, at: pd.DatetimeIndex) -> Floats:
        past, ahead = scale(*network_tables(hours), self.meta["scaling"])
        rows = hours.level.index.get_indexer(at)
        if (rows < PAST).any():
            raise ValueError(f"the network needs {PAST} hours of history before each forecast")
        ahead = np.concatenate([ahead, np.zeros((AHEAD, ahead.shape[1]), np.float32)])
        parts = []
        for start in range(0, len(rows), BATCH):
            chosen = rows[start : start + BATCH, None]
            feed = {
                "past": past[chosen + np.arange(-PAST + 1, 1)],
                "ahead": ahead[chosen + np.arange(1, AHEAD + 1)],
            }
            parts.append(np.mean([net.run(None, feed)[0] for net in self._networks], axis=0))
        return np.concatenate(parts)
