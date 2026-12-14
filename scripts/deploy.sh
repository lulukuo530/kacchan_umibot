#!/usr/bin/env bash
# 重新部署 Cloud Run Job：改完程式後執行 `direnv exec . scripts/deploy.sh`（需要 .envrc 的變數），本機或 Cloud Shell 皆可。
# push 到 main 時 GitHub Actions（.github/workflows/deploy.yml）也會跑這支。
# secret 已在 Secret Manager；排程（umibot-daily）不用重建。
set -euo pipefail

export CLOUDSDK_CORE_PROJECT=bakugo-katsuki-666  # 不吃 gcloud 目前的 project 設定
SA=bakugo-katsuki@$CLOUDSDK_CORE_PROJECT.iam.gserviceaccount.com

gcloud run jobs deploy umibot --source . --region asia-east1 --quiet \
  --service-account="$SA" \
  --max-retries=1 --task-timeout=300s --memory=512Mi \
  --set-env-vars="TELEGRAM_CHAT_ID=$TELEGRAM_CHAT_ID,GOOGLE_CALENDAR_ID=$GOOGLE_CALENDAR_ID,ICLOUD_USERNAME=$ICLOUD_USERNAME,GOOGLE_APPLICATION_CREDENTIALS=/secrets/google/key.json,GMAIL_TOKEN_FILE=/secrets/gmail/token.json" \
  --set-secrets="TELEGRAM_BOT_TOKEN=telegram-bot-token:latest,ICLOUD_APP_PASSWORD=icloud-app-password:latest,GARMIN_API_KEY=garmin-api-key:latest,ANTHROPIC_API_KEY=anthropic-api-key:latest,/secrets/gmail/token.json=gmail-token:latest,/secrets/google/key.json=google-sa-key:latest"
