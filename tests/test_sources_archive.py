from __future__ import annotations

import datetime as dt
import json
import urllib.error
from pathlib import Path

import pandas as pd
import pytest

from riopiracicaba import archive, sources
from riopiracicaba.sources import SourceError, download, parse_ana, parse_forecast, parse_state
from riopiracicaba.stations import FAR, FORECAST_COLUMNS, MAIN, NEAR, RUA_DO_PORTO, UPSTREAM

NOW = dt.datetime(2026, 3, 10, 12, 35)
MAIN_NUMBER = 14575


def test_the_answer_of_ana() -> None:
    row = "<DadosHidrometereologicos id='1'><DataHora>{} </DataHora><Nivel>{}</Nivel><Chuva>{}</Chuva>"
    end = "</DadosHidrometereologicos>"
    table = parse_ana(
        row.format("2026-01-01 01:00:00", "317", "0,4")
        + end
        + row.format("2026-01-01 00:45:00", "", "")
        + end
    )
    assert table.index.is_monotonic_increasing
    assert table["level"].iloc[1] == 3.17
    assert table["rain"].iloc[1] == 0.4
    assert table.iloc[0].isna().all()
    assert parse_ana("<nothing/>").empty


def test_the_state_network_answers_in_utc() -> None:
    items = [
        {"station_prefix_id": "30181", "date": "2026/01/01 03:10", "value": 315.9},
        {"station_prefix_id": "30181", "date": "2026/01/01 03:20", "value": None},
        {"station_prefix_id": "1", "date": "2026/01/01 03:20", "value": 5},
    ]
    parts = parse_state({"measurements": items}, [RUA_DO_PORTO])
    assert parts[RUA_DO_PORTO].to_dict() == {pd.Timestamp("2026-01-01 00:10"): 315.9}


def test_forecast_points_become_two_zones() -> None:
    places = [{"hourly": {"time": ["2026-01-01T00:00"], "rain": [float(i)]}} for i in range(len(NEAR + FAR))]
    assert parse_forecast(places, "rain").iloc[0].to_dict() == {"near": 1.5, "far": 5.5}


def test_all_the_forecasts_are_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    hourly = {"time": ["2026-01-01T00:00"], "precipitation": [2.0], "precipitation_previous_day1": [1.0]}
    monkeypatch.setattr(sources, "download", lambda url: json.dumps([{"hourly": hourly}] * len(NEAR + FAR)))
    tables = sources.forecasts(8)
    assert list(tables["fresh"].columns) == list(FORECAST_COLUMNS)
    assert tables["fresh"].iloc[0].eq(2).all()
    assert tables["day_old"].iloc[0].eq(1).all()


def test_an_answer_that_is_not_json(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sources, "download", lambda url: "<html>busy</html>")
    with pytest.raises(SourceError, match="not JSON"):
        sources.forecasts(8)


def test_a_silent_service_is_a_source_error(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def silent(*args: object, **kwargs: object) -> None:
        calls.append(args)
        raise urllib.error.URLError("timed out")

    monkeypatch.setattr("urllib.request.urlopen", silent)
    with pytest.raises(SourceError, match=r"example\.org did not answer"):
        download("http://example.org/x", tries=3, wait=0)
    assert len(calls) == 3


def test_ana_is_asked_one_gauge_at_a_time(monkeypatch: pytest.MonkeyPatch) -> None:
    asked = []
    monkeypatch.setattr(sources, "download", lambda url, **kwargs: asked.append(url) or "")
    assert sources.ana_readings(MAIN, dt.date(2026, 1, 2), dt.date(2026, 1, 3)).empty
    assert "codEstacao=62705000&dataInicio=02%2F01%2F2026" in asked[0]


def test_state_requests_are_split(monkeypatch: pytest.MonkeyPatch) -> None:
    asked = []
    monkeypatch.setattr(sources, "download", lambda url: asked.append(url) or '{"measurements": []}')
    parts = sources.state_readings(list(range(1, 16)), dt.date(2026, 1, 1), dt.date(2026, 1, 1))
    assert len(asked) == 2
    assert len(parts) == 15


class Network:
    """Stands in for ANA and the state network, and remembers what was asked."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, ana: bool = True) -> None:
        self.days: list[dt.date] = []
        self.past: list[dt.date] = []
        """Days asked only for the gauges of the state."""
        self.ana = ana
        self.state = True
        self.only_main = False
        self.now = NOW
        monkeypatch.setattr(archive, "ana_readings", self.months)
        monkeypatch.setattr(archive, "state_readings", self.day)

    def months(self, code: str, first: dt.date, last: dt.date, tries: int = 2) -> pd.DataFrame:
        if not self.ana or (self.only_main and code != MAIN):
            raise SourceError("down")
        return pd.DataFrame({"level": 2.0, "rain": 0.0}, index=pd.date_range(first, last, freq="6h"))

    def day(self, numbers: list[int], first: dt.date, last: dt.date) -> dict[int, pd.Series]:
        if not self.state:
            raise SourceError("down")
        if MAIN_NUMBER in numbers:
            self.days.append(first)
        else:
            self.past.append(first)
        times = pd.date_range(first, periods=4, freq="6h")
        return {n: pd.Series(250.0, times[times <= pd.Timestamp(self.now)]) for n in numbers}


def test_months_come_from_ana_and_the_newest_days_from_the_state(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    network, path = Network(monkeypatch), tmp_path / "x" / "readings.csv.gz"
    table = archive.update(path, NOW)
    assert network.days == [dt.date(2026, 3, d) for d in (8, 9, 10, 11)]
    assert len(network.past) == archive.USUAL_DAYS
    assert max(network.past) < min(network.days)
    again = archive.update(path, NOW)
    assert len(network.past) == archive.USUAL_DAYS, "the past of the state gauges is asked once"
    assert set(again.index) >= set(table.index)
    level = archive.by_gauge(again)[MAIN]["level"]
    assert level.iloc[0] == 2.0
    assert level.iloc[-1] == 2.5


def test_a_gap_is_filled_day_by_day(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    network, path = Network(monkeypatch), tmp_path / "readings.csv.gz"
    network.now = NOW - dt.timedelta(days=10)
    archive.update(path, network.now)
    network.now = NOW
    network.days.clear()
    archive.update(path, NOW)
    assert network.days[0] <= dt.date(2026, 2, 28)
    assert network.days[-1] == dt.date(2026, 3, 11)


def test_the_state_covers_for_ana(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    network = Network(monkeypatch, ana=False)
    archive.update(tmp_path / "readings.csv.gz", NOW)
    assert len(network.days) == archive.HISTORY_DAYS + 2


def test_ana_covers_for_the_state(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    network, path = Network(monkeypatch), tmp_path / "readings.csv.gz"
    archive.update(path, NOW - dt.timedelta(days=1))
    network.state = False
    tables = archive.by_gauge(archive.update(path, NOW))
    assert tables[MAIN]["level"].index.max() == pd.Timestamp("2026-03-10")
    assert tables[UPSTREAM]["level"].index.max() < pd.Timestamp("2026-03-08")


def test_ana_fills_in_when_the_state_is_late(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    network, path = Network(monkeypatch), tmp_path / "readings.csv.gz"
    archive.update(path, NOW)
    network.now = NOW - dt.timedelta(days=1)
    level = archive.by_gauge(archive.update(path, NOW))[MAIN]["level"]
    assert level[pd.Timestamp("2026-03-10")] == 2.0, "the newest reading is ANA's"
    assert level[pd.Timestamp("2026-03-09 00:00")] == 2.5, "the state has the last word on the hours it has"
    network.only_main = True
    level = archive.by_gauge(archive.update(path, NOW))[MAIN]["level"]
    assert level.index.max() == pd.Timestamp("2026-03-10"), "the main river is enough"
    network.ana = False
    level = archive.by_gauge(archive.update(path, NOW))[MAIN]["level"]
    assert level.index.max() < pd.Timestamp("2026-03-10")


def test_without_the_state_from_the_start(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    Network(monkeypatch).state = False
    tables = archive.by_gauge(archive.update(tmp_path / "readings.csv.gz", NOW))
    assert len(tables[MAIN])
    assert tables[UPSTREAM].empty


def test_no_readings_at_all(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    Network(monkeypatch, ana=False)
    monkeypatch.setattr(archive, "state_readings", lambda *args: {})
    with pytest.raises(SourceError, match="no readings"):
        archive.update(tmp_path / "readings.csv.gz", NOW)


def test_rua_do_porto_completes_only_the_newest_hours() -> None:
    times = pd.date_range("2026-01-01", periods=3, freq="1h")
    main = pd.Series([200.0, 210.0], times[:2])
    porto = pd.Series([999.0, 999.0, 222.0], times)
    table = pd.concat({14575: main, RUA_DO_PORTO: porto}, names=["number", "time"])
    tables = archive.by_gauge(table)
    assert tables[MAIN]["level"].tolist() == [2.0, 2.1, 2.22]
    assert tables["62690500"].empty


def test_the_folder_can_be_chosen(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("RIOPIRACICABA_DATA", str(tmp_path))
    assert archive.default_path() == tmp_path / "readings.csv.gz"
