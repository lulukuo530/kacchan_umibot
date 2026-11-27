"""預約提醒：行程完成後第 N 天起，若行事曆上沒有下一次，就提醒預約。"""

from datetime import date, timedelta

from umibot.digest import start_of

TITLES = ["貝恩動物醫院", "Maru 安親+洗澡"]  # 比對完整標題
GAP_DAYS = 10


def _last_day(event: dict) -> date:
    start = start_of(event)[0]
    end = event["start"].get("date") and event.get("end", {}).get("date")  # 全天活動 end 不含
    return max(start, date.fromisoformat(end) - timedelta(days=1)) if end else start


def due_reminders(events: list[dict], today: date, titles=TITLES, gap=GAP_DAYS) -> list[str]:
    """events 需涵蓋過去（找上次）與未來（確認是否已預約）。"""
    lines = []
    for title in titles:
        days = [_last_day(e) for e in events if e.get("summary") == title]
        if any(d >= today for d in days):  # 今天或之後已有行程，視為已預約
            continue
        if days and (last := max(days)) + timedelta(days=gap) <= today:
            lines.append(f"{title}：上次 {last:%m/%d}，已 {(today - last).days} 天，該預約下一次了")
    return lines
