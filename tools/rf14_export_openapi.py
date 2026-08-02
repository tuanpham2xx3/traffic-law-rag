"""Export the production-route OpenAPI schema for authorized RF14 local scans.

The production service deliberately disables its HTTP OpenAPI endpoint.  This
exporter builds the same route set offline with synthetic configuration and
never starts a server or loads real credentials.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_rag.api import create_fastapi_app
from traffic_rag.auth.security import AccessVerifier, TurnstileVerifier
from traffic_rag.config import ProductionConfig


DEFAULT_OUTPUT = Path("data/laws/eval/rf14/rf14.0/openapi.local.json")


def build_schema(*, server_url: str = "http://127.0.0.1:8000") -> dict:
    config = ProductionConfig(
        corpus_dir=Path("data/laws/runtime/corpus/current"),
        sqlite_path=Path(".tmp/rf14-openapi.sqlite3"),
        frontend_dist=Path("frontend/dist"),
        dry_run_auth=False,
        access_jwks_url="https://local-team.example.test/certs",
    )
    app = create_fastapi_app(
        config,
        runtime=None,
        session_secret="rf14-synthetic-session-secret-32-chars",
        turnstile=TurnstileVerifier(secret="rf14-synthetic-turnstile-secret"),
        access=AccessVerifier(owner_email="owner@example.test"),
    )
    schema = app.openapi()
    schema["servers"] = [{"url": server_url, "description": "Authorized RF14 loopback target"}]
    schema["x-rf14-authorized-target-only"] = True
    schema["x-rf14-required-host"] = "local-apihoidapgiaothong.example.test"
    return schema


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--server-url", default="http://127.0.0.1:8000")
    args = parser.parse_args(argv)
    schema = build_schema(server_url=args.server_url)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "paths": len(schema.get("paths", {}))}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
