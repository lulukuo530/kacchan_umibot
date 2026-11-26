"""行事曆：用 CalDAV 讀 iCloud。輸出格式與 umibot.calendar 相同，方便合併。"""

from datetime import datetime

import caldav

from umibot.calendar import TZ, window

ICLOUD_URL = "https://caldav.icloud.com"
EXCLUDED_CALENDARS = {"Eventbrite", "Birthdays", "Luma", "Data Engineering Zoomcamp"}


def make_calendars(username: str, app_password: str, exclude=EXCLUDED_CALENDARS) -> list:
    client = caldav.DAVClient(url=ICLOUD_URL, username=username, password=app_password)
    return [c for c in client.principal().calendars() if c.get_display_name() not in exclude]


def _to_event(component) -> dict:
    dt = component["DTSTART"].dt
    if isinstance(dt, datetime):
        start = {"dateTime": (dt if dt.tzinfo else dt.replace(tzinfo=TZ)).isoformat()}
    else:
        start = {"date": dt.isoformat()}
    event = {"start": start}
    end = component.get("DTEND")
    if end is not None and "date" in start:  # 全天活動的結束日（不含），多日活動才需要
        event["end"] = {"date": end.dt.isoformat()}
    if summary := str(component.get("SUMMARY", "")):
        event["summary"] = summary
    return event


def fetch_events(calendars: list, now: datetime, days: int = 1) -> list[dict]:
    start, end = window(now, days)
    events = []
    for cal in calendars:
        # event=True 會略過只放提醒事項的清單；expand 展開重複活動
        for obj in cal.search(start=start, end=end, event=True, expand=True):
            events.append(_to_event(obj.icalendar_component))
    return events
