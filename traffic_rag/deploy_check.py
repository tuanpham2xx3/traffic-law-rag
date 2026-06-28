"""Deployment preflight checks used by deploy/daytona/preflight.sh."""

from __future__ import annotations

import argparse
from pathlib import Path

from research.gemini_runtime import load_env_file
from traffic_rag.config import SECRET_NAME_RE, load_production_config


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-file", type=Path, required=True)
    args = parser.parse_args(argv)
    env = load_env_file(args.env_file)
    public_env = {
        name: value
        for name, value in env.items()
        if not (name.startswith("TRAFFIC_RAG_") and SECRET_NAME_RE.search(name))
    }
    load_production_config(public_env)
    required = (
        "GEMINI_API_KEYS",
        "TURNSTILE_SECRET",
        "CLOUDFLARE_ACCESS_OWNER_EMAIL",
        "CLOUDFLARE_ACCESS_ISS",
        "CLOUDFLARE_ACCESS_AUD",
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_ALERT_CHAT_ID",
    )
    missing = [name for name in required if not env.get(name)]
    if missing:
        raise SystemExit(f"missing required production values: {', '.join(missing)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
