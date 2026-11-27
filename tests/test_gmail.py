from unittest.mock import Mock

from umibot.gmail import API, QUERY, fetch_schedule_mails, format_mails


def _resp(data):
    return Mock(json=Mock(return_value=data))


def _msg(snippet="", **headers):
    return _resp(
        {
            "snippet": snippet,
            "payload": {"headers": [{"name": k, "value": v} for k, v in headers.items()]},
        }
    )


def test_fetch_schedule_mails_parses_headers():
    session = Mock()
    session.get.side_effect = [
        _resp({"messages": [{"id": "a"}, {"id": "b"}, {"id": "c"}]}),
        _msg("10:30 &amp; Zoom", From='"王小明" <ming@example.com>', Subject="會議通知"),
        _msg(From="bot@example.com", Subject="=?UTF-8?B?5L2g5aW9?="),  # 「你好」
        _msg(),
    ]

    got = fetch_schedule_mails(session)

    assert got == [
        {"from": "王小明", "subject": "會議通知", "snippet": "10:30 & Zoom"},
        {"from": "bot@example.com", "subject": "你好", "snippet": ""},
        {"from": "(未知寄件人)", "subject": "(無主旨)", "snippet": ""},
    ]
    assert session.get.call_args_list[0].args[0] == API
    assert session.get.call_args_list[1].args[0] == f"{API}/a"
    assert session.get.call_args_list[0].kwargs["params"]["q"] == QUERY


def test_fetch_schedule_mails_no_messages():
    session = Mock()
    session.get.return_value = _resp({})
    assert fetch_schedule_mails(session) == []
    session.get.return_value.raise_for_status.assert_called_once()


def test_format_mails():
    assert format_mails([]) == "近三天沒有行程相關信件"
    mails = [{"from": "A", "subject": "B", "snippet": "x" * 150}]
    assert format_mails(mails) == "• A：B\n  " + "x" * 100


def test_query_is_primary_three_days_subject_keywords():
    assert "category:primary" in QUERY and "newer_than:3d" in QUERY
    assert QUERY.endswith(")") and "subject:(invitation OR " in QUERY and "OR 面試 OR" in QUERY
