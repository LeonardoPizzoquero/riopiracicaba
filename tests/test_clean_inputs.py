from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from conftest import END, made_up_forecast, made_up_readings
from riopiracicaba.clean import Hours, hourly_rain, plausible, silence_broken_rain, to_hours
from riopiracicaba.inputs import network_tables, pace, tree_inputs
from riopiracicaba.stations import LEVEL_GAUGES, MAIN


def series(values: list[float], freq: str = "15min") -> pd.Series:
    return pd.Series(values, index=pd.date_range("2026-01-01", periods=len(values), freq=freq), dtype=float)


def test_a_spike_is_dropped_and_a_lasting_change_is_kept() -> None:
    spike = series([2.0] * 12 + [6.0] + [2.01] * 12)
    assert plausible(spike, 0.8, 8.5).max() < 3
    lasting = series([2.0] * 12 + [3.0] * 12)
    assert plausible(lasting, 0.8, 8.5).iloc[-1] == 3.0


def test_readings_out_of_range_are_dropped() -> None:
    assert plausible(series([2.0, 2621.0, 2.0, -3.0]), 0.8, 8.5).tolist() == [2.0, 2.0]
    assert plausible(series([99.0]), 0.8, 8.5).empty


def test_a_stuck_gauge_is_dropped() -> None:
    assert len(plausible(series([2.0] * 24 * 4 * 3), 0.8, 8.5)) <= 24 * 4 + 1


def test_rain_is_summed_up_to_the_hour() -> None:
    rain = pd.Series(
        [1.0, 2.0, 4.0, 90.0],
        index=pd.to_datetime(
            ["2026-01-01 00:15", "2026-01-01 01:00", "2026-01-01 01:15", "2026-01-01 01:30"]
        ),
    )
    hours = pd.date_range("2026-01-01 01:00", periods=2, freq="1h")
    assert hourly_rain(rain, hours).tolist() == [3.0, 4.0]


def test_a_rain_gauge_that_says_zero_for_a_month_is_silenced() -> None:
    hours = pd.date_range("2026-01-01", periods=24 * 40, freq="1h")
    rain = pd.DataFrame({"a": 0.5, "b": 0.5, "broken": 0.0}, index=hours)
    kept = silence_broken_rain(rain)
    assert np.isnan(kept["broken"].iloc[-1])
    assert kept["a"].iloc[-1] == 0.5


def test_other_gauges_are_held_back_by_their_delay(readings: dict[str, pd.DataFrame]) -> None:
    index = pd.date_range(end=END, periods=95 * 24, freq="1h")
    table = to_hours(readings, made_up_forecast(index), index).level
    assert table[MAIN][END] == readings[MAIN]["level"][END]
    assert table["62690500"][END] == readings["62690500"]["level"][END - pd.Timedelta("1h")]
    assert table["62693000"][END] == readings["62693000"]["level"][END - pd.Timedelta("3h")]


@pytest.mark.parametrize("horizon", [6, 12])
def test_inputs_do_not_look_at_the_future(hours: Hours, horizon: int) -> None:
    """Garbage after the hour, and after the horizon for the forecast rain, must change nothing."""
    changed = {}
    for name, ahead in (("level", 0), ("rain", 0), ("forecast", horizon)):
        table = getattr(hours, name).copy()
        table.loc[table.index > END + pd.Timedelta(hours=ahead)] = 777.0
        changed[name] = table
    after = replace(hours, **changed)
    pd.testing.assert_frame_equal(tree_inputs(hours, horizon)[:END], tree_inputs(after, horizon)[:END])
    pd.testing.assert_frame_equal(network_tables(hours)[0][:END], network_tables(after)[0][:END])


def test_the_pace_is_damped_and_limited() -> None:
    level = series([2.0, 2.1, 2.2, 2.3, 6.0], "1h")
    assert pace(level, 6).iloc[3] == pytest.approx(2.3 + 0.3 / 3 * 6 * 0.5)
    assert pace(level, 12).iloc[4] == pytest.approx(6.0 + 2.0)
    assert pace(level, 6).iloc[0] == 2.0


def test_the_made_up_river_has_every_gauge(hours: Hours) -> None:
    assert tuple(hours.level.columns) == LEVEL_GAUGES
    assert set(made_up_readings(days=1)) >= set(LEVEL_GAUGES)
