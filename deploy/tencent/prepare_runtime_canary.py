"""Safely update non-secret retriever-canary settings in runtime.env."""

from __future__ import annotations

import argparse
import os
from pathlib import Path


CANDIDATE = "bm25_location_locked_structural_completion"
CONTROL = "bm25_safe_router"
PREFIX = "TRAFFIC_RAG_LIVE_CANARY_"


def update_runtime_env(path: Path, *, enabled: bool, window_id: str, kill_switch: bool = False) -> None:
    if not window_id.strip():
        raise ValueError("window_id must not be empty")
    original = path.read_text(encoding="utf-8").splitlines()
    managed = {
        "TRAFFIC_RAG_DEFAULT_RETRIEVER": CONTROL,
        "TRAFFIC_RAG_ROLLBACK_RETRIEVER": CONTROL,
        "TRAFFIC_RAG_LIVE_CANARY_ENABLED": str(enabled).lower(),
        "TRAFFIC_RAG_LIVE_CANARY_CAPTURE_ENABLED": str(enabled).lower(),
        "TRAFFIC_RAG_LIVE_CANARY_PERCENT": "5",
        "TRAFFIC_RAG_LIVE_CANARY_CANDIDATE_RETRIEVER": CANDIDATE,
        "TRAFFIC_RAG_LIVE_CANARY_CONTROL_RETRIEVER": CONTROL,
        "TRAFFIC_RAG_LIVE_CANARY_ROLLBACK_RETRIEVER": CONTROL,
        "TRAFFIC_RAG_LIVE_CANARY_ENVIRONMENT": "tencent-demo",
        "TRAFFIC_RAG_LIVE_CANARY_OBSERVATION_WINDOW_ID": window_id.strip(),
        "TRAFFIC_RAG_LIVE_CANARY_OBSERVATION_LOG": "/opt/traffic-rag/logs/structural-canary-observations.jsonl",
        "TRAFFIC_RAG_LIVE_CANARY_ROUTER_ACCESS_LOG": "/opt/traffic-rag/logs/structural-canary-router.jsonl",
        "TRAFFIC_RAG_LIVE_CANARY_ROLLBACK_LOG": "/opt/traffic-rag/logs/structural-canary-rollback.jsonl",
        "TRAFFIC_RAG_LIVE_CANARY_KILL_SWITCH": str(kill_switch).lower(),
        "TRAFFIC_RAG_LIVE_CANARY_CANDIDATE_DISABLED": "false",
    }
    kept = []
    for line in original:
        key = line.split("=", 1)[0].strip() if "=" in line else ""
        if key in managed or key.startswith(PREFIX):
            continue
        kept.append(line)
    content = "\n".join([*kept, *[f"{key}={value}" for key, value in managed.items()]]) + "\n"
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(content, encoding="utf-8")
    os.chmod(temporary, 0o600)
    temporary.replace(path)
    os.chmod(path, 0o600)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("env_path", type=Path)
    parser.add_argument("--window-id", required=True)
    parser.add_argument("--disable", action="store_true")
    parser.add_argument("--kill-switch", action="store_true")
    args = parser.parse_args()
    update_runtime_env(
        args.env_path,
        enabled=not args.disable,
        window_id=args.window_id,
        kill_switch=args.kill_switch,
    )
    print(f"updated {args.env_path} (enabled={not args.disable}, kill_switch={args.kill_switch})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
