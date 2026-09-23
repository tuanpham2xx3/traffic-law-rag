#!/usr/bin/env bash
set -euo pipefail

release="${1:?usage: activate-demo-release.sh <release-id> [corpus-release-id]}"
corpus_release="${2:-}"
root=/opt/traffic-rag
new="$root/app/releases/$release"
old="$(readlink -f "$root/app/current")"
old_corpus="$(readlink -f "$root/corpus/current")"
new_corpus="$old_corpus"
env_backup="$root/secrets/runtime.env.before-$release"
release_env="$root/secrets/runtime.env.for-$release"
headers="$(mktemp)"

if [[ -n "$corpus_release" ]]; then
  new_corpus="$root/corpus/releases/$corpus_release"
fi

rollback() {
  rm -f "$headers"
  ln -sfn "$old" "$root/app/current"
  ln -sfn "$old_corpus" "$root/corpus/current"
  if [[ -f "$env_backup" ]]; then
    cp "$env_backup" "$root/secrets/runtime.env"
    chmod 600 "$root/secrets/runtime.env"
  fi
  sudo -n supervisorctl stop traffic-rag-api >/dev/null || true
  sudo -n supervisorctl start traffic-rag-api >/dev/null
}
trap 'rollback' ERR

test -d "$new"
test -x "$new/deploy/tencent/run-api.sh"
test -d "$new_corpus"
test -f "$env_backup"
test -f "$release_env"
(
  cd "$new"
  set -a
  source "$release_env"
  set +a
  PYTHONPATH="$new" "$root/venv/bin/python" -c 'import ftfy; import traffic_rag.api.local_main'
)
printf 'switching %s -> %s\n' "$old" "$new"
cp "$release_env" "$root/secrets/runtime.env"
chmod 600 "$root/secrets/runtime.env"
ln -sfn "$new" "$root/app/current"
ln -sfn "$new_corpus" "$root/corpus/current"
sudo -n supervisorctl stop traffic-rag-api >/dev/null || true
sudo -n supervisorctl start traffic-rag-api >/dev/null
printf 'supervisor stop/start completed\n'

ready=false
for attempt in $(seq 1 120); do
  if curl --silent --show-error --fail \
    --output /dev/null \
    --header 'Host: apipl.tuanpq.com' \
    http://127.0.0.1:8000/health/live; then
    ready=true
    printf 'API live after %s attempt(s)\n' "$attempt"
    break
  fi
  printf 'waiting for API (%s/120)\n' "$attempt"
  sleep 1
done
test "$ready" = true

for attempt in $(seq 1 3); do
  if curl --silent --show-error --fail \
    --output /dev/null \
    --dump-header "$headers" \
    --header 'Host: apipl.tuanpq.com' \
    --header 'Origin: https://pl.tuanpq.com' \
    --json '{"action":"chat_session"}' \
    http://127.0.0.1:8000/v1/session; then
    printf 'session smoke returned success\n'
    break
  fi
  printf 'session smoke retry (%s/3)\n' "$attempt"
  sleep 1
done

grep -qi '__Host-traffic_rag_session=' "$headers"
printf 'session cookie present\n'
grep -qi '__Host-traffic_rag_device=' "$headers"
printf 'device cookie present\n'
sudo -n supervisorctl status traffic-rag-api
printf 'ACTIVE=%s\nROLLBACK=%s\n' "$(readlink -f "$root/app/current")" "$old"
trap - ERR
rm -f "$headers"
