"""Fail-closed verifier for held-scope candidate exposure reviews.

Passing this review only verifies the bounded shortlist adjudication. It never
clears a source scope or authorizes validation/test use.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage

V3 = ROOT / "reports/train432-pretrain-v3"
SCREEN = V3 / "07-held-scope-exposure-screen-v1"
PACKETS = V3 / "07-held-scope-exposure-screen-v1/review-packets.jsonl"
SHARDS = V3 / "07-held-scope-review-shards-v1"
REVIEW_DIR = V3 / "07-held-scope-exposure-reviews"
VERDICTS = {"POTENTIAL_FULL_EXPOSURE", "POTENTIAL_PARTIAL_EXPOSURE",
            "RELATED_DISTINCT_SCOPE", "NO_MATERIAL_OVERLAP", "UNCERTAIN"}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_or_write_stage(out: Path, result: dict, inputs: list[Path]) -> None:
    """Verify an existing immutable result; only create a stage when absent."""
    summary = {k: v for k, v in result.items() if k != "scope_dispositions"}
    rows = result["scope_dispositions"]
    if out.exists():
        manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
        errors = []
        if manifest.get("passed") is not True:
            errors.append("existing_stage_not_passed")
        for item in manifest.get("files", []):
            path = out / item["path"]
            if not path.is_file() or sha(path) != item.get("sha256"):
                errors.append("existing_stage_file_hash:" + item["path"])
        try:
            saved_summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
            saved_rows = load_jsonl(out / "scope-dispositions.jsonl")
        except (OSError, json.JSONDecodeError):
            errors.append("existing_stage_payload_unreadable")
        else:
            if saved_summary != summary:
                errors.append("existing_stage_summary_differs_from_recomputed_result")
            if saved_rows != rows:
                errors.append("existing_stage_dispositions_differs_from_recomputed_result")
        if errors:
            raise ValueError("existing_immutable_stage_mismatch:" + ",".join(errors))
        print("existing immutable verification stage: hash and recomputed payload match")
        return
    write_stage(out, {"summary.json": summary, "scope-dispositions.jsonl": rows},
                schema=result["schema"], inputs=inputs, passed=True)


def verify(packets: list[dict], groups: list[list[dict]]) -> dict:
    expected = {}
    packet_by_scope = {}
    for packet in packets:
        sid = packet["scope_id"]
        packet_by_scope[sid] = packet
        for candidate in packet["candidates"]:
            key = (sid, candidate["candidate_id"])
            if key in expected:
                raise ValueError(f"duplicate_expected_scope_candidate:{key}")
            expected[key] = candidate

    receipts = {}
    errors = []
    for group in groups:
        for row in group:
            key = (row.get("scope_id"), row.get("candidate_id"))
            if key not in expected:
                errors.append(f"unexpected_pair:{key}")
                continue
            if key in receipts:
                errors.append(f"duplicate_receipt:{key}")
                continue
            packet = packet_by_scope[key[0]]
            candidate = expected[key]
            if row.get("scope_digest") != packet.get("scope_digest"):
                errors.append(f"scope_digest_mismatch:{key}")
            if row.get("passage_sha256") != candidate.get("passage_sha256"):
                errors.append(f"passage_hash_mismatch:{key}")
            if row.get("verdict") not in VERDICTS:
                errors.append(f"invalid_verdict:{key}")
            if row.get("actual_content_read") is not True:
                errors.append(f"passage_not_actually_read:{key}")
            if not row.get("reviewer") or not str(row.get("reason") or "").strip():
                errors.append(f"missing_review_provenance:{key}")
            basis = str(row.get("support_basis") or "").strip()
            verdict = row.get("verdict")
            if verdict in {"POTENTIAL_FULL_EXPOSURE", "POTENTIAL_PARTIAL_EXPOSURE"} and not basis:
                errors.append(f"potential_exposure_without_fact_basis:{key}")
            if verdict in {"NO_MATERIAL_OVERLAP", "RELATED_DISTINCT_SCOPE"} and basis:
                errors.append(f"nonexposure_with_support_basis:{key}")
            receipts[key] = row

    missing = sorted(set(expected) - set(receipts))
    if missing:
        errors.append(f"missing_candidate_reviews:{len(missing)}")

    # Optional references reduce repeated reading only for exact same scope and
    # exact same passage bytes; every candidate still needs its own receipt.
    for key, row in receipts.items():
        ref = row.get("content_review_ref")
        if not ref:
            continue
        ref_key = (ref.get("scope_id"), ref.get("candidate_id"))
        source = receipts.get(ref_key)
        if (source is None or ref_key[0] != key[0]
                or ref.get("scope_digest") != row.get("scope_digest")
                or ref.get("passage_sha256") != row.get("passage_sha256")
                or source.get("scope_digest") != row.get("scope_digest")
                or source.get("passage_sha256") != row.get("passage_sha256")
                or source.get("verdict") != row.get("verdict")
                or source.get("support_basis", "") != row.get("support_basis", "")
                or source.get("actual_content_read") is not True):
            errors.append(f"invalid_exact_content_reference:{key}")

    per_scope = {}
    for sid, packet in packet_by_scope.items():
        sr = [receipts[(sid, c["candidate_id"])] for c in packet["candidates"]
              if (sid, c["candidate_id"]) in receipts]
        verdicts = {r.get("verdict") for r in sr}
        if "UNCERTAIN" in verdicts:
            disposition = "HOLD_UNCERTAIN"
        elif verdicts & {"POTENTIAL_FULL_EXPOSURE", "POTENTIAL_PARTIAL_EXPOSURE"}:
            disposition = "HOLD_TRAIN_FACT_EXPOSURE"
        elif len(sr) != len(packet["candidates"]):
            disposition = "HOLD_REVIEW_INCOMPLETE"
        else:
            disposition = "NO_SHORTLISTED_TRAIN_FACT_EXPOSURE"
        per_scope[sid] = {
            "scope_id": sid, "disposition": disposition,
            "candidate_total": len(packet["candidates"]), "reviewed_candidates": len(sr),
            "potential_receipts": sum(r.get("verdict") in {"POTENTIAL_FULL_EXPOSURE", "POTENTIAL_PARTIAL_EXPOSURE"} for r in sr),
            "uncertain_receipts": sum(r.get("verdict") == "UNCERTAIN" for r in sr),
        }
    counts = Counter(r.get("verdict") for r in receipts.values())
    complete = not errors and len(receipts) == len(expected) and counts["UNCERTAIN"] == 0
    return {
        "schema": "train432-held-scope-exposure-human-review-verification-v1",
        "gate": "PASS_COMPLETE_BOUNDED_SCOPE_SCREEN" if complete else "HOLD_REVIEW_INCOMPLETE_OR_INVALID",
        "expected_pairs": len(expected), "reviewed_pairs": len(receipts),
        "counts": {v: counts.get(v, 0) for v in sorted(VERDICTS)},
        "scopes_without_shortlisted_exposure": sum(v["disposition"] == "NO_SHORTLISTED_TRAIN_FACT_EXPOSURE" for v in per_scope.values()),
        "scopes_with_potential_exposure": sum(v["disposition"] == "HOLD_TRAIN_FACT_EXPOSURE" for v in per_scope.values()),
        "scopes_uncertain": sum(v["disposition"] == "HOLD_UNCERTAIN" for v in per_scope.values()),
        "scope_dispositions": list(per_scope.values()), "errors": errors,
        "evaluation_authorized": False, "questions_authored": 0, "train_admitted": False,
        "limitations": [
            "A no-shortlist result is bounded by BM25 full-catalog retrieval plus reranker top-50; it is not exhaustive semantic proof.",
            "This gate does not close source, alias, relation, edition, or legal-effect obligations.",
            "No source scope is cleared and no validation/test question is authorized by this result.",
        ],
    }


def main() -> None:
    packets = load_jsonl(PACKETS)
    shard_paths = [SHARDS / f"reviewer-{name}.jsonl" for name in ("a", "b", "c")]
    review_paths = [REVIEW_DIR / f"reviewer-{name}.jsonl" for name in ("a", "b", "c")]
    if any(not p.is_file() for p in shard_paths):
        raise FileNotFoundError("missing_scope_review_shard")
    if any(not p.is_file() for p in review_paths):
        raise FileNotFoundError("missing_scope_review_receipt_file")
    shards = [load_jsonl(p) for p in shard_paths]
    reviews = [load_jsonl(p) for p in review_paths]
    assigned = [p["scope_id"] for group in shards for p in group]
    if len(assigned) != len(set(assigned)) or set(assigned) != {p["scope_id"] for p in packets}:
        raise ValueError("scope_shards_not_exact_disjoint_partition")
    result = verify(packets, reviews)
    print(json.dumps({k: v for k, v in result.items() if k != "scope_dispositions"}, ensure_ascii=False, indent=2))
    if result["errors"] or result["reviewed_pairs"] != result["expected_pairs"] or result["scopes_uncertain"]:
        raise SystemExit(2)
    inputs = [SCREEN / "manifest.json", PACKETS, SHARDS / "manifest.json",
              *shard_paths, *review_paths, Path(__file__)]
    digest = hashlib.sha256(b"".join(p.read_bytes() for p in inputs)).hexdigest()[:12]
    out = V3 / f"07-held-scope-exposure-review-verification-{digest}"
    verify_or_write_stage(out, result, inputs)


if __name__ == "__main__":
    main()
