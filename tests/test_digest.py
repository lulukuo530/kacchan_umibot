from datetime import date

from umibot.digest import format_week


def test_groups_sorts_and_marks_empty_days():
    events = [
        {"summary": "開會", "start": {"dateTime": "2026-11-27T09:30:00+08:00"}},
        {"summary": "全天", "start": {"date": "2026-11-27"}},
        {"start": {"dateTime": "2026-11-27T01:00:00Z"}},  # UTC 轉台北 09:00
        {"summary": "下週", "start": {"date": "2026-11-29"}},
    ]
    assert format_week(events, date(2026, 11, 27), days=3) == (
        "11/27（五）\n全天 全天\n09:00 (無標題)\n09:30 開會\n\n"
        "11/28（六）\n無行程\n\n"
        "11/29（日）\n全天 下週"
    )


def test_multi_day_all_day_event_shows_on_every_day_in_window():
    # end 不含：11/29 到 12/02（含）→ end 為 12/03；區間只看到 11/30 到 12/01
    events = [{"summary": "東京", "start": {"date": "2026-11-29"}, "end": {"date": "2026-12-03"}}]
    assert format_week(events, date(2026, 11, 30), days=2) == (
        "11/30（一）\n全天 東京\n\n12/01（二）\n全天 東京"
    )


def test_multi_day_event_stops_at_end_date():
    events = [{"summary": "東京", "start": {"date": "2026-11-29"}, "end": {"date": "2026-12-01"}}]
    assert format_week(events, date(2026, 11, 29), days=3) == (
        "11/29（日）\n全天 東京\n\n11/30（一）\n全天 東京\n\n12/01（二）\n無行程"
    )


def test_ongoing_event_started_before_window_shows_from_first_day():
    events = [{"summary": "旅行", "start": {"date": "2026-11-25"}, "end": {"date": "2026-11-28"}}]
    assert format_week(events, date(2026, 11, 27), days=1) == "11/27（五）\n全天 旅行"
