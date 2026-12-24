"""The last months of readings, kept in a file so that each forecast only downloads the newest days."""

from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

import pandas as pd

from riopiracicaba.sources import SourceError, ana_readings, state_readings
from riopiracicaba.stations import ANA_GAUGES, GAUGES, MAIN, RUA_DO_PORTO, STATE_GAUGES, Gauge

HISTORY_DAYS = 130
"""The slowest inputs are the median level of the last 60 days and the rain of the last months."""
RECENT_DAYS = 3
"""These days are always downloaded again, because late readings may still arrive."""
USUAL_DAYS = 62
"""History that a gauge of the state needs: its usual level is a median of 60 days."""
STATE_NUMBERS = [g.level_id for g in STATE_GAUGES if g.level_id is not None]
LATE = pd.Timedelta(hours=2)
"""If the state network has nothing newer about the main river, ANA is asked too."""
MAIN_NUMBERS = [RUA_DO_PORTO, *(g.level_id for g in GAUGES if g.code == MAIN)]
NUMBERS = [n for g in GAUGES for n in (g.level_id, g.rain_id) if n is not None] + [RUA_DO_PORTO]


def default_path() -> Path:
    base = os.environ.get("RIOPIRACICABA_DATA")
    return (Path(base) if base else Path.home() / ".cache" / "riopiracicaba") / "readings.csv.gz"


def load(path: Path) -> pd.Series:
    """Values indexed by gauge number and local time."""
    if not path.exists():
        return pd.Series(dtype=float)
    table = pd.read_csv(path, parse_dates=["time"])
    return table.set_index(["number", "time"])["value"]


def _stack(parts: dict[int, pd.Series]) -> pd.Series:
    known = {number: values for number, values in parts.items() if len(values)}
    return pd.concat(known, names=["number", "time"]) if known else pd.Series(dtype=float)


def history(first: dt.date, last: dt.date) -> pd.Series:
    """Months of readings from ANA, under the numbers that the state network gives to the same gauges."""
    parts: dict[int, pd.Series] = {}
    for gauge in ANA_GAUGES:
        parts |= _numbered(gauge, ana_readings(gauge.code, first, last))
    return _stack(parts)


def _numbered(gauge: Gauge, table: pd.DataFrame) -> dict[int, pd.Series]:
    parts = {}
    if gauge.level_id is not None:
        parts[gauge.level_id] = table["level"].dropna() * 100
    if gauge.rain_id is not None:
        parts[gauge.rain_id] = table["rain"].dropna()
    return parts


def from_ana_while_it_answers(first: dt.date, last: dt.date) -> pd.Series:
    """What ANA has of these days, the main river first. It stops at the first gauge without an answer."""
    parts: dict[int, pd.Series] = {}
    for gauge in sorted(ANA_GAUGES, key=lambda g: g.code != MAIN):
        try:
            parts |= _numbered(gauge, ana_readings(gauge.code, first, last, tries=1))
        except SourceError:
            break
    return _stack(parts)


def by_day(numbers: list[int], first: dt.date, last: dt.date) -> list[pd.Series]:
    """Readings of the state network, one day a request, which is what it answers fastest."""
    days = [first + dt.timedelta(days=n) for n in range((last - first).days + 1)]
    return [_stack(state_readings(numbers, day, day)) for day in days]


def is_late(days: list[pd.Series], now: dt.datetime) -> bool:
    """Whether the newest reading of the main river is too old."""
    times = [
        day.loc[number].index.max()
        for day in days
        for number in MAIN_NUMBERS
        if len(day) and number in day.index.get_level_values("number")
    ]
    return not times or bool(now - max(times) > LATE)


def newest(first: dt.date, now: dt.datetime) -> list[pd.Series]:
    """The newest days from the state network and, if it is down or late, from ANA."""
    today = now.date()
    try:
        days = by_day(NUMBERS, first, today + dt.timedelta(days=1))  # its days are in UTC, which is ahead
    except SourceError:
        return [history(first, today)]
    if not is_late(days, now):
        return days
    recent = from_ana_while_it_answers(max(first, today - dt.timedelta(days=1)), today)
    return [recent, *days]  # where both have a reading, the last one stays


def usual_levels(kept: pd.Series, before: dt.date) -> list[pd.Series]:
    """The past of the gauges of the state, asked only when the file has none of them."""
    if kept.index.get_level_values("number").isin(STATE_NUMBERS).any():
        return []
    try:
        return by_day(STATE_NUMBERS, before - dt.timedelta(days=USUAL_DAYS), before - dt.timedelta(days=1))
    except SourceError:
        return []  # the model has trees for this case


def update(path: Path, now: dt.datetime) -> pd.Series:
    """Bring the file up to `now`. Months come from ANA the first time, the newest days from the state."""
    kept = load(path)
    today = now.date()
    recent = today - dt.timedelta(days=RECENT_DAYS - 1)
    oldest = today - dt.timedelta(days=HISTORY_DAYS)
    start = oldest
    if len(kept):
        times = kept.index.get_level_values("time")
        kept = kept[(times >= pd.Timestamp(oldest)) & (times < pd.Timestamp(recent))]
        if len(kept):
            start = min(recent, kept.index.get_level_values("time").max().date())
    if not len(kept):
        try:
            kept, start = history(oldest, recent), recent
        except SourceError:
            """The state network has it too."""
    past = usual_levels(kept, start) if len(kept) else []
    parts = [kept, *past, *newest(start, now)]
    parts = [part for part in parts if len(part)]
    if not parts:
        raise SourceError("the state network has no readings")
    table = pd.concat(parts)
    table = table[~table.index.duplicated(keep="last")].sort_index()
    path.parent.mkdir(parents=True, exist_ok=True)
    table.rename("value").reset_index().to_csv(path, index=False)
    return table


def by_gauge(table: pd.Series) -> dict[str, pd.DataFrame]:
    """`level` (m) and `rain` (mm) of each gauge. Rua do Porto completes the newest hours of the main one."""
    known = set(table.index.get_level_values("number"))
    empty = pd.Series(dtype=float, index=pd.DatetimeIndex([]))

    def values(number: int | None) -> pd.Series:
        return table.loc[number] if number in known else empty

    out = {}
    for gauge in GAUGES:
        level = values(gauge.level_id) / 100
        if gauge.code == MAIN:
            newer = values(RUA_DO_PORTO) / 100
            level = pd.concat([level, newer[newer.index > level.index.max()] if len(level) else newer])
        out[gauge.code] = pd.DataFrame({"level": level, "rain": values(gauge.rain_id)}).sort_index()
    return out
