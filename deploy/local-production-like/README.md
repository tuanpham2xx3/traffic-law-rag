# Local production-like backend deployment

This folder is a local-only wrapper around the Daytona production contract.
It keeps the backend non-Docker and uses Docker only for optional database
tooling or isolated restore drills.

Default WSL root:

```text
$HOME/traffic-rag-local
```

Why this wrapper exists:

- the production templates hard-code `/home/daytona/traffic-rag`;
- this workstation WSL user may not have passwordless sudo;
- local rehearsal should not mutate the production Daytona scripts.

## Gates

### 1. Prepare layout

Safe to run without Python 3.11 and without secrets:

```bash
bash deploy/local-production-like/prepare-layout.sh
```

This creates:

```text
$HOME/traffic-rag-local/
  app/releases/<release-id>/
  app/current
  corpus/releases/<corpus-release-id>/
  corpus/current
  secrets/production.env
  supervisor/supervisord.conf
  supervisor/cloudflared-config.yml
  state/
  logs/
  tmp/
```

The generated `secrets/production.env` is copied from the production template
with local paths substituted, mode `600`, and placeholders preserved. Fill it
only outside the repository.

### 2. Bootstrap runtime

Requires a Linux Python `>=3.11` in WSL:

```bash
bash deploy/local-production-like/bootstrap-runtime.sh
```

Set `TRAFFIC_RAG_PYTHON=/path/to/python3.11` if the binary is not named
`python3.11` or `python3.12`.

This creates the virtualenv, installs production dependencies, installs
Supervisor into the virtualenv if needed, validates the corpus, and runs the
production deploy check.

For L1 origin-only rehearsal without real provider credentials, generate a
dummy local env and keep history disabled:

```bash
python deploy/local-production-like/make-l1-env.py
```

This is useful for process/config/corpus/SQLite health checks. It does not
prove Gemini, Turnstile, Cloudflare Access, Telegram, R2, or Supabase.

### 3. Start L1 origin rehearsal

Requires real staging/local production values in:

```text
$HOME/traffic-rag-local/secrets/production.env
```

Then run:

```bash
bash deploy/local-production-like/start-origin.sh
```

### 4. Promote current Windows workspace

After editing local code, promote the current Windows workspace into a new WSL
release and restart the running origin with:

```powershell
powershell -ExecutionPolicy Bypass -File .\deploy\local-production-like\promote-current-workspace.ps1
```

The helper creates a new app release under `$HOME/traffic-rag-local/app/releases`,
updates `app/current`, restarts `traffic-rag-api` through Supervisor, and verifies
`/health/ready` exposes the expected runtime/retriever versions.

To check the running BE version without copying or restarting:

```powershell
powershell -ExecutionPolicy Bypass -File .\deploy\local-production-like\promote-current-workspace.ps1 -VerifyOnly
```

The default generated Supervisor config sets `cloudflared` `autostart=false`
when no Linux `cloudflared` binary is present. This is L1 origin rehearsal only.
For L2 edge rehearsal, install `cloudflared` in WSL, regenerate the supervisor
config with:

```bash
TRAFFIC_RAG_LOCAL_CLOUDFLARED_AUTOSTART=true \
  bash deploy/local-production-like/prepare-layout.sh
```

and configure real staging Cloudflare Tunnel credentials.

## Useful commands

```bash
ROOT="${TRAFFIC_RAG_LOCAL_ROOT:-$HOME/traffic-rag-local}"
"$ROOT/venv/bin/supervisorctl" -c "$ROOT/supervisor/supervisord.conf" status
curl -fsS -H "Host: local-apihoidapgiaothong.example.test" \
  http://127.0.0.1:8000/health/live
curl -fsS -H "Host: local-apihoidapgiaothong.example.test" \
  http://127.0.0.1:8000/health/ready
```

Do not commit generated env files, runtime state, logs, or evidence.
