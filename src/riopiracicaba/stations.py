"""The gauges and places that the model was trained with. Changing them needs a new training."""

from __future__ import annotations

from dataclasses import dataclass

MAIN = "62705000"
"""Level of the Piracicaba river inside the city, by ANA."""

DOWNSTREAM = "62714000"
"""Level in Ártemis, downstream: used only to check the readings of the main gauge."""

FLOOD_LEVEL = 4.70
"""Metres. The press gives 4.68, 4.70 and 4.78 m for the overflow at Rua do Porto; not an official figure."""

HIGH_WATER = 3.5
"""Metres. The error is measured when the river is, or will be, at this level or higher."""


RUA_DO_PORTO = 30181
"""A second gauge, 100 m from the main one, within 5 cm of it. Its readings arrive in minutes, not in an hour,
so it completes the newest hours of the main gauge."""


@dataclass(frozen=True)
class Gauge:
    code: str
    river: str
    place: str
    lowest: float | None
    """Levels outside lowest..highest (metres) are broken readings. None: the gauge is used only for rain."""
    highest: float | None
    level_id: int | None
    """Numbers of the gauge in the state network (SIBH), for level and for rain."""
    rain_id: int | None
    delay: int = 1
    """Hours that its readings take to arrive. The model is trained with the same delay."""


ANA_GAUGES = (
    Gauge("62580600", "Jaguari", "Extrema", None, None, None, 9),
    Gauge("62606000", "Jaguari", "Pedreira", 0.64, 10.52, 9551, 15261),
    Gauge("62681000", "Atibaia", "Campinas", -0.16, 9.78, 9521, 15240),
    Gauge("62690500", "Atibaia", "Paulínia", -0.3, 12.46, 14617, 15177),
    Gauge("62693000", "Atibaia", "Americana", 0.0058, 12.7, 9480, 15234, delay=3),
    Gauge(MAIN, "Piracicaba", "Piracicaba", 0.8, 8.5, 14575, 445),
    Gauge("62707500", "Piracicaba", "Piracicaba (Luiz de Queiroz)", -1.0, 9.59, 15232, 446),
    Gauge(DOWNSTREAM, "Piracicaba", "Ártemis", 0.02, 9.0, 14878, None),
)
UPSTREAM = "s814"
"""Level at Santa Bárbara d'Oeste, 4 to 5 hours above the city. The model owes it most of its skill."""

STATE_GAUGES = (
    Gauge(UPSTREAM, "Piracicaba", "Santa Bárbara d'Oeste", 489.0, 501.0, 814, None, delay=0),
    Gauge("s638", "Piracicaba", "Americana (Aimaratá)", 0.0, 10.0, 638, None, delay=0),
    Gauge("s29695", "Ribeirão Quilombo", "Americana (Carioba)", 5.0, 15.0, 29695, None, delay=0),
    Gauge("s834", "Ribeirão Quilombo", "Sumaré", 0.5, 8.0, 834, None, delay=0),
    Gauge("s838", "Ribeirão Quilombo", "Americana (Av. Saudade)", 0.5, 10.0, 838, None, delay=0),
    Gauge("s812", "Corumbataí", "Rio Claro", 555.0, 566.0, 812, None, delay=0),
    Gauge("s841", "Corumbataí", "Piracicaba", -0.5, 10.0, 841, None, delay=0),
    Gauge("s30917", "Corumbataí", "Rio Claro (Batovi)", 529.0, 541.0, 30917, None, delay=0),
)
"""Gauges of the state alone. Their readings arrive in about 10 minutes. Some give metres above the sea."""

GAUGES = ANA_GAUGES + STATE_GAUGES
LEVEL_GAUGES = tuple(g.code for g in GAUGES if g.level_id is not None)
RAIN_GAUGES = tuple(g.code for g in GAUGES if g.rain_id is not None)

NEAR = ((-22.72, -47.65), (-22.55, -47.60), (-22.65, -47.20), (-22.80, -47.10))
FAR = ((-22.72, -46.80), (-22.90, -46.75), (-23.05, -46.45), (-22.85, -46.35))
"""Points of the rain forecast: the lower part of the basin, and the springs."""

WEATHER_MODELS = ("ecmwf_ifs025", "gfs_seamless", "icon_seamless")
FORECAST_COLUMNS = tuple(f"{model}_{zone}" for model in WEATHER_MODELS for zone in ("near", "far"))
