"""RF11.3 runtime integration adapter gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from traffic_rag.legal_evidence.runtime_adapter import guard_answer, rf11_cache_fingerprint


DEFAULT_OUT_DIR = Path("data/laws/eval/rf11/rf11_3_runtime_integration")
DECISION_PASS = "rf11_3_runtime_integration_pass"
DECISION_BLOCKED = "rf11_3_runtime_integration_blocked"


def build_report(*, out_dir: Path) -> dict:
    disabled = guard_answer(
        enabled=False,
        query="Điểm b khoản 1 Điều 32 quy định gì?",
        retrieved_chunk_ids=[],
        answer="raw answer",
        citations=["BAD"],
    )
    blocked_after_retry = guard_answer(
        enabled=True,
        query="Điểm b khoản 1 Điều 32 quy định gì?",
        retrieved_chunk_ids=[],
        answer="raw answer",
        citations=["BAD"],
        attempts=1,
    )
    cache_changed = rf11_cache_fingerprint("base", "abc") != "base"
    checks = {
        "disabled_preserves_answer": disabled["answer"] == "raw answer" and disabled["citations"] == ["BAD"],
        "enabled_fails_closed_after_retry": blocked_after_retry["repair_action"] == "fail_closed",
        "cache_fingerprint_changes": cache_changed,
    }
    decision = DECISION_PASS if all(checks.values()) else DECISION_BLOCKED
    report = {"campaign": "RF11.3", "decision": decision, "checks": checks}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "rf11_3_runtime_integration_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = build_report(out_dir=args.out_dir)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())

