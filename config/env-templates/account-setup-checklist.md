# Account setup checklist for Traffic-RAG live work

Use this checklist to collect what Codex needs for the remaining live-only
steps. Do not paste filled secrets into chat.

## 1. Supabase

- [ ] Supabase project ref.
- [ ] Project URL.
- [ ] Publishable/anon key for browser auth.
- [ ] Service role key.
- [ ] Database password.
- [ ] PostgreSQL connection URL for migrations/backups.
- [ ] JWKS URL.
- [ ] JWT issuer.
- [ ] JWT audience, expected `authenticated`.
- [ ] Two test users for BE-11/12/14/15 smoke.
- [ ] Short-lived JWT for User A.
- [ ] Short-lived JWT for User B.

Needed for:

- BE-11 history/auth migration and smoke.
- BE-12A analytics/feedback migration and smoke.
- BE-14 memory/context migration and smoke.
- BE-15 clarification-state migration and smoke.
- BE-13 Supabase logical backup.
- Frontend Google login through Supabase browser auth.

## 2. Cloudflare

- [ ] Cloudflare account has domain `pqt69.site`.
- [ ] DNS records for:
  - `hoidapgiaothong.pqt69.site`
  - `apihoidapgiaothong.pqt69.site`
  - `opshoidapgiaothong.pqt69.site`
- [ ] Cloudflare Tunnel configured for Daytona/live host.
- [ ] `cloudflared` token/config available on live host.
- [ ] Turnstile site key for frontend.
- [ ] Turnstile secret key for backend.
- [ ] Cloudflare Access app protecting ops host.
- [ ] Access owner email.
- [ ] Access issuer.
- [ ] Access audience tag.
- [ ] Access JWKS URL.
- [ ] Short-lived Access JWT for smoke.

Needed for:

- Public/API/ops routing.
- Turnstile `/v1/session`.
- Protected `/ops/*`.
- Phase 10 live deployment evidence.

## 3. Cloudflare R2

- [ ] Private bucket: `traffic-rag-private`.
- [ ] Account ID for endpoint URL.
- [ ] Bucket-scoped R2 access key ID.
- [ ] Bucket-scoped R2 secret access key.
- [ ] Confirm write/list/read permissions for backup prefix.
- [ ] Optional separate prune/delete credentials if retention pruning is enabled.

Needed for:

- BE-13 encrypted backup upload.
- BE-13 latest restore drill.
- Phase 10 R2 backup/restore evidence.

## 4. Gemini / Google AI

- [ ] Gemini API key or comma-separated key pool.
- [ ] Confirm allowed model: `gemini-3.1-flash-lite`.
- [ ] Confirm daily/request budget.

Needed for:

- Real answer smoke.
- Production runtime.
- Phase 10 promotion evidence.

## 5. Telegram

- [ ] Bot token.
- [ ] Private alert chat ID.
- [ ] Test alert message received.

Needed for:

- Alerts.
- Dead-man smoke.
- Phase 10 live alert evidence.

## 6. Daytona / live host

- [ ] Shell access to live host/workspace.
- [ ] `/home/daytona/traffic-rag/secrets/production.env` exists.
- [ ] `chmod 600 /home/daytona/traffic-rag/secrets/production.env`.
- [ ] `supabase` CLI installed.
- [ ] `pg_dump` installed.
- [ ] `psql` installed.
- [ ] `cloudflared` installed/configured.
- [ ] Python dependencies installed, including `boto3`.
- [ ] Supervisor entrypoint can start/restart the app.

Needed for:

- Live migrations.
- BE-13D live backup/restore drill.
- Full production smoke.
- Phase 10 go/no-go.

## 7. Generated secrets

- [ ] `TRAFFIC_RAG_SESSION_SECRET` generated with `openssl rand -hex 32`.
- [ ] `TRAFFIC_RAG_CHAT_ENCRYPTION_KEY` generated as base64 of 32 random bytes.
- [ ] `TRAFFIC_RAG_BACKUP_ENCRYPTION_KEY` generated as base64 of 32 random bytes.
- [ ] Keys are stored only in live secret env / password manager.

## 8. Optional GA4

- [ ] GA4 Measurement ID.
- [ ] Consent/opt-out smoke plan.
- [ ] Keep disabled until BE-12B activation is explicitly approved.
