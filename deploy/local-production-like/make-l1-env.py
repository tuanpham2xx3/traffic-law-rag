"""Generate a local-only L1 origin rehearsal env file.

This intentionally writes dummy external-provider values. It is suitable for
local process/config/corpus/SQLite health checks, not for real Gemini,
Turnstile, Cloudflare Access, Telegram, R2, or Supabase verification.
"""

from __future__ import annotations

import base64
import os
import re
from pathlib import Path


def main() -> int:
    env_path = Path(
        os.environ.get(
            "TRAFFIC_RAG_LOCAL_ENV",
            "/home/tuan/traffic-rag-local/secrets/production.env",
        )
    )
    text = env_path.read_text()
    replacements = {
        "TRAFFIC_RAG_PUBLIC_HOST": "local-hoidapgiaothong.example.test",
        "TRAFFIC_RAG_API_HOST": "local-apihoidapgiaothong.example.test",
        "TRAFFIC_RAG_OPS_HOST": "local-opshoidapgiaothong.example.test",
        "TRAFFIC_RAG_ALLOWED_ORIGIN": "https://local-hoidapgiaothong.example.test",
        "TRAFFIC_RAG_PUBLIC_HOSTS": "local-hoidapgiaothong.example.test",
        "TRAFFIC_RAG_API_HOSTS": "local-apihoidapgiaothong.example.test",
        "TRAFFIC_RAG_OPS_HOSTS": "local-opshoidapgiaothong.example.test",
        "GEMINI_API_KEYS": "local-l1-dummy-gemini-key-not-for-provider-calls",
        "TRAFFIC_RAG_SESSION_SECRET": os.urandom(32).hex(),
        "TRAFFIC_RAG_TURNSTILE_SECRET": "local-l1-dummy-turnstile-secret",
        "TRAFFIC_RAG_CF_ACCESS_OWNER_EMAIL": "owner@example.test",
        "TRAFFIC_RAG_CF_ACCESS_ISSUER": "https://local-team.cloudflareaccess.com",
        "TRAFFIC_RAG_CF_ACCESS_AUDIENCE": "local-l1-dummy-access-audience",
        "TRAFFIC_RAG_CF_ACCESS_JWKS_URL": "https://local-team.cloudflareaccess.com/cdn-cgi/access/certs",
        "TELEGRAM_BOT_TOKEN": "0000000000:local-l1-dummy-telegram-token",
        "TELEGRAM_ALERT_CHAT_ID": "0",
        "TRAFFIC_RAG_HISTORY_ENABLED": "false",
        "TRAFFIC_RAG_SUPABASE_URL": "https://local-project.supabase.co",
        "TRAFFIC_RAG_SUPABASE_JWKS_URL": "https://local-project.supabase.co/auth/v1/.well-known/jwks.json",
        "TRAFFIC_RAG_SUPABASE_JWT_ISSUER": "https://local-project.supabase.co/auth/v1",
        "TRAFFIC_RAG_SUPABASE_JWT_AUDIENCE": "authenticated",
        "TRAFFIC_RAG_SUPABASE_SERVICE_ROLE_KEY": "local-l1-dummy-supabase-service-role-key",
        "TRAFFIC_RAG_SUPABASE_DB_URL": "postgresql://traffic_rag:traffic_rag@127.0.0.1:54322/postgres",
        "SUPABASE_DB_PASSWORD": "local-l1-dummy-db-password",
        "TRAFFIC_RAG_CHAT_ENCRYPTION_KEY": base64.b64encode(os.urandom(32)).decode(),
        "TRAFFIC_RAG_CORPUS_R2_ENDPOINT_URL": "https://local-r2.example.test",
        "TRAFFIC_RAG_CORPUS_R2_ACCESS_KEY_ID": "local-l1-dummy-corpus-r2-access-key",
        "TRAFFIC_RAG_CORPUS_R2_SECRET_ACCESS_KEY": "local-l1-dummy-corpus-r2-secret-key",
        "TRAFFIC_RAG_BACKUP_R2_ENDPOINT_URL": "https://local-r2.example.test",
        "TRAFFIC_RAG_BACKUP_AWS_ACCESS_KEY_ID": "local-l1-dummy-r2-access-key",
        "TRAFFIC_RAG_BACKUP_AWS_SECRET_ACCESS_KEY": "local-l1-dummy-r2-secret-key",
        "R2_ENDPOINT_URL": "https://local-r2.example.test",
        "AWS_ACCESS_KEY_ID": "local-l1-dummy-r2-access-key",
        "AWS_SECRET_ACCESS_KEY": "local-l1-dummy-r2-secret-key",
        "TRAFFIC_RAG_BACKUP_ENCRYPTION_KEY": base64.b64encode(os.urandom(32)).decode(),
        "TRAFFIC_RAG_RESTORE_TARGET_DB_URL": "postgresql://traffic_rag_restore:traffic_rag@127.0.0.1:54323/postgres",
    }
    for key, value in replacements.items():
        text = re.sub(
            rf"^{re.escape(key)}=.*$",
            f"{key}={value}",
            text,
            flags=re.MULTILINE,
        )
    if "<" in text or ">" in text:
        missing = [
            line.split("=", 1)[0]
            for line in text.splitlines()
            if "=" in line and ("<" in line or ">" in line)
        ]
        raise SystemExit(f"env still has placeholders: {', '.join(missing)}")
    env_path.write_text(text)
    env_path.chmod(0o600)
    print(f"wrote local L1 env: {env_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
