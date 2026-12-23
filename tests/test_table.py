import datetime as dt
import shutil
from pathlib import Path

import pandas as pd
import pytest

from gridcast import table
from gridcast.places import STATES
from gridcast.reports import NAME, fiscal_year

REPORT = Path(__file__).parent / "reports" / "2026-11-30.xls"


def test_reads_a_real_report():
    rows = table.read_report(REPORT).set_index("state")
    assert sorted(rows.index) == sorted(STATES)
    assert set(rows["date"]) == {dt.date(2026, 11, 30)}
    # Checked by eye against the spreadsheet.
    sheet = pd.read_excel(REPORT, sheet_name="MOP_E", header=None, engine="calamine")
    line = sheet[sheet[1] == "UP"].iloc[0]
    assert rows.loc["Uttar Pradesh", "peak_mw"] == line[2]
    assert rows.loc["Uttar Pradesh", "energy_mu"] == line[4]


def edited(monkeypatch, change):
    sheet = pd.read_excel(REPORT, sheet_name="MOP_E", header=None, dtype=object, engine="calamine")
    change(sheet)
    monkeypatch.setattr(pd, "read_excel", lambda *a, **k: sheet)


def test_a_typing_error_drops_only_that_state(monkeypatch):
    def change(sheet):
        sheet.loc[sheet[1] == "Punjab", 2] = 12  # 12 MW for a whole state

    edited(monkeypatch, change)
    rows = table.read_report(REPORT)
    assert len(rows) == len(STATES) - 1
    assert "Punjab" not in set(rows["state"])


def test_a_missing_state_is_an_error(monkeypatch):
    def change(sheet):
        sheet.loc[sheet[1] == "Delhi", 1] = "Dilli"

    edited(monkeypatch, change)
    with pytest.raises(table.ReportError, match="Delhi"):
        table.read_report(REPORT)


def test_update_adds_each_day_once(tmp_path):
    folder = tmp_path / "raw"
    folder.mkdir()
    shutil.copy(REPORT, folder)
    file = tmp_path / "demand.csv"
    assert table.update(file, folder) == 1
    assert table.update(file, folder) == 0
    assert len(table.load(file)) == len(STATES)


def test_a_report_under_the_wrong_date_is_not_used(tmp_path):
    shutil.copy(REPORT, tmp_path / "2026-11-29.xls")
    assert table.update(tmp_path / "demand.csv", tmp_path) == 0


@pytest.mark.parametrize(
    "name", ["22.11.26_NLDC_PSP_705.xls", "05.08.24 NLDC_PSP.xls", "19.08.24_NLDC_PSp.xls"]
)
def test_every_spelling_of_the_file_name(name):
    assert NAME.search(name)


def test_fiscal_year_starts_in_april():
    assert fiscal_year(dt.date(2026, 3, 31)) == "2025-26"
    assert fiscal_year(dt.date(2026, 4, 1)) == "2026-27"
