"""The forecasting model and the simple guesses it has to beat."""

import lightgbm as lgb
import numpy as np
import pandas as pd

from gridcast.features import CALENDAR_FEATURES, DEMAND_FEATURES, WEATHER_FEATURES

SETTINGS = {
    "n_estimators": 500,
    "learning_rate": 0.03,
    "num_leaves": 15,
    "min_child_samples": 40,
    "subsample": 0.8,
    "subsample_freq": 1,
    "colsample_bytree": 0.7,
    "reg_lambda": 5.0,
    "verbose": -1,
    "random_state": 7,
}
LEVELS = {"low": 0.1, "forecast": 0.5, "high": 0.9}  # an 80% range around the middle
# The raw range held only 72.5% of the peaks from July to December 2025. This much wider, it held
# 80%. The number was fixed before the model was tested on 2026.
WIDEN = 1.2


def columns(use_weather: bool) -> list[str]:
    return CALENDAR_FEATURES + DEMAND_FEATURES + (WEATHER_FEATURES if use_weather else [])


class Model:
    """Predicts how far a day's peak will be above or below last week's level."""

    def __init__(self, use_weather: bool = True, threads: int = 0) -> None:
        self.columns = columns(use_weather)
        self.parts = {
            name: lgb.LGBMRegressor(objective="quantile", alpha=q, n_jobs=threads, **SETTINGS)
            for name, q in LEVELS.items()
        }

    def fit(self, table: pd.DataFrame) -> "Model":
        rows = table.dropna(subset=["peak_mw", "level"])
        change = np.log(rows["peak_mw"] / rows["level"])
        for part in self.parts.values():
            part.fit(rows[self.columns], change)
        return self

    def predict(self, table: pd.DataFrame) -> pd.DataFrame:
        answer = table[["date", "state"]].copy()
        guesses = np.column_stack(
            [np.exp(p.predict(table[self.columns])) * table["level"] for p in self.parts.values()]
        )
        # The three parts are fitted separately and could cross, so put them in order.
        low, middle, high = np.sort(guesses, axis=1).T
        answer["low"] = middle * (low / middle) ** WIDEN
        answer["forecast"] = middle
        answer["high"] = middle * (high / middle) ** WIDEN
        return answer


def simple_guesses(table: pd.DataFrame) -> pd.DataFrame:
    """Forecasts anyone could make: the same day last week, and the newest known day."""
    return pd.DataFrame(
        {
            "last_week": table["lag7"] * table["level"],
            "newest_day": table["lag2"] * table["level"],
        }
    )
