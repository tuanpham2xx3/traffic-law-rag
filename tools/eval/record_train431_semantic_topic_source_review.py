"""Record independent source/PDF review of semantic-topic discovery packet v6."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKET = ROOT / "reports/train431-question-roles-v1/03-topic-gap-source-review-v6/candidate-source-review.jsonl"
PDF_AUDIT = ROOT / "reports/train431-question-roles-v1/04-candidate-pdf-binding-audit-v4/candidate-pdf-bindings.jsonl"
OUT = ROOT / "reports/train431-question-roles-v1/08-semantic-topic-source-review-v1"

DECISIONS = {
    1: ("PASS_TOPIC_SOURCE_CANDIDATE", "inspection_technical", "Inspection warning trigger when the registration certificate differs from the actual vehicle; parent list supports meaning.", [8]),
    2: ("PASS_TOPIC_SOURCE_CANDIDATE", "amendment_validity", "Previously filed inspection-facility applications continue under named prior decrees; source-relative only.", [19]),
    3: ("HOLD_OUT_OF_SCOPE", "unknown", "Clemency great-merit threshold, unrelated to road traffic.", [12]),
    4: ("HOLD_OUT_OF_SCOPE", "unknown", "Police recruitment notice and registration window, unrelated to road traffic.", [16]),
    5: ("HOLD_OUT_OF_SCOPE", "unknown", "Heading-only amendment on death-sentence execution.", [18]),
    6: ("HOLD_OUT_OF_SCOPE", "unknown", "Vocational, employment, and loan support for released prisoners.", [20]),
    7: ("HOLD_OUT_OF_SCOPE", "unknown", "Prosecutor wording in criminal-judgment execution rules.", [21]),
    8: ("HOLD_OUT_OF_SCOPE", "unknown", "Eligibility to work in the Chinese border region.", [22]),
    9: ("HOLD_OUT_OF_SCOPE", "unknown", "Passport/national immigration database response time; quote operative text is p.22, unit span overreaches p.23.", [22, 23]),
    10: ("HOLD_OUT_OF_SCOPE", "unknown", "Heading-only amendment on commune-level regular police.", [23]),
    11: ("HOLD_OUT_OF_SCOPE", "unknown", "Drug-rehabilitation functions reassigned to commune police.", [34]),
    12: ("HOLD_OUT_OF_SCOPE", "unknown", "Airport immigration-separation access control.", [37]),
    13: ("HOLD_OUT_OF_SCOPE", "unknown", "Prison work-training-site notification and supervision.", [39]),
    14: ("HOLD_OUT_OF_SCOPE", "unknown", "Grassroots-security-force injury/death aid, not a road-traffic case.", [40]),
    15: ("HOLD_OUT_OF_SCOPE", "unknown", "Prisoner reintegration publicity and education.", [43]),
    16: ("HOLD_OUT_OF_SCOPE", "unknown", "Evidence-storage warehouse budgeting and management.", [45]),
    17: ("HOLD_OUT_OF_SCOPE", "unknown", "International cooperation on drug rehabilitation and post-rehabilitation issues.", [2]),
    18: ("HOLD_OUT_OF_SCOPE", "unknown", "Heading-only amendment on honor restoration/compensation in national-security protection.", [3]),
    19: ("HOLD_OUT_OF_SCOPE", "unknown", "Aviation-security duties and services.", [4]),
    20: ("HOLD_OUT_OF_SCOPE", "unknown", "Environmental/resource crime-detection support.", [9]),
    21: ("HOLD_OUT_OF_SCOPE", "unknown", "Heading-only custody/detention database amendment.", [9]),
    22: ("HOLD_OUT_OF_SCOPE", "unknown", "Criminal-code drug-weight calculation, unrelated to traffic.", [10]),
    23: ("HOLD_OUT_OF_SCOPE", "unknown", "Heading-only amendment on Public Security organization/promotion.", [12]),
    24: ("HOLD_SOURCE_UNAPPROVED_AND_DUPLICATE", "amendment_validity", "TT19 transition/effect rule is source-relevant but near-verbatim semantic duplicate of TRAIN TT12 Article 32; TT19 source is unapproved overlay and current effect unassessed.", [6, 7]),
    25: ("HOLD_SOURCE_UNAPPROVED_OVERLAY", "amendment_validity", "PDF confirms replacement of TT12 Appendix IV, but TT19 source is unapproved overlay, train-ineligible, and relation/current-law closure is unassessed.", [5]),
}


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    if OUT.exists():
        raise SystemExit(f"Refusing to overwrite immutable receipt: {OUT}")
    candidates, audits = read_jsonl(PACKET), read_jsonl(PDF_AUDIT)
    if len(candidates) != 25 or set(DECISIONS) != set(range(1, 26)):
        raise SystemExit("candidate_or_decision_count_mismatch")
    audit_by_unit = {row["unit_id"]: row for row in audits}
    results = []
    for index, source in enumerate(candidates, 1):
        disposition, topic, reason, visual_pages = DECISIONS[index]
        audit = audit_by_unit[source["unit_id"]]
        if audit.get("pdf_binding_status") != "PASS_HASH_AND_PAGE_BOUNDS":
            raise SystemExit(f"pdf_hash_or_page_gate_failed:{index}")
        if max(visual_pages) > audit.get("actual_pdf_page_count", 0):
            raise SystemExit(f"visual_page_out_of_bounds:{index}")
        results.append({
            "packet_row": index, "unit_id": source["unit_id"],
            "component_id": source["component_id"], "instrument_id": source["instrument_id"],
            "family": source["family"], "candidate_topic": source["audit_topic_hypothesis"],
            "reviewed_topic": topic, "disposition": disposition, "review_note": reason,
            "visual_pages_checked": visual_pages,
            "pdf_hash_matches_manifest": audit["actual_pdf_sha256"] == audit["expected_pdf_sha256"],
            "pdf_binding_status": audit["pdf_binding_status"],
            "authoring_authorized": False,
        })
    counts = Counter(row["disposition"] for row in results)
    plausible = [row for row in results if row["disposition"] == "PASS_TOPIC_SOURCE_CANDIDATE"]
    summary = {
        "schema": "train431-semantic-topic-source-review-v1",
        "gate": "HOLD_SOURCE_APPROVAL_AND_EVAL_COMPONENT_ISOLATION",
        "passed": False,
        "reviewed_rows": len(results), "row_dispositions": dict(counts),
        "topic_relevant_source_candidates": len(plausible),
        "source_approval_and_current_validity": "NOT_ASSESSED for ND-166 and ND-184; TT-19-2026-BXD is explicitly unapproved_overlay_draft/manual_review_required/train_eligible=false",
        "new_B1_source_admissions": 0,
        "pdf_hash_and_page_bounds": "25/25 PASS",
        "visual_review": "all 25 candidate row page locators visually inspected across two independent reviewer shards",
        "questions_created": 0, "candidate_pools_created": 0, "split_frozen": False,
        "provider_calls": 0, "optimizer_steps": 0, "authoring_authorized": False,
        "locked_test_note": "This source-only review did not inspect evaluation pools or locked-test content. A separate accidental test-item exposure occurred earlier in this session and is recorded in the parent status/plan; do not claim the original test is blind to this session.",
        "remaining_blockers": [
            "registration_plates, sanctions_violations, and licensing_points_training have no source candidate meeting current review minima",
            "amendment_validity remains below five and current effect closure is not assessed",
            "candidate source approvals/admissions are not certified for the two plausible ND-166 candidates",
            "evaluation-v2 component split and locked-test separation are not frozen",
        ],
    }
    OUT.mkdir(parents=True)
    (OUT / "reviewed-candidates.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in results), encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    lines = [
        "# TRAIN431 semantic-topic source review v1", "",
        "The 25-row phrase-based discovery packet received independent source/context/PDF review. This is not a question set or an evaluation split.", "",
        f"- Decisions: `{dict(counts)}`.",
        "- PDF hashes and physical page bounds: **25/25 PASS**; all candidate page locators were visually inspected.",
        "- Two passages are topically plausible (ND-166 inspection warning and source-relative transition), but source approval/current validity are not assessed; **0 new B1 source admissions**.",
        "- ND-184 lexical hits are false positives for this review; TT-19 hits remain held as unapproved overlay and/or semantic duplicate.",
        "- No question, pool, split, or training data was created or changed.",
        "- Locked-test exposure from a separate broad-search incident is documented in the parent status and plan; this source-only review did not inspect it.", "",
        "**HOLD.** The discovery expansion did not close underfilled topics or authorize all-case evaluation authoring.", "",
    ]
    (OUT / "STATUS.md").write_text("\n".join(lines), encoding="utf-8")
    manifest = {
        "schema": "train431-semantic-topic-source-review-manifest-v1",
        "input_hashes": {"candidate_packet": sha(PACKET), "pdf_audit": sha(PDF_AUDIT), "reviewer_source_packet": sha(PACKET)},
        "output_hashes": {name: sha(OUT / name) for name in ["reviewed-candidates.jsonl", "summary.json", "STATUS.md"]},
        "review_basis": "two independent reviewer shards; decisions transcribed from per-row reports",
        "provider_calls": 0, "optimizer_steps": 0, "authoring_authorized": False,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
