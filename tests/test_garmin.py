from datetime import date
from unittest.mock import Mock

import pytest

from umibot import garmin
from umibot.garmin import Status, advice, fetch_status, format_status, make_session

TODAY = date(2026, 11, 27)  # 週五，本週一是 11/23


def _session(**by_path):
    """依路徑片段回傳對應 JSON 的假 session。"""
    session = Mock()

    def get(url, params=None, timeout=None):
        for frag, data in by_path.items():
            if frag in url:
                return Mock(json=Mock(return_value=data))
        raise AssertionError(url)

    session.get.side_effect = get
    return session


def test_make_session_exchanges_key_for_bearer_token(monkeypatch):
    post = Mock(return_value=Mock(text=" jwt-token\n"))
    monkeypatch.setattr(garmin.requests.Session, "post", post)

    session = make_session("KEY")

    assert post.call_args.kwargs["headers"] == {"Authorization": "ApiKey KEY"}
    assert session.headers["Authorization"] == "Bearer jwt-token"
    post.return_value.raise_for_status.assert_called_once()


def test_make_session_retries_5xx_three_times_including_post(monkeypatch):
    monkeypatch.setattr(garmin.requests.Session, "post", Mock(return_value=Mock(text="t")))

    retry = make_session("KEY").get_adapter(garmin.BASE).max_retries

    assert retry.total == 3
    assert 504 in retry.status_forcelist
    assert retry.is_retry("POST", 504)


def test_fetch_status_parses_battery_sleep_and_week_counts():
    session = _session(
        bodyBattery=[{"bodyBatteryValuesArray": [[1, 60], [2, None], [3, 80]]}],
        dailySleepSummariesByDate=[
            {"calendarDate": "2026-11-26", "sleepTimeSeconds": 3600, "sleepScores": {}},
            {
                "calendarDate": "2026-11-27",
                "sleepTimeSeconds": 27000,
                "sleepScores": {"overall": {"value": 89}},
            },
        ],
        activities=[
            {"activityType": {"typeKey": "running"}},
            {"activityType": {"typeKey": "treadmill_running"}},
            {"activityType": {"typeKey": "strength_training"}},
            {"activityType": {"typeKey": "walking"}},
        ],
    )

    status = fetch_status(session, TODAY)

    assert status == Status(battery=80, sleep_hours=7.5, sleep_score=89, done=[2, 1])
    activity_call = next(c for c in session.get.call_args_list if "activities" in c.args[0])
    assert str(activity_call.kwargs["params"]["startDate"]) == "2026-11-23"


def test_fetch_status_handles_missing_data():
    session = _session(bodyBattery=[], dailySleepSummariesByDate=[], activities=[])
    assert fetch_status(session, TODAY) == Status(None, None, None, [0, 0])


@pytest.mark.parametrize(
    ("battery", "hours", "score", "expected"),
    [
        (80, 7.5, 89, "適合正常訓練"),
        (79, 7.5, 89, "可以訓練，強度放輕"),
        (50, 7.5, 89, "可以訓練，強度放輕"),
        (49, 7.5, 89, "建議休息"),
        (85, 7.5, 69, "可以訓練，強度放輕（睡眠不足，已調降）"),
        (85, 5.9, 90, "可以訓練，強度放輕（睡眠不足，已調降）"),
        (60, 5.0, 60, "建議休息（睡眠不足，已調降）"),
        (30, 5.0, 60, "建議休息"),  # 已是最低，不重複註記
        (85, None, None, "適合正常訓練"),  # 沒睡眠資料就不調整
        (None, 7.5, 89, None),
    ],
)
def test_advice(battery, hours, score, expected):
    assert advice(Status(battery, hours, score, [0, 0])) == expected


def test_format_status_full_and_goal_reached():
    text = format_status(Status(80, 7.5, 89, [1, 2]))
    assert text == (
        "🔋 Body Battery 80｜😴 睡眠 7.5 小時、分數 89\n"
        "今天建議：適合正常訓練\n"
        "🏃 跑步 1/3（還差 2）　🏋️ 重訓 2/2 ✅"
    )


def test_format_status_without_data():
    assert format_status(Status(None, None, None, [0, 0])) == (
        "🔋 無資料｜😴 無睡眠資料\n🏃 跑步 0/3（還差 3）　🏋️ 重訓 0/2（還差 2）"
    )
