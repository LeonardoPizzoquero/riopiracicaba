"""Public data: river and rain readings from ANA and the state network, rain forecasts from Open-Meteo."""

from __future__ import annotations

import datetime as dt
import json
import re
import time
import urllib.parse
import urllib.request
from collections.abc import Iterable, Sequence
from typing import Any

import pandas as pd

from riopiracicaba.stations import FAR, FORECAST_COLUMNS, NEAR, WEATHER_MODELS

ANA = "http://telemetriaws1.ana.gov.br/ServiceANA.asmx/DadosHidrometeorologicos"
"""Telemetry of ANA, the federal agency: months in seconds, but its newest reading is an hour old."""
STATE = "https://cth.daee.sp.gov.br/sibh/api/v2/measurements"
"""SIBH, the network of SP Águas: readings of ANA and gauges of the state. Quick only for a few days."""
OPEN_METEO = "https://previous-runs-api.open-meteo.com/v1/forecast"
AGENT = {"User-Agent": "riopiracicaba (https://github.com/LeonardoPizzoquero/riopiracicaba)"}
ROW = re.compile(r"<DadosHidrometereologicos .*?</DadosHidrometereologicos>", re.S)
FIELD = re.compile(r"<(\w+)>([^<]*)</")
PER_REQUEST = 8
UTC_OFFSET = pd.Timedelta(hours=3)
ISSUED = {"day_old": "precipitation_previous_day1", "fresh": "precipitation"}
"""day_old: each hour as forecast 24 hours before, which is what the model was trained with. fresh: the latest
run."""


class SourceError(RuntimeError):
    """A public service did not answer, or answered something that cannot be read."""


def download(url: str, tries: int = 4, wait: float = 5.0, timeout: float = 60.0) -> str:
    problem: Exception | None = None
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(
                urllib.request.Request(url, headers=AGENT), timeout=timeout
            ) as answer:
                return str(answer.read().decode("utf-8", "replace"))
        except OSError as error:
            problem = error
            if attempt < tries - 1:
                time.sleep(wait * (attempt + 1))
    raise SourceError(f"{urllib.parse.urlsplit(url).hostname} did not answer: {problem}")


def _number(text: str | None) -> float | None:
    return float(text.replace(",", ".")) if text and text.strip() else None


def parse_ana(xml: str) -> pd.DataFrame:
    """The answer of ANA as a table indexed by local time: `level` in metres and `rain` in millimetres."""
    rows = []
    for block in ROW.findall(xml):
        fields = dict(FIELD.findall(block))
        level = _number(fields.get("Nivel"))
        moment = dt.datetime.fromisoformat(fields["DataHora"].strip())
        rows.append((moment, None if level is None else level / 100, _number(fields.get("Chuva"))))
    table = pd.DataFrame(rows, columns=["time", "level", "rain"]).astype(
        {"time": "datetime64[ns]", "level": float, "rain": float}
    )
    return table.sort_values("time").drop_duplicates("time").set_index("time")


def ana_readings(code: str, first: dt.date, last: dt.date, tries: int = 2) -> pd.DataFrame:
    """Readings of one gauge. ANA refuses parallel requests, so ask for one gauge at a time."""
    query = {"codEstacao": code, "dataInicio": f"{first:%d/%m/%Y}", "dataFim": f"{last:%d/%m/%Y}"}
    return parse_ana(download(f"{ANA}?{urllib.parse.urlencode(query)}", tries=tries, timeout=30))


def parse_state(answer: dict[str, Any], numbers: Iterable[int]) -> dict[int, pd.Series]:
    """Values of each gauge by local time. The network answers in UTC."""
    wanted = {str(number): number for number in numbers}
    rows: dict[int, dict[pd.Timestamp, float]] = {number: {} for number in wanted.values()}
    for item in answer["measurements"]:
        number = wanted.get(str(item["station_prefix_id"]))
        if number is None or item["value"] is None:
            continue
        moment = pd.Timestamp(item["date"].replace("/", "-")) - UTC_OFFSET
        rows[number][moment] = float(item["value"])
    return {
        number: pd.Series(values, index=pd.DatetimeIndex(list(values)), dtype=float).sort_index()
        for number, values in rows.items()
    }


def state_readings(numbers: Sequence[int], first: dt.date, last: dt.date) -> dict[int, pd.Series]:
    """Readings of the state network between two days (UTC), in its own units: cm and mm."""
    out: dict[int, pd.Series] = {}
    for start in range(0, len(numbers), PER_REQUEST):
        group = numbers[start : start + PER_REQUEST]
        query = [("station_prefix_ids[]", str(number)) for number in group]
        query += [("start_date", f"{first} 00:00"), ("end_date", f"{last} 23:59")]
        out |= parse_state(_json(f"{STATE}?{urllib.parse.urlencode(query)}"), group)
    return out


def _json(url: str) -> Any:
    try:
        return json.loads(download(url))
    except json.JSONDecodeError as error:
        raise SourceError(f"{urllib.parse.urlsplit(url).hostname} sent something that is not JSON") from error


def parse_forecast(answer: list[dict[str, Any]], variable: str) -> pd.DataFrame:
    """Hourly rain (mm) of one weather model, as the mean of the near and of the far points."""
    hours = pd.to_datetime(answer[0]["hourly"]["time"])
    points = pd.DataFrame({i: place["hourly"][variable] for i, place in enumerate(answer)}, index=hours)
    points = points.astype(float)
    near = list(range(len(NEAR)))
    far = list(range(len(NEAR), len(NEAR) + len(FAR)))
    return pd.DataFrame({"near": points[near].mean(axis=1), "far": points[far].mean(axis=1)})


def forecasts(past_days: int, ahead_days: int = 3) -> dict[str, pd.DataFrame]:
    """The rain forecasts, `day_old` and `fresh`, one column for each weather model and zone."""
    parts: dict[str, dict[str, pd.Series]] = {kind: {} for kind in ISSUED}
    for model in WEATHER_MODELS:
        query = urllib.parse.urlencode(
            {
                "latitude": ",".join(str(lat) for lat, _ in NEAR + FAR),
                "longitude": ",".join(str(lon) for _, lon in NEAR + FAR),
                "hourly": ",".join(ISSUED.values()),
                "models": model,
                "timezone": "America/Sao_Paulo",
                "past_days": past_days,
                "forecast_days": ahead_days,
            }
        )
        answer = _json(f"{OPEN_METEO}?{query}")
        for kind, variable in ISSUED.items():
            zones = parse_forecast(answer, variable)
            for zone in zones:
                parts[kind][f"{model}_{zone}"] = zones[zone]
    return {kind: pd.DataFrame(columns)[list(FORECAST_COLUMNS)] for kind, columns in parts.items()}
