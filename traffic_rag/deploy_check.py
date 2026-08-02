"""Deployment preflight checks used by deploy/daytona/preflight.sh."""

from __future__ import annotations

import argparse
from pathlib import Path

from traffic_rag.runtime.gemini import load_env_file
from traffic_rag.config import SECRET_NAME_RE, load_production_config
from traffic_rag.security.content_encryption import ContentCipher


PLACEHOLDER_MARKERS = ("<", ">", "CHANGE_ME", "REPLACE_ME", "TODO")


def _is_missing(value: str | None) -> bool:
    if value is None or not value.strip():
        return True
    return any(marker in value for marker in PLACEHOLDER_MARKERS)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--release-git-commit")
    args = parser.parse_args(argv)
    env = load_env_file(args.env_file)
    public_env = {
        name: value
        for name, value in env.items()
        if not (name.startswith("TRAFFIC_RAG_") and SECRET_NAME_RE.search(name))
    }
    public_env.pop("TRAFFIC_RAG_ENV", None)
    load_production_config(public_env)
    required = (
        "GEMINI_API_KEYS",
        "TRAFFIC_RAG_SESSION_SECRET",
        "TRAFFIC_RAG_CF_ACCESS_OWNER_EMAIL",
        "TRAFFIC_RAG_CF_ACCESS_ISSUER",
        "TRAFFIC_RAG_CF_ACCESS_AUDIENCE",
        "TRAFFIC_RAG_CF_ACCESS_JWKS_URL",
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_ALERT_CHAT_ID",
    )
    missing = [name for name in required if _is_missing(env.get(name))]
    if env.get("TRAFFIC_RAG_HISTORY_ENABLED", "").casefold() in {"1", "true", "yes", "on"}:
        history_required = (
            "TRAFFIC_RAG_SUPABASE_SERVICE_ROLE_KEY",
            "TRAFFIC_RAG_CHAT_ENCRYPTION_KEY",
        )
        missing.extend(name for name in history_required if _is_missing(env.get(name)))
    if missing:
        raise SystemExit(f"missing required production values: {', '.join(missing)}")
    if env.get("TRAFFIC_RAG_HISTORY_ENABLED", "").casefold() in {"1", "true", "yes", "on"}:
        try:
            ContentCipher.from_base64(
                env["TRAFFIC_RAG_CHAT_ENCRYPTION_KEY"],
                key_version=int(env.get("TRAFFIC_RAG_CHAT_ENCRYPTION_KEY_VERSION", "1")),
            )
        except Exception as exc:
            raise SystemExit("invalid TRAFFIC_RAG_CHAT_ENCRYPTION_KEY") from exc
    production_env = dict(env)
    production_env["TRAFFIC_RAG_ENV"] = "production"
    load_production_config(production_env)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
