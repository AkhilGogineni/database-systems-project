#!/usr/bin/env bash
# Creates Lite's shared Cloud SQL (MySQL 8) database and loads everything into it.
#
# Prerequisites
#   - gcloud CLI, signed in:            gcloud auth login
#   - a GCP project with billing (education credits work)
#   - mysql client and cloud-sql-proxy: brew install mysql-client cloud-sql-proxy
#
# Usage (from the repo root)
#   PROJECT_ID=my-project \
#   DB_ROOT_PASSWORD='...' APP_DB_PASSWORD='...' DEV_TEMP_PASSWORD='...' \
#   ./scripts/setup_cloudsql.sh
#
# DEV_TEMP_PASSWORD is the first-login password for akhil, pranav, and william;
# MySQL forces each of them to choose a new one the first time they connect.
set -euo pipefail

: "${PROJECT_ID:?Set PROJECT_ID}"
: "${DB_ROOT_PASSWORD:?Set DB_ROOT_PASSWORD}"
: "${APP_DB_PASSWORD:?Set APP_DB_PASSWORD}"
: "${DEV_TEMP_PASSWORD:?Set DEV_TEMP_PASSWORD}"
REGION="${REGION:-us-east4}"
INSTANCE="${INSTANCE:-lite-mysql}"
PROXY_PORT="${PROXY_PORT:-3306}"
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"

gcloud config set project "$PROJECT_ID"
gcloud services enable sqladmin.googleapis.com

if ! gcloud sql instances describe "$INSTANCE" >/dev/null 2>&1; then
  gcloud sql instances create "$INSTANCE" \
    --database-version=MYSQL_8_0 \
    --edition=enterprise \
    --tier=db-f1-micro \
    --region="$REGION" \
    --storage-size=10GB \
    --root-password="$DB_ROOT_PASSWORD" \
    --database-flags=log_bin_trust_function_creators=on
fi
gcloud sql databases create lite_db --instance="$INSTANCE" 2>/dev/null || true

CONNECTION_NAME="$(gcloud sql instances describe "$INSTANCE" --format='value(connectionName)')"
echo "Connection name: $CONNECTION_NAME"

cloud-sql-proxy "$CONNECTION_NAME" --port "$PROXY_PORT" &
PROXY_PID=$!
trap 'kill $PROXY_PID' EXIT
sleep 5

run_sql() {
  MYSQL_PWD="$DB_ROOT_PASSWORD" mysql -h 127.0.0.1 -P "$PROXY_PORT" -u root lite_db
}

for f in 01_schema.sql 02_advanced.sql 03_data.sql; do
  echo "Loading $f"
  run_sql < "$ROOT_DIR/sql/$f"
done

echo "Loading 06_security.sql"
sed -e "s/__APP_PASSWORD__/$APP_DB_PASSWORD/" \
    -e "s/__DEV_TEMP_PASSWORD__/$DEV_TEMP_PASSWORD/g" \
    "$ROOT_DIR/sql/06_security.sql" | run_sql

echo "Done. Put this in your .env to use the Auth Proxy:"
echo "  DB_HOST=127.0.0.1  DB_PORT=$PROXY_PORT  DB_USER=lite_app  DB_NAME=lite_db"
echo "Each teammate runs:  cloud-sql-proxy $CONNECTION_NAME --port 3306"
