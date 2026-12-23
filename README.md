# riopiracicaba

[![ci](https://github.com/LeonardoPizzoquero/riopiracicaba/actions/workflows/ci.yml/badge.svg)](https://github.com/LeonardoPizzoquero/riopiracicaba/actions/workflows/ci.yml)
[![live forecast](https://github.com/LeonardoPizzoquero/riopiracicaba/actions/workflows/live.yml/badge.svg)](https://github.com/LeonardoPizzoquero/riopiracicaba/actions/workflows/live.yml)

[Português](README.pt-BR.md)

The level of the Piracicaba river, in the city of Piracicaba (São Paulo, Brazil), **6 and 12 hours ahead**. Every hour
a forecast is computed from public gauges and rain forecasts, and committed here before the river answers.

> **This is an experiment, not an official warning.** It can be late or low when the river rises. In danger, follow
> Defesa Civil: phone **199**.

![The river in the last 3 days and the forecast for the next 12 hours](https://raw.githubusercontent.com/LeonardoPizzoquero/riopiracicaba/live/latest.svg)

For people, there is a [page in Portuguese](https://riopiracicaba.leonardopizzoquero.dev). All the forecasts are in the [`live` branch](https://github.com/LeonardoPizzoquero/riopiracicaba/tree/live).

## Results

**Version 2 runs live since 22 December 2026 and has not been proven yet.** It is being judged on **January to March
2027**, by [a rule](docs/live-test.md) written before.

Until then there are only development numbers: each rainy season from 2016 to 2026, predicted by a model that did not see
it. These seasons helped to choose the inputs, so expect less in real use.

| Mean error with the river above 3.50 m | Best simple method | Version 2 | Difference |
|---|---|---|---|
| 6 hours ahead | 0.238 m | **0.145 m** | −39% |
| 12 hours ahead | 0.480 m | **0.303 m** | −37% |

The warning, "the river may pass 4.70 m in the next 12 hours", came before the 10 floods of the period, half of them
with 6 hours of notice or more, and two with only 2 hours. It gave 1 or 2 false alarms a year.

**What changed:** eight gauges of the state network, above all the one at Santa Bárbara d'Oeste, where the water passes 4
to 5 hours before the city. If it falls silent, another set of trees takes over:

| Gauges that answer | 6 hours | 12 hours |
|---|---|---|
| All | −39% | −37% |
| Without Santa Bárbara d'Oeste | −27% | −30% |
| Without the state network | −17% | −24% |

### Version 1 did not pass its final test

It was frozen with data until September 2026, and October to December (three floods) was opened once. The rule asked for
errors at least 20% lower than the best simple method at both horizons. It got **−17% at 6 hours** and −24% at 12, with
warnings 5, 5 and 3 hours before the floods and 2 false alarms.

<p>
<img src="docs/december-2026.en.png" width="49%" alt="The flood of December 2026: the river peaks at 6.30 m and the forecast of version 1, made 6 hours before, follows it about 3 hours late on the rise">
<img src="docs/rain-forecast.en.png" width="49%" alt="Rain in the 24 hours before each flood: forecast 16, 16 and 21 mm; measured 56, 37 and 52 mm">
</p>

The rain forecast said less than half of what fell. But even a perfect one would have helped little at 6 hours (from
−18% to −24%, by season): what was missing was mostly the water already on its way.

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

On a Mac, LightGBM also needs `brew install libomp`. The first forecast takes about 2 minutes, to download the last months; the next ones, about 15 seconds. For agents there are an
[`llms.txt`](llms.txt) and a [skill](skills/riopiracicaba/SKILL.md).

## How it works

1. **Readings** of 15 river gauges and 7 rain gauges, cleaned using only what had arrived by that hour.
2. **Rain forecasts** of three weather models (ECMWF, GFS, ICON) over 8 points of the basin.
3. **Gradient-boosted trees** learn how much the level will change. There are three sets, and each hour uses the one that
   fits the gauges that answered.
4. **More trees** estimate a height that the river should stay under 9 times out of 10. When it reaches 4.70 m, there is a
   warning.

**What did not help**, and is not used: a neural network, eight rain gauges near the city, fresher rain forecasts, other
settings of the trees, and 42 versions of the inputs proposed by an agent with
[evolab](https://github.com/LeonardoPizzoquero/evolab).

To train it again: [`training/dataset.py`](training/dataset.py), then [`training/train.py`](training/train.py).
[`training/seasons.py`](training/seasons.py) repeats the tables above. More about the sources and their problems in [docs/data.md](docs/data.md).

## Limits

- One city, one gauge. Streams such as the Córrego Morumbi and the Piracicamirim flood in minutes, have no public level
  gauge, and are **not** covered.
- Seven floods above 4.70 m from 2015 to September 2026, and three since: few to learn from, and few to be judged by.
- It knows nothing about dams, gates or lagoons that break.

## Credits

Readings: Agência Nacional de Águas e Saneamento Básico (ANA) and SP Águas. Weather: [Open-Meteo](https://open-meteo.com/),
CC BY 4.0. Code: MIT.
