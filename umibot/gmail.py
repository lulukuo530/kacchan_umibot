"""行程相關信件：用 OAuth refresh token 讀 Gmail（唯讀），只留日期落在未來 N 天內的信。"""

import html
import re
from datetime import date, timedelta
from email.header import decode_header, make_header
from email.utils import parseaddr

from google.auth.transport.requests import AuthorizedSession
from google.oauth2.credentials import Credentials

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
API = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
KEYWORDS = [
    "invitation", "interview", "meeting", "appointment", "reservation", "booking",
    "itinerary", "flight", "check-in",
    "邀請", "面試", "會議", "預約", "訂位", "訂房", "航班", "登機", "行程", "看診", "報到",
]  # fmt: skip
# 行程日期可能寫在較早收到的信裡，所以先抓近 30 天，再用信中的日期篩選
# shortcut: 只比對主旨關鍵字，且日期只從主旨與信件摘要（約 100 字）解析；漏信再放寬或改用 LLM
QUERY = f"in:inbox category:primary newer_than:30d subject:({' OR '.join(KEYWORDS)})"
MAX_MESSAGES = 30

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
DATE_PATTERNS = [
    re.compile(r"(?<!\d)(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)"),  # 2026-12-04
    re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?![\d/])"),  # 12/04
    re.compile(r"(\d{1,2})月\s*(\d{1,2})日"),  # 12月4日
    re.compile(rf"\b({'|'.join(MONTHS)})[a-z]*\.?\s+(\d{{1,2}})\b", re.IGNORECASE),  # Dec 4
]


def make_session(token_file: str) -> AuthorizedSession:
    # AuthorizedSession 會在 access token 過期時用 refresh token 自動更新
    return AuthorizedSession(Credentials.from_authorized_user_file(token_file, SCOPES))


def _decode(value: str) -> str:
    return str(make_header(decode_header(value)))


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def mail_dates(text: str, today: date) -> list[date]:
    """從文字抓出所有日期；沒寫年份的取今年，若已過去超過半年就算明年。"""
    found = []
    for n, pattern in enumerate(DATE_PATTERNS):
        for m in pattern.finditer(text):
            g = m.groups()
            if n == 0:
                found.append(_safe_date(int(g[0]), int(g[1]), int(g[2])))
                continue
            month = MONTHS.index(g[0][:3].lower()) + 1 if n == 3 else int(g[0])
            d = _safe_date(today.year, month, int(g[1]))
            if d and d < today - timedelta(days=180):
                d = _safe_date(today.year + 1, month, int(g[1]))
            found.append(d)
    return [d for d in found if d]


def fetch_schedule_mails(session, today: date, days: int = 7, query: str = QUERY) -> list[dict]:
    resp = session.get(API, params={"q": query, "maxResults": MAX_MESSAGES})
    resp.raise_for_status()
    mails = []
    for ref in resp.json().get("messages", []):
        r = session.get(
            f"{API}/{ref['id']}",
            params={"format": "metadata", "metadataHeaders": ["From", "Subject"]},
        )
        r.raise_for_status()
        data = r.json()
        headers = {h["name"]: h["value"] for h in data["payload"]["headers"]}
        subject = _decode(headers.get("Subject", "")) or "(無主旨)"
        text = f"{subject} {html.unescape(data.get('snippet', ''))}"
        due = [d for d in mail_dates(text, today) if today <= d < today + timedelta(days=days)]
        if due:  # 沒有日期、或日期不在這段期間內的信不顯示
            name, addr = parseaddr(_decode(headers.get("From", "")))
            mails.append(
                {"from": name or addr or "(未知寄件人)", "subject": subject, "date": min(due)}
            )
    return mails


_PREFIX = re.compile(r"^((re|fwd?|invitation|updated invitation)\s*:\s*)+", re.IGNORECASE)
_GUEST = re.compile(r"\s*\([^()]*@[^()]*\)$")  # 行事曆邀請主旨結尾的收件人信箱
WEEKDAYS = "一二三四五六日"


def split_subject(subject: str) -> tuple[str, str]:
    """去掉 Re:／Invitation: 與結尾信箱；行事曆邀請「標題 @ 時間」拆成 (標題, 時間)。"""
    title, _, when = _GUEST.sub("", _PREFIX.sub("", subject.strip())).partition(" @ ")
    return title.strip(), when.strip()


def format_mails(mails: list[dict]) -> str:
    """同一標題的信（回信、改期）合併成一筆；有行事曆時間就顯示，否則顯示信中的日期。"""
    merged: dict[str, str] = {}
    for m in mails:
        title, when = split_subject(m["subject"])
        d = m["date"]
        merged[title] = merged.get(title) or when or f"{d:%m/%d}（{WEEKDAYS[d.weekday()]}）"
    if not merged:
        return "未來七天沒有信件中的行程"
    return "\n".join(f"• {t}\n  🕒 {w}" for t, w in merged.items())
