"""The inputs of the models. Forecast rain is read up to the horizon; everything else stops at the hour."""

from __future__ import annotations

import pandas as pd

from riopiracicaba.clean import Hours
from riopiracicaba.stations import MAIN

AHEAD = 12
"""Hours of forecast rain that the inputs read."""


def pace(level: pd.Series, horizon: int) -> pd.Series:
    """The simple rival: the river keeps half of the pace of the last 3 hours, at most 2 m in all."""
    change = (level - level.shift(3)).fillna(0) / 3 * horizon * 0.5
    return level + change.clip(-2, 2)


def tree_inputs(hours: Hours, horizon: int) -> pd.DataFrame:
    """Levels, their recent changes, rain sums and forecast sums."""
    level, rain, forecast = hours.level, hours.rain, hours.forecast
    river = level[MAIN]
    x = {"level": river}
    for k in (1, 2, 3, 6, 12, 24, 48):
        x[f"d{k}"] = river - river.shift(k)
    x["max24"] = river.rolling(24, min_periods=6).max() - river
    x["min72"] = river - river.rolling(72, min_periods=12).min()
    x["mean7d"] = river.rolling(168, min_periods=48).mean()
    for code in level.columns:
        if code == MAIN:
            continue
        x[f"{code}_v"] = _over_usual(level[code])
        for k in (1, 3, 6, 12):
            x[f"{code}_d{k}"] = level[code] - level[code].shift(k)
    mean, median = rain.mean(axis=1), rain.median(axis=1)
    for k in (1, 3, 6, 12, 24, 48, 96):
        x[f"rain{k}"] = mean.rolling(k, min_periods=1).sum()
    for k in (6, 24):
        x[f"rainmax{k}"] = rain.rolling(k, min_periods=1).sum().max(axis=1)
        x[f"rainmed{k}"] = median.rolling(k, min_periods=1).sum()
    for days in (5, 20):
        x[f"soak{days}"] = _soak(mean, days)
    for zone in ("near", "far"):
        expected, worst = _zone(forecast, zone)
        for first, last in ((0, 3), (3, 6), (6, 12)):
            if first < horizon:
                steps = range(first + 1, min(last, horizon) + 1)
                x[f"fc_{zone}_{first}"] = _ahead(expected, steps)
                x[f"fcmax_{zone}_{first}"] = _ahead(worst, steps)
        x[f"fcbias_{zone}"] = (mean - expected).rolling(24, min_periods=12).sum()
    return pd.DataFrame(x).astype("float32")


def _over_usual(level: pd.Series) -> pd.Series:
    return level - level.rolling(1440, min_periods=240).median()


def _soak(rain: pd.Series, days: int) -> pd.Series:
    """How wet the soil is: rain that is forgotten by half every `days` days."""
    return rain.fillna(0).ewm(halflife=24 * days).mean() * 24


def _zone(forecast: pd.DataFrame, zone: str) -> tuple[pd.Series, pd.Series]:
    columns = forecast[[c for c in forecast.columns if c.endswith(zone)]]
    return columns.mean(axis=1), columns.max(axis=1)


def _ahead(rain: pd.Series, steps: range) -> pd.Series:
    return sum((rain.shift(-k) for k in steps), start=pd.Series(0.0, rain.index))
