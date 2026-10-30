"""Resume a v3.2 coverage wave after one client-side upstream timeout.

This revision never edits v3.2. It carries forward only attempts whose exact
packet, request, raw response, wire response, identity and schema reconstruct;
one timeout with no wire response is retained as failed history and retried as
one of the 49 outstanding packets. The timeout is bounded at 300 seconds and
each new packet is attempted once before the circuit breaker stops the wave.
All labels remain Silver-only.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from tools.data import question_pool_coverage_execution_v3_2 as v32
from tools.data.question_pool_campaign import digest, rows, sha
from tools.data.question_pool_source_rebind import verify_manifest

MODEL = v32.MODEL
APPROVED_RESPONSE_MODELS = v32.APPROVED_RESPONSE_MODELS
PILOT_IDS = v32.PILOT_IDS
REQUEST_TIMEOUT_SECONDS = 300
REVISION = "question-pool-coverage-execution-v3.3-timeout-resume"
BASELINE_NAME = "coverage-full92-v9-execution-v3_2"
RETRYABLE_PROVIDER_ERROR = "TimeoutError"


def _read(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _write(path: Path, value: Any) -> None:
    v32._write(Path(path), value)


def _hash_path(path: Path) -> str:
    return sha(Path(path))


def partition_resume_attempts(
    packets: list[dict[str, Any]], attempts: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Partition v3.2 attempt records into verified-looking, one timeout and pending.

    This is a conservative structural partition; callers must verify each
    carried response against immutable receipts before reuse.
    """
    packet_by_id = {packet.get("id"): packet for packet in packets}
    if len(packet_by_id) != len(packets) or None in packet_by_id:
        raise ValueError("resume_packet_ids_not_unique")
    seen: set[str] = set()
    carried: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []
    for attempt in attempts:
        packet_id = attempt.get("packet_id")
        if packet_id not in packet_by_id:
            raise ValueError("resume_attempt_packet_unknown")
        if packet_id in seen:
            raise ValueError("resume_duplicate_packet_attempt")
        seen.add(packet_id)
        errors = attempt.get("validation_errors")
        if attempt.get("identity_valid") is True and errors == []:
            carried.append(attempt)
            continue
        if _is_retryable_timeout_attempt(attempt):
            failed.append(attempt)
            continue
        raise ValueError("resume_failure_not_retryable:" + str(packet_id))
    if len(failed) != 1:
        raise ValueError("resume_expected_exactly_one_timeout")
    carried_ids = {attempt["packet_id"] for attempt in carried}
    pending = [packet for packet in packets if packet["id"] not in carried_ids]
    if len(pending) != len(failed) + len(packets) - len(seen):
        raise ValueError("resume_pending_partition_inconsistent")
    return carried, failed, pending


def _is_retryable_timeout_attempt(attempt: dict[str, Any]) -> bool:
    return (
        attempt.get("identity_valid") is None
        and attempt.get("identity_status") == "unverified"
        and attempt.get("provider_error") == RETRYABLE_PROVIDER_ERROR
        and attempt.get("validation_errors") == ["provider_identity_unverified:TimeoutError"]
        and attempt.get("wire_sha256") is None
    )


def _attempt_for_packet(attempt: dict[str, Any], packet_by_id: dict[str, dict[str, Any]]) -> dict[str, Any]:
    packet_id = attempt.get("packet_id")
    if packet_id not in packet_by_id:
        raise ValueError("resume_attempt_packet_unknown")
    if attempt.get("packet_sha256") != digest(packet_by_id[packet_id]):
        raise ValueError("resume_attempt_packet_hash_mismatch:" + str(packet_id))
    return packet_by_id[packet_id]


def _verify_failed_timeout(attempt: dict[str, Any], packet: dict[str, Any]) -> dict[str, Any]:
    raw_path = Path(attempt["raw"])
    request_path = Path(attempt["request"])
    wire_path = Path(attempt["wire"])
    if not raw_path.is_file() or not request_path.is_file():
        raise ValueError("resume_timeout_receipt_missing")
    if wire_path.exists():
        raise ValueError("resume_timeout_unexpected_wire_exists")
    if _hash_path(raw_path) != attempt.get("raw_sha256"):
        raise ValueError("resume_timeout_raw_hash_mismatch")
    if _hash_path(request_path) != attempt.get("request_sha256"):
        raise ValueError("resume_timeout_request_hash_mismatch")
    raw = _read(raw_path)
    request = _read(request_path)
    if raw.get("ok") is not False or raw.get("error") != RETRYABLE_PROVIDER_ERROR:
        raise ValueError("resume_timeout_signature_mismatch")
    if request.get("model") != MODEL or request.get("prompt") != v32.project_prompt(packet):
        raise ValueError("resume_timeout_prompt_or_model_mismatch")
    expected_prompt_hash = v32._hash_text(v32.project_prompt(packet))
    if request.get("prompt_sha256") != expected_prompt_hash or attempt.get("prompt_sha256") != expected_prompt_hash:
        raise ValueError("resume_timeout_prompt_hash_mismatch")
    return {"raw_sha256": _hash_path(raw_path), "request_sha256": _hash_path(request_path), "wire_absent": True}


def _verify_baseline(root: Path, budget_root: Path) -> tuple[Path, Path, dict[str, Any], dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    baseline = budget_root / BASELINE_NAME
    if not baseline.is_dir():
        raise FileNotFoundError("coverage_v32_baseline_missing")
    if issues := verify_manifest(root, baseline):
        raise ValueError(("coverage_v32_manifest_invalid", issues))
    v32._verify_preflight_inputs(baseline)
    baseline_pf_path = baseline / "preflight.json"
    baseline_hash = sha(baseline_pf_path)
    if baseline_hash != "c6674f9a0c7eab99332389b98de78d4e82bcdafa20d70fc4412d693cc7074633":
        raise ValueError("coverage_v32_preflight_identity_changed")
    runtime = baseline / "execution" / baseline_hash
    state = _read(runtime / "state.json")
    pilot_summary_path = runtime / "pilot-summary.json"
    pilot_summary = _read(pilot_summary_path)
    bulk_summary_path = runtime / "bulk-summary.json"
    bulk_summary = _read(bulk_summary_path)
    gate_path = runtime / "pilot-root-gate.json"
    if not gate_path.is_file() or not v32._root_gate_valid(
        runtime,
        sha(gate_path),
        baseline_hash,
        sha(pilot_summary_path),
    ):
        raise ValueError("coverage_v32_root_gate_invalid")
    if (
        state.get("stop_reason") != "STOP_REQUEST_OR_IDENTITY_UNVERIFIED"
        or bulk_summary.get("stop_reason") != "STOP_REQUEST_OR_IDENTITY_UNVERIFIED"
        or bulk_summary.get("processed") != 54
        or bulk_summary.get("packets_total") != 102
        or bulk_summary.get("bulk_execution_permitted") is not False
    ):
        raise ValueError("coverage_v32_stop_state_unexpected")
    packets = _read(baseline / "packets.json")
    return baseline, runtime, state, pilot_summary, bulk_summary, packets


def prepare_resume(root: Path, output: Path, budget_root: Path) -> dict[str, Any]:
    root = Path(root).resolve()
    output = Path(output).resolve()
    budget_root = Path(budget_root).resolve()
    if output.exists():
        raise FileExistsError(output)

    baseline, baseline_runtime, state, old_pilot, old_bulk, baseline_packets = _verify_baseline(root, budget_root)

    # Start from the canonical v3.2 source build, then derive a new output
    # revision before any external request is allowed.
    draft_preflight = v32.prepare(root, output, budget_root)
    packets = _read(output / "packets.json")
    if packets != baseline_packets or draft_preflight.get("packets") != 102:
        raise ValueError("coverage_resume_packet_lineage_drift")

    attempts = state.get("attempts")
    if not isinstance(attempts, list):
        raise ValueError("coverage_v32_state_attempts_invalid")
    carried, failed, pending = partition_resume_attempts(packets, attempts)
    if len(attempts) != 54 or len(carried) != 53 or len(failed) != 1 or len(pending) != 49:
        raise ValueError("coverage_v32_resume_counts_unexpected")

    packet_by_id = {packet["id"]: packet for packet in packets}
    recovered = _read(output / "recovered-control-api293.json")
    recovery_live = v32.recover_api293_control(root, budget_root, packets)
    if recovered != recovery_live:
        raise ValueError("coverage_v32_recovered_control_changed")
    verified_carryover: list[dict[str, Any]] = []
    verified_receipts: list[dict[str, Any]] = []
    for attempt in carried:
        packet = _attempt_for_packet(attempt, packet_by_id)
        if attempt.get("recovered_from_wire") is True:
            if attempt.get("packet_id") != recovery_live["packet_id"]:
                raise ValueError("coverage_v32_recovered_packet_mismatch")
            if (
                attempt.get("raw_sha256") != recovery_live["raw_sha256"]
                or attempt.get("request_sha256") != recovery_live["request_sha256"]
                or attempt.get("wire_sha256") != recovery_live["wire_sha256"]
                or attempt.get("recovered_response_sha256") != recovery_live["recovered_response_sha256"]
            ):
                raise ValueError("coverage_v32_recovered_receipt_mismatch")
            raw_ref = recovery_live["immutable_receipts"]
            verified_receipts.append({"packet_id": packet["id"], "recovered_from_wire": True, "receipt_hashes": raw_ref})
        else:
            response = v32.verify_attempt(packet, attempt)
            if response.get("ok") is not True:
                raise ValueError("coverage_v32_carried_response_not_successful:" + packet["id"])
            verified_receipts.append(
                {
                    "packet_id": packet["id"],
                    "recovered_from_wire": False,
                    "raw": attempt["raw"],
                    "request": attempt["request"],
                    "wire": attempt["wire"],
                    "raw_sha256": attempt["raw_sha256"],
                    "request_sha256": attempt["request_sha256"],
                    "wire_sha256": attempt["wire_sha256"],
                }
            )
        verified_carryover.append(attempt)

    timeout = failed[0]
    timeout_packet = _attempt_for_packet(timeout, packet_by_id)
    failure_receipt = _verify_failed_timeout(timeout, timeout_packet)
    if timeout_packet["id"] != "ND-156-2024::dieu_9::coverage_batch_1":
        raise ValueError("coverage_v32_failed_packet_unexpected")
    if [packet["id"] for packet in pending][0] != timeout_packet["id"]:
        raise ValueError("coverage_v32_retry_order_unexpected")

    # Snapshot the complete shared ledger after all baseline requests. Include
    # the failed reservation in prior usage and plan one explicit retry.
    with v32.provider_lock(budget_root):
        prior_receipts = v32._budget_receipts(budget_root)
        prior_calls = len(prior_receipts)
        prior_reserved = sum(row["reservation"] for row in prior_receipts)
    planned_calls = len(pending)
    planned_reserved = sum(len(v32.project_prompt(packet).encode("utf-8")) + 8024 for packet in pending)
    policy = v32.POLICY
    feasible = (
        prior_calls + planned_calls <= policy["request_limit"]
        and prior_reserved + planned_reserved <= policy["token_reservation_limit"]
    )

    preflight = _read(output / "preflight.json")
    preflight.update(
        {
            "revision": REVISION,
            "request_timeout_seconds": REQUEST_TIMEOUT_SECONDS,
            "resume_from": BASELINE_NAME,
            "resume_from_preflight_sha256": sha(baseline / "preflight.json"),
            "resume_from_bulk_summary_sha256": sha(baseline_runtime / "bulk-summary.json"),
            "carryover_success_count": len(verified_carryover),
            "failed_attempt_count": len(failed),
            "failed_packet_ids": [timeout_packet["id"]],
            "pending_packet_count": len(pending),
            "pending_packet_ids": [packet["id"] for packet in pending],
            "prior_calls": prior_calls,
            "prior_reservation": prior_reserved,
            "prior_ledger_receipts_sha256": digest(prior_receipts),
            "planned_calls": planned_calls,
            "planned_reservation": planned_reserved,
            "total_calls": prior_calls + planned_calls,
            "total_reservation": prior_reserved + planned_reserved,
            "limits": {"requests": policy["request_limit"], "reserved_tokens": policy["token_reservation_limit"]},
            "feasible": feasible,
            "pilot_then_remaining": {"reused": 1, "fresh_pilot": 2, "remaining_if_root_gate_passes": len(pending)},
            "provider_calls_performed": 0,
            "carryover_attempts_verified": True,
            "timeout_retry_policy": "one explicit retry per timeout; stop on first subsequent unverified response; no automatic retries",
            "semantic_denominator_verified": False,
            "train_admitted": False,
        }
    )
    if not feasible:
        preflight["stop_reason"] = "STOP_NOT_MET_BUDGET"
    _write(output / "preflight.json", preflight)

    # Bind the new revision to every v3.2 input, state summary and raw receipt.
    inputs = _read(output / "inputs.json")
    baseline_paths = [
        baseline / "manifest.json",
        baseline / "preflight.json",
        baseline / "inputs.json",
        baseline / "packets.json",
        baseline / "control-lineage.json",
        baseline / "recovered-control-api293.json",
        baseline_runtime / "state.json",
        baseline_runtime / "pilot-summary.json",
        baseline_runtime / "pilot-root-gate.json",
        baseline_runtime / "pilot-root-gate-manifest.json",
        baseline_runtime / "bulk-summary.json",
        root / "tools/data/question_pool_coverage_execution_v3_2.py",
    ]
    for path in baseline_paths:
        if not path.is_file():
            raise ValueError("coverage_v32_resume_input_missing:" + str(path))
        inputs[str(path.resolve())] = sha(path)
    inputs[str((root / "tools/data/question_pool_coverage_execution_v3_3.py").resolve())] = sha(
        root / "tools/data/question_pool_coverage_execution_v3_3.py"
    )
    for attempt in attempts:
        for key in ("raw", "request", "wire"):
            path = Path(attempt[key])
            if path.is_file():
                inputs[str(path.resolve())] = sha(path)
        # `wire` is absent only on the exact retained timeout attempt.
    _write(output / "inputs.json", inputs)

    # Record the one failed attempt separately from the carried successful
    # attempts. It is deliberately omitted from state.attempts so only the
    # failed packet remains todo and the v3.2 failure is never mistaken as a
    # successful response.
    _write(output / "carryover-attempts.json", verified_receipts)
    _write(output / "failed-attempts.json", [{**timeout, "receipt_verification": failure_receipt}])
    _write(output / "pending-packets.json", pending)
    _write(
        output / "resume-info.json",
        {
            "revision": REVISION,
            "baseline": str(baseline.resolve()),
            "baseline_manifest_sha256": sha(baseline / "manifest.json"),
            "baseline_preflight_sha256": sha(baseline / "preflight.json"),
            "baseline_state_sha256": sha(baseline_runtime / "state.json"),
            "baseline_pilot_summary_sha256": sha(baseline_runtime / "pilot-summary.json"),
            "baseline_root_gate_sha256": sha(baseline_runtime / "pilot-root-gate.json"),
            "baseline_bulk_summary_sha256": sha(baseline_runtime / "bulk-summary.json"),
            "carryover_attempt_count": len(verified_carryover),
            "failed_attempt_count": 1,
            "pending_count": len(pending),
            "raw_request_wire_immutability": "hashes pinned; no v3.2 receipt edited",
        },
    )

    final_preflight_hash = sha(output / "preflight.json")
    runtime = output / "execution" / final_preflight_hash
    runtime.mkdir(parents=True, exist_ok=False)
    _write(runtime / "state.json", {"attempts": verified_carryover, "stop_reason": None, "unlabeled_packet_ids": [], "failed_attempt_history": [{**timeout, "receipt_verification": failure_receipt}]})
    _write(
        runtime / "pilot-summary.json",
        {
            "stage": "pilot-carryover",
            "controls": list(PILOT_IDS),
            "all_identity_and_schema_pass": True,
            "preflight_sha256": final_preflight_hash,
            "root_semantic_gate_required": True,
            "bulk_execution_permitted": False,
            "carried_from": BASELINE_NAME,
            "carried_pilot_summary_sha256": sha(baseline_runtime / "pilot-summary.json"),
            "carried_root_gate_sha256": sha(baseline_runtime / "pilot-root-gate.json"),
            "carried_success_count": len(verified_carryover),
            "pending_packet_count": len(pending),
        },
    )

    # The package manifest freezes prepare-time files only. Execution outputs
    # are excluded because they are expected to grow as new receipts arrive.
    outputs = {
        str(path.relative_to(output)).replace("\\", "/"): sha(path)
        for path in output.rglob("*")
        if path.is_file() and path.name != "manifest.json" and "execution" not in path.relative_to(output).parts
    }
    _write(
        output / "manifest.json",
        {
            "revision": REVISION,
            "inputs": inputs,
            "outputs": outputs,
            "model_silver_only": True,
            "provider_calls": 0,
            "bulk_authorized": False,
            "baseline_v32_immutable": True,
        },
    )
    return preflight


def verify_resume_state(root: Path, output: Path, budget_root: Path, preflight_hash: str) -> dict[str, Any]:
    """Reconstruct the prepared carryover and timeout proof before live calls."""
    output = Path(output).resolve()
    budget_root = Path(budget_root).resolve()
    preflight_path = output / "preflight.json"
    if sha(preflight_path) != preflight_hash:
        raise RuntimeError("STOP_PREFLIGHT_HASH_MISMATCH")
    v32._verify_preflight_inputs(output)
    preflight = _read(preflight_path)
    if preflight.get("revision") != REVISION or preflight.get("request_timeout_seconds") != REQUEST_TIMEOUT_SECONDS:
        raise RuntimeError("STOP_RESUME_REVISION_MISMATCH")
    baseline = budget_root / BASELINE_NAME
    _, baseline_runtime, _, _, _, baseline_packets = _verify_baseline(Path(root).resolve(), budget_root)
    packets = _read(output / "packets.json")
    if packets != baseline_packets:
        raise RuntimeError("STOP_RESUME_PACKET_DRIFT")
    attempts = _read(baseline_runtime / "state.json").get("attempts", [])
    carried, failed, pending = partition_resume_attempts(packets, attempts)
    packet_by_id = {packet["id"]: packet for packet in packets}
    for attempt in carried:
        packet = _attempt_for_packet(attempt, packet_by_id)
        if attempt.get("recovered_from_wire") is True:
            live = v32.recover_api293_control(Path(root).resolve(), budget_root, packets)
            if attempt.get("recovered_response_sha256") != live["recovered_response_sha256"]:
                raise RuntimeError("STOP_RECOVERED_RESPONSE_DRIFT")
        else:
            v32.verify_attempt(packet, attempt)
    _verify_failed_timeout(failed[0], packet_by_id[failed[0]["packet_id"]])
    runtime = output / "execution" / preflight_hash
    state = _read(runtime / "state.json")
    if [a.get("packet_id") for a in state.get("attempts", [])] != [a.get("packet_id") for a in carried]:
        raise RuntimeError("STOP_CARRYOVER_STATE_DRIFT")
    if [p.get("id") for p in _read(output / "pending-packets.json")] != [p["id"] for p in pending]:
        raise RuntimeError("STOP_PENDING_PACKET_SET_DRIFT")
    history = _read(output / "failed-attempts.json")
    if len(history) != len(failed) or history[0].get("packet_id") != failed[0].get("packet_id"):
        raise RuntimeError("STOP_FAILED_HISTORY_DRIFT")
    live_calls, live_reservation = v32.budget_totals(budget_root)
    if (live_calls, live_reservation) != (preflight["prior_calls"], preflight["prior_reservation"]):
        raise RuntimeError("STOP_BUDGET_LEDGER_DRIFT_BEFORE_RESUME")
    return {"carried": carried, "failed": failed, "pending": pending, "state": state, "preflight": preflight}


def _root_gate_valid(runtime: Path, expected_hash: str, preflight_hash: str, pilot_summary_hash: str) -> bool:
    return v32._root_gate_valid(runtime, expected_hash, preflight_hash, pilot_summary_hash)


def _run_v32_with_resume_timeout(*args: Any, **kwargs: Any) -> dict[str, Any]:
    """Call the unchanged v3.2 engine with this revision's 300s transport cap."""
    old_timeout = v32.REQUEST_TIMEOUT_SECONDS
    v32.REQUEST_TIMEOUT_SECONDS = REQUEST_TIMEOUT_SECONDS
    try:
        return v32.run(*args, **kwargs)
    finally:
        v32.REQUEST_TIMEOUT_SECONDS = old_timeout


def run_resume(
    root: Path,
    output: Path,
    budget_root: Path,
    *,
    execute: bool,
    preflight_sha256: str | None,
    pilot_gate_sha256: str | None,
) -> dict[str, Any]:
    root = Path(root).resolve()
    output = Path(output).resolve()
    budget_root = Path(budget_root).resolve()
    preflight = v32.authorize_execution(output / "preflight.json", preflight_sha256, execute=execute)
    if preflight.get("planned_calls") != 49 or preflight.get("pending_packet_count") != 49:
        raise RuntimeError("STOP_RESUME_PENDING_SET_CHANGED")
    proof = verify_resume_state(root, output, budget_root, str(preflight_sha256))
    runtime = output / "execution" / str(preflight_sha256)
    summary_path = runtime / "pilot-summary.json"
    summary = _read(summary_path)
    if summary.get("all_identity_and_schema_pass") is not True or summary.get("preflight_sha256") != preflight_sha256:
        raise RuntimeError("STOP_CARRIED_PILOT_SUMMARY_INVALID")
    if not _root_gate_valid(runtime, str(pilot_gate_sha256 or ""), str(preflight_sha256), sha(summary_path)):
        raise RuntimeError("STOP_ROOT_RESUME_GATE_MISSING_OR_INVALID")
    # Reuse the tested v3.2 execution core, but make the one intentional change
    # explicit and reversible: this new revision's client deadline is 300s.
    result = _run_v32_with_resume_timeout(
        root,
        output,
        budget_root,
        stage="bulk",
        execute=execute,
        preflight_sha256=preflight_sha256,
        pilot_gate_sha256=pilot_gate_sha256,
    )
    result["resume_revision"] = REVISION
    result["carried_success_count"] = len(proof["carried"])
    result["failed_attempt_history_count"] = len(proof["failed"])
    result["request_timeout_seconds"] = REQUEST_TIMEOUT_SECONDS
    summary_out = runtime / "bulk-summary.json"
    _write(summary_out, result)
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
        return
    print(
        json.dumps(
            run_resume(
                root,
                args.output,
                args.budget_root,
                execute=args.execute_resume,
                preflight_sha256=args.preflight_sha256,
                pilot_gate_sha256=args.pilot_gate_sha256,
            ),
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
