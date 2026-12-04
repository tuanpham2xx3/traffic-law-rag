"""Fail-closed verifier for human review of the full-corpus TRAIN-neighbor shortlist."""
from __future__ import annotations

import json
import hashlib
import re
from collections import Counter
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest

V3 = ROOT / "reports/train432-pretrain-v3"
PACKETS = V3 / "07-train-exposure-review-packets-v1/review-packets.jsonl"
REVIEW_DIR = V3 / "07-train-exposure-reviews"
OUT = V3 / "07-train-exposure-review-verification-v1"
VERDICTS = {"POTENTIAL_FULL_EXPOSURE", "POTENTIAL_PARTIAL_EXPOSURE", "RELATED_DISTINCT_SCOPE", "NO_MATERIAL_OVERLAP", "UNCERTAIN"}


def has_encoding_damage(text: str) -> bool:
    return "\ufffd" in text or bool(re.search(r"\w\?\w|\?\?[A-Za-zÀ-ỹ]", text))


def verify(packets: list[dict], review_groups: list[list[dict]]) -> dict:
    expected = {(p["query_id"], c["candidate_id"]): c for p in packets for c in p["candidates"]}
    packet_by_query = {p["query_id"]: p for p in packets}
    receipts = {}
    errors = []
    for group in review_groups:
        for r in group:
            key = (r.get("query_id"), r.get("candidate_id"))
            if key not in expected:
                errors.append(f"unexpected_pair:{key}")
                continue
            if key in receipts:
                errors.append(f"duplicate_review:{key}")
                continue
            candidate = expected[key]
            query = packet_by_query[key[0]]
            if r.get("passage_sha256") != candidate.get("passage_sha256"):
                errors.append(f"passage_hash_mismatch:{key}")
            if r.get("verdict") not in VERDICTS:
                errors.append(f"invalid_verdict:{key}")
            idxs = r.get("supported_eval_fact_indices")
            n = len(query["required_facts"])
            if not isinstance(idxs, list) or any(type(i) is not int or i < 0 or i >= n for i in idxs) or len(set(idxs)) != len(idxs):
                errors.append(f"invalid_eval_fact_indices:{key}")
                idxs = []
            verdict = r.get("verdict")
            if verdict == "NO_MATERIAL_OVERLAP" and idxs:
                errors.append(f"no_overlap_with_fact_support:{key}")
            if verdict == "RELATED_DISTINCT_SCOPE" and idxs:
                errors.append(f"distinct_scope_with_fact_support:{key}")
            if verdict == "POTENTIAL_FULL_EXPOSURE" and set(idxs) != set(range(n)):
                errors.append(f"full_exposure_missing_eval_fact:{key}")
            if verdict == "POTENTIAL_PARTIAL_EXPOSURE" and not idxs:
                errors.append(f"partial_exposure_without_eval_fact:{key}")
            if r.get("actual_content_read") is not True or not r.get("reason") or not r.get("reviewer"):
                errors.append(f"missing_manual_review_evidence:{key}")
            if has_encoding_damage(str(r.get("reason") or "")):
                errors.append(f"review_reason_encoding_damage:{key}")
            receipts[key] = r
    missing = sorted(set(expected) - set(receipts))
    if missing:
        errors.append(f"missing_candidate_reviews:{len(missing)}")
    identical_content_decisions: dict[tuple[str, str], set[tuple[str, tuple[int, ...]]]] = {}
    for (qid, _candidate_id), receipt in receipts.items():
        packet = packet_by_query[qid]
        candidate = next(c for c in packet["candidates"] if c["candidate_id"] == _candidate_id)
        key = (qid, str(candidate.get("passage_sha256")))
        indices = tuple(receipt.get("supported_eval_fact_indices") or [])
        identical_content_decisions.setdefault(key, set()).add((str(receipt.get("verdict")), indices))
    for key, decisions in identical_content_decisions.items():
        if len(decisions) > 1:
            errors.append(f"identical_content_decision_conflict:{key}")
    by_query = {}
    for qid, packet in packet_by_query.items():
        qr = [receipts[(qid, c["candidate_id"])] for c in packet["candidates"] if (qid, c["candidate_id"]) in receipts]
        verdicts = {r["verdict"] for r in qr}
        if "UNCERTAIN" in verdicts:
            disposition = "HOLD_UNCERTAIN"
        elif verdicts & {"POTENTIAL_FULL_EXPOSURE", "POTENTIAL_PARTIAL_EXPOSURE"}:
            disposition = "HOLD_POTENTIAL_TRAIN_FACT_EXPOSURE"
        else:
            disposition = "CLEAR_AFTER_BOUNDED_MULTI_CHANNEL_SCREEN"
        by_query[qid] = {"query_id": qid, "split": packet["split"], "disposition": disposition,
                         "reviewed_candidates": len(qr), "candidate_total": len(packet["candidates"]),
                         "potential_exposure_receipt_count": sum(r["verdict"] in {"POTENTIAL_FULL_EXPOSURE", "POTENTIAL_PARTIAL_EXPOSURE"} for r in qr),
                         "uncertain_receipt_count": sum(r["verdict"] == "UNCERTAIN" for r in qr)}
    counts = Counter(r.get("verdict") for r in receipts.values())
    return {
        "schema": "train432-train-exposure-human-review-verification-v1",
        "gate": "PASS_COMPLETE_BOUNDED_HUMAN_REVIEW" if not errors and len(receipts) == len(expected) else "HOLD_REVIEW_INCOMPLETE_OR_INVALID",
        "expected_pairs": len(expected), "reviewed_pairs": len(receipts),
        "counts": {v: counts.get(v, 0) for v in sorted(VERDICTS)},
        "query_dispositions": list(by_query.values()),
        "queries_clear_after_bounded_screen": sum(x["disposition"] == "CLEAR_AFTER_BOUNDED_MULTI_CHANNEL_SCREEN" for x in by_query.values()),
        "queries_with_potential_exposure": sum(x["disposition"] == "HOLD_POTENTIAL_TRAIN_FACT_EXPOSURE" for x in by_query.values()),
        "queries_uncertain": sum(x["disposition"] == "HOLD_UNCERTAIN" for x in by_query.values()),
        "errors": errors,
        "evaluation_authorized": False,
        "limitations": ["This is a human-reviewed candidate shortlist generated by full-catalog BM25 and a baseline reranker over BM25 top-50.",
                        "A clear disposition is bounded evidence, not exhaustive proof against every possible semantic paraphrase.",
                        "Potential exposures require independent adjudication or a new isolated evaluation case; no flag is automatically opened."],
    }


def main() -> None:
    packets = load_jsonl(PACKETS)
    all_paths = sorted(REVIEW_DIR.glob("reviewer-*.jsonl")) if REVIEW_DIR.exists() else []
    corrected = {p.stem.split("-corrected", 1)[0]: p for p in all_paths if "-corrected" in p.stem}
    base_paths = [p for p in all_paths if "-corrected" not in p.stem]
    # An immutable corrected full-shard derivative supersedes its source shard.
    # The original remains available and is not edited.
    paths = sorted(corrected.get(p.stem, p) for p in base_paths)
    paths.extend(sorted(p for base, p in corrected.items() if not any(q.stem == base for q in base_paths)))
    paths = sorted(set(paths))
    if not paths:
        raise FileNotFoundError("no_train_exposure_review_receipts")
    groups = [load_jsonl(path) for path in paths]
    result = verify(packets, groups)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["errors"]:
        raise SystemExit(2)
    extra_inputs = []
    for path in paths:
        if "-corrected" in path.stem:
            sidecar = path.with_name(path.stem + ".manifest.json")
            if sidecar.is_file():
                extra_inputs.append(sidecar)
    extra_inputs.extend(REVIEW_DIR.glob("*adjudication*.jsonl"))
    stage_inputs = sorted(set([PACKETS, *paths, *extra_inputs, Path(__file__)]))
    digest = hashlib.sha256(b"".join(p.read_bytes() for p in stage_inputs)).hexdigest()[:12]
    out = V3 / f"07-train-exposure-review-verification-{digest}"
    if out.exists():
        stage_errors = _verify_stage_manifest(out)
        if stage_errors:
            raise ValueError(f"existing_verification_stage_invalid:{stage_errors}")
    else:
        write_stage(out, {"summary.json": {k: v for k, v in result.items() if k != "query_dispositions"},
                      "query-dispositions.jsonl": result["query_dispositions"]},
                schema=result["schema"], inputs=stage_inputs, passed=True)


if __name__ == "__main__":
    main()
