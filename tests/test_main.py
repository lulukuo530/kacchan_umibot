from datetime import datetime
from unittest.mock import Mock

import pytest

from umibot import __main__ as app
from umibot import telegram
from umibot.calendar import TZ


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
    mail = {"from": "王小明", "subject": "會議通知", "snippet": "10:30"}
    monkeypatch.setattr(app.gmail, "fetch_schedule_mails", Mock(return_value=[mail]))

    text = app.build_message(datetime(2026, 11, 27, 8, 0, tzinfo=TZ))

    assert "09:30 開會" in text
    assert "📧 信件中的行程（近三天）\n• 王小明：會議通知\n  10:30" in text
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


def test_telegram_send_posts_and_truncates(monkeypatch):
    post = Mock()
    monkeypatch.setattr(telegram.requests, "post", post)
    telegram.send("tok", "123", "x" * 5000)
    assert post.call_args.args[0].endswith("/bottok/sendMessage")
    assert len(post.call_args.kwargs["data"]["text"]) == 4096
    post.return_value.raise_for_status.assert_called_once()


def test_telegram_send_raises_on_http_error(monkeypatch):
    post = Mock()
    post.return_value.raise_for_status.side_effect = RuntimeError("401")
    monkeypatch.setattr(telegram.requests, "post", post)
    with pytest.raises(RuntimeError):
        telegram.send("tok", "123", "hi")
