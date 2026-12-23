"""Read the state table out of a daily report, and keep the numbers in one CSV file."""

import datetime as dt
import re
from pathlib import Path

import pandas as pd

from gridcast.places import STATES

SHORT_NAMES = {"UP": "Uttar Pradesh", "MP": "Madhya Pradesh"}
TITLE = "power supply position in states"
COLUMNS = ["date", "state", "peak_mw", "energy_mu", "shortage_mw"]


class ReportError(Exception):
    """The report does not look as expected. Better no number than a wrong one."""


def _text(cell: object) -> str:
    return re.sub(r"\s+", " ", str(cell)).strip()


def _column(header: list[str], *words: str) -> int:
    """The first column whose two header lines contain all the words."""
    for number, text in enumerate(header):
        if all(word in text for word in words):
            return number
    raise ReportError(f"no column for {words}")


def _report_date(sheet: pd.DataFrame) -> dt.date:
    for cell in sheet.head(6).to_numpy().ravel():
        try:
            return dt.datetime.strptime(_text(cell), "%d-%b-%Y").date() - dt.timedelta(days=1)
        except ValueError:
            if isinstance(cell, dt.datetime):
                return cell.date() - dt.timedelta(days=1)
    raise ReportError("no reporting date")


def read_report(path: Path) -> pd.DataFrame:
    """One row per state. Rows and columns are found by name, because their places move."""
    try:
        sheet = pd.read_excel(
            path, sheet_name="MOP_E", header=None, dtype=object, engine="calamine"
        )
    except ValueError as error:
        raise ReportError(str(error)) from error
    titles = [i for i, cell in enumerate(sheet[0]) if TITLE in _text(cell).lower()]
    if not titles:
        raise ReportError("no table of states")
    top = titles[0]
    header = [
        f"{_text(a)} {_text(b)}".lower()
        for a, b in zip(sheet.iloc[top + 1], sheet.iloc[top + 2], strict=True)
    ]
    peak = _column(header, "max", "demand", "met")
    energy = _column(header, "energy met")
    short = _column(header, "shortage", "maximum demand")
    names = _column(header, "states")
    day = _report_date(sheet)
    rows = []
    for _, row in sheet.iloc[top + 3 : top + 50].iterrows():
        name = _text(row[names])
        state = SHORT_NAMES.get(name, name)
        if state in STATES:
            rows.append([day, state, row[peak], row[energy], row[short]])
    table = pd.DataFrame(rows, columns=COLUMNS)
    if sorted(table["state"]) != sorted(STATES):
        raise ReportError(f"states missing or repeated: {set(STATES) - set(table['state'])}")
    table[COLUMNS[2:]] = table[COLUMNS[2:]].apply(pd.to_numeric, errors="coerce")
    # Reports have typing errors now and then. Average load is energy over 24 hours, so a peak
    # below it, or many times above it, means that one of the two numbers is wrong.
    ratio = table["peak_mw"] / (table["energy_mu"] * 1000 / 24)
    sound = ratio.between(0.95, 3)
    if (~sound).sum() > 2:
        raise ReportError("peak and energy do not fit together")
    for state in table.loc[~sound, "state"]:
        print(f"{day}: left out {state}, its peak and energy do not fit together", flush=True)
    return table[sound]


def load(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=COLUMNS)
    return pd.read_csv(path, parse_dates=["date"]).assign(date=lambda t: t["date"].dt.date)


def update(path: Path, folder: Path) -> int:
    """Read every report in the folder that the CSV file does not have. Returns how many."""
    table = load(path)
    known = set(table["date"])
    added = []
    for report in sorted(folder.glob("*.xls*")):
        day = dt.date.fromisoformat(report.stem)
        if day in known:
            continue
        try:
            rows = read_report(report)
        except ReportError as error:
            print(f"{report.name}: skipped, {error}", flush=True)
            continue
        if rows["date"].iloc[0] != day:
            print(f"{report.name}: skipped, it describes {rows['date'].iloc[0]}", flush=True)
            continue
        added.append(rows)
    if added:
        parts = [table, *added] if len(table) else added
        table = pd.concat(parts).sort_values(["date", "state"]).round(3)
        path.parent.mkdir(parents=True, exist_ok=True)
        table.to_csv(path, index=False)
    return len(added)
