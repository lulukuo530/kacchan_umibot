from unittest.mock import Mock

import pytest

from umibot import __main__ as app
from umibot import news
from umibot.news import Item

RSS = """<rss><channel><title>x</title>
<item><title>A &amp; B</title><link>https://n/1</link><description><![CDATA[（中央社）導言一]]></description></item>
<item><title>C</title><link>https://n/2</link><description>d2</description></item>
<item><title>D</title><link>https://n/3</link><description>d3</description></item>
<item><title>E</title><link>https://n/4</link><description>d4</description></item></channel></rss>""".encode()


def test_fetch_headlines_takes_first_three_with_lead(monkeypatch):
    get = Mock()
    get.return_value.content = RSS
    monkeypatch.setattr(news.requests, "get", get)
    items = news.fetch_headlines("https://feed")
    assert items[0] == Item("A & B", "https://n/1", "（中央社）導言一") and len(items) == 3
    get.return_value.raise_for_status.assert_called_once()


def test_summarize_sends_title_and_lead_and_parses_one_line_each(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    post = Mock()
    post.return_value.json.return_value = {
        "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": "甲\n乙\n"}]
    }
    monkeypatch.setattr(news.requests, "post", post)
    items = [Item("a", "l", "導言a"), Item("b", "l", "導言b")]
    assert news.summarize(items) == ["甲", "乙"]
    assert "標題：a\n導言：導言a" in post.call_args.kwargs["json"]["messages"][0]["content"]
    post.return_value.json.return_value = {"content": [{"type": "text", "text": "只有一行"}]}
    post.reset_mock()
    with pytest.raises(ValueError):
        news.summarize(items)
    assert post.call_count == 3  # 行數不符會重問


def test_format_news_escapes_and_adds_summary():
    sections = {"台灣": [Item("A & B", "https://n/?a=1&b=2", "x")]}
    assert news.format_news(sections) == (
        '📰 台灣新聞\n• <a href="https://n/?a=1&amp;b=2">A &amp; B</a>'
    )
    assert news.format_news(sections, ["摘要 <1>"]).endswith(
        "A &amp; B</a>\n<blockquote>摘要 &lt;1&gt;</blockquote>"
    )


def test_build_news_survives_one_failing_section(monkeypatch):
    def fetch(url):
        if "intworld" in url:
            raise OSError
        return [Item("T", "https://n", "d")]

    monkeypatch.setattr(app.news, "fetch_headlines", fetch)
    monkeypatch.setattr(app.news, "summarize", Mock(return_value=["摘"]))
    text = app.build_news()
    assert "📰 台灣新聞" in text and "國際新聞\n" not in text
    assert text.endswith("⚠️ 讀取失敗：國際新聞")


def test_build_news_falls_back_to_headlines_when_ai_fails(monkeypatch):
    monkeypatch.setattr(app.news, "fetch_headlines", lambda u: [Item("T", "https://n", "d")])
    monkeypatch.setattr(app.news, "summarize", Mock(side_effect=OSError))
    text = app.build_news()
    assert "T</a>" in text and text.endswith("⚠️ 讀取失敗：AI 摘要")
