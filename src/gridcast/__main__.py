"""Command line: python -m gridcast <command>."""

import argparse
import datetime as dt
from pathlib import Path

from gridcast import reports, weather


def main() -> None:
    parser = argparse.ArgumentParser(prog="gridcast")
    commands = parser.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("fetch", help="download Grid-India's daily reports")
    fetch.add_argument("--start", type=dt.date.fromisoformat, required=True)
    fetch.add_argument("--end", type=dt.date.fromisoformat, default=dt.date.today())
    fetch.add_argument("--folder", type=Path, default=Path("data/raw"))
    wx = commands.add_parser("weather", help="download old weather forecasts")
    wx.add_argument("--start", type=dt.date.fromisoformat, required=True)
    wx.add_argument("--end", type=dt.date.fromisoformat, default=dt.date.today())
    wx.add_argument("--file", type=Path, default=Path("data/weather.csv"))
    args = parser.parse_args()
    if args.command == "fetch":
        reports.fetch(args.start, args.end, args.folder)
    elif args.command == "weather":
        weather.update(args.file, args.start, args.end)


if __name__ == "__main__":
    main()
