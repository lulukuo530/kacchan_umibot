from datetime import date
from unittest.mock import Mock

import pytest

from umibot import weather
from umibot.weather import fetch_weather_code, greeting


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        (0, "お早うございます ☀️"),
        (2, "お早うございます ⛅"),
        (3, "お早うございます ☁️"),
        (61, "お早うございます 🌧️"),
        (81, "お早うございます 🌧️"),
        (95, "お早うございます ⛈️"),
        (None, "お早うございます"),  # 天氣讀不到仍要有問候
        (150, "お早うございます"),  # 未知代碼
    ],
)
def test_greeting(code, expected):
    assert greeting(code) == expected


def test_fetch_weather_code(monkeypatch):
    get = Mock()
    get.return_value.json.return_value = {"daily": {"weather_code": [61]}}
    monkeypatch.setattr(weather.requests, "get", get)

    assert fetch_weather_code(date(2026, 11, 27)) == 61
    params = get.call_args.kwargs["params"]
    assert params["start_date"] == params["end_date"] == "2026-11-27"
    get.return_value.raise_for_status.assert_called_once()
