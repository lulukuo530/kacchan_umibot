"""每日訊息：python -m umibot [--dry-run] [--now=YYYY-MM-DD]"""

import html
import logging
import os
import sys
from datetime import datetime, time, timedelta

from umibot import apple_calendar, calendar, garmin, gmail, news, telegram, weather
from umibot.calendar import TZ
from umibot.digest import format_week_table
from umibot.reminders import due_reminders

DAYS = 7
LOOKBACK = 90  # 提醒要往前找上次行程
LOOKAHEAD = 60  # 提醒要往後確認是否已預約
log = logging.getLogger(__name__)


def collect(sources: dict) -> tuple[dict, list[str]]:
    """單一來源失敗不影響其他來源，失敗的來源名稱回傳給訊息註記。"""
    results, failed = {}, []
    for name, fetch in sources.items():
        try:
            results[name] = fetch()
        except Exception:
            log.exception("%s 讀取失敗", name)
            failed.append(name)
    return results, failed


def build_message(now: datetime) -> str:
    env = os.environ
    today = now.astimezone(TZ).date()
    start = now - timedelta(days=LOOKBACK)
    span = LOOKBACK + LOOKAHEAD
    sources = {
        "Google 日曆": lambda: calendar.fetch_events(
            calendar.make_session(), env["GOOGLE_CALENDAR_ID"], start, span
        ),
        "Apple 日曆": lambda: apple_calendar.fetch_events(
            apple_calendar.make_calendars(env["ICLOUD_USERNAME"], env["ICLOUD_APP_PASSWORD"]),
            start,
            span,
        ),
        "Garmin": lambda: garmin.fetch_status(garmin.make_session(env["GARMIN_API_KEY"]), today),
        "天氣": lambda: weather.fetch_weather_code(today),
        "Gmail": lambda: gmail.fetch_schedule_mails(
            gmail.make_session(env["GMAIL_TOKEN_FILE"]), today, DAYS
        ),
    }
    results, failed = collect(sources)
    events = results.get("Google 日曆", []) + results.get("Apple 日曆", [])

    sections = [weather.greeting(results.get("天氣"))]
    if reminders := due_reminders(events, today):
        lines = "\n".join(f"• {html.escape(r)}" for r in reminders)
        sections.append(f"🔔 預約提醒\n{lines}")
    table = format_week_table(events, today, DAYS)
    sections.append(f"📅 接下來一週行程\n<pre>{html.escape(table)}</pre>")
    if "Gmail" in results:
        mails = html.escape(gmail.format_mails(results["Gmail"]))
        sections.append(f"📧 信件中的行程（未來七天）\n{mails}")
    if "Garmin" in results:
        sections.append("💪 今日狀態\n" + html.escape(garmin.format_status(results["Garmin"])))
    if failed:
        sections.append("⚠️ 讀取失敗：" + "、".join(failed))
    return "\n\n".join(sections)


def build_news() -> str:
    """各分類獨立抓取；失敗的分類略過，全部失敗則回空字串（不送）。"""
    sections, failed = collect(
        {name: lambda u=url: news.fetch_headlines(u) for name, url in news.SECTIONS.items()}
    )
    items = [i for group in sections.values() for i in group]
    summaries = None
    if items:
        got, bad = collect({"AI 摘要": lambda: news.summarize(items)})
        summaries, failed = got.get("AI 摘要"), failed + bad
    text = news.format_news(sections, summaries)
    if failed:
        text += (
            ("\n\n" if text else "")
            + "⚠️ 讀取失敗："
            + "、".join(n if n == "AI 摘要" else f"{n}新聞" for n in failed)
        )
    return text


def main() -> None:
    now = datetime.now(TZ)
    demo = next((a for a in sys.argv if a.startswith("--now=")), None)
    if demo:  # 示範用：假設現在是指定日期的早上 8 點，例如 --now=2026-12-08
        now = datetime.combine(datetime.fromisoformat(demo[6:]).date(), time(8), TZ)
    text = build_message(now)
    if demo:
        text = f"（示範：假設今天是 {now:%m/%d}）\n\n" + text
    texts = [text, build_news()]  # 新聞獨立成第二則訊息，抓不到不影響行程
    for t in filter(None, texts):
        if "--dry-run" in sys.argv:
            print(t, end="\n\n")
        else:
            telegram.send(os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"], t)


if __name__ == "__main__":
    main()
