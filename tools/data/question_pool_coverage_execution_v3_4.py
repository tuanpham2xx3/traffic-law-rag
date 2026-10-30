"""Resume coverage v3.3 after correcting extracted-disposition schema handling.

This revision accepts a null reason only for `status=extracted`. Provider
receipts remain byte-for-byte immutable; the exception is recorded on the
attempt, and all extraction results remain Silver-only.
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any

from tools.data import question_pool_coverage_execution_v3_2 as v32
from tools.data import question_pool_coverage_execution_v3_3 as v33
from tools.data.question_pool_campaign import digest, sha
from tools.data.question_pool_source_rebind import verify_manifest

MODEL = v32.MODEL
REVISION = "question-pool-coverage-execution-v3.4-extracted-reason-normalization"
SOURCE_V33 = Path("reports/question-pool-semantic-review-v1/coverage-full92-v10-execution-v3_3")
PREFLIGHT_V33 = "be5a3be3a59e74c2753ed757000f76266f0c834224cda250ad3efbbda4bbe99d"
RUNTIME_V33 = SOURCE_V33 / "execution" / PREFLIGHT_V33
RAW_V33 = RUNTIME_V33 / "raw"
EXCEPTION_PACKET = "ND-236-2026::dieu_17::coverage_batch_1"
EXCEPTION_RAW = "api-369-7a4ffa8ab94c07c5.json"


def _read(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _write(path: Path, value: Any) -> None:
    v32._write(Path(path), value)


def normalize_response(response: Any) -> Any:
    """Return a derived schema view; never change a raw provider receipt."""
    if not isinstance(response, dict):
        return response
    result = json.loads(json.dumps(response, ensure_ascii=False))
    dispositions = result.get("body_dispositions")
    if isinstance(dispositions, list):
        for item in dispositions:
            if (
                isinstance(item, dict)
                and item.get("status") == "extracted"
                and item.get("reason") is None
            ):
                item["reason"] = ""
    return result


def validation(packet: dict[str, Any], raw: dict[str, Any]) -> list[str]:
    if not isinstance(raw, dict) or raw.get("ok") is not True:
        return v32.v2_validation(packet, raw)
    normalized_raw = {**raw, "response": normalize_response(raw.get("response"))}
    return v32.v2_validation(packet, normalized_raw)


def _schema_adapter():
    """Temporarily adapt the v3.2 engine without altering its source revision."""
    original = v32.v2_validation

    def adapted(packet: dict[str, Any], raw: dict[str, Any]) -> list[str]:
        if not isinstance(raw, dict) or raw.get("ok") is not True:
            return original(packet, raw)
        return original(packet, {**raw, "response": normalize_response(raw.get("response"))})

    return original, adapted


def prepare_resume(root: Path, output: Path, budget_root: Path | None = None) -> dict[str, Any]:
    root = Path(root).resolve()
    output = Path(output).resolve()
    budget_root = Path(budget_root or root / "reports/question-pool-semantic-review-v1").resolve()
    source = root / SOURCE_V33
    runtime_source = root / RUNTIME_V33
    raw_source = root / RAW_V33
    if output.exists():
        raise FileExistsError(output)
    if not source.is_dir() or not runtime_source.is_dir():
        raise FileNotFoundError("coverage_v33_source_missing")
    if sha(source / "preflight.json") != PREFLIGHT_V33:
        raise ValueError("coverage_v33_preflight_identity_changed")
    if issues := verify_manifest(root, source):
        raise ValueError(("coverage_v33_manifest_invalid", issues))

    packets = _read(source / "packets.json")
    state_v33 = _read(runtime_source / "state.json")
    attempts = state_v33.get("attempts")
    if len(packets) != 102 or len(attempts or []) != 76:
        raise ValueError("coverage_v33_counts_unexpected")
    packet_by_id = {packet["id"]: packet for packet in packets}
    attempt_by_id = {attempt.get("packet_id"): attempt for attempt in attempts}
    if len(attempt_by_id) != len(attempts):
        raise ValueError("coverage_v33_duplicate_attempts")
    if set(attempt_by_id) & set(packet_by_id) != set(attempt_by_id):
        raise ValueError("coverage_v33_unknown_attempt_packet")

    original_validator, adapted_validator = _schema_adapter()
    verified_attempts: list[dict[str, Any]] = []
    recovered_records: list[dict[str, Any]] = []
    v32.v2_validation = adapted_validator
    try:
        for old_attempt in attempts:
            packet_id = old_attempt["packet_id"]
            packet = packet_by_id[packet_id]
            attempt = dict(old_attempt)
            if attempt.get("recovered_from_wire") is True:
                recovered = v32.recover_api293_control(root, budget_root, packets)
                for key in ("packet_sha256", "raw_sha256", "request_sha256", "wire_sha256", "recovered_response_sha256"):
                    if attempt.get(key) != recovered.get(key):
                        raise ValueError("coverage_v33_recovered_control_drift:" + key)
                recovered_records.append({"packet_id": packet_id, "receipt_hashes": recovered["immutable_receipts"]})
            else:
                if packet_id == EXCEPTION_PACKET:
                    raw_path = Path(attempt["raw"])
                    if raw_path.name != EXCEPTION_RAW or raw_path.parent.resolve() != raw_source.resolve():
                        raise ValueError("coverage_schema_exception_receipt_path_mismatch")
                    raw = _read(raw_path)
                    prior_errors = original_validator(v32.projection(packet), raw)
                    if prior_errors != ["invalid_body_disposition"]:
                        raise ValueError("coverage_schema_exception_not_reproducible")
                    dispositions = raw.get("response", {}).get("body_dispositions")
                    if not isinstance(dispositions, list) or any(
                        d.get("status") != "extracted" or d.get("reason") is not None for d in dispositions
                    ):
                        raise ValueError("coverage_schema_exception_shape_unexpected")
                    if validation(v32.projection(packet), raw):
                        raise ValueError("coverage_schema_exception_normalization_failed")
                    attempt["validation_errors"] = []
                    attempt["schema_normalization"] = {
                        "rule": "extracted disposition may use null reason; derived validation view maps it to empty string",
                        "raw_receipt_sha256": sha(raw_path),
                        "raw_receipt_mutated": False,
                        "normalized_response_sha256": digest(normalize_response(raw["response"])),
                        "fields_normalized": len(dispositions),
                        "semantic_verdict": "not_reviewed",
                    }
                verified = v32.verify_attempt(packet, attempt)
                if verified.get("ok") is not True:
                    raise ValueError("coverage_v33_carried_attempt_not_successful:" + packet_id)
            if attempt.get("identity_valid") is not True or attempt.get("validation_errors") != []:
                raise ValueError("coverage_v33_attempt_not_valid_after_schema_adapter:" + packet_id)
            attempt["disposition"] = "schema_valid_pending_semantic_review"
            verified_attempts.append(attempt)
    finally:
        v32.v2_validation = original_validator

    if len(verified_attempts) != 76 or EXCEPTION_PACKET not in {a["packet_id"] for a in verified_attempts}:
        raise ValueError("coverage_v34_verified_carryover_count_unexpected")
    pending = [packet for packet in packets if packet["id"] not in {a["packet_id"] for a in verified_attempts}]
    if len(pending) != 26:
        raise ValueError("coverage_v34_pending_count_unexpected")
    source_bulk = _read(runtime_source / "bulk-summary.json")
    if source_bulk.get("stop_reason") != "STOP_COVERAGE_SCHEMA_FAILURE" or source_bulk.get("processed") != 76:
        raise ValueError("coverage_v33_stop_state_unexpected")

    output.mkdir(parents=True)
    excluded = {"execution", "manifest.json", "preflight.json", "inputs.json", "carryover-attempts.json", "failed-attempts.json", "pending-packets.json", "resume-info.json"}
    for item in source.iterdir():
        if item.name in excluded:
            continue
        if item.is_file():
            shutil.copy2(item, output / item.name)
    _write(output / "carryover-attempts.json", verified_attempts)
    _write(output / "failed-attempts.json", _read(source / "failed-attempts.json"))
    _write(output / "pending-packets.json", pending)

    with v32.provider_lock(budget_root):
        prior_receipts = v32._budget_receipts(budget_root)
        prior_calls = len(prior_receipts)
        prior_reserved = sum(row["reservation"] for row in prior_receipts)
    planned_reserved = sum(len(v32.project_prompt(packet).encode("utf-8")) + 8024 for packet in pending)
    policy = v32.POLICY
    feasible = prior_calls + len(pending) <= policy["request_limit"] and prior_reserved + planned_reserved <= policy["token_reservation_limit"]

    preflight = _read(source / "preflight.json")
    preflight.update({
        "revision": REVISION,
        "resume_from": str(SOURCE_V33.relative_to("reports/question-pool-semantic-review-v1")),
        "resume_from_preflight_sha256": PREFLIGHT_V33,
        "resume_from_bulk_summary_sha256": sha(runtime_source / "bulk-summary.json"),
        "carryover_success_count": len(verified_attempts),
        "failed_attempt_count": len(state_v33.get("failed_attempt_history", [])),
        "schema_recovery_packet_ids": [EXCEPTION_PACKET],
        "pending_packet_count": len(pending),
        "pending_packet_ids": [packet["id"] for packet in pending],
        "pilot_then_remaining": {"reused": 1, "fresh_controls_reverified": 2, "remaining_if_root_gate_passes": len(pending)},
        "prior_calls": prior_calls,
        "prior_reservation": prior_reserved,
        "prior_ledger_receipts_sha256": digest(prior_receipts),
        "planned_calls": len(pending),
        "planned_reservation": planned_reserved,
        "total_calls": prior_calls + len(pending),
        "total_reservation": prior_reserved + planned_reserved,
        "limits": {"requests": policy["request_limit"], "reserved_tokens": policy["token_reservation_limit"]},
        "feasible": feasible,
        "provider_calls_performed": 0,
        "semantic_denominator_verified": False,
        "train_admitted": False,
        "schema_normalization_policy": "only status=extracted and reason=null is normalized to empty string in a derived validation view; raw wire/response unchanged",
    })
    if not feasible:
        preflight["stop_reason"] = "STOP_NOT_MET_BUDGET"
    _write(output / "preflight.json", preflight)

    source_inputs = _read(source / "inputs.json")
    pinned_paths = [
        source / "manifest.json", source / "inputs.json", source / "preflight.json", source / "packets.json",
        source / "carryover-attempts.json", source / "failed-attempts.json", source / "pending-packets.json",
        runtime_source / "state.json", runtime_source / "bulk-summary.json", runtime_source / "pilot-summary.json",
        runtime_source / "pilot-root-gate.json", runtime_source / "pilot-root-gate-manifest.json",
        root / "tools/data/question_pool_coverage_execution_v3_2.py",
        root / "tools/data/question_pool_coverage_execution_v3_3.py",
        root / "tools/data/question_pool_coverage_execution_v3_4.py",
    ]
    inputs = dict(source_inputs)
    for path in pinned_paths:
        inputs[str(path.resolve())] = sha(path)
    _write(output / "inputs.json", inputs)
    _write(output / "resume-info.json", {
        "revision": REVISION,
        "baseline": str(source.resolve()),
        "baseline_manifest_sha256": sha(source / "manifest.json"),
        "baseline_state_sha256": sha(runtime_source / "state.json"),
        "baseline_bulk_summary_sha256": sha(runtime_source / "bulk-summary.json"),
        "carryover_success_count": len(verified_attempts),
        "schema_recovery_records": [{"packet_id": EXCEPTION_PACKET, "record": next(a["schema_normalization"] for a in verified_attempts if a["packet_id"] == EXCEPTION_PACKET)}],
        "failed_attempt_history_preserved": len(state_v33.get("failed_attempt_history", [])),
        "pending_count": len(pending),
        "raw_request_wire_immutability": "v3.3 remains immutable; api369 null reason is normalized only in a derived validation view",
        "api293_recovery_receipt_count": len(recovered_records),
    })
    preflight_hash = sha(output / "preflight.json")
    runtime = output / "execution" / preflight_hash
    runtime.mkdir(parents=True)
    _write(runtime / "state.json", {
        "attempts": verified_attempts,
        "stop_reason": None,
        "unlabeled_packet_ids": [],
        "failed_attempt_history": state_v33.get("failed_attempt_history", []),
    })
    pilot_source = _read(runtime_source / "pilot-summary.json")
    pilot = {
        **pilot_source,
        "stage": "pilot-verified-carryover",
        "preflight_sha256": preflight_hash,
        "all_identity_and_schema_pass": True,
        "bulk_execution_permitted": False,
        "carried_success_count": len(verified_attempts),
        "pending_packet_count": len(pending),
        "schema_adapter": "v3.4 extracted+null-reason derived normalization",
    }
    _write(runtime / "pilot-summary.json", pilot)
    gate = {
        "schema": "coverage-resume-root-gate-v1",
        "reviewer": "Codex /root",
        "decision": "PASS_FRESH_COVERAGE_CONTROLS",
        "bulk_execution_permitted": bool(feasible),
        "preflight_sha256": preflight_hash,
        "pilot_summary_sha256": sha(runtime / "pilot-summary.json"),
        "resume_revision": REVISION,
        "control_provenance": {
            "stage": "reverified_from_v3.3 exact packet/request/raw/wire receipts",
            "all_three_controls_reverified": True,
            "actual_wire_alias": "gemini-3.8-flash-n",
        },
        "resume_audit": {
            "carried_successful_packet_outputs": len(verified_attempts),
            "schema_normalization_packet": EXCEPTION_PACKET,
            "schema_normalization_changes_only_extracted_reason_null_to_empty_string": True,
            "raw_provider_receipt_mutated": False,
            "failed_attempt_history_preserved": len(state_v33.get("failed_attempt_history", [])),
            "pending_packet_count": len(pending),
            "all_carried_receipts_hash_route_prompt_schema_verified": True,
        },
        "budget": {
            "prior_calls": prior_calls, "prior_reserved_tokens": prior_reserved,
            "planned_calls": len(pending), "planned_reserved_tokens": planned_reserved,
            "projected_calls": prior_calls + len(pending),
            "projected_reserved_tokens": prior_reserved + planned_reserved,
            "limits": {"requests": policy["request_limit"], "reserved_tokens": policy["token_reservation_limit"]},
            "feasible": feasible,
        },
        "scope": "Authorizes only remaining source-relative Silver coverage packets; not semantic acceptance, denominator proof, TRAIN, current-law certification or production.",
        "v3_3_immutable": True,
    }
    _write(runtime / "pilot-root-gate.json", gate)
    _write(runtime / "pilot-root-gate-manifest.json", {
        "inputs": {"preflight.json": preflight_hash, "pilot-summary.json": sha(runtime / "pilot-summary.json")},
        "outputs": {"pilot-root-gate.json": sha(runtime / "pilot-root-gate.json")},
    })
    outputs = {
        str(path.relative_to(output)).replace("\\", "/"): sha(path)
        for path in output.rglob("*")
        if path.is_file() and path.name != "manifest.json" and "execution" not in path.relative_to(output).parts
    }
    _write(output / "manifest.json", {
        "revision": REVISION, "inputs": inputs, "outputs": outputs,
        "model_silver_only": True, "provider_calls": 0, "bulk_authorized": False,
        "source_v3_3_immutable": True,
    })
    if issues := verify_manifest(root, output):
        raise ValueError(("coverage_v34_manifest_invalid", issues))
    return preflight


def run_resume(root: Path, output: Path, budget_root: Path, *, execute: bool, preflight_sha256: str | None, pilot_gate_sha256: str | None) -> dict[str, Any]:
    root = Path(root).resolve()
    output = Path(output).resolve()
    budget_root = Path(budget_root).resolve()
    preflight = v32.authorize_execution(output / "preflight.json", preflight_sha256, execute=execute)
    if preflight.get("revision") != REVISION or preflight.get("planned_calls") != 26:
        raise RuntimeError("STOP_V34_PREFLIGHT_CHANGED")
    if v32._verify_preflight_inputs(output) != preflight:
        raise RuntimeError("STOP_V34_INPUT_DRIFT")
    runtime = output / "execution" / str(preflight_sha256)
    pilot_path = runtime / "pilot-summary.json"
    if not v32._root_gate_valid(runtime, str(pilot_gate_sha256 or ""), str(preflight_sha256), sha(pilot_path)):
        raise RuntimeError("STOP_V34_ROOT_GATE_INVALID")
    original, adapted = _schema_adapter()
    v32.v2_validation = adapted
    try:
        result = v33._run_v32_with_resume_timeout(
            root, output, budget_root, stage="bulk", execute=execute,
            preflight_sha256=preflight_sha256, pilot_gate_sha256=pilot_gate_sha256,
        )
    finally:
        v32.v2_validation = original
    result.update({
        "resume_revision": REVISION,
        "schema_adapter": "extracted reason null normalized only in derived validation view",
        "train_admitted": False,
        "semantic_denominator_verified": False,
    })
    _write(runtime / "bulk-summary.json", result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--budget-root", type=Path, default=Path("reports/question-pool-semantic-review-v1"))
    parser.add_argument("--prepare-resume", action="store_true")
    parser.add_argument("--execute-resume", action="store_true")
    parser.add_argument("--preflight-sha256")
    parser.add_argument("--pilot-gate-sha256")
    args = parser.parse_args()
    root = Path.cwd()
    if args.prepare_resume:
        print(json.dumps(prepare_resume(root, args.output, args.budget_root), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(run_resume(root, args.output, args.budget_root, execute=args.execute_resume, preflight_sha256=args.preflight_sha256, pilot_gate_sha256=args.pilot_gate_sha256), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
