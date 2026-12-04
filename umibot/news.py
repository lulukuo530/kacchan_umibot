"""新聞摘要：中央社即時新聞 RSS（免金鑰）各取前幾則，再由 Claude 依導言寫一句摘要。"""

import html
import os
import xml.etree.ElementTree as ET
from typing import NamedTuple

import requests

# 其他中央社分類：social 社會、finance 財經、local 地方、mainland 兩岸
SECTIONS = {
    "台灣": "https://feeds.feedburner.com/rsscna/politics",
    "國際": "https://feeds.feedburner.com/rsscna/intworld",
}
COUNT = 3
MODEL = "claude-haiku-5-5"
PROMPT = (
    "以下是{n}則新聞，每則含標題與導言。請依序為每則寫一句繁體中文補充（40字內），"
    "讀者已看過標題，所以不要重述標題，改寫導言中標題沒提到的關鍵細節"
    "（原因、數字、時間、下一步）。只能根據所給內容，不可補充沒有的事實。"
    "每則一行，不要編號或其他文字。\n\n{items}"
)


class Item(NamedTuple):
    title: str
    link: str
    lead: str  # RSS 的導言，摘要的依據


def fetch_headlines(url: str, count: int = COUNT) -> list[Item]:
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    items = ET.fromstring(resp.content).iterfind("./channel/item")
    return [
        Item(i.findtext("title", ""), i.findtext("link", ""), i.findtext("description", ""))
        for i in items
    ][:count]


def _ask(items: list[Item]) -> list[str]:
    resp = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"},
        json={
            "model": MODEL,
            "max_tokens": 2048,
            "messages": [
                {
                    "role": "user",
                    "content": PROMPT.format(
                        n=len(items),
                        items="\n\n".join(f"標題：{i.title}\n導言：{i.lead}" for i in items),
                    ),
                }
            ],
        },
        timeout=60,
    )
    resp.raise_for_status()
    # 回應可能先有 thinking 區塊，只取文字區塊
    text = "".join(b["text"] for b in resp.json()["content"] if b["type"] == "text")
    return [line.strip() for line in text.splitlines() if line.strip()]


def summarize(items: list[Item], attempts: int = 3) -> list[str]:
    """一次呼叫 Claude 取得每則新聞的一句摘要。模型偶爾行數不符，重問幾次；仍不符就丟例外，
    由呼叫端退回只列標題。"""
    for _ in range(attempts):
        lines = _ask(items)
        if len(lines) == len(items):
            return lines
    raise ValueError(f"摘要行數 {len(lines)} 不等於新聞數 {len(items)}")


def format_news(sections: dict[str, list[Item]], summaries: list[str] | None = None) -> str:
    """summaries 依各分類標題攤平後的順序對應；None 表示只列標題。"""
    out, n = [], 0
    for name, items in sections.items():
        lines = []
        for it in items:
            line = f'• <a href="{html.escape(it.link)}">{html.escape(it.title)}</a>'
            if summaries:
                line += f"\n<blockquote>{html.escape(summaries[n])}</blockquote>"
            lines.append(line)
            n += 1
        lines = "\n".join(lines)
        out.append(f"📰 {name}新聞\n{lines}")
    return "\n\n".join(out)
