from datetime import date, datetime
from unittest.mock import Mock

import pytest

from umibot import __main__ as app
from umibot import telegram
from umibot.calendar import TZ
from umibot.garmin import Status


@pytest.fixture(autouse=True)
def fake_garmin_and_weather(monkeypatch):
    monkeypatch.setenv("GARMIN_API_KEY", "k")
    monkeypatch.setattr(app.weather, "fetch_weather_code", Mock(return_value=0))
    monkeypatch.setattr(app.garmin, "make_session", Mock())
    monkeypatch.setattr(app.garmin, "fetch_status", Mock(return_value=Status(80, 7.5, 89, [1, 1])))


def test_collect_survives_a_failing_source():
    def boom():
        raise RuntimeError("down")

    results, failed = app.collect({"A": lambda: [{"x": 1}], "B": boom})
    assert results == {"A": [{"x": 1}]}
    assert failed == ["B"]


def test_build_message_notes_failed_source(monkeypatch):
    env = {
        "GOOGLE_CALENDAR_ID": "me",
        "ICLOUD_USERNAME": "u",
        "ICLOUD_APP_PASSWORD": "p",
        "GMAIL_TOKEN_FILE": "t",
    }
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(app.calendar, "make_session", Mock())
    ev = {"summary": "開會", "start": {"dateTime": "2026-11-27T09:30:00+08:00"}}
    monkeypatch.setattr(app.calendar, "fetch_events", Mock(return_value=[ev]))
    monkeypatch.setattr(app.apple_calendar, "make_calendars", Mock(side_effect=OSError))
    monkeypatch.setattr(app.gmail, "make_session", Mock())
    mail = {"from": "王小明", "subject": "會議通知 <A&B>", "date": date(2026, 12, 9)}
    monkeypatch.setattr(app.gmail, "fetch_schedule_mails", Mock(return_value=[mail]))

    text = app.build_message(datetime(2026, 11, 27, 8, 0, tzinfo=TZ))

    assert "<pre>" in text and "09:30 開會" in text
    assert "📧 信件中的行程（未來七天）\n• 會議通知 &lt;A&amp;B&gt;\n  🕒 12/09（三）" in text
    assert text.endswith("⚠️ 讀取失敗：Apple 日曆")


def test_build_message_omits_mail_section_when_gmail_fails(monkeypatch):
    for k in ("GOOGLE_CALENDAR_ID", "ICLOUD_USERNAME", "ICLOUD_APP_PASSWORD", "GMAIL_TOKEN_FILE"):
        monkeypatch.setenv(k, "x")
    monkeypatch.setattr(app.calendar, "make_session", Mock())
    monkeypatch.setattr(app.calendar, "fetch_events", Mock(return_value=[]))
    monkeypatch.setattr(app.apple_calendar, "make_calendars", Mock())
    monkeypatch.setattr(app.apple_calendar, "fetch_events", Mock(return_value=[]))
    monkeypatch.setattr(app.gmail, "make_session", Mock(side_effect=OSError))

    text = app.build_message(datetime(2026, 11, 27, 8, 0, tzinfo=TZ))

    assert "📧" not in text
    assert text.endswith("⚠️ 讀取失敗：Gmail")


def test_telegram_send_posts_html(monkeypatch):
    post = Mock()
    monkeypatch.setattr(telegram.requests, "post", post)
    telegram.send("tok", "123", "<pre>x</pre>")
    assert post.call_args.args[0].endswith("/bottok/sendMessage")
    assert post.call_args.kwargs["data"]["parse_mode"] == "HTML"
    assert post.call_args.kwargs["data"]["disable_web_page_preview"] == "true"
    post.return_value.raise_for_status.assert_called_once()


def test_telegram_send_raises_on_http_error(monkeypatch):
    post = Mock()
    post.return_value.raise_for_status.side_effect = RuntimeError("401")
    monkeypatch.setattr(telegram.requests, "post", post)
    with pytest.raises(RuntimeError):
        telegram.send("tok", "123", "hi")


def test_build_message_puts_reminders_on_top(monkeypatch):
    for k in ("GOOGLE_CALENDAR_ID", "ICLOUD_USERNAME", "ICLOUD_APP_PASSWORD", "GMAIL_TOKEN_FILE"):
        monkeypatch.setenv(k, "x")
    monkeypatch.setattr(app.calendar, "make_session", Mock())
    monkeypatch.setattr(app.calendar, "fetch_events", Mock(return_value=[]))
    monkeypatch.setattr(app.apple_calendar, "make_calendars", Mock())
    visit = {"summary": "貝恩動物醫院", "start": {"date": "2026-11-28"}}
    monkeypatch.setattr(app.apple_calendar, "fetch_events", Mock(return_value=[visit]))
    monkeypatch.setattr(app.gmail, "make_session", Mock())
    monkeypatch.setattr(app.gmail, "fetch_schedule_mails", Mock(return_value=[]))

    text = app.build_message(datetime(2026, 12, 8, 8, 0, tzinfo=TZ))

    assert text.startswith(
        "お早うございます ☀️\n\n🔔 預約提醒\n• 貝恩動物醫院：上次 11/28，已 10 天"
    )
    assert text.index("🔔") < text.index("📅")


def test_build_message_section_order_and_garmin_failure(monkeypatch):
    for k in ("GOOGLE_CALENDAR_ID", "ICLOUD_USERNAME", "ICLOUD_APP_PASSWORD", "GMAIL_TOKEN_FILE"):
        monkeypatch.setenv(k, "x")
    monkeypatch.setattr(app.calendar, "make_session", Mock())
    monkeypatch.setattr(app.calendar, "fetch_events", Mock(return_value=[]))
    monkeypatch.setattr(app.apple_calendar, "make_calendars", Mock())
    visit = {"summary": "貝恩動物醫院", "start": {"date": "2026-11-28"}}
    monkeypatch.setattr(app.apple_calendar, "fetch_events", Mock(return_value=[visit]))
    monkeypatch.setattr(app.gmail, "make_session", Mock())
    monkeypatch.setattr(app.gmail, "fetch_schedule_mails", Mock(return_value=[]))
    now = datetime(2026, 12, 8, 8, 0, tzinfo=TZ)

    text = app.build_message(now)

    assert text.index("🔔") < text.index("📅") < text.index("📧") < text.index("💪 今日狀態")
    assert "今天建議：適合正常訓練" in text

    monkeypatch.setattr(app.garmin, "make_session", Mock(side_effect=OSError))
    text = app.build_message(now)
    assert "💪" not in text and text.endswith("⚠️ 讀取失敗：Garmin")


def test_build_message_starts_with_greeting_and_survives_weather_failure(monkeypatch):
    for k in ("GOOGLE_CALENDAR_ID", "ICLOUD_USERNAME", "ICLOUD_APP_PASSWORD", "GMAIL_TOKEN_FILE"):
        monkeypatch.setenv(k, "x")
    monkeypatch.setattr(app.calendar, "make_session", Mock())
    monkeypatch.setattr(app.calendar, "fetch_events", Mock(return_value=[]))
    monkeypatch.setattr(app.apple_calendar, "make_calendars", Mock())
    monkeypatch.setattr(app.apple_calendar, "fetch_events", Mock(return_value=[]))
    monkeypatch.setattr(app.gmail, "make_session", Mock())
    monkeypatch.setattr(app.gmail, "fetch_schedule_mails", Mock(return_value=[]))
    now = datetime(2026, 12, 8, 8, 0, tzinfo=TZ)

    assert app.build_message(now).startswith("お早うございます ☀️\n\n📅")

    monkeypatch.setattr(app.weather, "fetch_weather_code", Mock(side_effect=OSError))
    text = app.build_message(now)
    assert text.startswith("お早うございます\n\n📅")
    assert text.endswith("⚠️ 讀取失敗：天氣")
