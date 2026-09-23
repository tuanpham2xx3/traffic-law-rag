#!/usr/bin/env bash
set -euo pipefail

set -a
source /opt/traffic-rag/secrets/runtime.env
set +a

cd /opt/traffic-rag/app/current
export PYTHONPATH="/opt/traffic-rag/app/current${PYTHONPATH:+:$PYTHONPATH}"
exec /opt/traffic-rag/venv/bin/uvicorn traffic_rag.api.local_main:app \
  --host 127.0.0.1 \
  --port 8000 \
  --workers 1
