"""What the model may look at when it forecasts a day.

A forecast for day T is made during day T-1. The newest report then describes day T-2, so
nothing newer than T-2 is ever used. `tests/test_features.py` checks this.
"""

import datetime as dt

import holidays
import numpy as np
import pandas as pd

from gridcast.places import STATES

NEWEST = 2  # days between the newest known demand and the day being forecast
CODES = {
    "Maharashtra": "MH", "Gujarat": "GJ", "Uttar Pradesh": "UP", "Tamil Nadu": "TN",
    "Rajasthan": "RJ", "Madhya Pradesh": "MP", "Karnataka": "KA", "Telangana": "TS",
    "Andhra Pradesh": "AP", "Punjab": "PB", "Haryana": "HR", "West Bengal": "WB", "Delhi": "DL",
}  # fmt: skip
WEATHER = ["tmax", "tmin", "tmean", "humidity", "rain", "sun"]
WEATHER_FEATURES = [*WEATHER, "heat3", "tmean_change", "rain_change", "sun_change"]
DEMAND_FEATURES = [
    "lag2", "lag3", "lag7", "lag14", "lag364", "week", "trend", "weekday_effect", "energy_ratio",
]  # fmt: skip
CALENDAR_FEATURES = [
    "state", "weekday", "season_sin", "season_cos", "holiday", "holiday_before", "holiday_after",
    "holiday_lag2", "holiday_lag7",
]  # fmt: skip


def _wide(table: pd.DataFrame, column: str, days: pd.DatetimeIndex) -> pd.DataFrame:
    wide = table.pivot(index="date", columns="state", values=column)
    wide.index = pd.to_datetime(wide.index)
    return wide.reindex(index=days, columns=list(STATES)).astype(float)


def _holidays(days: pd.DatetimeIndex) -> pd.DataFrame:
    years = range(days[0].year, days[-1].year + 1)
    table = {}
    for state in STATES:
        dates = holidays.country_holidays("IN", subdiv=CODES[state], years=years)
        table[state] = [float(day.date() in dates) for day in days]
    return pd.DataFrame(table, index=days)


def build(demand: pd.DataFrame, weather: pd.DataFrame, end: dt.date) -> pd.DataFrame:
    """One row per state and day up to `end`, with the features and, where known, the answer."""
    days = pd.date_range(min(demand["date"]), end)
    peak = _wide(demand, "peak_mw", days)
    energy = _wide(demand, "energy_mu", days)
    known = peak.shift(NEWEST)
    week = known.rolling(7, min_periods=4).mean()
    # Everything about demand is divided by last week's level, so that one model fits a small
    # state and a large one, and yearly growth does not matter.
    parts = {
        "peak_mw": peak,
        "level": week,
        "lag2": known / week,
        "lag3": peak.shift(3) / week,
        "lag7": peak.shift(7) / week,
        "lag14": peak.shift(14) / week,
        "lag364": peak.shift(364) / peak.shift(364).rolling(7, min_periods=4).mean(),
        "week": week / known.rolling(28, min_periods=14).mean(),
        "trend": known.rolling(3, min_periods=2).mean() / week,
        "weekday_effect": sum(peak.shift(7 * k) / week.shift(7 * k) for k in (1, 2, 3)) / 3,
        "energy_ratio": (energy.shift(NEWEST) * 1000 / 24) / known,
    }
    sky = {name: _wide(weather, name, days) for name in WEATHER}
    parts |= sky
    parts["heat3"] = sky["tmean"].rolling(3).mean()
    for name in ("tmean", "rain", "sun"):
        # Compared with the days that `level` averages.
        usual = sky[name].shift(NEWEST).rolling(7, min_periods=4).mean()
        parts[f"{name}_change"] = sky[name] - usual
    off = _holidays(days)
    parts |= {
        "holiday": off,
        "holiday_before": off.shift(1),
        "holiday_after": off.shift(-1),
        "holiday_lag2": off.shift(2),
        "holiday_lag7": off.shift(7),
    }
    table = pd.concat({k: v.stack(future_stack=True) for k, v in parts.items()}, axis=1)
    table.index.names = ["date", "state"]
    table = table.reset_index()
    table["weekday"] = table["date"].dt.weekday
    angle = 2 * np.pi * table["date"].dt.day_of_year / 365.25
    table["season_sin"], table["season_cos"] = np.sin(angle), np.cos(angle)
    table["state"] = pd.Categorical(table["state"], categories=list(STATES))
    return table
