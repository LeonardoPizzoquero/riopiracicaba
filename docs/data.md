# Data

Nothing here is an official product of the agencies below.

| Source | What | Use |
|---|---|---|
| [ANA](https://www.gov.br/ana/pt-br), telemetry service | level and rain, every 15 to 60 minutes, since 2015 | training, and the last months of each forecast |
| [SP Águas](https://cth.daee.sp.gov.br/sibh/), SIBH network | the same readings of ANA, the gauge at Rua do Porto, the rain gauge in Extrema, and 8 level gauges of its own | training (since 2016, those 8), the last 3 days of each forecast, and the truth of the live test |
| [Open-Meteo](https://open-meteo.com/) (CC BY 4.0) | rain forecasts of ECMWF, GFS and ICON as they were issued, since January 2024; ERA5 reanalysis | training and live forecast |

The readings and the weather are **not** in this repository. Each logged forecast keeps only the level that it started
from. ANA asks for credit when its data is used. The free service of Open-Meteo is for non-commercial use.

## Things that we learned about it

- **The newest reading is late.** ANA's arrives about an hour after the fact, and Americana's about three. The gauge at
  Rua do Porto takes about 10 minutes and agrees within 5 cm with ANA's, 100 m away, so it fills in the newest hours. The
  other gauges are held back in training by the delay that they have in real life.
- **Gauges die.** ANA's 62697240, one hour upstream of the city, has said nothing since 16 October 2025. The live
  model does not use it, and has backup trees for the day when the state gauges stop.
- **The water is seen before it arrives.** The river at Santa Bárbara d'Oeste moves 4 to 5 hours before the city, in every
  year since 2016, and its readings arrive in about 10 minutes.
- **The state network can be late.** On the night of 23 December 2026 it stopped at 20:30, for every gauge, while ANA
  went on. When its newest reading of the main river is more than 2 hours old, the program asks ANA as well.
- **The state network answers one day at a time.** Longer requests, or more than 8 gauges in one, fail or take minutes.
- **Broken readings are common** (one said 2,621 m). `clean.py` drops them using only what was known at the time.
- **Before 2024 nobody kept the forecasts**, so ERA5 stands in for them in training. It is about as close to the gauges
  as a forecast from the day before.
- **4.70 m is the press's number** for the overflow at Rua do Porto (4.68 and 4.78 are quoted too), not an official one.
