# riopiracicaba

[![ci](https://github.com/LeonardoPizzoquero/riopiracicaba/actions/workflows/ci.yml/badge.svg)](https://github.com/LeonardoPizzoquero/riopiracicaba/actions/workflows/ci.yml)
[![live forecast](https://github.com/LeonardoPizzoquero/riopiracicaba/actions/workflows/live.yml/badge.svg)](https://github.com/LeonardoPizzoquero/riopiracicaba/actions/workflows/live.yml)

[Português](README.pt-BR.md)

The level of the Piracicaba river, in the city of Piracicaba (São Paulo, Brazil), **6 and 12 hours ahead**. Every hour
a forecast is computed from public gauges and rain forecasts, and committed here before the river answers.

> **This is an experiment, not an official warning.** It has predicted rises too late and too low. In danger, follow
> Defesa Civil: phone **199**.

![The river in the last 3 days and the forecast for the next 12 hours](https://raw.githubusercontent.com/LeonardoPizzoquero/riopiracicaba/live/latest.svg)

For people, there is a [page in Portuguese](https://riopiracicaba.leonardopizzoquero.dev). All the forecasts are in the [`live` branch](https://github.com/LeonardoPizzoquero/riopiracicaba/tree/live).

## Results

**It did not pass its final test.** The model was frozen with data until September 2026, and October to December (three
floods) was opened once. The rule, written before, asked for errors at least 20% lower than the best simple method at
both horizons.

| Mean error with the river above 3.50 m | Best simple method | Model | Difference |
|---|---|---|---|
| 6 hours ahead | 0.203 m | **0.168 m** | −17% (needed −20%) |
| 12 hours ahead | 0.451 m | **0.344 m** | −24% |

The warning, "the river may pass 4.70 m in the next 12 hours", came before the three floods:

| Flood | Notice |
|---|---|
| 25 October 2026 | 5 hours |
| 25 November 2026 | 5 hours |
| 7 December 2026 | 3 hours |

It gave 2 false alarms, against 4 of the simple method. In real use the notice is shorter, because the readings arrive
late. The model that runs live was trained again until 22 December 2026, and is being judged on
**January to March 2027**: [the rule](docs/live-test.md) is already written.

<p>
<img src="docs/december-2026.en.png" width="49%" alt="The flood of December 2026: the river peaks at 6.30 m and the forecast made 6 hours before follows it about 3 hours late on the rise">
<img src="docs/rain-forecast.en.png" width="49%" alt="Rain in the 24 hours before each flood: forecast 16, 16 and 21 mm; measured 56, 37 and 52 mm">
</p>

**Why it is late:** the rain. In the 24 hours before each flood, the forecasts from the day before said less than half
of what fell. Water takes only 3 to 7 hours to come down from Americana, so beyond that the river depends on rain that
has not fallen yet.

## Use

```bash
pip install git+https://github.com/LeonardoPizzoquero/riopiracicaba
riopiracicaba now          # the forecast, in Portuguese; --json for all the numbers
riopiracicaba mcp          # serve it to AI agents
```

```python
from riopiracicaba import Model, forecast, local_now, snapshot

forecast(Model(), snapshot(), local_now())
```

On a Mac, LightGBM also needs `brew install libomp`. A forecast takes about half a minute, most of it waiting for the public services. For agents there are an
[`llms.txt`](llms.txt) and a [skill](skills/riopiracicaba/SKILL.md).

## How it works

1. **Readings** of 7 river gauges and 7 rain gauges, cleaned using only what had arrived by that hour.
2. **Rain forecasts** of three weather models (ECMWF, GFS, ICON) over 8 points of the basin.
3. **Two models, averaged**: gradient-boosted trees (60%) and a neural network (40%) that reads the last 5 days and walks
   through the forecast rain. Alone, each one was worse than the average.
4. **A third model** estimates a height that the river should stay under 9 times out of 10. When it reaches 4.70 m, there
   is a warning. In high water it is too sure of itself: it held 71% of the time.

An agent also proposed 42 versions of the inputs with [evolab](https://github.com/LeonardoPizzoquero/evolab). None was
better than the first one, so none is used.

To train it again: `pip install -e ".[dev]" torch onnx`, then [`training/dataset.py`](training/dataset.py) and
[`training/train.py`](training/train.py). More about the sources and their problems in [docs/data.md](docs/data.md).

## Limits

- One city, one gauge. Streams such as the Córrego Morumbi and the Piracicamirim flood in minutes, have no public level
  gauge, and are **not** covered.
- Seven floods above 4.70 m from 2015 to September 2026, and three since: few to learn from, and few to be judged by.
- It knows nothing about dams, gates or lagoons that break.

## Credits

Readings: Agência Nacional de Águas e Saneamento Básico (ANA) and SP Águas. Weather: [Open-Meteo](https://open-meteo.com/),
CC BY 4.0. Code: MIT.
