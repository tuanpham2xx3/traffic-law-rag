"""Record the independent review of supplemental TRAIN431 topic-source candidates.

This is a source-only receipt. It never reads evaluation questions, pools,
labels, or locked-test content. It cannot authorize questions, pools, or splits.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKET = ROOT / "reports/train431-question-roles-v1/03-topic-gap-source-review-v5/candidate-source-review.jsonl"
PDF_AUDIT = ROOT / "reports/train431-question-roles-v1/04-candidate-pdf-binding-audit-v3/candidate-pdf-bindings.jsonl"
PRIOR = ROOT / "reports/train431-question-roles-v1/06-independent-all-topic-source-review-v3/unique-unit-dispositions.jsonl"
OUT = ROOT / "reports/train431-question-roles-v1/07-independent-underfilled-source-review-v5"
PRIOR_PACKET = ROOT / "reports/train431-question-roles-v1/03-topic-gap-source-review-v4/candidate-source-review.jsonl"

# Dispositions and visual page checks supplied by independent reviewers.
# Existing source metadata is retained; source approval is checked separately from visual passage verification.
DECISIONS = {
    1: ("PASS_SOURCE_CANDIDATE", "inspection_technical", "Art.19(2): end-of-life disposition; retain parent list for context.", [14]),
    2: ("HOLD_SOURCE_UNAPPROVED_OVERLAY", "amendment_validity", "Transition rule is visible on p.19, but TT-12 source is marked unapproved_overlay_draft, manual_review_required, and train-ineligible; do not count until source approval.", [19, 20]),
    3: ("HOLD", "out_of_scope", "Amnesty procedure amendment; unrelated to road traffic.", [15]),
    4: ("HOLD", "out_of_scope", "Police recruitment and screening; unrelated to road traffic.", [16]),
    5: ("HOLD", "out_of_scope", "Execution, burial, and family notification for sentenced persons.", [18]),
    6: ("HOLD", "out_of_scope", "Reintegration support for released prisoners.", [20, 21]),
    7: ("HOLD", "out_of_scope", "Border-region travel-document procedure.", [22]),
    8: ("HOLD", "out_of_scope", "Voluntary drug-rehabilitation application.", [24, 25]),
    9: ("HOLD", "out_of_scope", "Prison labor/training-facility construction.", [38]),
    10: ("HOLD", "out_of_scope", "Community-security-force benefit procedure.", [40]),
    11: ("HOLD", "out_of_scope", "Prisoner classification after temporary extraction.", [42, 43]),
    12: ("HOLD", "out_of_scope", "Aviation-security management responsibility.", [7]),
    13: ("HOLD", "out_of_scope", "Environmental enforcement in agriculture, forestry, and fisheries.", [9]),
    14: ("PASS_SOURCE_CANDIDATE", "transport_business", "Art.77(3): cargo-loader responsibility; distinct claim, with TRAIN-neighbor review noted.", [64]),
    15: ("PASS_SOURCE_CANDIDATE", "road_infrastructure", "Art.81(7): inspection, complaints, reports, and violation handling in road activity.", [66]),
    16: ("PASS_SOURCE_CANDIDATE", "traffic_rules_safety", "Art.72(1)(d): driver right to report violations; not a sanction.", [46]),
    17: ("PASS_SOURCE_CANDIDATE", "traffic_rules_safety", "Traffic police response to congestion; distinct traffic-safety candidate.", [50]),
    18: ("HOLD", "sanctions_violations", "Genuine traffic provision but generic state-management item near TRAIN patrol/scope passages.", [56]),
    19: ("HOLD", "out_of_scope", "Generic violations in a managed area; no road-traffic-specific scope.", [18]),
    20: ("HOLD", "out_of_scope", "Commune-police institutional role, unrelated to road traffic.", [23]),
    21: ("HOLD", "out_of_scope", "Compulsory rehabilitation dossier field.", [29]),
    22: ("HOLD", "out_of_scope", "Airport isolation-zone credentials and security.", [37]),
    23: ("HOLD", "out_of_scope", "Prison work-area security and incident handling.", [39]),
    24: ("HOLD", "out_of_scope", "Prisoner classification.", [42]),
    25: ("HOLD", "out_of_scope", "Immigration authority's air-transport ban.", [5]),
    26: ("HOLD", "out_of_scope", "Environmental, resource, and food-safety crime prevention.", [8]),
    27: ("HOLD", "out_of_scope", "Police officer promotion criteria.", [12]),
    28: ("HOLD", "out_of_scope", "Prisoner-status evidence and documentation.", [13, 14]),
    29: ("HOLD", "out_of_scope", "Replacement form for joining People's Public Security.", [17]),
    30: ("HOLD", "out_of_scope", "Police duties related to death-penalty execution and burial.", [18]),
    31: ("HOLD", "out_of_scope", "Criminal-sentence reintegration amendment heading.", [18]),
    32: ("HOLD", "out_of_scope", "Unrelated criminal-sentence amendment; PDF says 'chi tiết', OCR says 'chỉ tiết'.", [21]),
    33: ("HOLD", "out_of_scope", "Criminal-judgment execution database.", [21]),
    34: ("HOLD", "out_of_scope", "Amendment to travel-document form for children under 14.", [22]),
    35: ("HOLD", "out_of_scope", "Passport and immigration-document procedure.", [22]),
    36: ("HOLD", "out_of_scope", "Commune-police organization and authority; no traffic rule.", [23]),
    37: ("HOLD", "out_of_scope", "Drug-rehabilitation service dossier.", [26]),
    38: ("HOLD", "out_of_scope", "Only an article-title change; no substantive road duty.", [37, 38]),
    39: ("HOLD", "out_of_scope", "Prison labor, vocational guidance, and training; excerpt truncates mid-provision.", [38]),
    40: ("HOLD", "out_of_scope", "Security-force benefit for illness, injury, or death; not identified as a traffic case.", [40]),
    41: ("HOLD", "out_of_scope", "Criminal-judgment execution amendment heading.", [41]),
    42: ("HOLD", "out_of_scope", "Civil-judgment evidence/document warehouse organization.", [44]),
    43: ("HOLD", "out_of_scope", "Customs authority wording repeal.", [2]),
    44: ("HOLD", "out_of_scope", "Military-unit property compensation authority; not traffic compensation.", [3]),
    45: ("HOLD", "out_of_scope", "Airport security and emergency plan.", [7]),
    46: ("HOLD", "out_of_scope", "Repeal in criminal-judgment execution rules.", [9]),
    47: ("HOLD", "out_of_scope", "Detention data management.", [9, 10]),
}


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    if OUT.exists():
        raise SystemExit(f"Refusing to overwrite immutable receipt: {OUT}")
    packet, pdf_rows, prior = read_jsonl(PACKET), read_jsonl(PDF_AUDIT), read_jsonl(PRIOR)
    prior_packet = read_jsonl(PRIOR_PACKET)
    if len(packet) != 47 or set(DECISIONS) != set(range(1, 48)):
        raise SystemExit("supplemental_packet_or_decision_count_mismatch")
    pdf_by_unit = {r["unit_id"]: r for r in pdf_rows}
    prior_pass = {r["unit_id"] for r in prior if r.get("counted_as_source_candidate")}
    prior_component_by_unit = {r["unit_id"]: r["component_id"] for r in prior_packet}
    reviewed = []
    for row_no, source in enumerate(packet, 1):
        status, topic, rationale, visual_pages = DECISIONS[row_no]
        binding = pdf_by_unit.get(source["unit_id"])
        if not binding or binding.get("pdf_binding_status") != "PASS_HASH_AND_PAGE_BOUNDS":
            raise SystemExit(f"pdf_binding_not_pass:{row_no}:{source['unit_id']}")
        if not set(visual_pages).issubset(set(source.get("physical_pages") or [])):
            # Reviewer pages may narrow a multi-page text span; require the pages
            # remain inside the pinned PDF rather than silently changing source locators.
            if max(visual_pages) > binding.get("actual_pdf_page_count", 0):
                raise SystemExit(f"visual_page_out_of_pdf_bounds:{row_no}")
        reviewed.append({
            "packet_row": row_no, "unit_id": source["unit_id"],
            "component_id": source["component_id"], "instrument_id": source["instrument_id"],
            "family": source["family"], "candidate_topic_hypothesis": source["audit_topic_hypothesis"],
            "reviewed_topic": topic, "disposition": status, "rationale": rationale,
            "pdf_binding_status": binding["pdf_binding_status"],
            "pdf_sha256_matches_manifest": binding["actual_pdf_sha256"] == binding["expected_pdf_sha256"],
            "visual_pages_checked": visual_pages,
            "overlaps_prior_accepted_source_unit": source["unit_id"] in prior_pass,
            "authoring_authorized": False,
        })
    strict = [r for r in reviewed if r["disposition"] == "PASS_SOURCE_CANDIDATE"]
    if any(r["overlaps_prior_accepted_source_unit"] for r in strict):
        raise SystemExit("supplemental_candidate_overlaps_prior_accepted_source_unit")
    topic_counts = Counter(r["reviewed_topic"] for r in strict)
    prior_components = {prior_component_by_unit[unit_id] for unit_id in prior_pass if unit_id in prior_component_by_unit}
    combined_components = prior_components | {r["component_id"] for r in strict}
    baseline = {"registration_plates": 1, "inspection_technical": 17, "fees_finance": 6,
                "road_infrastructure": 8, "transport_business": 3,
                "traffic_rules_safety": 12, "amendment_validity": 2}
    combined = Counter(baseline) + topic_counts
    summary = {
        "schema": "train431-underfilled-source-review-v2",
        "gate": "HOLD_EVAL_V2_SOURCE_COVERAGE_AND_SPLIT",
        "passed": False,
        "supplemental_rows_reviewed": 47,
        "row_dispositions": dict(Counter(r["disposition"] for r in reviewed)),
        "reviewer_shard_count_conflict": "RESOLVED: reviewer confirmed the detailed row list has five PASS (rows 1, 2, 14, 15, 16); aggregate four-PASS count was a typo. Row 2 is separately excluded because source approval is not assessed.",
        "strict_new_source_candidates": len(strict),
        "citation_locator_note": "Row 2 quote is visually present on p.19 and metadata spans pp.19-20, but the source is unapproved and remains HOLD; no source metadata was mutated.",
        "prior_row40_locator_advisory": "Prior packet row 40 remains HOLD and is not counted; reviewer follow-up notes operative text is on p.40, source unit spans pp.40-41, and a trailing '41' in the quote is a page-number artifact. Correct source boundary before any future reuse.",
        "combined_unique_components": len(combined_components),
        "strict_new_source_topic_counts": dict(sorted(topic_counts.items())),
        "combined_with_prior_85_row_review": {"strict_candidates": sum(combined.values()), "topic_counts": dict(sorted(combined.items()))},
        "remaining_topics_below_five_strict_sources": [t for t in ["registration_plates", "sanctions_violations", "licensing_points_training", "amendment_validity"] if combined.get(t, 0) < 5],
        "provider_calls": 0, "optimizer_steps": 0, "questions_created": 0,
        "candidate_pools_created": 0, "split_frozen": False,
        "authoring_authorized": False,
        "locked_test_note": "During this session a broad text search accidentally printed one locked-test pool item. No file was changed, no training/metric used that item, and it is excluded from all source-review decisions. Treat the original locked test as exposed to this review session; do not claim it remained blind here.",
        "next_action": "Expand sources for registration, sanctions, licensing points, and amendment validity; screen table units only after component isolation can be proven without opening locked-test content; then rebuild and independently freeze a disjoint eval-v2 split.",
    }
    OUT.mkdir(parents=True)
    (OUT / "reviewed-candidates.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in reviewed), encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    lines = [
        "# TRAIN431 supplemental source review", "",
        "Independent review of 47 additional source candidates. This is source screening only; no questions, pools, splits, or TRAIN admissions were created.", "",
        f"- Row decisions: **{summary['row_dispositions']}**.",
        f"- Strict additional source candidates: **{len(strict)}**; the transition candidate is excluded because its source is an unapproved overlay.",
        f"- Combined strict candidate count across the two source-review packets: **{sum(combined.values())}**.",
        f"- Combined topic counts: `{dict(sorted(combined.items()))}`.",
        f"- Still below five candidates: `{summary['remaining_topics_below_five_strict_sources']}`.",
        "- PDF SHA/page binding: all 47/47 pass; visual page checks recorded per candidate.",
        "- Evaluation-v2 split remains unfrozen; current-law/effect closure remains uncertified.",
        "- A locked-test pool item was accidentally surfaced by a broad search in this session. It was not used, changed, or scored. The test must not be described as blind to this session.", "",
        "## Decision", "",
        "**HOLD.** The packet rejects many lexical false positives from ND-184. The few accepted candidates do not close topic gaps, create evaluation cases, or authorize evaluation authoring. Continue with source discovery and split isolation; do not reuse the exposed original test as a blind estimate.", "",
        "See `reviewed-candidates.jsonl` for candidate-level decisions and `summary.json` for machine-readable counts.", "",
    ]
    (OUT / "STATUS.md").write_text("\n".join(lines), encoding="utf-8")
    manifest = {
        "schema": "train431-underfilled-source-review-manifest-v2",
        "input_hashes": {"candidate_packet": sha(PACKET), "pdf_audit": sha(PDF_AUDIT), "prior_review": sha(PRIOR), "prior_packet": sha(PRIOR_PACKET)},
        "output_hashes": {name: sha(OUT / name) for name in ["reviewed-candidates.jsonl", "summary.json", "STATUS.md"]},
        "review_basis": "three independent visual/source reviewers; exact decisions transcribed into DECISIONS",
        "provider_calls": 0, "optimizer_steps": 0, "questions_created": 0,
        "candidate_pools_created": 0, "authoring_authorized": False,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
