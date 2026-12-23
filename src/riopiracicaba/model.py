"""The trained model: gradient-boosted trees, in one set for each group of gauges that may fall silent."""

from __future__ import annotations

import gzip
import json
from dataclasses import replace
from functools import cache
from importlib.resources import files
from typing import Any

import lightgbm as lgb
import numpy as np
import numpy.typing as npt
import pandas as pd

from riopiracicaba.clean import Hours
from riopiracicaba.inputs import tree_inputs
from riopiracicaba.stations import MAIN, STATE_GAUGES, UPSTREAM

HORIZONS = (6, 12)
TARGETS = {"level6": 6, "level12": 12, "high12": 12}
"""What is predicted, and how many hours of forecast rain it reads."""
STATE = tuple(gauge.code for gauge in STATE_GAUGES)
SETS: dict[str, tuple[str, ...]] = {"full": (), "no_upstream": (UPSTREAM,), "ana_only": STATE}
"""The gauges that each set of trees does without. A set is lost without a gauge it was trained with."""


def choose_set(level: pd.DataFrame) -> pd.Series:
    """The set to use at each hour, from the gauges that had arrived."""
    known = level[list(STATE)].notna()
    names = np.where(known[UPSTREAM], "full", np.where(known.any(axis=1), "no_upstream", "ana_only"))
    return pd.Series(names, index=level.index)


def without(hours: Hours, codes: tuple[str, ...]) -> Hours:
    return replace(hours, level=hours.level.drop(columns=list(codes)))


class Model:
    """Loads the weights of a folder with `meta.json` and `SET-TARGET-SEED.txt.gz` (LightGBM)."""

    def __init__(self, folder: Any = None) -> None:
        self.folder = files("riopiracicaba") / "weights" if folder is None else folder
        self.meta: dict[str, Any] = json.loads((self.folder / "meta.json").read_text(encoding="utf-8"))
        self._trees = cache(self._load)

    @property
    def version(self) -> str:
        return str(self.meta["version"])

    def _load(self, name: str) -> list[lgb.Booster]:
        packed = [(self.folder / f"{name}-{seed}.txt.gz").read_bytes() for seed in range(self.meta["seeds"])]
        return [lgb.Booster(model_str=gzip.decompress(text).decode()) for text in packed]

    def predict(self, hours: Hours, at: pd.DatetimeIndex) -> pd.DataFrame:
        """One row for each hour of `at`: the level now, in 6 h and in 12 h, `high12`, a level that the river
        should stay under in the next 12 hours about 9 times out of 10 (all in metres), and the `set` used."""
        out = pd.DataFrame({"level": hours.level[MAIN].reindex(at)})
        out[list(TARGETS)] = np.nan
        out["set"] = choose_set(hours.level.reindex(at))
        for name, rows in out[out["level"].notna()].groupby("set"):
            seen = without(hours, SETS[str(name)])
            for target, horizon in TARGETS.items():
                x = tree_inputs(seen, horizon).loc[rows.index]
                out.loc[rows.index, target] = rows["level"] + self._mean(f"{name}-{target}", x)
        return out

    def _mean(self, name: str, x: pd.DataFrame) -> npt.NDArray[np.float64]:
        return np.asarray(np.mean([tree.predict(x) for tree in self._trees(name)], axis=0))
