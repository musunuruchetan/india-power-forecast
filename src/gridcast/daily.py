"""The job that runs every day: read new reports, forecast tomorrow, score finished days."""

import datetime as dt
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from gridcast import features, reports, table, weather
from gridcast.model import Model, simple_guesses

INDIA = ZoneInfo("Asia/Kolkata")
METHODS = ("forecast", "last_week", "newest_day")
MIN_WEATHER_DAYS = 365  # with less history the model cannot learn what weather does
OLDEST_REPORT = 5  # days; with older data than this, no forecast is better than a bad one


def forecast(
    demand: pd.DataFrame, past: pd.DataFrame, coming: pd.DataFrame | None, now: dt.datetime
) -> pd.DataFrame:
    """Tomorrow's peak in every state. `coming` is None when no weather forecast was available."""
    today = now.astimezone(INDIA).date()
    day = today + dt.timedelta(days=1)
    newest = max(demand["date"])
    if (day - newest).days > OLDEST_REPORT:
        raise RuntimeError(f"the newest report is from {newest}, too old to forecast {day}")
    # Reports newer than T-2 do not exist in training, so they are not used here either.
    demand = demand[demand["date"] <= day - dt.timedelta(days=features.NEWEST)]
    enough = past["date"].nunique() >= MIN_WEATHER_DAYS
    use_weather = enough and coming is not None and len(coming) > 0
    sky = pd.concat([past, coming]) if use_weather else past
    rows = features.build(demand, sky.drop_duplicates(["date", "state"], keep="first"), day)
    tomorrow = rows["date"] == pd.Timestamp(day)
    if use_weather:
        use_weather = bool(rows.loc[tomorrow, "tmax"].notna().all())
    answer = Model(use_weather).fit(rows[~tomorrow]).predict(rows[tomorrow])
    answer = answer.join(simple_guesses(rows[tomorrow])).dropna(subset=["forecast"])
    numbers = ["low", "forecast", "high", "last_week", "newest_day"]
    answer[numbers] = answer[numbers].round(0)
    return answer.assign(
        date=day,
        newest_report=newest,
        weather=use_weather,
        made_at=now.astimezone(INDIA).isoformat(timespec="minutes"),
    )


def save(answer: pd.DataFrame, folder: Path) -> Path | None:
    """Write a forecast once. Changing one later would make the record worthless."""
    path = folder / f"{answer['date'].iloc[0]}.csv"
    if path.exists():
        return None
    folder.mkdir(parents=True, exist_ok=True)
    answer.to_csv(path, index=False)
    return path


def load_forecasts(folder: Path) -> pd.DataFrame:
    files = sorted(folder.glob("*.csv"))
    if not files:
        return pd.DataFrame()
    everything = pd.concat([pd.read_csv(f, parse_dates=["date"]) for f in files])
    return everything.assign(date=everything["date"].dt.date)


def score(forecasts: pd.DataFrame, demand: pd.DataFrame) -> pd.DataFrame:
    """Every saved forecast next to what happened, with each method's miss in percent."""
    if forecasts.empty:
        return pd.DataFrame()
    actual = demand[["date", "state", "peak_mw"]].rename(columns={"peak_mw": "actual"})
    done = forecasts.merge(actual, on=["date", "state"])
    for method in METHODS:
        done[f"{method}_miss"] = ((done[method] - done["actual"]) / done["actual"] * 100).round(2)
    done["in_range"] = done["actual"].between(done["low"], done["high"])
    return done


def fresh_weather(file: Path, today: dt.date) -> pd.DataFrame | None:
    """The forecast for today and tomorrow, or None if Open-Meteo refuses.

    It limits use per address, and GitHub's machines share addresses, so this will happen.
    """
    try:
        old = weather.load(file)
        if len(old):
            weather.update(file, max(old["date"]) + dt.timedelta(days=1), today)
        return weather.live(today, today + dt.timedelta(days=1))
    except (RuntimeError, OSError) as error:
        print(f"no weather: {error}", flush=True)
        return None


def run(root: Path, now: dt.datetime | None = None, last_try: bool = False) -> None:
    now = now or dt.datetime.now(INDIA)
    today = now.astimezone(INDIA).date()
    data, folder = root / "data", root / "forecasts"
    known = table.load(data / "demand.csv")
    start = max(known["date"]) - dt.timedelta(days=10) if len(known) else dt.date(2023, 1, 1)
    have = set(known["date"])
    try:
        reports.fetch(start, today, data / "raw", skip=have)
    except OSError as error:  # Grid-India only answers computers in India
        print(f"no new reports: {error}", flush=True)
    print(f"{table.update(data / 'demand.csv', data / 'raw')} new reports read", flush=True)
    demand = table.load(data / "demand.csv")

    tomorrow = today + dt.timedelta(days=1)
    if not (folder / f"{tomorrow}.csv").exists():
        coming = fresh_weather(data / "weather.csv", today)
        fresh = max(demand["date"]) >= today - dt.timedelta(days=1)
        # Early runs wait for yesterday's report and the weather. The last run takes what it has.
        if (coming is not None and fresh) or last_try:
            past = weather.load(data / "weather.csv")
            saved = save(forecast(demand, past, coming, now), folder)
            print(f"saved {saved}", flush=True)
        else:
            print("waiting for a later run", flush=True)
    scores = score(load_forecasts(folder), demand)
    if len(scores):
        scores.to_csv(root / "scores.csv", index=False)


def site_data(root: Path) -> dict:
    """Everything the web page shows, as plain numbers."""
    demand = table.load(root / "data" / "demand.csv")
    forecasts = load_forecasts(root / "forecasts")
    scores = score(forecasts, demand)
    recent = demand[demand["date"] > max(demand["date"]) - dt.timedelta(days=28)]
    backtest = root / "data" / "backtest.json"

    def rows(frame: pd.DataFrame, names: list[str]) -> list[dict]:
        return json.loads(frame[names].to_json(orient="records", date_format="iso"))

    def dated(frame: pd.DataFrame) -> pd.DataFrame:
        return frame.assign(date=frame["date"].astype(str))

    shown = ["date", "state", "low", "forecast", "high", "last_week", "newest_day"]
    return {
        "demand": rows(dated(recent), ["date", "state", "peak_mw"]),
        "forecasts": rows(dated(forecasts), [*shown, "weather", "made_at"])
        if len(forecasts)
        else [],
        "scores": rows(
            dated(scores),
            ["date", "state", "actual", "in_range", *(f"{m}_miss" for m in METHODS)],
        )
        if len(scores)
        else [],
        "backtest": json.loads(backtest.read_text()) if backtest.exists() else None,
    }
