import datetime as dt

import pandas as pd

from gridcast import features
from gridcast.model import columns


def test_no_feature_knows_the_future(demand, sky):
    """Change everything that was unknown when a forecast was made. No feature may move."""
    day = dt.date(2026, 3, 10)
    later = demand["date"] > day - dt.timedelta(days=features.NEWEST)
    changed = demand.copy()
    changed.loc[later, ["peak_mw", "energy_mu"]] *= 3

    def row(table):
        built = features.build(table, sky, max(demand["date"]))
        return built[built["date"] == pd.Timestamp(day)][[*columns(True), "level"]]

    pd.testing.assert_frame_equal(row(demand), row(changed))


def test_a_missing_report_leaves_a_gap_and_not_a_shift(demand, sky):
    gone = dt.date(2026, 3, 1)
    built = features.build(demand[demand["date"] != gone], sky, max(demand["date"]))
    delhi = built[built["state"] == "Delhi"].set_index("date")
    assert pd.isna(delhi.loc["2026-03-03", "lag2"])
    full = features.build(demand, sky, max(demand["date"]))
    want = full[full["state"] == "Delhi"].set_index("date").loc["2026-03-12", "lag2"]
    assert delhi.loc["2026-03-12", "lag2"] == want


def test_republic_day_is_a_holiday_everywhere(demand, sky):
    built = features.build(demand, sky, max(demand["date"]))
    assert built.loc[built["date"] == "2026-01-26", "holiday"].eq(1).all()
