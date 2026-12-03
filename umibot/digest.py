"""合併多個行事曆來源，整理成每週表格。"""

import unicodedata
from datetime import date, datetime, time, timedelta

from umibot.calendar import TZ

WEEKDAYS = "一二三四五六日"


def start_of(event: dict) -> tuple[date, bool, time]:
    s = event["start"]
    if "dateTime" in s:
        t = datetime.fromisoformat(s["dateTime"]).astimezone(TZ)
        return t.date(), True, t.time()
    return date.fromisoformat(s["date"]), False, time.min  # 全天活動排在當天最前面


def title_of(event: dict) -> str:
    if title := event.get("summary"):
        return title
    # 私人活動對只有「查看詳情」權限的 service account 會被 Google 隱藏標題
    return "(私人行程)" if event.get("visibility") == "private" else "(無標題)"


def _days(event: dict, first_day: date, last_day: date) -> list[date]:
    """活動落在哪些天。多日全天活動每天都出現，end 為不含的結束日。"""
    start = start_of(event)[0]
    end = event["start"].get("date") and event.get("end", {}).get("date")
    last = date.fromisoformat(end) - timedelta(days=1) if end else start
    first, last = max(start, first_day), min(max(last, start), last_day)
    return [first + timedelta(days=i) for i in range((last - first).days + 1)]


def _by_day(events: list[dict], first_day: date, days: int) -> dict[date, list[dict]]:
    last_day = first_day + timedelta(days=days - 1)
    by_day: dict[date, list[dict]] = {}
    for e in sorted(events, key=start_of):
        for d in _days(e, first_day, last_day):
            by_day.setdefault(d, []).append(e)
    return by_day


def _width(text: str) -> int:
    """等寬字型下的顯示寬度：全形字佔 2，組合字元與變體選擇符佔 0。"""
    return sum(
        0
        if unicodedata.category(c) in ("Mn", "Cf")
        else 2
        if unicodedata.east_asian_width(c) in "WF"
        else 1
        for c in text
    )


def _pad(text: str, width: int) -> str:
    return text + " " * (width - _width(text))


def format_week_table(events: list[dict], first_day: date, days: int = 7) -> str:
    """日期／時間／行程三欄的等寬表格；同一天只在第一列顯示日期。"""
    by_day = _by_day(events, first_day, days)
    rows = [("日期", "時間", "行程")]
    for d in (first_day + timedelta(days=i) for i in range(days)):
        label = f"{d:%m/%d}（{WEEKDAYS[d.weekday()]}）"
        if d not in by_day:
            rows.append((label, "", "無行程"))
        for n, e in enumerate(by_day.get(d, [])):
            _, timed, t = start_of(e)
            when = f"{t:%H:%M}" if timed else "全天"
            rows.append((label if n == 0 else "", when, title_of(e)))
    w = [max(_width(r[c]) for r in rows) for c in range(2)]
    return "\n".join(f"{_pad(a, w[0])} {_pad(b, w[1])} {c}".rstrip() for a, b, c in rows)
