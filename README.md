# kacchan_umibot

每天透過 Telegram 傳送兩則訊息給自己：

1. **每日行程**：天氣問候、預約提醒、接下來一週行程表（Google 日曆 + Apple 日曆）、Gmail 信件中的未來七天行程、Garmin 今日狀態。
2. **每日新聞摘要**：各分類新聞標題，經 Anthropic API 摘要。抓不到時不送，不影響第一則。

任一資料來源失敗不會中斷整則訊息，訊息末尾會註記「⚠️ 讀取失敗：…」。

## 本機執行

```
cp .envrc.example .envrc   # 填入變數後 direnv allow
uv sync
uv run python -m umibot --dry-run             # 只印出，不發送
uv run python -m umibot --dry-run --now=2026-12-08   # 假設今天是指定日期
uv run pytest
```

## 環境變數

| 變數 | 說明 |
|---|---|
| `TELEGRAM_BOT_TOKEN`、`TELEGRAM_CHAT_ID` | BotFather 取得的 token；chat id 用 `getUpdates` 查 |
| `GOOGLE_APPLICATION_CREDENTIALS`、`GOOGLE_CALENDAR_ID` | 讀取日曆的 service account 金鑰與日曆 ID |
| `ICLOUD_USERNAME`、`ICLOUD_APP_PASSWORD` | Apple 日曆（CalDAV），使用 app 專用密碼 |
| `GMAIL_OAUTH_CLIENT_FILE`、`GMAIL_TOKEN_FILE` | Gmail 唯讀授權；執行 `uv run python scripts/gmail_auth.py` 產生 token |
| `GARMIN_API_KEY` | Garmin Connect Personal API key |
| `ANTHROPIC_API_KEY` | 新聞摘要 |

## 部署（Cloud Run Job + Cloud Scheduler）

```
direnv exec . scripts/deploy.sh   # 部署；之後改程式只需重跑這個
```

Job 名稱 `umibot`，排程 `umibot-daily`（Secret 已放在 Secret Manager，排程不用重建）。手動觸發：

```
gcloud run jobs execute umibot --region asia-east1 --wait
```

### 自動部署（GitHub Actions）

push 到 `main`（或在 Actions 頁手動按 Run workflow）時，`.github/workflows/deploy.yml` 會先跑 `pytest`，通過後執行 `scripts/deploy.sh`。用 Workload Identity Federation 登入 GCP，GitHub 不存任何金鑰。

第一次使用前，在本機跑一次（需要已登入的 gcloud）：

```
direnv exec . scripts/setup_github_deploy.sh
```

它會建立 `github-deployer` service account 與 WIF pool/provider（只允許這個 repo），最後印出要加到 GitHub repo → Settings → Secrets and variables → Actions → **Variables** 的五個值：`GCP_WORKLOAD_IDENTITY_PROVIDER`、`GCP_DEPLOY_SA`、`TELEGRAM_CHAT_ID`、`GOOGLE_CALENDAR_ID`、`ICLOUD_USERNAME`。

## 隱私

只以唯讀權限讀取自己的 Gmail 與日曆，資料僅在記憶體中處理，不儲存、不分享。詳見 [PRIVACY.md](PRIVACY.md)。
