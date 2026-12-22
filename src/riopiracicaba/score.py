"""Compare the logged forecasts with what the river did."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from riopiracicaba.live import Record
from riopiracicaba.model import HORIZONS
from riopiracicaba.sources import ISSUED
from riopiracicaba.stations import FLOOD_LEVEL, HIGH_WATER

REQUIRED = 0.8
"""The live test asks for at most 80% of the error of the best simple method, at both horizons."""
EVENT_GAP = pd.Timedelta("4D")
"""Crossings closer than this are the same flood."""


def errors(log: list[Record], level: pd.Series, horizon: int) -> pd.DataFrame:
    """Absolute errors (m) in the hours of high water, one column for each method."""
    rows = {}
    for record in log:
        hour = pd.Timestamp(record["hour"])
        truth = level.get(hour + pd.Timedelta(hours=horizon), np.nan)
        if pd.isna(truth) or max(record["level"], truth) < HIGH_WATER:
            continue
        said = {"stays": record["level"], "pace": record["pace"][str(horizon)]}
        said |= {kind: record[kind][str(horizon)] for kind in ISSUED if kind in record}
        rows[hour] = {method: abs(value - truth) for method, value in said.items()}
    return pd.DataFrame.from_dict(rows, orient="index")


def crossings(level: pd.Series, limit: float = FLOOD_LEVEL) -> list[pd.Timestamp]:
    """The first hour of each flood."""
    starts: list[pd.Timestamp] = []
    last: pd.Timestamp | None = None
    for hour in level.index[level >= limit]:
        if last is None or hour - last > EVENT_GAP:
            starts.append(hour)
        last = hour
    return starts


def warnings(log: list[Record], level: pd.Series, kind: str) -> dict[str, Any]:
    """Hours of notice for each flood, counted from when the forecast was issued, and false alarms."""
    issued = {
        pd.Timestamp(r["hour"]): pd.Timestamp(r["issued_at"])
        for r in log
        if kind in r and r[kind]["warning"] and r["level"] < FLOOD_LEVEL
    }
    notice: dict[str, float | None] = {}
    for start in crossings(level):
        first = [at for hour, at in issued.items() if start - pd.Timedelta("24h") <= hour < start]
        gained = (start - min(first)).total_seconds() / 3600 if first else 0.0
        notice[start.isoformat()] = round(gained, 1) if gained > 0 else None
    false = []
    last: pd.Timestamp | None = None
    for hour in sorted(issued):
        if last is None or hour - last > pd.Timedelta("24h"):
            ahead = level[hour : hour + pd.Timedelta("36h")]
            settled = level.index.max() >= hour + pd.Timedelta("12h")
            if settled and not (ahead >= FLOOD_LEVEL).any():
                false.append(hour.isoformat())
        last = hour
    return {"notice_hours": notice, "false_alarms": false}


def report(log: list[Record], level: pd.Series) -> dict[str, Any]:
    """Everything the live test looks at. `level` is hourly, in metres, indexed by local time."""
    out: dict[str, Any] = {"forecasts": len(log), "horizons": {}, "warnings": {}}
    for horizon in HORIZONS:
        table = errors(log, level, horizon)
        entry: dict[str, Any] = {"hours_of_high_water": len(table)}
        if len(table):
            mean = table.mean()
            rival = str(mean[["stays", "pace"]].idxmin())
            entry["error_m"] = {k: round(float(v), 3) for k, v in mean.items()}
            entry["best_simple"] = rival
            entry["ratio"] = {k: round(float(mean[k] / mean[rival]), 3) for k in ISSUED if k in mean}
        out["horizons"][str(horizon)] = entry
    for kind in ISSUED:
        out["warnings"][kind] = warnings(log, level, kind)
    return out
