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

