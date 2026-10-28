"""CLI for the balanced legal reranker dataset execution harness."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from tools.ops.stage_harness import (  # noqa: E402
    HarnessBusy,
    HarnessConfigError,
    HarnessError,
    PipelineHarness,
    load_registry,
)


DEFAULT_REGISTRY = Path("tools/ops/balanced_dataset_pipeline_v3.json")


def _exit_code(status: str, *, informational: bool = False) -> int:
    if informational or status.startswith("PASS_") or status == "PAUSED_MAX_STAGES":
        return 0
    if status in {"STOP_CONFIG_CHANGED", "STOP_SOURCE_INTEGRITY", "STOP_ARTIFACT_INTEGRITY", "STOP_CONFIG_INVALID"}:
        return 3
    return 2


def _print(payload: dict, as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(payload.get("status", "UNKNOWN"))
        if payload.get("next_stage"):
            print(f"next_stage={payload['next_stage']}")
        for error in payload.get("errors", payload.get("preflight_errors", [])):
            print(error)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("validate", "status", "run", "resume"))
    parser.add_argument("--root", type=Path, default=REPOSITORY_ROOT)
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--max-stages", type=int)
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = args.root.resolve()
    registry_path = args.registry if args.registry.is_absolute() else root / args.registry
    try:
        harness = PipelineHarness(load_registry(registry_path, root=root))
        if args.action == "validate":
            result = harness.validate()
            payload = {
                "pipeline_id": harness.registry.pipeline_id,
                "edition": harness.registry.edition,
                "status": result.status,
                "errors": list(result.errors),
                "stage_order": list(result.stage_order),
                "ledger": harness.registry.ledger,
            }
            code = _exit_code(result.status)
        elif args.action == "status":
            payload = harness.status()
            code = _exit_code(str(payload["status"]), informational=True)
        else:
            result = harness.run(resume=args.action == "resume", max_stages=args.max_stages)
            payload = {
                "pipeline_id": harness.registry.pipeline_id,
                "edition": harness.registry.edition,
                "status": result.status,
                "next_stage": result.next_stage,
                "ledger": str(result.ledger_path.relative_to(root)),
            }
            code = _exit_code(result.status)
    except HarnessBusy as exc:
        payload, code = {"status": "STOP_NOT_MET_PIPELINE_LOCKED", "errors": [str(exc)]}, 2
    except (HarnessConfigError, HarnessError) as exc:
        payload, code = {"status": "STOP_CONFIG_INVALID", "errors": [str(exc)]}, 3
    _print(payload, args.json)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
