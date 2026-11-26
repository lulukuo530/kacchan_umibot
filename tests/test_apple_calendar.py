from datetime import date, datetime
from unittest.mock import Mock

from icalendar import Event

from umibot.apple_calendar import TZ, fetch_events, make_calendars


def _obj(summary, dtstart, dtend=None):
    ev = Event()
    if summary is not None:
        ev.add("summary", summary)
    ev.add("dtstart", dtstart)
    if dtend:
        ev.add("dtend", dtend)
    return Mock(icalendar_component=ev)


def test_fetch_normalizes_across_calendars():
    cal1 = Mock()
    cal1.search.return_value = [_obj("開會", datetime(2026, 11, 27, 9, 30, tzinfo=TZ))]
    cal2 = Mock()
    cal2.search.return_value = [
        _obj("生日", date(2026, 11, 27), date(2026, 11, 30)),
        _obj(None, datetime(2026, 11, 27, 8, 0)),  # 無標題、無時區 → 視為台北時間
    ]

    got = fetch_events([cal1, cal2], datetime(2026, 11, 27, 4, 0, tzinfo=TZ), days=7)

    assert got == [
        {"start": {"dateTime": "2026-11-27T09:30:00+08:00"}, "summary": "開會"},
        {"start": {"date": "2026-11-27"}, "end": {"date": "2026-11-30"}, "summary": "生日"},
        {"start": {"dateTime": "2026-11-27T08:00:00+08:00"}},
    ]
    kwargs = cal1.search.call_args.kwargs
    assert kwargs["start"].isoformat() == "2026-11-27T00:00:00+08:00"
    assert kwargs["end"].isoformat() == "2026-12-04T00:00:00+08:00"
    assert kwargs["event"] is True and kwargs["expand"] is True


def test_no_calendars_returns_empty():
    assert fetch_events([], datetime(2026, 11, 27, tzinfo=TZ)) == []


def test_make_calendars_skips_excluded(monkeypatch):
    def cal(name):
        return Mock(get_display_name=Mock(return_value=name))

    client = Mock()
    client.principal.return_value.calendars.return_value = [cal("Work"), cal("Birthdays")]
    monkeypatch.setattr("umibot.apple_calendar.caldav.DAVClient", Mock(return_value=client))

    got = make_calendars("u", "p")

    assert [c.get_display_name() for c in got] == ["Work"]
