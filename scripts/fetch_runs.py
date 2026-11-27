"""抓近 N 天（預設 30）的跑步紀錄，印出表格並存成 CSV。

用法：GARMIN_API_KEY=... uv run python scripts/fetch_runs.py [天數] [輸出.csv]
"""

import csv
import os
import sys
from datetime import date, timedelta

from umibot.garmin import GOALS, _get, make_session

RUN_TYPES = GOALS[0][1]  # running / treadmill_running / trail_running
PAGE = 100

FIELDS = [
    "日期",
    "名稱",
    "類型",
    "距離(km)",
    "時間",
    "配速(/km)",
    "平均心率",
    "最大心率",
    "爬升(m)",
    "步頻",
    "卡路里",
]


def fetch_runs(session, start: date, end: date) -> list[dict]:
    activities, offset = [], 0
    while True:
        page = _get(
            session,
            "/activitylist-service/activities/search/activities",
            start=offset,
            limit=PAGE,
            startDate=start,
            endDate=end,
        )
        activities += page
        if len(page) < PAGE:
            break
        offset += PAGE
    runs = [a for a in activities if a["activityType"]["typeKey"] in RUN_TYPES]
    return sorted(runs, key=lambda a: a["startTimeLocal"])


def _hms(seconds: float | None) -> str:
    if not seconds:
        return ""
    s = round(seconds)
    h, m = divmod(s // 60, 60)
    return f"{h}:{m:02d}:{s % 60:02d}" if h else f"{m}:{s % 60:02d}"


def to_row(a: dict) -> dict:
    km = (a.get("distance") or 0) / 1000
    secs = a.get("duration") or 0
    cadence = a.get("averageRunningCadenceInStepsPerMinute")
    return dict(
        zip(
            FIELDS,
            [
                a["startTimeLocal"][:16],
                a.get("activityName") or "",
                a["activityType"]["typeKey"],
                f"{km:.2f}",
                _hms(secs),
                _hms(secs / km) if km else "",
                a.get("averageHR") and round(a["averageHR"]),
                a.get("maxHR") and round(a["maxHR"]),
                a.get("elevationGain") and round(a["elevationGain"]),
                cadence and round(cadence),
                a.get("calories") and round(a["calories"]),
            ],
            strict=True,
        )
    )


def summary(runs: list[dict]) -> str:
    km = sum((a.get("distance") or 0) for a in runs) / 1000
    secs = sum((a.get("duration") or 0) for a in runs)
    pace = _hms(secs / km) if km else "-"
    return f"共 {len(runs)} 次、{km:.1f} km、{_hms(secs) or '0:00'}，平均配速 {pace}/km"


def main() -> None:
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    out = sys.argv[2] if len(sys.argv) > 2 else f"runs_{date.today():%Y%m%d}.csv"
    end = date.today()
    start = end - timedelta(days=days - 1)

    runs = fetch_runs(make_session(os.environ["GARMIN_API_KEY"]), start, end)
    rows = [to_row(a) for a in runs]

    print(f"{start} ~ {end}")
    for r in rows:
        print("  ".join(str(r[f] or "-") for f in FIELDS))
    print(summary(runs))

    with open(out, "w", newline="", encoding="utf-8-sig") as f:  # BOM 讓 Excel 正確顯示中文
        writer = csv.DictWriter(f, FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"已存到 {out}")


if __name__ == "__main__":
    main()
