"""Add evidence-specific reasons to ten C-shard receipts with blank explanations.

The verdicts and fact indices remain unchanged. The original and v2 derivative
are immutable; this emits a full corrected v3 shard plus hash-bound adjudication.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl

V3 = ROOT / "reports/train432-pretrain-v3"
REVIEW = V3 / "07-train-exposure-reviews"
PACKETS = V3 / "07-train-exposure-review-packets-v1/review-packets.jsonl"
PARENT = REVIEW / "reviewer-c-corrected-v2.jsonl"
ADJ = REVIEW / "c-reason-adjudication-v1.jsonl"
OUTPUT = REVIEW / "reviewer-c-corrected-v3.jsonl"
MANIFEST = REVIEW / "reviewer-c-corrected-v3.manifest.json"

REASONS = {
    "baseline::582f62bf674c5faa231a": "This passage specifies the minimum area and shared-use obstruction rule for a fixed emissions-testing facility; it does not state the roadside CSGT inspection sequence or its checklist.",
    "baseline::ddd7467d445e46ea79de": "This is the same fixed emissions-testing facility area/shared-use requirement, not the order or list of items for a roadside vehicle-condition inspection.",
    "final::all33-r26-042": "This general scope clause lists road-safety subject areas; it does not prescribe the sequence or items used by CSGT to inspect vehicle condition.",
    "final::coverage_e35e80dcd225462b": "This passage concerns facility setup for emissions testing and obstruction-free shared use, not a roadside inspection procedure or its checklist.",
    "final::all33-r26-032": "This provision concerns the Vehicle Registration Department's annual reporting duties; it does not describe CSGT's vehicle-inspection sequence or inspection items.",
    "final::s500_0081": "This passage gives the area requirement for a fixed emissions-testing station and a condition for shared use; it does not state the roadside inspection order or checklist.",
    "final::missing12-next50-035": "This amendment sets an oral/question-and-answer testing accommodation for a specific licence-knowledge exam group; it does not address roadside vehicle-condition checks.",
    "baseline::51a171589b6690cb2a26": "This is a training-attendance and course-assessment eligibility rule, not a CSGT roadside inspection sequence or list of vehicle-condition items.",
    "baseline::d16c0792521f8ea843aa": "This provision authorizes use of weight-control infrastructure for monitoring and enforcement; it does not specify the roadside vehicle inspection order or checklist.",
    "final::wave9-017": "This provision governs attendance and assessment in a training course; it does not state how CSGT checks vehicle condition or the items checked.",
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    for path in (ADJ, OUTPUT, MANIFEST):
        if path.exists():
            raise FileExistsError(f"immutable_output_exists:{path}")
    rows = load_jsonl(PARENT)
    packets = {p["query_id"]: p for p in load_jsonl(PACKETS)}
    by_pair = {(r["query_id"], r["candidate_id"]): r for r in rows}
    if len(rows) != 900 or len(by_pair) != len(rows):
        raise ValueError("unexpected_or_duplicate_parent_rows")
    packet_candidates = {
        (p["query_id"], c["candidate_id"]): c
        for p in packets.values() for c in p["candidates"]
    }
    target_qid = "v3-test-092"
    adjudications = []
    updated = dict(by_pair)
    for cid, reason in REASONS.items():
        key = (target_qid, cid)
        if key not in by_pair or key not in packet_candidates:
            raise ValueError(f"missing_target_receipt_or_candidate:{key}")
        old = by_pair[key]
        candidate = packet_candidates[key]
        if old.get("reason") or old.get("actual_content_read") is not True:
            raise ValueError(f"target_not_blank_or_not_read:{key}")
        if old.get("passage_sha256") != candidate.get("passage_sha256"):
            raise ValueError(f"candidate_hash_mismatch:{key}")
        revised = dict(old)
        revised["reason"] = reason
        revised["adjudication_source"] = "c-reason-adjudication-v1"
        updated[key] = revised
        adjudications.append({
            "query_id": target_qid, "candidate_id": cid,
            "passage_sha256": old["passage_sha256"],
            "parent_verdict": old["verdict"],
            "supported_eval_fact_indices": old["supported_eval_fact_indices"],
            "reason": reason, "actual_content_read": True,
            "reviewer": "reviewer-root-independent",
        })
    if len(REASONS) != 10:
        raise ValueError("unexpected_adjudication_count")
    ordered = [updated[(r["query_id"], r["candidate_id"])] for r in rows]
    ADJ.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in adjudications), encoding="utf-8")
    OUTPUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in ordered), encoding="utf-8")
    manifest = {
        "schema": "train432-train-exposure-review-c-corrected-v3",
        "parent_sha256": sha(PARENT.read_bytes()),
        "packet_sha256": sha(PACKETS.read_bytes()),
        "adjudication_sha256": sha(ADJ.read_bytes()),
        "output_sha256": sha(OUTPUT.read_bytes()),
        "receipt_count": len(ordered), "reason_rows_added": len(adjudications),
        "verdicts_or_fact_indices_changed": False,
        "evaluation_authorized": False, "train_admitted": False,
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
