"""Raw readings into one row per hour. Row `t` holds only what had arrived by `t`."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from riopiracicaba.stations import GAUGES, MAIN

HELD = 3
"""A gauge that goes silent keeps its last level for this many hours."""


@dataclass(frozen=True)
class Hours:
    """Aligned hourly tables: level (m) and rain (mm) by gauge, and forecast rain (mm) by model and zone."""

    level: pd.DataFrame
    rain: pd.DataFrame
    forecast: pd.DataFrame


def plausible(level: pd.Series, lowest: float, highest: float) -> pd.Series:
    """Drop broken readings: out of range, stuck for a day, or a jump of over 60 cm that does not last."""
    level = level.where((level > lowest) & (level < highest)).dropna()
    if level.empty:
        return level
    usual = level.rolling("3h", closed="left").median()
    jump = (level - usual).abs() > 0.6
    steady = level.diff().abs() < 0.4
    lasting = jump & jump.shift(1, fill_value=False) & jump.shift(2, fill_value=False) & steady
    level = level[~jump | lasting]
    day = level.rolling("24h")
    stuck = day.max() - day.min() == 0
    return level[~(stuck & (level.index - level.index[0] > pd.Timedelta("1D")))]


def hourly_level(level: pd.Series, hours: pd.DatetimeIndex) -> pd.Series:
    return level.resample("1h", label="right", closed="right").last().reindex(hours).ffill(limit=HELD)


def hourly_rain(rain: pd.Series, hours: pd.DatetimeIndex) -> pd.Series:
    valid = rain.where((rain >= 0) & (rain < 60))
    total = valid.resample("1h", label="right", closed="right").sum(min_count=1).reindex(hours)
    return total.where(total < 120)


def silence_broken_rain(rain: pd.DataFrame) -> pd.DataFrame:
    """A gauge that says almost nothing for a month while the others measure rain is broken."""
    month = rain.rolling(24 * 30, min_periods=200).sum()
    usual = month.median(axis=1).to_numpy()[:, None]
    return rain.where(~((month < 0.15 * np.minimum(usual, 400)) & (usual > 60)))


def to_hours(readings: dict[str, pd.DataFrame], forecast: pd.DataFrame, hours: pd.DatetimeIndex) -> Hours:
    """Every gauge is held back by its usual delay, except the level of the main one."""
    level, rain = {}, {}
    for gauge in GAUGES:
        table = readings[gauge.code]
        if gauge.lowest is not None and gauge.highest is not None:
            kept = hourly_level(plausible(table["level"], gauge.lowest, gauge.highest), hours)
            level[gauge.code] = kept if gauge.code == MAIN else kept.shift(gauge.delay)
        if gauge.rain_id is not None:
            rain[gauge.code] = hourly_rain(table["rain"], hours).shift(gauge.delay)
    return Hours(pd.DataFrame(level), silence_broken_rain(pd.DataFrame(rain)), forecast.reindex(hours))
