"""每週行程：python -m umibot [--dry-run]"""

import logging
import os
import sys
from datetime import datetime

from umibot import apple_calendar, calendar, telegram
from umibot.calendar import TZ
from umibot.digest import format_week

DAYS = 7
log = logging.getLogger(__name__)


def collect(sources: dict) -> tuple[list[dict], list[str]]:
    """單一來源失敗不影響其他來源，失敗的來源名稱回傳給訊息註記。"""
    events, failed = [], []
    for name, fetch in sources.items():
        try:
            events += fetch()
        except Exception:
            log.exception("%s 讀取失敗", name)
            failed.append(name)
    return events, failed


def build_message(now: datetime) -> str:
    env = os.environ
    sources = {
        "Google 日曆": lambda: calendar.fetch_events(
            calendar.make_session(), env["GOOGLE_CALENDAR_ID"], now, DAYS
        ),
        "Apple 日曆": lambda: apple_calendar.fetch_events(
            apple_calendar.make_calendars(env["ICLOUD_USERNAME"], env["ICLOUD_APP_PASSWORD"]),
            now,
            DAYS,
        ),
    }
    events, failed = collect(sources)
    text = "📅 接下來一週行程\n\n" + format_week(events, now.astimezone(TZ).date(), DAYS)
    if failed:
        text += "\n\n⚠️ 讀取失敗：" + "、".join(failed)
    return text


def main() -> None:
    text = build_message(datetime.now(TZ))
    if "--dry-run" in sys.argv:
        print(text)
    else:
        telegram.send(os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"], text)


if __name__ == "__main__":
    main()
