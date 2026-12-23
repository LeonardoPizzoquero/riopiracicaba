"""MCP server: lets an AI agent read the forecast of the Piracicaba river."""

from __future__ import annotations

from typing import Any

from mcp.server import MCPServer

from riopiracicaba.chart import summary
from riopiracicaba.live import forecast, local_now, snapshot
from riopiracicaba.model import Model
from riopiracicaba.sources import SourceError
from riopiracicaba.stations import FLOOD_LEVEL

mcp = MCPServer("riopiracicaba")


@mcp.tool(structured_output=True)
def river_forecast() -> dict[str, Any]:
    """Level of the Piracicaba river in the city of Piracicaba (SP, Brazil) now and in 6 and 12 hours, in
    metres, with a warning when it may pass the overflow level in the next 12 hours. Takes about
    15 seconds, and 2 minutes the first time.

    This is an experiment and NOT an official warning: it has missed the start of floods and gives a few
    hours of notice at best. Always say so, and send people in danger to Defesa Civil (phone 199)."""
    try:
        record = forecast(Model(), snapshot(), local_now())
    except SourceError as problem:
        return {"error": str(problem), "official_warnings": "Defesa Civil, phone 199"}
    return {
        **record,
        "overflow_level": FLOOD_LEVEL,
        "summary_pt": summary(record),
        "official_warnings": "Defesa Civil, phone 199",
    }


def run() -> None:
    mcp.run()
