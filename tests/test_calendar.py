from datetime import datetime
from unittest.mock import Mock

from umibot.calendar import TZ, fetch_events


def test_fetch_events_queries_taipei_window():
    session = Mock()
    session.get.return_value.json.return_value = {"items": [{"summary": "x"}]}
    # 台北 04:00 仍算台北的 11/27
    got = fetch_events(session, "me@gmail.com", datetime(2026, 11, 27, 4, 0, tzinfo=TZ), days=7)
    params = session.get.call_args.kwargs["params"]
    assert params["timeMin"] == "2026-11-27T00:00:00+08:00"
    assert params["timeMax"] == "2026-12-04T00:00:00+08:00"
    assert session.get.call_args.args[0].endswith("/calendars/me@gmail.com/events")
    assert got == [{"summary": "x"}]
    session.get.return_value.raise_for_status.assert_called_once()


def test_fetch_events_defaults_to_one_day():
    session = Mock()
    session.get.return_value.json.return_value = {}
    assert fetch_events(session, "me@gmail.com", datetime(2026, 11, 27, tzinfo=TZ)) == []
    assert session.get.call_args.kwargs["params"]["timeMax"] == "2026-11-28T00:00:00+08:00"
