"""行程相關信件：用 OAuth refresh token 讀 Gmail（唯讀）。"""

import re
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
# shortcut: 只比對主旨，本文提到關鍵字的信會漏掉；漏太多再放寬或改用 LLM 判斷
QUERY = f"in:inbox category:primary newer_than:3d subject:({' OR '.join(KEYWORDS)})"
MAX_MESSAGES = 10  # shortcut: 只取前 10 封，量大再改成分頁


def make_session(token_file: str) -> AuthorizedSession:
    # AuthorizedSession 會在 access token 過期時用 refresh token 自動更新
    return AuthorizedSession(Credentials.from_authorized_user_file(token_file, SCOPES))


def _decode(value: str) -> str:
    return str(make_header(decode_header(value)))


def fetch_schedule_mails(session, query: str = QUERY) -> list[dict]:
    resp = session.get(API, params={"q": query, "maxResults": MAX_MESSAGES})
    resp.raise_for_status()
    mails = []
    for ref in resp.json().get("messages", []):
        r = session.get(
            f"{API}/{ref['id']}",
            params={"format": "metadata", "metadataHeaders": ["From", "Subject"]},
        )
        r.raise_for_status()
        headers = {h["name"]: h["value"] for h in r.json()["payload"]["headers"]}
        name, addr = parseaddr(_decode(headers.get("From", "")))
        mails.append(
            {
                "from": name or addr or "(未知寄件人)",
                "subject": _decode(headers.get("Subject", "")) or "(無主旨)",
            }
        )
    return mails


_PREFIX = re.compile(r"^((re|fwd?|invitation|updated invitation)\s*:\s*)+", re.IGNORECASE)
_GUEST = re.compile(r"\s*\([^()]*@[^()]*\)$")  # 行事曆邀請主旨結尾的收件人信箱


def split_subject(subject: str) -> tuple[str, str]:
    """去掉 Re:／Invitation: 與結尾信箱；行事曆邀請「標題 @ 時間」拆成 (標題, 時間)。"""
    title, _, when = _GUEST.sub("", _PREFIX.sub("", subject.strip())).partition(" @ ")
    return title.strip(), when.strip()


def format_mails(mails: list[dict]) -> str:
    """同一標題的信（回信、改期）合併成一筆，有時間的優先。"""
    merged: dict[str, str] = {}
    for m in mails:
        title, when = split_subject(m["subject"])
        merged[title] = merged.get(title) or when
    if not merged:
        return "近三天沒有行程相關信件"
    return "\n".join(f"• {t}" + (f"\n  🕒 {w}" if w else "") for t, w in merged.items())
