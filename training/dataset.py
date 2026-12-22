"""dataset.py CACHE LAST_DAY : downloads the history once and writes CACHE/dataset.pkl.

Kept out of the repository: the readings belong to ANA and the weather to Open-Meteo (see docs/data.md).
"""

from __future__ import annotations

import datetime as dt
import json
import pickle
import sys
import time
import urllib.parse
from pathlib import Path

import numpy as np
import pandas as pd

from riopiracicaba.clean import hourly_level, plausible, to_hours
from riopiracicaba.sources import ANA, OPEN_METEO, download, parse_ana, parse_forecast
from riopiracicaba.stations import DOWNSTREAM, FAR, GAUGES, MAIN, NEAR, WEATHER_MODELS

START = pd.Timestamp("2015-07-20")
FIRST_FORECAST = 2024
"""Open-Meteo keeps the forecasts as they were issued from January 2024."""
REANALYSIS = "https://archive-api.open-meteo.com/v1/archive"


def cached(path: Path, url: str) -> str:
    if not path.exists():
        path.write_text(download(url, wait=30), encoding="utf-8")
        time.sleep(1)
    return path.read_text(encoding="utf-8")


def readings(cache: Path, last: dt.date) -> dict[str, pd.DataFrame]:
    tables = {}
    for gauge in GAUGES:
        years = []
        for year in range(2015, last.year + 1):
            until = min(dt.date(year, 12, 31), last)
            query = urllib.parse.urlencode(
                {"codEstacao": gauge.code, "dataInicio": f"01/01/{year}", "dataFim": f"{until:%d/%m/%Y}"}
            )
            years.append(parse_ana(cached(cache / f"ana-{gauge.code}-{year}.xml", f"{ANA}?{query}")))
        table = pd.concat(years)
        tables[gauge.code] = table[~table.index.duplicated()].loc["2015-07-01":]
    return tables


def weather(
    cache: Path, name: str, url: str, variable: str, first: str, last: str, **extra: str
) -> pd.DataFrame:
    places = {
        "latitude": ",".join(str(lat) for lat, _ in NEAR + FAR),
        "longitude": ",".join(str(lon) for _, lon in NEAR + FAR),
        "timezone": "America/Sao_Paulo",
        "start_date": first,
        "end_date": last,
        "hourly": variable,
    }
    text = cached(cache / f"{name}.json", f"{url}?{urllib.parse.urlencode(places | extra)}")
    return parse_forecast(json.loads(text), variable)


def forecast(cache: Path, last: dt.date, hours: pd.DatetimeIndex) -> pd.DataFrame:
    """Archived forecasts. Before them, reanalysis (ERA5) stands in: about as close to the gauges."""
    columns = {}
    for model in WEATHER_MODELS:
        halves = []
        for year in range(FIRST_FORECAST, last.year + 1):
            for first, end in (
                (dt.date(year, 1, 1), dt.date(year, 6, 30)),
                (dt.date(year, 7, 1), dt.date(year, 12, 31)),
            ):
                if first <= last:
                    name = f"forecast-{model}-{first}"
                    span = (str(first), str(min(end, last)))
                    halves.append(
                        weather(cache, name, OPEN_METEO, "precipitation_previous_day1", *span, models=model)
                    )
        table = pd.concat(halves)
        for zone in table:
            columns[f"{model}_{zone}"] = table[zone][~table.index.duplicated()].reindex(hours)
    issued = pd.DataFrame(columns)
    begins = issued.dropna(how="all").index.min()
    past = pd.concat(
        weather(
            cache,
            f"era5-{year}",
            REANALYSIS,
            "precipitation",
            f"{year}-01-01",
            f"{year}-12-31",
            models="era5",
        )
        for year in range(2015, begins.year + 1)
    ).reindex(hours)
    for column in issued:
        zone = "near" if column.endswith("near") else "far"
        issued.loc[issued.index < begins, column] = past[zone]
    return issued


def target(raw: pd.Series, downstream: pd.Series, hours: pd.DatetimeIndex) -> pd.Series:
    """The true level. Unlike the inputs, it may look at the readings that came later to drop broken ones."""
    raw = raw.where((raw > 0.8) & (raw < 8.5))
    raw = raw.where((raw - raw.rolling(5, center=True, min_periods=2).median()).abs() < 0.35)
    level = raw.resample("1h", label="right", closed="right").last().reindex(hours)
    day = level.rolling(24, center=True, min_periods=20)
    level = level.where((day.max() - day.min()) != 0)
    pair = pd.concat([level, downstream], axis=1).dropna()
    pair.columns = ["here", "there"]
    step = (pair["there"] / 0.25).round() * 0.25
    curve = pair["here"].groupby(step).median()[pair["here"].groupby(step).size() > 20]
    around = pd.concat([downstream.shift(k) for k in range(-6, 7)], axis=1)
    highest = np.interp(around.max(axis=1), curve.index, curve.values)
    lowest = np.interp(around.min(axis=1), curve.index, curve.values)
    odd = ((level > highest + 1) | (level < lowest - 1)) & around.notna().any(axis=1)
    return level.where(~odd)


def main() -> None:
    cache, last = Path(sys.argv[1]), dt.date.fromisoformat(sys.argv[2])
    cache.mkdir(parents=True, exist_ok=True)
    tables = readings(cache, last)
    end = tables[MAIN]["level"].last_valid_index().floor("h")
    hours = pd.date_range(START, end, freq="1h")
    data = to_hours(tables, forecast(cache, last, hours), hours)
    below = next(g for g in GAUGES if g.code == DOWNSTREAM)
    there = hourly_level(plausible(tables[DOWNSTREAM]["level"], below.lowest, below.highest), hours)
    truth = target(tables[MAIN]["level"], there, hours)
    (cache / "dataset.pkl").write_bytes(pickle.dumps({"hours": data, "target": truth}))
    print(f"{len(hours)} hours until {end}; {int((truth >= 3.5).sum())} of high water")


if __name__ == "__main__":
    main()
