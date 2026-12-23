"""Weather forecasts from Open-Meteo, reduced to a few daily numbers per state.

Training uses old forecasts exactly as they were issued two days ahead, never the weather that
really happened. Otherwise the test scores would be better than anything possible live.
"""

import datetime as dt
import time
from pathlib import Path

import pandas as pd
import requests

from gridcast.places import CITIES

PAST_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
LIVE_URL = "https://api.open-meteo.com/v1/forecast"
MODEL = "gfs_seamless"
HOURLY = ("temperature_2m", "relative_humidity_2m", "precipitation", "shortwave_radiation")
ISSUED = "_previous_day2"  # the forecast made two days before each hour
COLUMNS = ["date", "state", "tmax", "tmin", "tmean", "humidity", "rain", "sun"]


def _get(url: str, params: dict) -> dict:
    for attempt in range(5):
        response = requests.get(url, params=params, timeout=60)
        if response.status_code == 200:
            return response.json()
        busy = response.status_code in (429, 500, 502, 503, 504)
        if not busy or "Daily" in response.text or attempt == 4:
            raise RuntimeError(f"Open-Meteo answered {response.status_code}: {response.text[:200]}")
        time.sleep(65 if response.status_code == 429 else 2 ** (attempt + 1))
    raise AssertionError("unreachable")


def _daily(hourly: dict, suffix: str) -> pd.DataFrame:
    """Hours to days. A day with missing hours is dropped, because its maximum would be wrong."""
    hours = pd.DataFrame({name: hourly[name + suffix] for name in HOURLY}, dtype=float)
    hours["date"] = pd.to_datetime(hourly["time"]).date
    days = hours.groupby("date")
    table = pd.DataFrame(
        {
            "tmax": days["temperature_2m"].max(),
            "tmin": days["temperature_2m"].min(),
            "tmean": days["temperature_2m"].mean(),
            "humidity": days["relative_humidity_2m"].mean(),
            "rain": days["precipitation"].sum(),
            "sun": days["shortwave_radiation"].mean(),
        }
    )
    complete = days[list(HOURLY)].count().eq(24).all(axis=1)
    return table[complete]


def _by_state(url: str, suffix: str, start: dt.date, end: dt.date) -> pd.DataFrame:
    tables = []
    for state, cities in CITIES.items():
        params = {
            "latitude": ",".join(str(lat) for _, lat, _ in cities),
            "longitude": ",".join(str(lon) for _, _, lon in cities),
            "hourly": ",".join(name + suffix for name in HOURLY),
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "timezone": "Asia/Kolkata",
            "models": MODEL,
        }
        answer = _get(url, params)
        answers = answer if isinstance(answer, list) else [answer]
        days = pd.concat([_daily(city["hourly"], suffix) for city in answers])
        by_date = days.groupby(level=0)
        mean = by_date.mean()[by_date.size() == len(cities)]
        tables.append(mean.assign(state=state).reset_index(names="date"))
        time.sleep(0.5)
    return pd.concat(tables)[COLUMNS]


def past(start: dt.date, end: dt.date) -> pd.DataFrame:
    """What the forecast issued two days earlier said about each day."""
    return _by_state(PAST_URL, ISSUED, start, end)


def live(start: dt.date, end: dt.date) -> pd.DataFrame:
    """The newest forecast, for days that have not happened yet."""
    return _by_state(LIVE_URL, "", start, end)


def load(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=COLUMNS)
    return pd.read_csv(path, parse_dates=["date"]).assign(date=lambda t: t["date"].dt.date)


def update(path: Path, start: dt.date, end: dt.date) -> None:
    """Add the missing days to the file, about three months at a time."""
    table = load(path)
    if len(table):
        start = max(start, max(table["date"]) + dt.timedelta(days=1))
    while start <= end:
        stop = min(start + dt.timedelta(days=89), end)
        new = past(start, stop)
        print(f"weather {start} to {stop}: {len(new)} rows", flush=True)
        table = pd.concat([table, new]) if len(table) else new
        table.sort_values(["date", "state"]).round(2).to_csv(path, index=False)
        start = stop + dt.timedelta(days=1)
        time.sleep(10)
