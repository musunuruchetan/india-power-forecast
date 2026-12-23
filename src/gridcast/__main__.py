"""Command line: python -m gridcast <command>."""

import argparse
import datetime as dt
import json
from pathlib import Path

from gridcast import backtest, daily, reports, table, weather


def save_backtest(root: Path, start: dt.date, end: dt.date) -> None:
    demand = table.load(root / "data" / "demand.csv")
    sky = weather.load(root / "data" / "weather.csv")
    answer = {"start": str(start), "end": str(end)}
    kinds = [("without_weather", False)] + ([("with_weather", True)] if len(sky) else [])
    for name, use_weather in kinds:
        results = backtest.replay(demand, sky, start, end, use_weather)
        answer[name] = backtest.summary(results)
        answer[name]["states"] = backtest.average_error(results, "forecast").round(2).to_dict()
    (root / "data" / "backtest.json").write_text(json.dumps(answer, indent=1))
    print(json.dumps(answer, indent=1))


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
    job = commands.add_parser("daily", help="read new reports, forecast tomorrow, score old days")
    job.add_argument("--last-try", action="store_true", help="forecast with whatever is available")
    commands.add_parser("site", help="write docs/data.json for the web page")
    test = commands.add_parser("backtest", help="replay the past and save the result")
    test.add_argument("--start", type=dt.date.fromisoformat, required=True)
    test.add_argument("--end", type=dt.date.fromisoformat, required=True)
    args = parser.parse_args()
    root = Path.cwd()
    if args.command == "fetch":
        reports.fetch(args.start, args.end, args.folder)
    elif args.command == "weather":
        weather.update(args.file, args.start, args.end)
    elif args.command == "daily":
        daily.run(root, last_try=args.last_try)
    elif args.command == "site":
        text = json.dumps(daily.site_data(root), separators=(",", ":"))
        (root / "docs" / "data.json").write_text(text)
    elif args.command == "backtest":
        save_backtest(root, args.start, args.end)


if __name__ == "__main__":
    main()
