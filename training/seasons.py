"""seasons.py CACHE [SET] : each pair of rainy seasons, by trees that never saw them. Development numbers.

These seasons helped to choose the inputs, so the result is kinder than a real test."""

from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from train import fit, lesson

from riopiracicaba.inputs import pace, tree_inputs
from riopiracicaba.model import SETS, TARGETS, without
from riopiracicaba.score import crossings
from riopiracicaba.stations import FLOOD_LEVEL, HIGH_WATER, MAIN

FOLDS = ((2015, 2020), (2016, 2021), (2017, 2022), (2018, 2023), (2019, 2024), (2025, 2026))
"""A season runs from July to June and is named after the year in which it starts."""


def unseen(hours, truth: pd.Series, name: str, target: str) -> pd.Series:
    x = tree_inputs(without(hours, SETS[name]), TARGETS[target])
    season = x.index.year - (x.index.month < 7)
    change, weight, rows = lesson(hours, truth, target)
    said = np.full(len(x), np.nan)
    for fold in FOLDS:
        inside = np.isin(season, fold)
        said[inside] = fit(x, change, weight, rows & ~inside, target, 0).predict(x[inside])
    return hours.level[MAIN] + said


def notice(high: pd.Series, level: pd.Series, truth: pd.Series) -> tuple[list[int], int]:
    """Hours of notice of each flood, and false alarms."""
    alarm = high.index[(high >= FLOOD_LEVEL) & (level < FLOOD_LEVEL)]
    gained = []
    for start in crossings(truth):
        first = alarm[(alarm >= start - pd.Timedelta("24h")) & (alarm < start)]
        gained.append(int((start - first[0]).total_seconds() // 3600) if len(first) else 0)
    begins = [h for i, h in enumerate(alarm) if i == 0 or h - alarm[i - 1] > pd.Timedelta("24h")]
    false = sum(not (truth[h : h + pd.Timedelta("36h")] >= FLOOD_LEVEL).any() for h in begins)
    return gained, false


def main() -> None:
    data = pickle.loads((Path(sys.argv[1]) / "dataset.pkl").read_bytes())
    hours, truth = data["hours"], data["target"]
    level = hours.level[MAIN]
    for name in sys.argv[2:] or SETS:
        for target, horizon in (("level6", 6), ("level12", 12)):
            after = truth.shift(-horizon)
            high = (np.fmax(level, after) >= HIGH_WATER) & after.notna() & level.notna()
            simple = min((rival - after)[high].abs().mean() for rival in (level, pace(level, horizon)))
            error = (unseen(hours, truth, name, target) - after)[high].abs().mean()
            line = f"{name:12s} {horizon:2d} h: {error:.3f} m, best simple {simple:.3f} m"
            print(line, f"{error / simple - 1:+.1%} ({high.sum()} hours)", flush=True)
        gained, false = notice(unseen(hours, truth, name, "high12"), level, truth)
        print(f"{name:12s} floods: hours of notice {gained}, false alarms {false}", flush=True)


if __name__ == "__main__":
    main()
