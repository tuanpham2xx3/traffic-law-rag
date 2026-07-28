#!/usr/bin/env bash
set -euo pipefail

ENV_FILE="${1:-/home/tuan/traffic-rag-demo/secrets/demo.env}"

replace_placeholder() {
  local name="$1"
  local placeholder="$2"
  local value="$3"

  if grep -Fqx "${name}=${placeholder}" "${ENV_FILE}"; then
    sed -i "s#^${name}=${placeholder}\$#${name}=${value}#" "${ENV_FILE}"
  fi
}

replace_placeholder \
  "TRAFFIC_RAG_SESSION_SECRET" \
  "<generate-at-least-32-random-bytes>" \
  "$(openssl rand -hex 32)"
replace_placeholder \
  "TRAFFIC_RAG_DEMO_IDENTITY_SECRET" \
  "<generate-at-least-32-random-bytes>" \
  "$(openssl rand -hex 32)"
replace_placeholder \
  "TRAFFIC_RAG_CHAT_ENCRYPTION_KEY" \
  "<base64-for-exactly-32-random-bytes>" \
  "$(openssl rand -base64 32 | tr -d '\n')"

chmod 600 "${ENV_FILE}"

for name in \
  TRAFFIC_RAG_SESSION_SECRET \
  TRAFFIC_RAG_DEMO_IDENTITY_SECRET \
  TRAFFIC_RAG_CHAT_ENCRYPTION_KEY; do
  if grep -Eq "^${name}=<.*>$|^${name}=$" "${ENV_FILE}"; then
    echo "${name}=<missing>"
    exit 1
  fi
  echo "${name}=<configured>"
done
