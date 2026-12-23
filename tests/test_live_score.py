from __future__ import annotations

import datetime as dt
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from conftest import END, made_up_forecast, made_up_readings
from riopiracicaba import cli, live, mcp_server
from riopiracicaba.chart import picture, summary
from riopiracicaba.clean import Hours
from riopiracicaba.live import Snapshot, append, forecast, read_log, snapshot
from riopiracicaba.model import SETS, Model, choose_set
from riopiracicaba.score import crossings, errors, report, warnings
from riopiracicaba.sources import SourceError
from riopiracicaba.stations import MAIN, STATE_GAUGES, UPSTREAM

ISSUED = dt.datetime(2026, 3, 10, 12, 35)


@pytest.fixture(scope="module")
def model() -> Model:
    return Model()


@pytest.fixture
def network(monkeypatch: pytest.MonkeyPatch) -> None:
    index = pd.date_range(end=END + pd.Timedelta("40h"), periods=24 * 100, freq="1h")
    table = made_up_forecast(index)
    monkeypatch.setattr(live, "update", lambda path, now: None)
    monkeypatch.setattr(live, "by_gauge", lambda table: made_up_readings())
    monkeypatch.setattr(live, "forecasts", lambda days: {"day_old": table, "fresh": table * 2})


def test_the_shipped_model_answers_for_many_hours(model: Model, hours: Hours) -> None:
    at = hours.level.index[(hours.level.index > END - pd.Timedelta("30D")) & (hours.level.index <= END)]
    said = model.predict(hours, at)
    assert said.notna().all().all()
    assert said["level12"].between(0.5, 9).all()
    one = model.predict(hours, at[-1:])
    pd.testing.assert_frame_equal(one, said.iloc[-1:], atol=1e-4)
    assert (said["high12"] >= said["level"] - 0.6).all()


def silent(hours: Hours, codes: list[str], since: pd.Timestamp) -> Hours:
    level = hours.level.copy()
    level.loc[since:, codes] = float("nan")
    return Hours(level, hours.rain, hours.forecast)


@pytest.mark.parametrize(
    ("codes", "expected"),
    [([], "full"), ([UPSTREAM], "no_upstream"), ([g.code for g in STATE_GAUGES], "ana_only")],
)
def test_each_silence_has_its_own_trees(model: Model, hours: Hours, codes: list[str], expected: str) -> None:
    """The set changes at the hour of the silence, and what it does without does not matter."""
    quiet = silent(hours, codes, END)
    said = model.predict(quiet, pd.DatetimeIndex([END - pd.Timedelta("1h"), END]))
    assert said["set"].tolist() == ["full", expected]
    noisy = quiet.level.copy()
    noisy.loc[: END - pd.Timedelta("1h"), list(SETS[expected])] += 1.0
    again = model.predict(Hours(noisy, hours.rain, hours.forecast), pd.DatetimeIndex([END]))
    pd.testing.assert_frame_equal(again, said.iloc[1:])


def test_one_gauge_of_the_state_is_enough_to_leave_the_last_set(hours: Hours) -> None:
    others = [g.code for g in STATE_GAUGES][:-1]
    assert choose_set(silent(hours, others, END).level)[END] == "no_upstream"


def test_no_reading_no_forecast(model: Model, hours: Hours) -> None:
    said = model.predict(hours, pd.DatetimeIndex([END + pd.Timedelta("10h")]))
    assert said.drop(columns="set").isna().all().all()


@pytest.mark.usefixtures("network")
def test_a_forecast_from_the_newest_readings(model: Model) -> None:
    now_is = snapshot(ISSUED)
    assert now_is.hour == END
    record = forecast(model, now_is, ISSUED)
    assert record["hour"] == "2026-03-10T12:00:00"
    assert record["silent_gauges"] == []
    assert record["set"] == "full"
    assert record["level"] == pytest.approx(made_up_readings()[MAIN]["level"][END], abs=0.01)
    assert set(record["fresh"]) == {"6", "12", "high12", "warning"}
    json.dumps(record)


@pytest.mark.usefixtures("network")
def test_old_readings_give_no_forecast() -> None:
    with pytest.raises(SourceError, match="no reading since"):
        snapshot(ISSUED + dt.timedelta(hours=9))


def test_a_refused_reading_gives_no_forecast(model: Model, hours: Hours) -> None:
    level = hours.level.copy()
    level.loc[END, MAIN] = float("nan")
    broken = Snapshot(END, {"day_old": Hours(level, hours.rain, hours.forecast)})
    with pytest.raises(SourceError, match="refused"):
        forecast(model, broken, ISSUED)


def test_a_logged_forecast_is_never_changed(record: dict, tmp_path: Path) -> None:
    assert append(tmp_path, record)
    assert not append(tmp_path, {**record, "level": 9.9})
    assert append(tmp_path, {**record, "hour": "2026-04-01T00:00:00"})
    assert [r["level"] for r in read_log(tmp_path)] == [3.9, 3.9]
    assert len(list(tmp_path.glob("*.jsonl"))) == 2


def test_the_picture_is_valid_and_says_what_matters(record: dict, hours: Hours) -> None:
    svg = picture(hours.level[MAIN], record)
    ET.fromstring(svg)
    assert "não é alerta oficial" in svg
    assert "3,90 m" in svg
    assert "Pode passar do nível de transbordamento" in summary(record)
    calm = {**record, "day_old": {**record["day_old"], "warning": False}}
    assert "Pode passar" not in summary(calm)


def flood() -> pd.Series:
    """Rises 10 cm an hour from 3 m, passes 4.70 m at 17:00 of the first day."""
    hours = pd.date_range("2026-03-10", periods=72, freq="1h")
    return pd.Series([min(3 + 0.1 * i, 6.0) for i in range(72)], hours).round(2)


def entry(hour: str, level: float, six: float, warning: bool) -> dict:
    said = {"6": six, "12": six, "high12": 5.0, "warning": warning}
    at = pd.Timestamp(hour)
    issued = (at + pd.Timedelta("30min")).isoformat()
    return {
        "hour": at.isoformat(),
        "issued_at": issued,
        "level": level,
        "pace": {"6": level, "12": level},
        "day_old": said,
    }


def test_errors_are_measured_in_high_water() -> None:
    log = [entry("2026-03-09 12:00", 2.0, 2.0, False), entry("2026-03-10 04:00", 3.4, 3.8, False)]
    table = errors(log, flood(), 6)
    assert len(table) == 1
    assert table.iloc[0].to_dict() == pytest.approx({"stays": 0.6, "pace": 0.6, "day_old": 0.2})


def test_notice_counts_from_when_the_forecast_was_issued() -> None:
    level = flood()
    assert crossings(level) == [pd.Timestamp("2026-03-10 17:00")]
    log = [entry("2026-03-10 11:00", 4.1, 4.5, True), entry("2026-03-10 12:00", 4.2, 4.6, True)]
    found = warnings(log, level, "day_old")
    assert found == {"notice_hours": {"2026-03-10T17:00:00": 5.5}, "false_alarms": []}
    assert warnings([], level, "day_old")["notice_hours"] == {"2026-03-10T17:00:00": None}


def test_a_false_alarm() -> None:
    calm = pd.Series(3.0, pd.date_range("2026-03-10", periods=72, freq="1h"))
    log = [entry("2026-03-10 11:00", 3.0, 4.5, True), entry("2026-03-10 12:00", 3.0, 4.5, True)]
    assert warnings(log, calm, "day_old")["false_alarms"] == ["2026-03-10T11:00:00"]


def test_the_report() -> None:
    log = [entry("2026-03-10 04:00", 3.4, 3.8, False)]
    six = report(log, flood())["horizons"]["6"]
    assert six["best_simple"] == "stays"
    assert six["ratio"]["day_old"] == pytest.approx(0.333, abs=0.001)
    assert report([], flood())["horizons"]["12"] == {"hours_of_high_water": 0}


@pytest.mark.usefixtures("network")
def test_the_command_line(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(live, "local_now", lambda: ISSUED)
    monkeypatch.setattr(cli, "local_now", lambda: ISSUED)
    assert cli.main(["now"]) == 0
    assert "Rio Piracicaba a" in capsys.readouterr().out
    assert cli.main(["now", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["hour"] == "2026-03-10T12:00:00"
    assert cli.main(["live", str(tmp_path)]) == 0
    assert cli.main(["live", str(tmp_path)]) == 0
    assert "already logged" in capsys.readouterr().out
    names = {"forecasts-2026-03.jsonl", "latest.json", "latest.svg", "recent.json"}
    assert {p.name for p in tmp_path.iterdir()} == names
    week = json.loads((tmp_path / "recent.json").read_text(encoding="utf-8"))
    assert week["first_hour"] == "2026-03-03T12:00:00"
    assert len(week["level"]) == 7 * 24 + 1
    monkeypatch.setattr(
        cli,
        "state_readings",
        lambda numbers, first, last: {numbers[0]: made_up_readings()[MAIN]["level"] * 100},
    )
    assert cli.main(["score", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out)["forecasts"] == 1
    assert cli.main(["score", str(tmp_path), "--since", "2027-01-01"]) == 1


def test_a_source_problem_is_told_without_a_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def down() -> None:
        raise SourceError("ANA did not answer")

    monkeypatch.setattr(cli, "snapshot", down)
    assert cli.main(["now"]) == 2
    assert "ANA did not answer" in capsys.readouterr().err
    monkeypatch.setattr(mcp_server, "snapshot", down)
    assert mcp_server.river_forecast()["error"] == "ANA did not answer"


@pytest.mark.usefixtures("network")
def test_the_agent_is_told_that_it_is_not_official(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mcp_server, "local_now", lambda: ISSUED)
    monkeypatch.setattr(mcp_server, "snapshot", lambda: snapshot(ISSUED))
    answer = mcp_server.river_forecast()
    assert "199" in answer["official_warnings"]
    assert answer["overflow_level"] == 4.7
    served = []
    monkeypatch.setattr(mcp_server, "mcp", SimpleNamespace(run=lambda: served.append(True)))
    assert cli.main(["mcp"]) == 0
    assert served == [True]
