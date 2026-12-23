import datetime as dt

import pandas as pd
import pytest

from gridcast import daily
from gridcast.places import STATES


@pytest.fixture
def morning(demand):
    """The morning after the newest reported day."""
    day = max(demand["date"]) + dt.timedelta(days=1)
    return dt.datetime.combine(day, dt.time(10, 30), daily.INDIA)


def split(sky, morning):
    today = morning.date()
    return sky[sky["date"] < today], sky[sky["date"] >= today]


def test_forecasts_tomorrow_for_every_state(demand, sky, morning):
    past, coming = split(sky, morning)
    answer = daily.forecast(demand, past, coming, morning)
    assert set(answer["date"]) == {morning.date() + dt.timedelta(days=1)}
    assert sorted(answer["state"]) == sorted(STATES)
    assert (answer["low"] <= answer["forecast"]).all()
    assert (answer["forecast"] <= answer["high"]).all()
    assert answer["weather"].all()
    usual = demand.groupby("state")["peak_mw"].mean()
    assert (answer.set_index("state")["forecast"] / usual).between(0.6, 1.4).all()


def test_forecasts_without_weather_and_says_so(demand, sky, morning):
    past, _ = split(sky, morning)
    answer = daily.forecast(demand, past, None, morning)
    assert len(answer) == len(STATES)
    assert not answer["weather"].any()


def test_does_not_claim_weather_it_could_not_learn_from(demand, sky, morning):
    past, coming = split(sky, morning)
    answer = daily.forecast(demand, past.iloc[:0], coming, morning)
    assert not answer["weather"].any()


def test_refuses_to_forecast_from_old_reports(demand, sky, morning):
    with pytest.raises(RuntimeError, match="too old"):
        daily.forecast(demand, sky, None, morning + dt.timedelta(days=7))


def test_a_saved_forecast_is_never_changed(tmp_path):
    first = pd.DataFrame({"date": [dt.date(2026, 5, 1)], "forecast": [1]})
    assert daily.save(first, tmp_path)
    assert daily.save(first.assign(forecast=2), tmp_path) is None
    assert daily.load_forecasts(tmp_path)["forecast"].tolist() == [1]


def test_scores_only_days_that_have_happened(demand):
    known, unknown = max(demand["date"]), max(demand["date"]) + dt.timedelta(days=1)
    row = {"state": "Delhi", "last_week": 90, "newest_day": 100, "low": 90, "high": 120}
    forecasts = pd.DataFrame([{**row, "date": known, "forecast": 110}, {**row, "date": unknown}])
    demand.loc[(demand["date"] == known) & (demand["state"] == "Delhi"), "peak_mw"] = 100
    scores = daily.score(forecasts, demand)
    assert scores["date"].tolist() == [known]
    assert scores["forecast_miss"].tolist() == [10]
    assert scores["last_week_miss"].tolist() == [-10]
    assert scores["in_range"].tolist() == [True]


@pytest.fixture
def offline(monkeypatch, tmp_path, demand, sky, morning):
    """The daily job with its files in place and no internet."""
    (tmp_path / "data").mkdir()
    demand.to_csv(tmp_path / "data" / "demand.csv", index=False)
    past, coming = split(sky, morning)
    past.to_csv(tmp_path / "data" / "weather.csv", index=False)
    monkeypatch.setattr(daily.reports, "fetch", lambda *a, **k: [])
    return monkeypatch, tmp_path, coming


def test_an_early_run_waits_for_weather_and_the_last_run_does_not(offline, morning):
    monkeypatch, root, _ = offline
    monkeypatch.setattr(daily, "fresh_weather", lambda *a: None)
    daily.run(root, morning)
    assert not (root / "forecasts").exists()
    daily.run(root, morning, last_try=True)
    assert len(daily.load_forecasts(root / "forecasts")) == len(STATES)


def test_still_forecasts_when_grid_india_does_not_answer(offline, morning):
    monkeypatch, root, coming = offline

    def refuse(*args, **kwargs):
        raise ConnectionError("Connection reset by peer")

    monkeypatch.setattr(daily.reports, "fetch", refuse)
    monkeypatch.setattr(daily, "fresh_weather", lambda *a: coming)
    daily.run(root, morning)
    assert len(daily.load_forecasts(root / "forecasts")) == len(STATES)


def test_page_data_before_and_after_the_first_forecast(offline, morning):
    monkeypatch, root, coming = offline
    empty = daily.site_data(root)
    assert empty["forecasts"] == [] and empty["scores"] == [] and empty["demand"]
    monkeypatch.setattr(daily, "fresh_weather", lambda *a: coming)
    daily.run(root, morning)
    assert len(daily.site_data(root)["forecasts"]) == len(STATES)


def test_no_weather_when_open_meteo_refuses(monkeypatch, tmp_path):
    def refuse(*args):
        raise RuntimeError("Daily API request limit exceeded")

    monkeypatch.setattr(daily.weather, "live", refuse)
    assert daily.fresh_weather(tmp_path / "weather.csv", dt.date(2026, 5, 1)) is None
