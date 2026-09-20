#!/usr/bin/env bash
set -euo pipefail

release="${1:?usage: activate-demo-release.sh <release-id>}"
root=/opt/traffic-rag
new="$root/app/releases/$release"
old="$(readlink -f "$root/app/current")"
env_backup="$root/secrets/runtime.env.before-$release"
release_env="$root/secrets/runtime.env.for-$release"
headers="$(mktemp)"

rollback() {
  ln -sfn "$old" "$root/app/current"
  if [[ -f "$env_backup" ]]; then
    cp "$env_backup" "$root/secrets/runtime.env"
    chmod 600 "$root/secrets/runtime.env"
  fi
  sudo -n supervisorctl restart traffic-rag-api >/dev/null || true
}
trap 'rollback' ERR

test -d "$new"
test -f "$env_backup"
test -f "$release_env"
printf 'switching %s -> %s\n' "$old" "$new"
cp "$release_env" "$root/secrets/runtime.env"
chmod 600 "$root/secrets/runtime.env"
ln -sfn "$new" "$root/app/current"
sudo -n supervisorctl restart traffic-rag-api >/dev/null || true
printf 'supervisor restart requested\n'

for _ in $(seq 1 20); do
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
  printf 'waiting for API (%s/20)\n' "$_"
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
