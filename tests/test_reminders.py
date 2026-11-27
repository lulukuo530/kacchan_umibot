from datetime import date

from umibot.reminders import due_reminders

T = ["診所"]


def _ev(day, title="診所", end=None):
    e = {"summary": title, "start": {"date": day}}
    if end:
        e["end"] = {"date": end}
    return e


def test_due_on_tenth_day_after_last_visit():
    assert due_reminders([_ev("2026-11-28")], date(2026, 12, 8), T) == [
        "診所：上次 11/28，已 10 天，該預約下一次了"
    ]


def test_not_due_before_tenth_day():
    assert due_reminders([_ev("2026-11-28")], date(2026, 12, 7), T) == []


def test_keeps_reminding_after_due_day_until_booked():
    assert due_reminders([_ev("2026-11-28")], date(2026, 12, 12), T)
    assert due_reminders([_ev("2026-11-28"), _ev("2026-12-20")], date(2026, 12, 12), T) == []


def test_event_today_counts_as_booked_not_done():
    assert due_reminders([_ev("2026-12-08"), _ev("2026-11-20")], date(2026, 12, 8), T) == []


def test_multi_day_all_day_uses_last_day_and_ignores_other_titles():
    events = [_ev("2026-11-16", end="2026-11-18"), _ev("2026-12-01", title="別的")]
    # 最後一天是 11/17，+10 = 11/27
    assert due_reminders(events, date(2026, 11, 26), T) == []
    assert due_reminders(events, date(2026, 11, 27), T)


def test_timed_event_and_no_history():
    timed = {"summary": "診所", "start": {"dateTime": "2026-11-28T17:00:00+08:00"}}
    assert due_reminders([timed], date(2026, 12, 8), T)
    assert due_reminders([], date(2026, 12, 8), T) == []
