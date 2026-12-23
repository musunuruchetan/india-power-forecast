"""Replay the past: retrain at the start of every month and forecast that month.

Every model only ever sees days that were already published when it would have been trained.
"""

import datetime as dt

import pandas as pd

from gridcast import features
from gridcast.model import Model, simple_guesses


def replay(
    demand: pd.DataFrame, weather: pd.DataFrame, start: dt.date, end: dt.date, use_weather: bool
) -> pd.DataFrame:
    table = features.build(demand, weather, end)
    results = []
    for month in pd.date_range(start, end, freq="MS"):
        past = table[table["date"] <= month - pd.Timedelta(days=features.NEWEST)]
        now = table["date"].between(month, min(month + pd.offsets.MonthEnd(0), pd.Timestamp(end)))
        rows = table[now]
        guess = Model(use_weather).fit(past).predict(rows)
        results.append(guess.join(simple_guesses(rows)).assign(actual=rows["peak_mw"]))
    return pd.concat(results, ignore_index=True)


def average_error(results: pd.DataFrame, column: str) -> pd.Series:
    """Average miss in percent, per state, over the days that every method can be scored on."""
    rows = results.dropna(subset=["actual", "last_week", "newest_day"])
    miss = (rows[column] - rows["actual"]).abs() / rows["actual"] * 100
    return miss.groupby(rows["state"], observed=True).mean()


def summary(results: pd.DataFrame) -> dict[str, float]:
    """The average of the states' errors, so that each state counts the same."""
    answer = {
        name: float(average_error(results, name).mean())
        for name in ("forecast", "last_week", "newest_day")
    }
    known = results.dropna(subset=["actual"])
    answer["in_range"] = float(known["actual"].between(known["low"], known["high"]).mean() * 100)
    answer["days"] = int(known["date"].nunique())
    return answer
