# The live test

Written on 22 December 2026, before any water of the test period. Version 1 failed its final test (see the
[README](../README.md#results)), so the model gets no claim until it passes this one.

Version 2 took its place on the same day. The rule did not change.

## What is tested

- **Period:** forecasts for hours from 1 January 2027 00:00 to 31 March 2027 23:00, local time.
- **Model:** version `2026-12-22-v2`, trained on readings until 22 December 2026 14:00. No new training, no new inputs
  and no new thresholds during the period. If a bug forces a change, it is written below with its date.
- **Sets:** the forecast counts whichever of the three sets of trees made it. The log says which one, in `set`.
- **Record:** every forecast is committed to the [`live`](https://github.com/LeonardoPizzoquero/riopiracicaba/tree/live)
  branch before the river answers. A logged hour is never changed.
- **Truth:** the hourly level of ANA gauge 62705000.

## The rule

Error is the mean absolute error in **high water**: the hours when the river is at 3.50 m or more, at the time of the
forecast or at the time that it is for. The rival is the best of two simple methods: "it stays as it is" and "it keeps
half of its pace".

The model **passes** if, with the rain forecast it was trained with (`day_old`), its error is **at least 20% lower**
than the rival's at both 6 and 12 hours, and the 95% interval of the difference (paired, resampling days) excludes zero.

The test needs at least 100 hours of high water. With less, the result is "not enough water", not a pass.

## Reported without a pass mark

- The same numbers with the latest rain forecast (`fresh`), a second version that runs side by side.
- For each time that the river passes 4.70 m: how many hours before a forecast **issued** a warning. And the false alarms.
- How many hours have no forecast, because a public service or GitHub did not answer.

## What to expect

On the rainy seasons of 2016 to 2026, each one hidden from the training, version 2 had errors 39% (6 hours) and 37%
(12 hours) lower than the rival. Those seasons helped to choose its inputs, so the real gain should be smaller. If it
stays above 20%, the model passes. It would probably fail at 6 hours if the state network stopped for most of a flood.

## Changes before the test

- 23 December 2026: ANA is asked too when the state network is more than 2 hours late. The model did not change.

## Changes during the test

None.
