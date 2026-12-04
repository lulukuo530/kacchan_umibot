"""Garmin Connect Personal API：Body Battery、睡眠、本週運動次數，並給出今日訓練建議。"""

from dataclasses import dataclass
from datetime import date, timedelta

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE = "https://personal.connectapi.garmin.com"
TIMEOUT = 30

# 訓練建議門檻
BATTERY_NORMAL = 80  # 以上：正常訓練
BATTERY_LIGHT = 50  # 以上：強度放輕；未達則休息
SLEEP_SCORE_MIN = 70  # 睡眠分數或時數不足就降一級
SLEEP_HOURS_MIN = 6

# 每週目標：(顯示名稱, 計入的 Garmin 活動類型, 次數)
GOALS = [
    ("🏃 跑步", {"running", "treadmill_running", "trail_running"}, 3),
    ("🏋️ 重訓", {"strength_training"}, 2),
]


@dataclass(frozen=True)
class Status:
    battery: int | None
    sleep_hours: float | None
    sleep_score: int | None
    done: list[int]  # 與 GOALS 同順序的本週完成次數


def make_session(api_key: str) -> requests.Session:
    session = requests.Session()
    # Garmin 偶爾回 5xx（如 504），等 1、2、4 秒各重試一次；換 token 是 POST，也要納入
    retry = Retry(
        total=3, backoff_factor=1, status_forcelist=[500, 502, 503, 504], allowed_methods=None
    )
    session.mount("https://", HTTPAdapter(max_retries=retry))
    # access token 24 小時有效且沒有 refresh，每次執行都用金鑰換新的
    resp = session.post(
        f"{BASE}/personalapitoken-service/personal-api/personal-api-key/token",
        headers={"Authorization": f"ApiKey {api_key}"},
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    session.headers["Authorization"] = f"Bearer {resp.text.strip()}"
    return session


def _get(session, path: str, **params):
    resp = session.get(BASE + path, params=params, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def fetch_battery(session, today: date) -> int | None:
    reports = _get(
        session,
        "/wellness-service/wellness/bodyBattery/reports/daily",
        startDate=today,
        endDate=today,
    )
    levels = [
        v[1] for r in reports for v in r.get("bodyBatteryValuesArray") or [] if v[1] is not None
    ]
    return levels[-1] if levels else None  # 最後一筆是目前的值


def fetch_sleep(session, today: date) -> tuple[float, int | None] | None:
    items = _get(
        session,
        "/sleep-service/sleep/dailySleepSummariesByDate",
        startDate=today - timedelta(days=1),
        endDate=today,
    )
    for item in items:
        if item["calendarDate"] == today.isoformat():  # 以起床當天為準
            score = ((item.get("sleepScores") or {}).get("overall") or {}).get("value")
            return item["sleepTimeSeconds"] / 3600, score
    return None


def fetch_week_counts(session, today: date) -> list[int]:
    monday = today - timedelta(days=today.weekday())
    activities = _get(
        session,
        "/activitylist-service/activities/search/activities",
        start=0,
        limit=100,
        startDate=monday,
        endDate=today,
    )
    types = [a["activityType"]["typeKey"] for a in activities]
    return [sum(t in goal_types for t in types) for _, goal_types, _ in GOALS]


def fetch_status(session, today: date) -> Status:
    sleep = fetch_sleep(session, today)
    return Status(
        battery=fetch_battery(session, today),
        sleep_hours=sleep[0] if sleep else None,
        sleep_score=sleep[1] if sleep else None,
        done=fetch_week_counts(session, today),
    )


ADVICE = ["適合正常訓練", "可以訓練，強度放輕", "建議休息"]


def advice(status: Status) -> str | None:
    if status.battery is None:
        return None
    level = 0 if status.battery >= BATTERY_NORMAL else 1 if status.battery >= BATTERY_LIGHT else 2
    short_sleep = (status.sleep_score is not None and status.sleep_score < SLEEP_SCORE_MIN) or (
        status.sleep_hours is not None and status.sleep_hours < SLEEP_HOURS_MIN
    )
    if short_sleep and level < 2:
        return ADVICE[level + 1] + "（睡眠不足，已調降）"
    return ADVICE[level]


def format_status(status: Status) -> str:
    battery = f"🔋 Body Battery {status.battery}" if status.battery is not None else "🔋 無資料"
    if status.sleep_hours is None:
        sleep = "😴 無睡眠資料"
    else:
        score = f"、分數 {status.sleep_score}" if status.sleep_score is not None else ""
        sleep = f"😴 睡眠 {status.sleep_hours:.1f} 小時{score}"
    lines = [f"{battery}｜{sleep}"]
    if (text := advice(status)) is not None:
        lines.append(f"今天建議：{text}")
    goals = []
    for (label, _, target), n in zip(GOALS, status.done, strict=True):
        goals.append(
            f"{label} {n}/{target} ✅"
            if n >= target
            else f"{label} {n}/{target}（還差 {target - n}）"
        )
    lines.append("　".join(goals))
    return "\n".join(lines)
