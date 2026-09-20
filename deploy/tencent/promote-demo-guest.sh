#!/usr/bin/env bash
set -euo pipefail

release="${1:?usage: promote-demo-guest.sh <release-id> <archive>}"
archive="${2:?usage: promote-demo-guest.sh <release-id> <archive>}"
root=/opt/traffic-rag
old="$(readlink -f "$root/app/current")"
new="$root/app/releases/$release"
env_file="$root/secrets/runtime.env"
backup="$root/secrets/runtime.env.before-$release"

test -f "$archive"
test ! -e "$new"
cp -a "$old" "$new"
tar -xf "$archive" -C "$new"
chmod 755 "$new/deploy/tencent/run-api.sh"
rm -f "$archive"

cp "$env_file" "$backup"
sed -i \
  -e '/^TRAFFIC_RAG_APP_MODE=/d' \
  -e '/^TRAFFIC_RAG_HISTORY_BACKEND=/d' \
  -e '/^TRAFFIC_RAG_HISTORY_ENABLED=/d' \
  -e '/^TRAFFIC_RAG_DEMO_/d' \
  -e '/^TRAFFIC_RAG_CHAT_ENCRYPTION_KEY=/d' \
  "$env_file"

demo_secret="$(openssl rand -hex 32)"
chat_key="$(openssl rand -base64 32 | tr -d '\n')"
{
  printf '%s\n' 'TRAFFIC_RAG_APP_MODE=demo_ip'
  printf '%s\n' 'TRAFFIC_RAG_HISTORY_BACKEND=sqlite_demo'
  printf '%s\n' 'TRAFFIC_RAG_HISTORY_ENABLED=true'
  printf '%s\n' 'TRAFFIC_RAG_DEMO_HISTORY_PATH=/opt/traffic-rag/state/demo-history.sqlite3'
  printf '%s\n' 'TRAFFIC_RAG_DEMO_HISTORY_TTL_SECONDS=604800'
  printf '%s\n' 'TRAFFIC_RAG_DEMO_DEVICE_COOKIE_MAX_AGE_SECONDS=604800'
  printf 'TRAFFIC_RAG_DEMO_IDENTITY_SECRET=%s\n' "$demo_secret"
  printf 'TRAFFIC_RAG_CHAT_ENCRYPTION_KEY=%s\n' "$chat_key"
} >> "$env_file"
chmod 600 "$env_file"
cp "$env_file" "$root/secrets/runtime.env.for-$release"
chmod 600 "$root/secrets/runtime.env.for-$release"

cd "$new"
set -a
source "$env_file"
set +a
PYTHONPATH="$new" "$root/venv/bin/python" -c \
  'from traffic_rag.api.local_main import app; print(app.title)'

printf 'OLD=%s\nNEW=%s\nENV_BACKUP=%s\n' "$old" "$new" "$backup"
