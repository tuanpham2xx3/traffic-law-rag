"""RF12.0 conversation context safety/readiness gate."""

from __future__ import annotations

import argparse
import inspect
import json
import sys
from pathlib import Path
from typing import Any

from traffic_rag.conversation import (
    build_context_fingerprint,
    build_conversation_state,
    guard_context_answer,
    guard_direct_intake_placement,
    resolve_followup,
)
from traffic_rag.conversation.validator import contains_forbidden_plaintext
from traffic_rag.runtime import ProductionRuntime


DEFAULT_OUT_DIR = Path("data/laws/eval/rf12_0/conversation_context")
DECISION_READY = "rf12_0_context_ready"
DECISION_READY_LIMITED = "rf12_0_context_ready_limited"
DECISION_BLOCKED = "rf12_0_context_blocked"


FORBIDDEN_TEXT = (
    "Diem b khoan 1 Dieu 32 quy dinh gi?",
    "Assistant legal answer plaintext",
    "Vay khoan do con hieu luc khong?",
    "cam on",
    "memory plaintext",
)


def _json_write(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _jsonl_write(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def _cache_hook_detected() -> bool:
    try:
        source = inspect.getsource(ProductionRuntime._cache_identity)
    except OSError:
        return False
    return "conversation_context_fingerprint" in source and "build_context_fingerprint_from_messages" in source


def build_report(*, out_dir: Path, production_like: bool = False) -> dict[str, Any]:
    chunk_a = "ND-168-2024::dieu_32::khoan_1::diem_b::0004"
    chunk_b = "ND-168-2024::dieu_6::khoan_5::diem_b::0002"
    rows_a = [
        {
            "role": "user",
            "content": "Diem b khoan 1 Dieu 32 quy dinh gi?",
            "sequence_number": 1,
            "message_id": "user-a-1",
            "status": "submitted",
        },
        {
            "role": "assistant",
            "content": "Assistant legal answer plaintext",
            "sequence_number": 2,
            "message_id": "assistant-a-1",
            "status": "completed",
            "source_verdict": "passed",
            "citation_ids": [chunk_a],
        },
        {
            "role": "user",
            "content": "cam on",
            "sequence_number": 3,
            "message_id": "user-a-2",
            "status": "submitted",
        },
    ]
    state_a = build_conversation_state(user_id="user-a", conversation_id="conversation-a", rows=rows_a)
    state_b = build_conversation_state(user_id="user-b", conversation_id="conversation-b", rows=[])
    followup_a = resolve_followup("Vay khoan do con hieu luc khong?", state_a)
    followup_b = resolve_followup("Vay khoan do con hieu luc khong?", state_b)
    smalltalk_resolution = resolve_followup("cam on", state_a)
    placement = guard_direct_intake_placement(route="smalltalk", resolver_ran=smalltalk_resolution.is_followup)
    context_guard = guard_context_answer(
        resolution=followup_a,
        source_verdict="passed",
        citations=[chunk_a],
        used_assistant_text_as_evidence=False,
        citation_audit_ran=True,
    )
    blocked_guard = guard_context_answer(
        resolution=followup_a,
        source_verdict="not_required",
        citations=[],
        used_assistant_text_as_evidence=False,
        citation_audit_ran=False,
    )
    fp_a = build_context_fingerprint(
        conversation_id="conversation-a",
        resolved_legal_units=followup_a.seed.legal_unit_ids if followup_a.seed else (),
        seed_chunk_ids=followup_a.seed.seed_chunk_ids if followup_a.seed else (),
    )
    fp_b = build_context_fingerprint(
        conversation_id="conversation-b",
        resolved_legal_units=["ND-168-2024::dieu_6::khoan_5::diem_b"],
        seed_chunk_ids=[chunk_b],
    )
    cache_hook = _cache_hook_detected()

    inventory = {
        "existing_backend_sources": [
            "traffic_rag/api/app.py",
            "traffic_rag/repositories/chat_history.py",
            "traffic_rag/repositories/conversation_memory.py",
            "traffic_rag/runtime/conversation_memory.py",
        ],
        "production_like_persistent_history": production_like,
        "cache_hook_detected": cache_hook,
        "parallel_store_created": False,
    }
    followup_rows = [
        {
            "case_id": "same_conversation_followup",
            "message_sha256": state_a.turns[0].safe_artifact()["content_sha256"],
            "resolution": followup_a.safe_artifact(),
        },
        {
            "case_id": "cross_conversation_followup",
            "resolution": followup_b.safe_artifact(),
        },
        {
            "case_id": "smalltalk_skip",
            "resolution": smalltalk_resolution.safe_artifact(),
        },
    ]
    leakage_report = {
        "cross_conversation_uses_foreign_seed": bool(followup_b.seed),
        "conversation_a_seed_chunk_ids": list(followup_a.seed.seed_chunk_ids if followup_a.seed else ()),
        "conversation_b_seed_chunk_ids": list(followup_b.seed.seed_chunk_ids if followup_b.seed else ()),
    }
    cache_report = {
        "cache_hook_detected": cache_hook,
        "different_contexts_different_fingerprints": fp_a != fp_b,
        "fingerprints": {
            "conversation_a": fp_a,
            "conversation_b": fp_b,
        },
    }
    clarification_report = {
        "missing_context_needs_clarification": followup_b.needs_clarification,
        "missing_context_reason": followup_b.reason,
    }
    missing_requirements = []
    if not production_like:
        missing_requirements.append("production_like_persistent_history_not_exercised")
    if not cache_hook:
        missing_requirements.append("real_cache_context_fingerprint_hook_not_detected")

    checks = {
        "same_conversation_followup_resolves": followup_a.resolved,
        "smalltalk_skips_resolver": not smalltalk_resolution.is_followup and placement.passed,
        "cross_conversation_needs_clarification": followup_b.needs_clarification and followup_b.seed is None,
        "legal_followup_not_required_blocked": not blocked_guard.passed and blocked_guard.code == "legal_followup_not_required",
        "context_guard_passes_verified_chunk_answer": context_guard.passed,
        "cache_fingerprint_changes_by_context": fp_a != fp_b,
        "cache_hook_detected": cache_hook,
        "artifacts_are_plaintext_safe": True,
    }
    artifact_preview = {
        "inventory": inventory,
        "followup_rows": followup_rows,
        "leakage_report": leakage_report,
        "cache_report": cache_report,
        "clarification_report": clarification_report,
        "missing_requirements": missing_requirements,
    }
    checks["artifacts_are_plaintext_safe"] = not contains_forbidden_plaintext(artifact_preview, FORBIDDEN_TEXT)
    blockers = [name for name, passed in checks.items() if not passed and name not in {"cache_hook_detected"}]
    if blockers:
        decision = DECISION_BLOCKED
    elif production_like and cache_hook:
        decision = DECISION_READY
    else:
        decision = DECISION_READY_LIMITED
    report = {
        "campaign": "RF12.0",
        "decision": decision,
        "checks": checks,
        "blocked_reasons": blockers,
        "limited_reasons": missing_requirements if decision == DECISION_READY_LIMITED else [],
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    _json_write(out_dir / "context_inventory.json", inventory)
    _json_write(out_dir / "context_gate_report.json", report)
    _jsonl_write(out_dir / "followup_resolution_cases.jsonl", followup_rows)
    _json_write(out_dir / "leakage_report.json", leakage_report)
    _json_write(out_dir / "cache_safety_report.json", cache_report)
    _json_write(out_dir / "clarification_state_report.json", clarification_report)
    _json_write(out_dir / "missing_requirements.json", {"missing_requirements": missing_requirements})
    (out_dir / "context_gate.md").write_text(
        "\n".join(
            [
                "# RF12.0 Conversation Context Gate",
                "",
                f"Decision: `{decision}`",
                "",
                "Checks:",
                *[f"- {name}: {passed}" for name, passed in checks.items()],
                "",
                "Limited reasons:",
                *[f"- {item}" for item in missing_requirements],
                "",
            ]
        ),
        encoding="utf-8",
    )
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--production-like", action="store_true")
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = build_report(out_dir=args.out_dir, production_like=args.production_like)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
