# Public demo deployment

This profile runs the demo backend directly in WSL like a small VPS. It does
not use Docker, production databases, production tunnel credentials, or the
existing `deploy/daytona` runtime.

## Fixed topology

- Frontend: Vercel at `hoidapgiaothong.pqt69.site`.
- API: Cloudflare Tunnel to `127.0.0.1:8010`.
- Ops: separate Cloudflare Access protected hostname.
- Runtime root: `/home/tuan/traffic-rag-demo`.
- Process owner: Supervisor with one Uvicorn worker and one `cloudflared`
  connector.
- Storage: separate operational and encrypted history SQLite files.

The laptop is still a single point of failure. Sleep, reboot, network loss, or
power loss makes the demo unavailable until WSL and the tunnel recover.

## First setup

1. Install Python 3 and a pinned `cloudflared` binary. When `uv` is available,
   bootstrap creates a user-owned virtual environment and installs Supervisor
   without `sudo`; otherwise install the system `venv` package.
2. Run `prepare-layout.sh` from the repository.
3. Run `generate-local-secrets.sh`, then replace every remaining placeholder
   in `/home/tuan/traffic-rag-demo/secrets/demo.env`.
4. Copy a validated corpus release and point `corpus/current` at it.
5. Create a dedicated locally managed Cloudflare named tunnel. Put only its
   tunnel-scoped credential JSON under the demo `cloudflared` directory.
6. Replace the placeholders in `cloudflared/config.yml` and keep it mode 0600.
7. Create the owner-only Cloudflare Access application for the ops hostname
   before publishing the ops DNS route.
8. Run `preflight.sh`, then `start.sh`, then `smoke.sh`.
9. Run `register-startup-task.ps1` from an elevated Windows PowerShell if
   automatic start at logon is wanted.

Never put `cert.pem`, an account API token, a remotely managed tunnel token, or
any application secret in this repository or in Supervisor configuration.
`generate-local-secrets.sh` only fills the three local placeholders for
session signing, anonymous identity derivation, and chat encryption. It never
prints generated values and leaves already configured values unchanged.

## Cloudflare defense layers

Turnstile Managed is the human-verification control at SPA entry. The API
still enforces exact Origin, CSRF, signed session cookies, trusted
`CF-Connecting-IP`, IP-plus-device identity, durable rate counters, queue
capacity, provider budgets, and SSE caps. An edge challenge is not the only
defense and must never replace the origin checks.

Recommended edge order:

1. Cloudflare Access on the exact ops hostname, owner email only, MFA required,
   maximum 8-hour session, no Bypass and no Everyone policy.
2. Cloudflare managed WAF rules scoped to the two demo origin hostnames.
3. Turnstile Managed widget restricted to the exact Vercel demo hostname.
4. Rate rules for session creation and ask bursts only when the current
   Cloudflare plan can scope them without affecting production hostnames.
5. Bot Fight or Super Bot Fight only after JSON, CORS, SSE, Turnstile, and
   accessibility compatibility smoke tests pass.

Do not use interactive edge challenges on `/v1/*`, SSE, CORS preflight, or
health responses. Those clients need stable JSON or event-stream responses.
For bots that pass the edge, the durable application owner/network limits
remain the authority. Store rule IDs, expressions, thresholds, actions,
managed ruleset versions, Access IDs, and retention settings in a copy of
`cloudflare-security-evidence.template.json`.

The frontend DNS record is proxied through Cloudflare before Vercel. Expected
evidence is both `cf-ray` and `x-vercel-id` on the frontend, plus `cf-ray` on
the tunneled API. Keep Vercel caching dynamic at the Cloudflare layer until
HTML, Turnstile, redirects, and rollback behavior have been reviewed.

The application renders a dedicated full-page Turnstile gate before the chat
workspace exists in the DOM. A Cloudflare Managed Challenge before FE HTML is
an optional additional edge layer and requires a hostname-scoped WAF rule; it
does not replace Turnstile Siteverify or the origin controls.

## Vercel demo project

Use a separate Vercel project with Root Directory `frontend`, build command
`npm run build`, and output directory `dist`. Set only:

```dotenv
VITE_TRAFFIC_RAG_APP_MODE=demo_ip
VITE_TRAFFIC_RAG_API_BASE=https://apihoidapgiaothong.pqt69.site
VITE_TRAFFIC_RAG_PUBLIC_HOST=hoidapgiaothong.pqt69.site
VITE_TRAFFIC_RAG_OPS_HOST=opshoidapgiaothong.pqt69.site
VITE_TRAFFIC_RAG_MOCK=false
VITE_TURNSTILE_SITE_KEY=<public-site-key>
VITE_GA4_ENABLED=false
```

Do not set Supabase variables, development auth bypass, Gemini keys, session
secrets, identity secrets, encryption keys, or the Turnstile secret in Vercel.
All `VITE_*` values are public.

`frontend/vercel.json` applies SPA rewrites and the CSP/security headers needed
for the application and Cloudflare Turnstile.

## Release and rollback

Commit reviewed changes first, then run `promote-current-workspace.ps1`. It
archives the exact Git commit, installs the artifact, runs preflight before the
atomic symlink switch, restarts only the demo API, runs local and public smoke,
and automatically restores the previous release on failure.

RF15 rollout config is fingerprinted. Generate a secret-free fragment instead
of editing its fingerprint manually:

```powershell
py -3 -m tools.ops.rf15_rollout_config `
  --mode off `
  --canary-percent 0 `
  --kill-switch `
  --config-version rf15-demo-off-v2 `
  --rollout-step rf15:off
```

For any active mode, keep the assignment secret only in
`/home/tuan/traffic-rag-demo/secrets/demo.env`. `shadow` adds no provider calls;
`canary` and `serve` must not be enabled until
`rf15_release_preflight` reports `canary_authorized=true` for the same release
tuple and rollout-config fingerprint.

For the first release, before the API DNS route exists, pass
`-SkipPublicSmoke`. This skips only the public HTTP check; local live/ready
checks still have to pass. Re-run `smoke.sh` without the flag immediately after
publishing DNS.

Run `test-supervisor-restart.sh` for the API/tunnel recovery drill. Run
`rollback-app.sh` for an explicit backend rollback. Vercel rollback remains a
separate deployment promotion in the Vercel project.

## Debug without changing the public process

Keep the Supervisor-owned public API on port 8010. For reload debugging, source
the demo env and run a second loopback-only process:

```bash
/home/tuan/traffic-rag-demo/venv/bin/uvicorn traffic_rag.api.main:app \
  --host 127.0.0.1 --port 8011 --reload --no-proxy-headers
```
