"""Fail-closed, isolated runner for source-bound historical negative deficits.

Preflight is offline. Provider calls require an explicit execution command and
the exact hash of the preflight reviewed by the coordinator.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from tools.data.question_pool_campaign import digest, sha
from tools.data.question_pool_gemini_repair_worker import POLICY, provider_lock
from tools.data.question_pool_negative_review import verify_response
from tools.data.question_pool_proposition_pilot_v2 import safe_sender
from tools.data.question_pool_semantic_review import BoundedClient, write
from tools.data.question_pool_source_rebind import verify_manifest
from tools.data.verify_reranker_negatives import PROMPT

MODEL = "ag/gemini-3.8-flash-high"
APPROVED_RESPONSE_MODELS = {"gemini-3.8-flash-n"}
REVIEWER = "9router/" + MODEL
SOURCE_PACKET_DIR = Path("reports/question-pool-historical-negative-deficit-v1")
SOURCE_PACKET_FILE = SOURCE_PACKET_DIR / "packets.json"
SOURCE_PREFLIGHT_FILE = SOURCE_PACKET_DIR / "preflight.json"
SOURCE_MANIFEST_FILE = SOURCE_PACKET_DIR / "manifest.json"
SOURCE_DISPOSITION_FILE = SOURCE_PACKET_DIR / "execution-disposition.json"
DEFAULT_OUTPUT_DIR = Path("reports/question-pool-historical-negative-deficit-v3")
BUDGET_DIR = Path("reports/question-pool-semantic-review-v1")
RAW_DIR = BUDGET_DIR / "historical-negative-deficit-v3"


def unlabeled(reason: str) -> dict[str, Any]:
    return {
        "schema_valid": False,
        "verified_negative": False,
        "label": "unlabeled",
        "reason": reason,
    }


def provider_identity(
    request: dict[str, Any],
    raw: dict[str, Any],
    wire: dict[str, Any] | None,
    *,
    expected_model: str = MODEL,
    approved_models: set[str] | frozenset[str] = frozenset(APPROVED_RESPONSE_MODELS),
) -> dict[str, Any]:
    """Validate both the recorded request route and the actual upstream model."""
    request_model = request.get("model") if isinstance(request, dict) else None
    reported_model = raw.get("model") if isinstance(raw, dict) else None
    actual_model = wire.get("model") if isinstance(wire, dict) else None
    request_match = request_model == expected_model
    reported_match = reported_model == expected_model
    response_alias_approved = isinstance(actual_model, str) and actual_model in approved_models
    raw_success = isinstance(raw, dict) and raw.get("ok") is True
    return {
        "expected_model": expected_model,
        "request_model": request_model,
        "reported_model": reported_model,
        "actual_response_model": actual_model,
        "approved_response_models": sorted(approved_models),
        "request_model_match": request_match,
        "reported_model_match": reported_match,
        "response_alias_approved": response_alias_approved,
        "raw_success": raw_success,
        "valid": bool(request_match and reported_match and response_alias_approved and raw_success),
    }


def guarded_sender(
    folder: Path,
    model: str = MODEL,
    *,
    sender: Callable[[str, str], dict[str, Any]] | None = None,
) -> Callable[[str, str], dict[str, Any]]:
    """Block a stale/mismatched reservation before it reaches the HTTP sender."""
    folder = Path(folder)
    send = sender or safe_sender(folder, model=model)

    def guarded(prompt: str, name: str) -> dict[str, Any]:
        request_path = folder / (name + ".request.json")
        if not request_path.exists():
            return {
                "ok": False,
                "model": model,
                "request_model": None,
                "actual_model": None,
                "error": "request_receipt_missing",
            }
        try:
            request = json.loads(request_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {
                "ok": False,
                "model": model,
                "request_model": None,
                "actual_model": None,
                "error": "request_receipt_invalid",
            }
        if request.get("model") != model:
            return {
                "ok": False,
                "model": model,
                "request_model": request.get("model"),
                "actual_model": None,
                "error": "request_model_mismatch",
            }
        result = send(prompt, name)
        if not isinstance(result, dict):
            return {
                "ok": False,
                "model": model,
                "request_model": model,
                "actual_model": None,
                "error": "sender_result_invalid",
            }
        return {**result, "request_model": model}

    return guarded


def guarded_batch_results(batches, submit):
    """Stop after the first batch whose requested/actual model identity fails."""
    for batch in batches:
        outcome = submit(batch)
        yield batch, outcome
        if not provider_identity(
            outcome.get("request", {}),
            outcome.get("raw", {}),
            outcome.get("wire"),
        )["valid"]:
            return


def adjudicate_with_provenance(
    packet: dict[str, Any],
    raw: dict[str, Any],
    request: dict[str, Any],
    wire: dict[str, Any] | None,
    batch: list[dict[str, Any]],
) -> dict[str, Any]:
    """Only a confirmed route+response identity may reach semantic adjudication."""
    identity = provider_identity(request, raw, wire)
    reviewer = None
    decision = unlabeled("provider_model_identity_mismatch")
    if identity["valid"]:
        entry = {
            "packet_sha256": digest(packet),
            "fact_revision_sha256": packet.get("fact_revision_sha256"),
            "prompt_sha256": request.get("prompt_sha256"),
            "reviewer": REVIEWER,
            "verdict": None,
        }
        response = raw.get("response")
        verdicts = response.get("verdicts", []) if isinstance(response, dict) else []
        matches = [v for v in verdicts if isinstance(v, dict) and v.get("id") == packet.get("id")]
        entry["verdict"] = matches[0] if len(matches) == 1 else None
        try:
            decision = verify_response(packet, entry, raw, request, batch)
        except (ValueError, TypeError, KeyError):
            decision = unlabeled("response_contract_invalid_or_missing")
        if decision.get("schema_valid") is True:
            reviewer = REVIEWER
    elif not identity["raw_success"]:
        reason = raw.get("error") if isinstance(raw, dict) else "invalid_raw_response"
        decision = unlabeled("provider_request_failed:" + str(reason or "unknown"))
    return {
        "decision": decision,
        "reviewer": reviewer,
        "provider_provenance": identity,
    }


def _normalize_space(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def verify_candidate_source_quote(candidate: dict[str, Any], source_text: str) -> dict[str, str]:
    """Bind the exact quote to source file and the visible chunk to its own hash.

    `source_quote` may be a strict excerpt of the full visible chunk. The packet's
    top-level quote hash binds that excerpt; nested `chunk_text_sha256` binds the
    full visible chunk. Keep these distinct while requiring both to match.
    """
    quote = candidate.get("source_quote")
    passage = candidate.get("candidate_passage_visible")
    source = candidate.get("source") or {}
    if not isinstance(quote, str) or not isinstance(passage, str):
        raise ValueError("candidate_source_quote_or_passage_missing")
    normalized_quote = _normalize_space(quote)
    if not normalized_quote or normalized_quote not in _normalize_space(source_text):
        raise ValueError("candidate_source_quote_not_verified")
    quote_sha = hashlib.sha256(quote.encode()).hexdigest()
    passage_sha = hashlib.sha256(passage.encode()).hexdigest()
    if quote_sha != candidate.get("source_quote_sha256"):
        raise ValueError("candidate_source_quote_hash_mismatch")
    if passage_sha != candidate.get("candidate_source_sha256"):
        raise ValueError("candidate_passage_source_hash_mismatch")
    if passage_sha != source.get("chunk_text_sha256"):
        raise ValueError("candidate_chunk_text_hash_mismatch")
    return {"source_quote_sha256": quote_sha, "chunk_text_sha256": passage_sha}


def _implementation_hashes(root: Path) -> dict[str, str]:
    """Pin code that controls request routing, provider locking, and verdicts."""
    paths = (
        Path(__file__),
        Path("tools/data/question_pool_proposition_pilot_v2.py"),
        Path("tools/data/question_pool_negative_review.py"),
        Path("tools/data/question_pool_semantic_review.py"),
        Path("tools/data/question_pool_gemini_repair_worker.py"),
    )
    result: dict[str, str] = {}
    for path in paths:
        resolved = path if path.is_absolute() else root / path
        if not resolved.is_file():
            raise FileNotFoundError("preflight_implementation_missing:" + str(resolved))
        result[str(resolved)] = sha(resolved)
    return result


def _review_projection(candidate: dict[str, Any]) -> dict[str, Any]:
    packet = {
        "id": candidate["id"],
        "query": candidate["query"],
        "required_facts": candidate["required_facts"],
        "candidate_doc_id": candidate["candidate_doc_id"],
        "candidate_passage_visible": candidate["candidate_passage_visible"],
        "fact_revision_sha256": candidate["fact_revision_sha256"],
        "parent_positive_packet_sha256": candidate["parent_positive_packet_sha256"],
        "candidate_source_sha256": digest({
            "source": candidate["source"],
            "passage_sha256": candidate["candidate_source_sha256"],
        }),
    }
    return packet


def _load_and_verify_candidates(root: Path) -> tuple[list[dict[str, Any]], dict[str, str]]:
    source_dir = root / SOURCE_PACKET_DIR
    source_paths = [
        root / SOURCE_PACKET_FILE,
        root / SOURCE_PREFLIGHT_FILE,
        root / SOURCE_MANIFEST_FILE,
        root / SOURCE_DISPOSITION_FILE,
    ]
    for folder in (
        root / "reports/question-pool-semantic-review-v1/packets-v2",
        root / "reports/question-pool-source-rebind-v4",
        root / "reports/question-pool-label-reuse-audit-v2",
        root / "reports/question-pool-historical-negative-jobs-v1",
    ):
        if issues := verify_manifest(root, folder):
            raise ValueError("pinned_input_manifest_invalid:" + str(folder) + ":" + str(issues))
    manifest = json.loads((source_dir / "manifest.json").read_text(encoding="utf-8"))
    for name, expected in manifest.get("inputs", {}).items():
        if sha(Path(name)) != expected:
            raise ValueError("prepared_input_hash_drift:" + name)
    for name, expected in manifest.get("outputs", {}).items():
        if sha(source_dir / name) != expected:
            raise ValueError("prepared_output_hash_drift:" + name)
    disposition = json.loads((source_dir / "execution-disposition.json").read_text(encoding="utf-8"))
    if disposition.get("eligible_negative_decisions") != 0:
        raise ValueError("invalid_prior_execution_disposition")
    preflight = json.loads((source_dir / "preflight.json").read_text(encoding="utf-8"))
    candidates = json.loads((source_dir / "packets.json").read_text(encoding="utf-8"))
    if not isinstance(candidates, list) or len(candidates) != 8:
        raise ValueError("expected_eight_source_bound_candidates")
    if preflight.get("candidate_count") != 8 or preflight.get("queries") != 4:
        raise ValueError("prepared_preflight_contract_mismatch")
    by_query: dict[str, list[dict[str, Any]]] = {}
    input_hashes = {str(p): sha(p) for p in source_paths}
    for candidate in candidates:
        candidate_hash = candidate.get("packet_sha256")
        if candidate_hash != digest({k: v for k, v in candidate.items() if k != "packet_sha256"}):
            raise ValueError("candidate_packet_hash_mismatch:" + str(candidate.get("id")))
        if candidate.get("train_admitted") is not False:
            raise ValueError("candidate_must_remain_out_of_train")
        src = candidate.get("source") or {}
        source_path = Path(src.get("source_md", ""))
        if not source_path.exists() or sha(source_path) != src.get("source_file_sha256"):
            raise ValueError("candidate_source_file_hash_mismatch:" + str(candidate.get("id")))
        source_text = source_path.read_text(encoding="utf-8")
        quote = candidate.get("source_quote")
        try:
            verify_candidate_source_quote(candidate, source_text)
        except ValueError as error:
            raise ValueError(str(error) + ":" + str(candidate.get("id"))) from error
        input_hashes[str(source_path)] = src["source_file_sha256"]
        if src.get("split") != "train" or src.get("protected") is not False or src.get("source_exact_span") is not True:
            raise ValueError("candidate_source_not_train_safe:" + str(candidate.get("id")))
        passage = candidate.get("candidate_passage_visible")
        if not isinstance(passage, str) or hashlib.sha256(passage.encode()).hexdigest() != candidate.get("candidate_source_sha256"):
            raise ValueError("candidate_passage_source_hash_mismatch:" + str(candidate.get("id")))
        if hashlib.sha256(passage.encode()).hexdigest() != candidate.get("candidate_visible_sha256"):
            raise ValueError("candidate_visible_hash_mismatch:" + str(candidate.get("id")))
        if src.get("canonical_family") == candidate.get("target_positive_family"):
            raise ValueError("candidate_same_family_as_positive:" + str(candidate.get("id")))
        if not candidate.get("query_complete") or type(candidate.get("pair_tokens")) is not int or candidate["pair_tokens"] > 384:
            raise ValueError("candidate_pair384_gate_failed:" + str(candidate.get("id")))
        by_query.setdefault(candidate["query_id"], []).append(candidate)
    if set(by_query) != {"s500_0011", "s500_0046", "s500_0077", "s500_0405"}:
        raise ValueError("unexpected_deficit_query_ids")
    for query_id, group in by_query.items():
        if len(group) != 2 or len({p["candidate_visible_sha256"] for p in group}) != 2:
            raise ValueError("candidate_pair_not_content_distinct:" + query_id)
    return candidates, input_hashes


def _budget_snapshot(budget_root: Path) -> tuple[int, int]:
    receipts = [json.loads(p.read_text(encoding="utf-8")) for p in budget_root.rglob("*.request.json")]
    return len(receipts), sum(r.get("reservation", 0) for r in receipts)


def assert_live_budget_snapshot(
    preflight: dict[str, Any],
    actual_count: int,
    actual_reservation: int,
    completed_requests: int,
    completed_reservation: int,
) -> dict[str, Any]:
    """Fail closed if any unplanned provider reservation appeared since preflight."""
    expected_count = preflight.get("prior_requests") + completed_requests
    expected_reservation = preflight.get("prior_reservation") + completed_reservation
    if actual_count != expected_count or actual_reservation != expected_reservation:
        raise RuntimeError("shared_budget_changed_repreflight_required")
    return {
        "matched": True,
        "expected_requests": expected_count,
        "actual_requests": actual_count,
        "expected_reservation": expected_reservation,
        "actual_reservation": actual_reservation,
    }


def verify_raw_file_unchanged(path: Path, original_bytes: bytes) -> str:
    """Verify review code did not rewrite the immutable provider receipt."""
    current = Path(path).read_bytes()
    if current != original_bytes:
        raise RuntimeError("raw_trace_changed_after_response")
    return hashlib.sha256(current).hexdigest()


def build_preflight(root: Path, output_dir: Path) -> dict[str, Any]:
    candidates, inputs = _load_and_verify_candidates(root)
    packets = [_review_projection(c) for c in candidates]
    batches = [packets[i:i + 4] for i in range(0, len(packets), 4)]
    prompts = [PROMPT + json.dumps(batch, ensure_ascii=False) for batch in batches]
    planned_reservation = sum(len(prompt.encode()) + 8024 for prompt in prompts)
    prior_requests, prior_reservation = _budget_snapshot(root / BUDGET_DIR)
    inputs.update(_implementation_hashes(root))
    result = {
        "revision": "historical-negative-deficit-v3",
        "source_packets": str(root / SOURCE_PACKET_FILE),
        "queries": 4,
        "candidates": len(candidates),
        "batch_size": 4,
        "planned_requests": len(batches),
        "prior_requests": prior_requests,
        "planned_reservation": planned_reservation,
        "prior_reservation": prior_reservation,
        "projected_requests": prior_requests + len(batches),
        "projected_reservation": prior_reservation + planned_reservation,
        "request_limit": POLICY["request_limit"],
        "reservation_limit": POLICY["token_reservation_limit"],
        "model_requested": MODEL,
        "approved_response_models": sorted(APPROVED_RESPONSE_MODELS),
        "pair384_pass": all(p["pair_tokens"] <= 384 and p["query_complete"] for p in candidates),
        "source_binding_pass": True,
        "labels_admitted_to_train": False,
        "independent_review_pending": True,
        "input_hashes": inputs,
        "prompt_hashes": [hashlib.sha256(p.encode()).hexdigest() for p in prompts],
        "feasible": prior_requests + len(batches) <= POLICY["request_limit"] and prior_reservation + planned_reservation <= POLICY["token_reservation_limit"],
    }
    result["preflight_sha256"] = digest(result)
    return result


def write_preflight(root: Path, output_dir: Path) -> dict[str, Any]:
    if output_dir.exists():
        raise FileExistsError(output_dir)
    result = build_preflight(root, output_dir)
    if not result["feasible"]:
        raise RuntimeError("STOP_BUDGET_PREFLIGHT_FAILED")
    output_dir.mkdir(parents=True)
    write(output_dir / "preflight.json", result)
    write(output_dir / "manifest.json", {
        "revision": "historical-negative-deficit-v3-preflight",
        "inputs": result["input_hashes"],
        "outputs": {"preflight.json": sha(output_dir / "preflight.json")},
        "model": MODEL,
        "train_admitted": False,
        "provider_calls_started": False,
        "create_only": True,
    })
    return result


def _wire_model(raw_folder: Path, name: str) -> dict[str, Any] | None:
    path = raw_folder / (name + ".wire.json")
    if not path.exists():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def execute(root: Path, output_dir: Path, expected_preflight_sha256: str) -> dict[str, Any]:
    preflight_path = output_dir / "preflight.json"
    if not preflight_path.exists():
        raise FileNotFoundError("run --preflight before --execute")
    stored = json.loads(preflight_path.read_text(encoding="utf-8"))
    if stored.get("preflight_sha256") != expected_preflight_sha256:
        raise ValueError("preflight_approval_hash_mismatch")
    current = build_preflight(root, output_dir)
    if current.get("prior_requests") != stored.get("prior_requests") or current.get("prior_reservation") != stored.get("prior_reservation"):
        raise ValueError("shared_budget_changed_repreflight_required")
    if current.get("preflight_sha256") != expected_preflight_sha256 or not current.get("feasible"):
        raise ValueError("preflight_changed_or_infeasible")
    candidates, _ = _load_and_verify_candidates(root)
    packets = [_review_projection(c) for c in candidates]
    batches = [packets[i:i + 4] for i in range(0, len(packets), 4)]
    prompts = [PROMPT + json.dumps(batch, ensure_ascii=False) for batch in batches]
    raw_folder = root / RAW_DIR
    if raw_folder.exists():
        raise FileExistsError(raw_folder)
    raw_folder.mkdir(parents=True)
    client = BoundedClient(
        raw_folder,
        MODEL,
        budget_root=root / BUDGET_DIR,
        send=guarded_sender(raw_folder, MODEL),
        policy=POLICY,
    )
    entries: list[dict[str, Any]] = []
    calls: list[dict[str, Any]] = []
    completed_requests = 0
    completed_reservation = 0
    def submit_batch(batch: list[dict[str, Any]]) -> dict[str, Any]:
        nonlocal completed_requests, completed_reservation
        prompt = PROMPT + json.dumps(batch, ensure_ascii=False)
        prompt_reservation = len(prompt.encode()) + 8024
        with provider_lock(root / BUDGET_DIR):
            before_count, before_reservation = _budget_snapshot(root / BUDGET_DIR)
            assert_live_budget_snapshot(
                stored,
                before_count,
                before_reservation,
                completed_requests,
                completed_reservation,
            )
            if before_count + 1 > POLICY["request_limit"] or before_reservation + prompt_reservation > POLICY["token_reservation_limit"]:
                raise RuntimeError("STOP_BUDGET_PREFLIGHT_FAILED_BEFORE_SEND")
            raw, name = client.request(prompt)
            completed_requests += 1
            completed_reservation += prompt_reservation
        raw_path = raw_folder / (name + ".json")
        request_path = raw_folder / (name + ".request.json")
        wire_path = raw_folder / (name + ".wire.json")
        request = json.loads(request_path.read_text(encoding="utf-8"))
        wire = _wire_model(raw_folder, name)
        raw_bytes = raw_path.read_bytes()
        return {
            "name": name,
            "prompt": prompt,
            "raw": raw,
            "request": request,
            "wire": wire,
            "raw_path": raw_path,
            "request_path": request_path,
            "wire_path": wire_path,
            "raw_bytes": raw_bytes,
            "raw_sha256_at_receipt": hashlib.sha256(raw_bytes).hexdigest(),
        }

    for batch_number, (batch, outcome) in enumerate(guarded_batch_results(batches, submit_batch), start=1):
        name = outcome["name"]
        prompt = outcome["prompt"]
        raw = outcome["raw"]
        request = outcome["request"]
        wire = outcome["wire"]
        raw_path = outcome["raw_path"]
        request_path = outcome["request_path"]
        wire_path = outcome["wire_path"]
        raw_bytes = outcome["raw_bytes"]
        raw_sha256_at_receipt = outcome["raw_sha256_at_receipt"]
        identity = provider_identity(request, raw, wire)
        for packet in batch:
            result = adjudicate_with_provenance(packet, raw, request, wire, batch)
            source = next(c for c in candidates if c["id"] == packet["id"])
            entries.append({
                "id": packet["id"],
                "query_id": source["query_id"],
                "packet_sha256": digest(packet),
                "source_candidate_packet_sha256": source["packet_sha256"],
                "fact_revision_sha256": packet["fact_revision_sha256"],
                "reviewer": result["reviewer"],
                "decision": result["decision"],
                "provider_provenance": result["provider_provenance"],
                "raw": str(raw_path),
                "raw_sha256": raw_sha256_at_receipt,
                "request": str(request_path),
                "request_sha256": sha(request_path),
                "wire": str(wire_path) if wire_path.exists() else None,
                "wire_sha256": sha(wire_path) if wire_path.exists() else None,
                "prompt_sha256": request.get("prompt_sha256"),
                "batch_ids": [p["id"] for p in batch],
            })
        unchanged_raw_sha256 = verify_raw_file_unchanged(raw_path, raw_bytes)
        if unchanged_raw_sha256 != raw_sha256_at_receipt:
            raise RuntimeError("raw_trace_sha256_changed_after_response")
        calls.append({
            "request_id": name,
            "model_requested": MODEL,
            "actual_response_model": wire.get("model") if wire else None,
            "ok": raw.get("ok") is True,
            "usage": raw.get("usage", {}),
            "error": raw.get("error"),
            "raw_sha256": raw_sha256_at_receipt,
            "request_sha256": sha(request_path),
            "wire_sha256": sha(wire_path) if wire_path.exists() else None,
        })
        write(output_dir / "results.json", {
            "reviews": entries,
            "calls": calls,
            "train_admitted": False,
            "independent_negative_review_pending": True,
            "semantic_stage_complete": False,
        })
        if not identity["valid"]:
            write(output_dir / "stop.json", {
                "reason": "provider_model_identity_mismatch_or_request_failed",
                "request_id": name,
                "provider_provenance": identity,
                "retry": False,
            })
            break
    counts = Counter(e["decision"].get("label", "unlabeled") for e in entries)
    summary = {
        "candidates": 8,
        "reviewed": len(entries),
        "labels": dict(counts),
        "reviewer_missing_ids": [e["id"] for e in entries if e["reviewer"] is None],
        "train_admitted": False,
        "independent_negative_review_pending": True,
        "semantic_stage_complete": False,
        "calls": calls,
    }
    write(output_dir / "summary.json", summary)
    write(output_dir / "execution-manifest.json", {
        "revision": "historical-negative-deficit-v2-execution",
        "preflight_sha256": sha(preflight_path),
        "inputs": stored.get("input_hashes", {}),
        "outputs": {p.name: sha(p) for p in output_dir.iterdir() if p.is_file()},
        "raw_receipts": {str(p): sha(p) for p in raw_folder.iterdir() if p.is_file()},
        "calls": calls,
        "train_admitted": False,
        "independent_negative_review_pending": True,
        "create_only": True,
    })
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--preflight", action="store_true")
    group.add_argument("--execute", action="store_true")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--expected-preflight-sha256")
    args = parser.parse_args()
    output = args.output if args.output.is_absolute() else args.root / args.output
    if args.preflight:
        result = write_preflight(args.root, output)
    else:
        if not args.expected_preflight_sha256:
            parser.error("--execute requires --expected-preflight-sha256")
        result = execute(args.root, output, args.expected_preflight_sha256)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
