# Traffic-RAG live env templates

These files are safe templates for collecting production/live account values.
They intentionally contain placeholders only.

Do not paste real secrets into chat and do not commit filled env files. Fill the
real file on the approved live host, normally:

```bash
/home/daytona/traffic-rag/secrets/production.env
chmod 600 /home/daytona/traffic-rag/secrets/production.env
```

## Files

- `production.env.template` — main backend/live Daytona env.
- `live-smoke.env.template` — short-lived user JWT/session values for BE-11,
  BE-12A, BE-14, BE-15 production smoke.
- `account-setup-checklist.md` — account-by-account checklist for Supabase,
  Cloudflare/R2, Gemini, Telegram, and Daytona.

Frontend public env lives with the frontend in `frontend/.env.example`. Copy it
to `frontend/.env.local` for local browser testing.

## Generate local-only secrets

Use these only on your secure machine/live host:

```bash
openssl rand -hex 32
python - <<'PY'
import base64, os
print(base64.b64encode(os.urandom(32)).decode())
PY
```

Use the hex value for `TRAFFIC_RAG_SESSION_SECRET`.
Use the base64 value for `TRAFFIC_RAG_CHAT_ENCRYPTION_KEY` and
`TRAFFIC_RAG_BACKUP_ENCRYPTION_KEY`.
