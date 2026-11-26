"""合併多個行事曆來源，整理成每週訊息。"""

from datetime import date, datetime, time, timedelta

from umibot.calendar import TZ

WEEKDAYS = "一二三四五六日"


def _start(event: dict) -> tuple[date, bool, time]:
    s = event["start"]
    if "dateTime" in s:
        t = datetime.fromisoformat(s["dateTime"]).astimezone(TZ)
        return t.date(), True, t.time()
    return date.fromisoformat(s["date"]), False, time.min  # 全天活動排在當天最前面


def _line(event: dict) -> str:
    _, timed, t = _start(event)
    title = event.get("summary", "(無標題)")
    return f"{t:%H:%M} {title}" if timed else f"全天 {title}"


def _days(event: dict, first_day: date, last_day: date) -> list[date]:
    """活動落在哪些天。多日全天活動每天都出現，end 為不含的結束日。"""
    start = _start(event)[0]
    end = event["start"].get("date") and event.get("end", {}).get("date")
    last = date.fromisoformat(end) - timedelta(days=1) if end else start
    first, last = max(start, first_day), min(max(last, start), last_day)
    return [first + timedelta(days=i) for i in range((last - first).days + 1)]


def format_week(events: list[dict], first_day: date, days: int = 7) -> str:
    last_day = first_day + timedelta(days=days - 1)
    by_day: dict[date, list[dict]] = {}
    for e in sorted(events, key=_start):
        for d in _days(e, first_day, last_day):
            by_day.setdefault(d, []).append(e)
    blocks = []
    for i in range(days):
        d = first_day + timedelta(days=i)
        lines = [_line(e) for e in by_day.get(d, [])] or ["無行程"]
        blocks.append(f"{d:%m/%d}（{WEEKDAYS[d.weekday()]}）\n" + "\n".join(lines))
    return "\n\n".join(blocks)
