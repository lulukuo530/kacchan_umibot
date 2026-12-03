"""本月跑步紀錄：python scripts/month_runs.py [--month=YYYY-MM]（需要 GARMIN_API_KEY）"""

import os
import sys
from datetime import date, timedelta

from umibot import garmin

RUN_TYPES = garmin.GOALS[0][1]  # running / treadmill_running / trail_running


def month_range(arg: str | None) -> tuple[date, date]:
    first = date.fromisoformat(f"{arg}-01") if arg else date.today().replace(day=1)
    next_first = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
    return first, min(next_first - timedelta(days=1), date.today())


def fetch_runs(session, start: date, end: date) -> list[dict]:
    runs, offset = [], 0
    while True:
        page = garmin._get(
            session,
            "/activitylist-service/activities/search/activities",
            start=offset,
            limit=100,
            startDate=start,
            endDate=end,
        )
        runs += [a for a in page if a["activityType"]["typeKey"] in RUN_TYPES]
        if len(page) < 100:
            return sorted(runs, key=lambda a: a["startTimeLocal"])
        offset += 100


def pace(seconds: float, meters: float) -> str:
    if not meters:
        return "-"
    per_km = seconds / (meters / 1000)
    return f"{int(per_km // 60)}'{int(per_km % 60):02d}\""


def hms(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def format_runs(runs: list[dict], start: date, end: date) -> str:
    lines = [f"🏃 {start:%Y-%m} 跑步紀錄（{start:%m/%d}–{end:%m/%d}）", ""]
    lines.append("日期        距離(km)  時間      配速/km  均心率  爬升(m)  名稱")
    for a in runs:
        dist, dur = a.get("distance") or 0, a.get("duration") or 0
        hr = a.get("averageHR")
        gain = a.get("elevationGain")
        lines.append(
            f"{a['startTimeLocal'][:10]}  {dist / 1000:8.2f}  {hms(dur)}  {pace(dur, dist):>7}"
            f"  {f'{hr:.0f}' if hr else '-':>6}  {f'{gain:.0f}' if gain is not None else '-':>7}"
            f"  {a.get('activityName') or ''}"
        )
    total_d = sum(a.get("distance") or 0 for a in runs)
    total_t = sum(a.get("duration") or 0 for a in runs)
    longest = max((a.get("distance") or 0 for a in runs), default=0)
    lines += [
        "",
        (
            f"共 {len(runs)} 次｜總距離 {total_d / 1000:.2f} km｜總時間 {hms(total_t)}"
            f"｜平均配速 {pace(total_t, total_d)}｜最長 {longest / 1000:.2f} km"
        ),
    ]
    return "\n".join(lines)


def main() -> None:
    arg = next((a[8:] for a in sys.argv if a.startswith("--month=")), None)
    start, end = month_range(arg)
    session = garmin.make_session(os.environ["GARMIN_API_KEY"])
    print(format_runs(fetch_runs(session, start, end), start, end))


if __name__ == "__main__":
    main()
