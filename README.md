# India power demand forecast

Forecasts tomorrow's peak electricity demand in 13 Indian states, saves the forecast before the
day starts, and scores it in public once the real number is out.

![The scoreboard page: a 3D night map of India where taller states have a higher expected peak](docs/screenshot.png)

Many forecasting projects only show a test on old data. Here every forecast is committed before
the answer exists, and the
[commit history](https://github.com/musunuruchetan/india-power-forecast/commits/main/forecasts)
shows when. Saved forecasts are never edited.

## Results on past days

A replay of 1 January to 22 December 2026 (356 days), retraining each month on earlier days only:

| Method | Average miss |
| --- | --- |
| This model | **3.8%** |
| This model without weather | 4.4% |
| Same as the newest reported day | 5.4% |
| Same as the same day last week | 7.5% |

82% of the results fell inside the likely range, which aims for 80%. Settings and the width of the
range were chosen on July to December 2025, before the model was run on 2026. Each state counts
the same in the average. The hardest states were Punjab (5.7%) and Haryana (4.9%), the easiest
Madhya Pradesh (2.6%).

The weather inputs are old forecasts as they were issued two days ahead, not the weather that
happened, because only a forecast exists when the job runs. If no weather forecast is available on
a day, the version without weather is used and the saved file says so. The first live forecast, for
24 December 2026, was made that way.

Live results are in `scores.csv` once the first forecast day is over.

## How it works

1. **Read.** Grid-India publishes a spreadsheet each morning with every state's highest demand of
   the day before. The parser finds rows and columns by name, because the layout moves, and drops
   numbers that contradict each other.
2. **Learn.** One LightGBM model covers all states. It predicts how far a day's peak will be from
   the state's last-week level, using recent demand, the weekday, the season, state holidays and the
   weather forecast.
   Three quantile versions give the middle and the likely range.
3. **Save.** The forecast for tomorrow goes to `forecasts/<date>.csv`, once.
4. **Score.** When the real number arrives, `scores.csv` records the miss next to the two simple
   guesses.

A forecast for a day is made the day before, when the newest report describes the day before that.
So the model never sees anything newer than two days before its target. A test checks this.

## Run it

Needs [uv](https://docs.astral.sh/uv/). Downloading reports only works from inside India, because
Grid-India refuses other connections. The CSV files in `data/` are enough for everything else.

```
uv sync
uv run pytest
uv run python -m gridcast backtest --start 2026-01-01 --end 2026-12-22
uv run python -m gridcast daily        # read new reports, forecast tomorrow, score old days
uv run python -m gridcast site         # refresh the web page's data
```

## Limits

- The numbers are demand that was met. Where power was cut, true demand was higher.
- Some reports are missing or have typing errors. Those days are left out, not guessed.
- Peaks only, one number per state per day.
- A day on which the job does not run has no forecast. It is not filled in later.

## Data

Demand: [Grid-India](https://grid-india.in) daily power supply position reports.
Weather: [Open-Meteo](https://open-meteo.com) (CC BY 4.0).
State outlines: [DataMeet India community](https://github.com/datameet/maps) (CC BY 4.0), simplified by
`scripts/make_map.py`. 3D: three.js (MIT). Typeface: Archivo (OFL). Code: MIT.
