from datetime import date

from umibot.digest import _width, format_week_table, title_of


def test_table_groups_sorts_and_marks_empty_days():
    events = [
        {"summary": "開會", "start": {"dateTime": "2026-11-27T09:30:00+08:00"}},
        {"summary": "全天", "start": {"date": "2026-11-27"}},
        {"start": {"dateTime": "2026-11-27T01:00:00Z"}},  # UTC 轉台北 09:00
        {"summary": "下週", "start": {"date": "2026-11-29"}},
    ]
    assert format_week_table(events, date(2026, 11, 27), days=3) == (
        "日期        時間  行程\n"
        "11/27（五） 全天  全天\n"
        "            09:00 (無標題)\n"
        "            09:30 開會\n"
        "11/28（六）       無行程\n"
        "11/29（日） 全天  下週"
    )


def test_multi_day_all_day_event_repeats_on_each_day_in_window():
    # end 不含：11/29 到 12/02（含）→ end 為 12/03；區間只看到 11/30 到 12/01
    events = [{"summary": "東京", "start": {"date": "2026-11-29"}, "end": {"date": "2026-12-03"}}]
    lines = format_week_table(events, date(2026, 11, 30), days=2).splitlines()
    assert [ln.split()[-1] for ln in lines[1:]] == ["東京", "東京"]


def test_multi_day_event_stops_at_end_date():
    events = [{"summary": "東京", "start": {"date": "2026-11-29"}, "end": {"date": "2026-12-01"}}]
    lines = format_week_table(events, date(2026, 11, 29), days=3).splitlines()
    assert [ln.split()[-1] for ln in lines[1:]] == ["東京", "東京", "無行程"]


def test_ongoing_event_started_before_window_shows_from_first_day():
    events = [{"summary": "旅行", "start": {"date": "2026-11-25"}, "end": {"date": "2026-11-28"}}]
    assert format_week_table(events, date(2026, 11, 27), days=1).splitlines()[1].endswith("旅行")


def test_columns_align_by_display_width_not_character_count():
    events = [{"summary": "x", "start": {"date": "2026-11-27"}}]
    head, row = format_week_table(events, date(2026, 11, 27), days=1).splitlines()
    # 全形字佔 2 欄寬：表頭「行程」與資料列「x」的顯示起點相同
    assert _width(head[: head.index("行程")]) == _width(row[: row.index("x")])


def test_title_of_labels_hidden_private_events():
    assert title_of({"summary": "開會", "visibility": "private"}) == "開會"
    assert title_of({"visibility": "private"}) == "(私人行程)"
    assert title_of({"visibility": "default"}) == "(無標題)"
    assert title_of({}) == "(無標題)"
