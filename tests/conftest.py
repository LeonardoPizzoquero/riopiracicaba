"""A made-up river: no real readings in the repository."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from riopiracicaba.clean import Hours, to_hours
from riopiracicaba.stations import FORECAST_COLUMNS, GAUGES

END = pd.Timestamp("2026-03-10 12:00")


def made_up_readings(end: pd.Timestamp = END, days: int = 100) -> dict[str, pd.DataFrame]:
    """A calm river with one flood at the end, every 15 minutes, for all the gauges."""
    times = pd.date_range(end=end, periods=days * 96, freq="15min")
    draw = np.random.default_rng(1)
    age = (end - times).total_seconds().to_numpy() / 3600
    flood = 3.2 * np.exp(-(((age - 6) / 12) ** 2))
    tables = {}
    for i, gauge in enumerate(GAUGES):
        base = 1.5 + 0.1 * i if (gauge.lowest or 0) < 5 else gauge.lowest + 2
        level = base + 0.1 * np.sin(age / 40) + flood + draw.normal(0, 0.005, len(times))
        rain = np.where((age > 8) & (age < 20), draw.exponential(0.8, len(times)), 0.0)
        tables[gauge.code] = pd.DataFrame({"level": level, "rain": rain}, index=times)
    return tables


def made_up_forecast(hours: pd.DatetimeIndex) -> pd.DataFrame:
    draw = np.random.default_rng(2)
    values = draw.exponential(0.3, (len(hours), len(FORECAST_COLUMNS)))
    return pd.DataFrame(values, index=hours, columns=list(FORECAST_COLUMNS))


@pytest.fixture(scope="session")
def readings() -> dict[str, pd.DataFrame]:
    return made_up_readings()


@pytest.fixture(scope="session")
def hours(readings: dict[str, pd.DataFrame]) -> Hours:
    index = pd.date_range(end=END + pd.Timedelta("24h"), periods=95 * 24, freq="1h")
    return to_hours(readings, made_up_forecast(index), index)


@pytest.fixture
def record() -> dict:
    said = {"6": 4.4, "12": 4.9, "high12": 5.3, "warning": True}
    return {
        "issued_at": "2026-03-10T12:35:00",
        "hour": "2026-03-10T12:00:00",
        "model": "test",
        "level": 3.9,
        "pace": {"6": 4.6, "12": 5.2},
        "set": "full",
        "silent_gauges": [],
        "day_old": said,
        "fresh": {**said, "6": 4.5},
    }
