"""早安問候：用 Open-Meteo（免金鑰）取得當日天氣代碼，轉成 emoji。"""

from datetime import date

import requests

# shortcut: 座標固定為新北市，搬家或換城市再改成環境變數
LAT, LON = 25.01, 121.47
URL = "https://api.open-meteo.com/v1/forecast"

# WMO 天氣代碼 → emoji，由上而下第一個符合的上限為準
EMOJI = [
    (0, "☀️"),
    (1, "🌤️"),
    (2, "⛅"),
    (3, "☁️"),
    (48, "🌫️"),
    (57, "🌦️"),
    (67, "🌧️"),
    (77, "❄️"),
    (82, "🌧️"),
    (86, "🌨️"),
    (99, "⛈️"),
]


def fetch_weather_code(today: date) -> int:
    resp = requests.get(
        URL,
        params={
            "latitude": LAT,
            "longitude": LON,
            "daily": "weather_code",
            "timezone": "Asia/Taipei",
            "start_date": today.isoformat(),
            "end_date": today.isoformat(),
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["daily"]["weather_code"][0]


def greeting(code: int | None) -> str:
    emoji = next((e for upper, e in EMOJI if code is not None and code <= upper), "")
    return f"お早うございます {emoji}".rstrip()
