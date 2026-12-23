"""Find and download Grid-India's daily power supply position (PSP) reports.

Grid-India publishes one report per day, usually the next morning. Its website lists them
through a JSON API. File names end in a random number, so the list is needed to find them.
"""

import datetime as dt
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

LIST_URL = "https://webapi.grid-india.in/api/v1/file"
FILE_URL = "https://webcdn.grid-india.in/"
# How each kind of Excel file begins. Anything else is an error page.
MAGIC = {".xls": b"\xd0\xcf\x11\xe0", ".xlsx": b"PK\x03\x04"}
NAME = re.compile(r"(\d\d)\.(\d\d)\.(\d\d)[ _]NLDC[ _]PSP", re.IGNORECASE)


def _request(method: str, url: str, **kwargs) -> requests.Response:
    for attempt in range(4):
        try:
            response = requests.request(method, url, timeout=60, **kwargs)
            response.raise_for_status()
            return response
        except requests.RequestException:
            if attempt == 3:
                raise
            time.sleep(2 ** (attempt + 1))
    raise AssertionError("unreachable")


def fiscal_year(day: dt.date) -> str:
    """The April to March year that the website files a day under, such as 2026-27."""
    start = day.year if day.month >= 4 else day.year - 1
    return f"{start}-{(start + 1) % 100:02d}"


def list_month(year: int, month: int) -> dict[dt.date, str]:
    """The Excel reports of one month, by the day they describe."""
    query = {
        "_source": "grdw",
        "_type": "daily_psp_report",
        "_fileDate": fiscal_year(dt.date(year, month, 1)),
        "_month": f"{month:02d}",
    }
    found = {}
    for record in _request("POST", LIST_URL, json=query).json().get("retData") or []:
        path = record.get("FilePath") or ""
        match = NAME.search(path) or NAME.search(record.get("Title_") or "")
        if match and Path(path).suffix.lower() in MAGIC:
            day, mon, year2 = map(int, match.groups())
            found[dt.date(2000 + year2, mon, day)] = path
    return found


def download(path: str) -> bytes:
    content = _request("GET", FILE_URL + path).content
    if not content.startswith(MAGIC[Path(path).suffix.lower()]):
        raise ValueError(f"{path} is not an Excel file")
    return content


def saved_report(folder: Path, day: dt.date) -> Path | None:
    return next((p for s in MAGIC if (p := folder / f"{day}{s}").exists()), None)


def fetch(
    start: dt.date, end: dt.date, folder: Path, skip: set[dt.date] | None = None
) -> list[dt.date]:
    """Download the reports from start to end that are neither in the folder nor in `skip`."""
    folder.mkdir(parents=True, exist_ok=True)
    wanted = {}
    month = start.replace(day=1)
    while month <= end:
        listed = list_month(month.year, month.month)
        print(f"{month:%Y-%m}: {len(listed)} reports listed", flush=True)
        wanted |= {
            day: path
            for day, path in listed.items()
            if start <= day <= end and day not in (skip or ()) and not saved_report(folder, day)
        }
        month = (month + dt.timedelta(days=32)).replace(day=1)

    def save(item: tuple[dt.date, str]) -> dt.date | None:
        day, path = item
        try:
            suffix = Path(path).suffix.lower()
            (folder / f"{day}{suffix}").write_bytes(download(path))
            return day
        except (requests.RequestException, ValueError) as error:
            print(f"{day}: {error}", flush=True)
            return None

    with ThreadPoolExecutor(3) as pool:  # few at a time, to be polite to a public server
        saved = [day for day in pool.map(save, sorted(wanted.items())) if day]
    print(f"{len(saved)} reports downloaded", flush=True)
    return saved
