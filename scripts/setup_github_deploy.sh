#!/usr/bin/env bash
# 一次性設定：讓 GitHub Actions 能用 Workload Identity Federation 部署 umibot。
# 在本機用已登入的 gcloud 執行：`direnv exec . scripts/setup_github_deploy.sh`
# 重跑也沒關係（已存在的資源會略過）。
set -euo pipefail

PROJECT=bakugo-katsuki-666
REPO=lulukuo530/kacchan_umibot
RUNTIME_SA=bakugo-katsuki@$PROJECT.iam.gserviceaccount.com
DEPLOY_SA=github-deployer@$PROJECT.iam.gserviceaccount.com
POOL=github
PROVIDER=github

NUMBER=$(gcloud projects describe "$PROJECT" --format='value(projectNumber)')

gcloud services enable iamcredentials.googleapis.com sts.googleapis.com --project "$PROJECT"

gcloud iam service-accounts describe "$DEPLOY_SA" --project "$PROJECT" >/dev/null 2>&1 ||
  gcloud iam service-accounts create github-deployer --project "$PROJECT" \
    --display-name="GitHub Actions deployer"

for role in roles/run.sourceDeveloper roles/serviceusage.serviceUsageConsumer; do
  gcloud projects add-iam-policy-binding "$PROJECT" --quiet --condition=None \
    --member="serviceAccount:$DEPLOY_SA" --role="$role" >/dev/null
done
# 部署時要把 Job 設成以 runtime SA 執行
gcloud iam service-accounts add-iam-policy-binding "$RUNTIME_SA" --project "$PROJECT" --quiet \
  --member="serviceAccount:$DEPLOY_SA" --role=roles/iam.serviceAccountUser >/dev/null

gcloud iam workload-identity-pools describe "$POOL" --project "$PROJECT" --location=global \
  >/dev/null 2>&1 ||
  gcloud iam workload-identity-pools create "$POOL" --project "$PROJECT" --location=global \
    --display-name="GitHub Actions"

gcloud iam workload-identity-pools providers describe "$PROVIDER" --project "$PROJECT" \
  --location=global --workload-identity-pool="$POOL" >/dev/null 2>&1 ||
  gcloud iam workload-identity-pools providers create-oidc "$PROVIDER" --project "$PROJECT" \
    --location=global --workload-identity-pool="$POOL" \
    --issuer-uri=https://token.actions.githubusercontent.com \
    --attribute-mapping=google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.ref=assertion.ref \
    --attribute-condition="assertion.repository=='$REPO'"

# 只有這個 repo 的 workflow 能扮演 deployer
gcloud iam service-accounts add-iam-policy-binding "$DEPLOY_SA" --project "$PROJECT" --quiet \
  --role=roles/iam.workloadIdentityUser \
  --member="principalSet://iam.googleapis.com/projects/$NUMBER/locations/global/workloadIdentityPools/$POOL/attribute.repository/$REPO" \
  >/dev/null

cat <<EOF

完成。到 GitHub repo → Settings → Secrets and variables → Actions → Variables 加上：
  GCP_WORKLOAD_IDENTITY_PROVIDER = projects/$NUMBER/locations/global/workloadIdentityPools/$POOL/providers/$PROVIDER
  GCP_DEPLOY_SA                  = $DEPLOY_SA
  TELEGRAM_CHAT_ID               = ${TELEGRAM_CHAT_ID:-<你的 chat id>}
  GOOGLE_CALENDAR_ID             = ${GOOGLE_CALENDAR_ID:-<你的日曆 ID>}
  ICLOUD_USERNAME                = ${ICLOUD_USERNAME:-<你的 iCloud 帳號>}
EOF
