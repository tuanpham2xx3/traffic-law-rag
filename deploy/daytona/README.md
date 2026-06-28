# Daytona deployment templates

These files implement the approved Phase 10 deployment shape:

- direct Python virtualenv;
- Supervisor in the Daytona entrypoint;
- `cloudflared` forced to HTTP/2;
- FastAPI/Uvicorn bound to `127.0.0.1:8000`;
- no Docker, systemd, Nginx, Certbot, Redis, PostgreSQL, or pgvector for the
  initial production stack.

All secrets are owner-entered on the VPS. The example files contain placeholders
only and must fail preflight when required secret values are absent.

## Bootstrap

Copy or unpack the repository to the release directory, point `app/current` at
that release, then run:

```bash
TRAFFIC_RAG_ROOT=/home/daytona/traffic-rag \
TRAFFIC_RAG_REPO=/home/daytona/traffic-rag/app/current \
/home/daytona/traffic-rag/app/current/deploy/daytona/bootstrap.sh
```

Fill `/home/daytona/traffic-rag/secrets/production.env`, set mode `600`, place
the validated corpus under `/home/daytona/traffic-rag/corpus/current`, and copy
the real Cloudflare tunnel config to
`/home/daytona/traffic-rag/supervisor/cloudflared-config.yml`.

## Daytona Entrypoint

Configure the Daytona startup command to run:

```bash
/home/daytona/traffic-rag/app/current/deploy/daytona/entrypoint.sh
```

The entrypoint runs preflight first, then starts Supervisor in the foreground.

## Required Checks

```bash
/home/daytona/traffic-rag/app/current/deploy/daytona/preflight.sh
TRAFFIC_RAG_SKIP_PUBLIC_SMOKE=1 /home/daytona/traffic-rag/app/current/deploy/daytona/smoke.sh
/home/daytona/traffic-rag/app/current/deploy/daytona/rollback-app.sh
/home/daytona/traffic-rag/app/current/deploy/daytona/rollback-corpus.sh
```

Unset `TRAFFIC_RAG_SKIP_PUBLIC_SMOKE` after Cloudflare Tunnel and hostnames are
live.
