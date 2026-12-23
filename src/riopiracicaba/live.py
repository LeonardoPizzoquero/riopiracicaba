"""The forecast of this hour, and the log where each forecast is written before the river answers."""

from __future__ import annotations

import datetime as dt
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any, NamedTuple
from zoneinfo import ZoneInfo

import pandas as pd

from riopiracicaba.archive import HISTORY_DAYS, by_gauge, default_path, update
from riopiracicaba.clean import Hours, to_hours
from riopiracicaba.inputs import AHEAD, pace
from riopiracicaba.model import HORIZONS, Model, choose_set
from riopiracicaba.sources import SourceError, forecasts
from riopiracicaba.stations import FLOOD_LEVEL, LEVEL_GAUGES, MAIN

LOCAL = ZoneInfo("America/Sao_Paulo")
RAIN_DAYS = 3
"""Past days of rain forecasts: the inputs compare the last 24 hours with what fell."""
OLDEST = pd.Timedelta(hours=6)
"""With older readings than this there is no forecast."""

Record = dict[str, Any]


class Snapshot(NamedTuple):
    hour: pd.Timestamp
    hours: dict[str, Hours]
    """The hourly tables, with the `day_old` and with the `fresh` rain forecast."""


def local_now() -> dt.datetime:
    return dt.datetime.now(LOCAL).replace(tzinfo=None, microsecond=0)


def snapshot(now: dt.datetime | None = None, archive: Path | None = None) -> Snapshot:
    """Download everything that is needed for a forecast now. The readings are kept in `archive`."""
    now = now or local_now()
    tables = by_gauge(update(archive or default_path(), now))
    last = tables[MAIN]["level"].last_valid_index()
    if last is None or now - last > OLDEST:
        raise SourceError(f"the main gauge has no reading since {last or 'the start of the history'}")
    hour = last.floor("h")
    hours = pd.date_range(end=hour + pd.Timedelta(hours=AHEAD), periods=(HISTORY_DAYS - 1) * 24, freq="1h")
    rain = forecasts(RAIN_DAYS)
    return Snapshot(hour, {kind: to_hours(tables, table, hours) for kind, table in rain.items()})


def forecast(model: Model, now_is: Snapshot, issued_at: dt.datetime) -> Record:
    """A forecast as plain data. Levels in metres, local time."""
    hour = now_is.hour
    at = pd.DatetimeIndex([hour])
    known = next(iter(now_is.hours.values())).level
    river = known[MAIN]
    if pd.isna(river[hour]):
        raise SourceError(f"the reading of {hour} was refused as broken")
    record: Record = {
        "issued_at": issued_at.isoformat(),
        "hour": hour.isoformat(),
        "model": model.version,
        "level": round(float(river[hour]), 2),
        "pace": {str(h): round(float(pace(river, h)[hour]), 2) for h in HORIZONS},
        "set": str(choose_set(known.loc[at]).iloc[0]),
        "silent_gauges": [code for code in LEVEL_GAUGES if pd.isna(known[code][hour])],
    }
    for kind, hours in now_is.hours.items():
        row = model.predict(hours, at).iloc[0]
        record[kind] = {
            **{str(h): round(float(row[f"level{h}"]), 2) for h in HORIZONS},
            "high12": round(float(row["high12"]), 2),
            "warning": bool(row["high12"] >= FLOOD_LEVEL),
        }
    return record


def log_path(folder: Path, hour: str) -> Path:
    return folder / f"forecasts-{hour[:7]}.jsonl"


def read_log(folder: Path) -> Iterator[Record]:
    for path in sorted(folder.glob("forecasts-*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            yield json.loads(line)


def append(folder: Path, record: Record) -> bool:
    """Write a forecast once. An hour that is already in the log is never changed."""
    folder.mkdir(parents=True, exist_ok=True)
    path = log_path(folder, record["hour"])
    if path.exists() and any(r["hour"] == record["hour"] for r in read_log(folder)):
        return False
    with path.open("a", encoding="utf-8", newline="\n") as log:
        log.write(json.dumps(record) + "\n")
    return True
