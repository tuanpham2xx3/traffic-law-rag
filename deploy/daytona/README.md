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

## BE-11 Supabase history rollout

When `TRAFFIC_RAG_HISTORY_ENABLED=true`, fill the Supabase project URL, JWKS,
issuer, service-role key, and a base64-encoded 32-byte
`TRAFFIC_RAG_CHAT_ENCRYPTION_KEY` in
`/home/daytona/traffic-rag/secrets/production.env`. Preflight fails closed if
the BE-11 runtime secrets are missing or the encryption key is malformed.

Apply the chat-history schema with an owner-entered Postgres URL:

```bash
TRAFFIC_RAG_SUPABASE_DB_URL='postgresql://...' \
/home/daytona/traffic-rag/app/current/deploy/daytona/apply-be11-supabase.sh
```

Then run the live history smoke using two different short-lived Supabase user
JWTs. Provide either a real Turnstile token so the script can create a session,
or an existing production session cookie plus CSRF token:

```bash
TRAFFIC_RAG_BE11_USER_A_JWT='...' \
TRAFFIC_RAG_BE11_USER_B_JWT='...' \
TRAFFIC_RAG_BE11_TURNSTILE_TOKEN='...' \
/home/daytona/traffic-rag/app/current/deploy/daytona/be11-history-smoke.sh
```

The smoke verifies that user A can create/read chat history from a second
client and that user B receives `404` for user A's conversation.

## BE-12A product analytics rollout

After BE-11 history smoke passes, run the BE-12A smoke with two different
short-lived Supabase user JWTs and a Cloudflare Access JWT for the ops host.
If the BE-12A user/session variables are empty, the smoke falls back to the
BE-11 user/session variables so the same short-lived deploy credentials can be
reused.

```bash
TRAFFIC_RAG_BE12A_USER_A_JWT='...' \
TRAFFIC_RAG_BE12A_USER_B_JWT='...' \
TRAFFIC_RAG_BE12A_TURNSTILE_TOKEN='...' \
TRAFFIC_RAG_BE12A_OPS_ACCESS_JWT='...' \
/home/daytona/traffic-rag/app/current/deploy/daytona/be12a-product-smoke.sh
```

The smoke verifies a completed ask exposes an assistant message ID, user A can
submit message-scoped feedback, user B cannot submit feedback for user A's
message, `/ops/reports/summary` records at least one new usage row and feedback
row, and the ops summary does not leak the smoke prompt.
