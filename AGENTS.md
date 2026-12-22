# AGENTS.md

Guidance for AI coding agents (and humans) working **on** this repository.
To **use** riopiracicaba as a tool, read [`llms.txt`](llms.txt) and the [skill](skills/riopiracicaba/SKILL.md).

## Project in one paragraph

riopiracicaba predicts the level of the Piracicaba river 6 and 12 hours ahead. A GitHub workflow writes one forecast an
hour to the `live` branch, and a rule written in advance judges them. It ships a Python API, a CLI and an MCP server.

## Setup

```bash
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[mcp,dev]"
```

## Checks (all must pass before a commit)

| Command | What it checks |
|---|---|
| `ruff check .` | lint |
| `ruff format --check .` | formatting (run `ruff format .` to fix) |
| `mypy` | strict type checking of `src/riopiracicaba` |
| `pytest --cov` | tests, without network; fails below 90% coverage |

## Layout

| Path | Contents |
|---|---|
| `src/riopiracicaba/stations.py` | gauges, their delays, forecast points, flood level |
| `src/riopiracicaba/sources.py` | downloads from ANA, the state network and Open-Meteo |
| `src/riopiracicaba/archive.py` | the last months of readings, kept in a file |
| `src/riopiracicaba/clean.py` | raw readings into one row per hour |
| `src/riopiracicaba/inputs.py` | inputs of the trees and of the network |
| `src/riopiracicaba/model.py`, `weights/` | the trained model |
| `src/riopiracicaba/live.py`, `chart.py`, `score.py` | the forecast, its picture, and its judgement |
| `src/riopiracicaba/cli.py`, `mcp_server.py` | CLI and MCP tool |
| `training/` | builds the dataset and trains (needs PyTorch) |
| `site/` | the public page ([its README](site/README.md)) |
| `.github/workflows/live.yml`, `score.yml` | the hourly forecast and the daily score |
| `.github/workflows/clock.yml` | asks for a forecast every half hour, because the schedule of GitHub is not reliable |

## Conventions

- **Until 31 March 2027 the live test is running**: do not change weights, inputs, cleaning, gauges or thresholds. A bug
  that forces a change goes into `docs/live-test.md` with its date.
- **Never look ahead**: row `t` uses what had arrived by `t`. `test_inputs_do_not_look_at_the_future` guards this.
- **A logged forecast is never edited**, in the code or by hand.
- **Never official**: every output for people carries the notice and the phone of Defesa Civil.
- **No raw readings in the repository**; `recent.json` in the `live` branch has only the hourly level of the last week,
  for the site. Tests use a made-up river.
- **English only in code**; Portuguese in what people read and in `README.pt-BR.md`.
- Types: full annotations; `mypy --strict` must pass. Conventional Commits.

## Definition of done

1. All checks above pass. 2. New behaviour has tests; fixes have a regression test.
3. README (both languages), `llms.txt` and the skill updated if the CLI, the MCP tool or the log changed.
