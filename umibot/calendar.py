"""行事曆：用 service account 讀 Google Calendar REST API。"""

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import google.auth
from google.auth.transport.requests import AuthorizedSession

TZ = ZoneInfo("Asia/Taipei")
SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]
EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/{}/events"


def make_session() -> AuthorizedSession:
    creds, _ = google.auth.default(scopes=SCOPES)
    return AuthorizedSession(creds)


def window(now: datetime, days: int) -> tuple[datetime, datetime]:
    start = datetime.combine(now.astimezone(TZ).date(), time.min, TZ)
    return start, start + timedelta(days=days)


def fetch_events(session, calendar_id: str, now: datetime, days: int = 1) -> list[dict]:
    start, end = window(now, days)
    resp = session.get(
        EVENTS_URL.format(calendar_id),
        params={
            "timeMin": start.isoformat(),
            "timeMax": end.isoformat(),
            "singleEvents": "true",  # 展開重複活動
            "orderBy": "startTime",
        },
    )
    resp.raise_for_status()
    return resp.json().get("items", [])
