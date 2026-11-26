import requests

MAX_LEN = 4096  # shortcut: 超過上限直接截斷，真的太長再改成分段送


def send(token: str, chat_id: str, text: str) -> None:
    resp = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data={"chat_id": chat_id, "text": text[:MAX_LEN]},
        timeout=30,
    )
    resp.raise_for_status()
