"""Command line."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

from riopiracicaba.chart import picture, summary
from riopiracicaba.clean import hourly_level, plausible
from riopiracicaba.live import Snapshot, append, forecast, local_now, read_log, snapshot
from riopiracicaba.model import Model
from riopiracicaba.score import report
from riopiracicaba.sources import SourceError, state_readings
from riopiracicaba.stations import GAUGES, MAIN

NOTICE = "Experimento, não é alerta oficial. Em emergência, siga a Defesa Civil: 199."


RECENT_DAYS = 7


def recent(level: pd.Series, hour: pd.Timestamp) -> dict[str, Any]:
    """The hourly level of the last week, for the site. A missing hour is null."""
    last = level[hour - pd.Timedelta(days=RECENT_DAYS) : hour]
    values = [None if pd.isna(value) else round(float(value), 2) for value in last]
    return {"first_hour": last.index[0].isoformat(), "level": values}


def write_live(folder: Path, now_is: Snapshot, issued_at: dt.datetime) -> bool:
    """Log the forecast and refresh the files of the site. False if this hour was already there."""
    record = forecast(Model(), now_is, issued_at)
    if not append(folder, record):
        return False
    (folder / "latest.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    level = now_is.hours["day_old"].level[MAIN]
    (folder / "latest.svg").write_text(picture(level, record), encoding="utf-8", newline="\n")
    week = json.dumps(recent(level, now_is.hour))
    (folder / "recent.json").write_text(week + "\n", encoding="utf-8")
    return True


def river(first: dt.date, last: dt.date) -> pd.Series:
    """Hourly level of the main gauge, for the score."""
    gauge = next(g for g in GAUGES if g.code == MAIN)
    assert gauge.lowest is not None
    assert gauge.highest is not None
    assert gauge.level_id is not None
    parts = []
    while first <= last:
        parts.append(state_readings([gauge.level_id], first, first)[gauge.level_id])
        first += dt.timedelta(days=1)
    raw = pd.concat(parts) / 100
    raw = raw[~raw.index.duplicated()]
    hours = pd.date_range(raw.index.min().ceil("h"), raw.index.max().floor("h"), freq="1h")
    return hourly_level(plausible(raw, gauge.lowest, gauge.highest), hours)


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(
        prog="riopiracicaba",
        description="Level of the Piracicaba river 6 and 12 hours ahead. Not an official warning.",
    )
    commands = top.add_subparsers(dest="command", required=True)
    now = commands.add_parser("now", help="forecast with the latest public readings")
    now.add_argument("--json", action="store_true", help="print all the numbers")
    live = commands.add_parser("live", help="add this hour's forecast to a log folder")
    live.add_argument("folder", type=Path)
    score = commands.add_parser("score", help="compare a log folder with what the river did")
    score.add_argument("folder", type=Path)
    score.add_argument("--since", type=dt.date.fromisoformat, help="first day, such as 2027-01-01")
    score.add_argument("--until", type=dt.date.fromisoformat, help="last day")
    commands.add_parser("mcp", help="serve the forecast to AI agents (stdio)")
    return top


def run(options: argparse.Namespace) -> int:
    if options.command == "mcp":
        from riopiracicaba.mcp_server import run as serve  # noqa: PLC0415

        serve()
    elif options.command == "now":
        record = forecast(Model(), snapshot(), local_now())
        print(json.dumps(record, indent=1) if options.json else f"{summary(record)}\n{NOTICE}")
    elif options.command == "live":
        print(
            "logged"
            if write_live(options.folder, snapshot(), local_now())
            else "this hour was already logged"
        )
    else:
        first, last = options.since or dt.date.min, options.until or dt.date.max
        log = [r for r in read_log(options.folder) if first <= dt.date.fromisoformat(r["hour"][:10]) <= last]
        if not log:
            print("no forecasts in this period", file=sys.stderr)
            return 1
        begins, ends = (dt.date.fromisoformat(log[i]["hour"][:10]) for i in (0, -1))
        level = river(begins, min(ends + dt.timedelta(days=2), local_now().date()))
        print(json.dumps(report(log, level), indent=1))
    return 0


def main(arguments: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    options = parser().parse_args(arguments)
    try:
        return run(options)
    except SourceError as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
