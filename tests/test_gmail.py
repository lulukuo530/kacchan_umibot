from datetime import date
from unittest.mock import Mock

import pytest

from umibot.gmail import (
    API,
    QUERY,
    fetch_schedule_mails,
    format_mails,
    mail_dates,
    split_subject,
)

TODAY = date(2026, 12, 3)


def _resp(data):
    return Mock(json=Mock(return_value=data))


def _msg(snippet="", **headers):
    return _resp(
        {
            "snippet": snippet,
            "payload": {"headers": [{"name": k, "value": v} for k, v in headers.items()]},
        }
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Interview @ Fri 2026-12-04 10:30 - 11:00 (GMT+8)", [date(2026, 12, 4)]),
        ("訂位 12/5 19:00", [date(2026, 12, 5)]),
        ("12月6日 看診", [date(2026, 12, 6)]),
        ("Flight on Dec 7 and 12/8", [date(2026, 12, 8), date(2026, 12, 7)]),
        ("26/11/2026 receipt, 24/7 support", []),  # 日／月倒置或不是日期
        ("meeting 1/5", [date(2027, 1, 5)]),  # 已過去超過半年 → 明年
        ("meeting 2026-02-30", []),  # 不存在的日期
        ("no date here", []),
    ],
)
def test_mail_dates(text, expected):
    assert sorted(mail_dates(text, TODAY)) == sorted(expected)


def test_fetch_keeps_only_mails_dated_within_window():
    session = Mock()
    session.get.side_effect = [
        _resp({"messages": [{"id": "a"}, {"id": "b"}, {"id": "c"}, {"id": "d"}]}),
        _msg(From='"王小明" <ming@example.com>', Subject="Invitation: 面試 @ Fri 2026-12-04 10:30"),
        _msg("Tips for your flight", From="eva@example.com", Subject="EVA Air travel tips"),
        _msg("flight on 11/25", From="x@example.com", Subject="Flight itinerary"),  # 已過去
        _msg(
            "Dec 9 reservation", From="bot@example.com", Subject="=?UTF-8?B?6KiC5L2N?="
        ),  # 「訂位」
    ]

    got = fetch_schedule_mails(session, TODAY, days=7)

    assert got == [
        {
            "from": "王小明",
            "subject": "Invitation: 面試 @ Fri 2026-12-04 10:30",
            "date": date(2026, 12, 4),
        },
        {"from": "bot@example.com", "subject": "訂位", "date": date(2026, 12, 9)},
    ]
    assert session.get.call_args_list[0].args[0] == API
    assert session.get.call_args_list[0].kwargs["params"]["q"] == QUERY
    assert session.get.call_args_list[1].args[0] == f"{API}/a"


def test_fetch_window_is_exclusive_of_day_seven():
    session = Mock()
    session.get.side_effect = [
        _resp({"messages": [{"id": "a"}]}),
        _msg("on 12/10", From="x@example.com", Subject="meeting"),  # 今天 + 7 天，不算
    ]
    assert fetch_schedule_mails(session, TODAY, days=7) == []


def test_fetch_no_messages():
    session = Mock()
    session.get.return_value = _resp({})
    assert fetch_schedule_mails(session, TODAY) == []
    session.get.return_value.raise_for_status.assert_called_once()


def test_split_subject():
    assert split_subject(
        "Invitation: Hiring Manager Interview @ Fri 2026-12-04 10:30 - 11:00 (GMT+8) (me@gmail.com)"
    ) == ("Hiring Manager Interview", "Fri 2026-12-04 10:30 - 11:00 (GMT+8)")
    assert split_subject("Re: Re: 訂位確認") == ("訂位確認", "")
    assert split_subject("Updated invitation: 會議 (a@b.com)") == ("會議", "")


def test_format_mails_merges_same_title_prefers_calendar_time_else_date():
    mails = [
        {"from": "A", "subject": "訂位確認", "date": date(2026, 12, 5)},
        {"from": "B", "subject": "Re: 訂位確認", "date": date(2026, 12, 5)},
        {
            "from": "C",
            "subject": "Invitation: 面試 @ 12/04 10:30 (x@y.com)",
            "date": date(2026, 12, 4),
        },
    ]
    assert format_mails(mails) == "• 訂位確認\n  🕒 12/05（六）\n• 面試\n  🕒 12/04 10:30"
    assert format_mails([]) == "未來七天沒有信件中的行程"
