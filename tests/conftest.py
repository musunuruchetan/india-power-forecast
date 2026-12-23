import datetime as dt

import numpy as np
import pandas as pd
import pytest

from gridcast.features import WEATHER
from gridcast.places import STATES

START = dt.date(2025, 1, 1)
DAYS = 500


@pytest.fixture
def demand() -> pd.DataFrame:
    """Made-up demand: a weekly rhythm, a hot season and some noise."""
    noise = np.random.default_rng(1)
    rows = []
    for number, state in enumerate(STATES):
        for i in range(DAYS):
            day = START + dt.timedelta(days=i)
            level = 5000 + 1500 * number
            season = 1 + 0.2 * np.sin(i / 58)
            weekend = 0.95 if day.weekday() == 6 else 1.0
            peak = level * season * weekend * noise.normal(1, 0.02)
            rows.append([day, state, peak, peak * 0.021, 0.0])
    return pd.DataFrame(rows, columns=["date", "state", "peak_mw", "energy_mu", "shortage_mw"])


@pytest.fixture
def sky() -> pd.DataFrame:
    noise = np.random.default_rng(2)
    rows = [
        [START + dt.timedelta(days=i), state, *noise.normal(25, 5, len(WEATHER))]
        for i in range(DAYS + 2)
        for state in STATES
    ]
    return pd.DataFrame(rows, columns=["date", "state", *WEATHER])
