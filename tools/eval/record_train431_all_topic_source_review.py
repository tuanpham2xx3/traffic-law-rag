"""Record independent source-review dispositions for the all-topic packet.

The decisions were supplied by three independent reviewers. The script joins
those decisions to the immutable candidate packet and refuses to overwrite.
It does not change source text, questions, pools, split assignments, or test data.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKET = ROOT / "reports/train431-question-roles-v1/03-topic-gap-source-review-v4/candidate-source-review.jsonl"
PDF_AUDIT = ROOT / "reports/train431-question-roles-v1/04-candidate-pdf-binding-audit-v2/candidate-pdf-bindings.jsonl"
OUT = ROOT / "reports/train431-question-roles-v1/06-independent-all-topic-source-review-v3"
SPLIT_PROPOSAL = ROOT / "reports/train431-question-roles-v1/02-eval-v2-feasibility/component-split-proposal.jsonl"
R6_UNITS = ROOT / "reports/all33-coverage-v2-r6/02-answer-units/answer-units.jsonl"
TABLE_CONTEXT = ROOT / "reports/train432-ready-to-train-v1/08-context-corpus-v3/chunks.jsonl"

# Row numbers are 1-based positions in the immutable source-review packet.
PASS_ROWS = (
    set(range(1, 30)) - {3, 4, 12, 26, 27, 28}
    | set(range(30, 58)) - {32, 40, 41, 44, 46, 47, 48, 50, 51, 52, 53, 56, 57}
    | set(range(61, 73)) | {75, 76}
)
RECLASSIFIED = {
    2: ("inspection_technical", None),
    5: ("transport_business", "traffic_rules_safety"),
    6: ("traffic_rules_safety", None),
    36: ("traffic_rules_safety", None),
    37: ("traffic_rules_safety", None),
    39: ("inspection_technical", None),
    49: ("inspection_technical", None),
    54: ("traffic_rules_safety", None),
    55: ("inspection_technical", None),
    57: ("transport_business", None),
    62: ("inspection_technical", None),
    75: ("road_infrastructure", None),
    76: ("inspection_technical", None),
}
HOLD_REASONS = {
    3: "Out of road-traffic scope: public-security/military-service amendment; cited numeral 16 is a page number; locator narrowed to p15 only.",
    4: "Out of scope: drug-rehabilitation provider registration.",
    12: "Quote has chapter-heading bleed and the point only cross-refers to other duties; insufficient standalone answerability until rebuilt.",
    26: "Out of scope: drug-rehabilitation cost reimbursement.",
    27: "Out of scope: prison earnings/accounting.",
    28: "Out of scope: commune security-force equipment funding.",
    32: "Potential semantic near-neighbor to TRAIN parking-facility location; distinguish terminal/interchange siting before use.",
    40: "Generic compliance statement without a concrete answer fact; duplicate source unit appears again at row 57.",
    41: "Adjacent four-wheel commercial-transport conditions overlap TRAIN families; needs a distinct fact/query.",
    44: "Generic cross-reference with no concrete operational answer.",
    46: "Semantic neighbor to TRAIN rescue-service classification; distinct rule needs explicit contrast.",
    47: "Generic software/compliance statement; weak standalone evaluation target.",
    48: "Related to TRAIN quadricycle Article 48 conditions; resolve parent/subfact overlap.",
    50: "Out of scope: drug-rehabilitation decree amendment.",
    51: "Out of scope: aviation-security enforcement.",
    52: "Out of scope: environment/agriculture enforcement and information exchange.",
    53: "Semantic near-neighbor to TRAIN military/police exemption; distinguish oversight scope before use.",
    56: "Only names traffic-safety works in a category list; too thin as a standalone evaluation target.",
    57: "Duplicate of row 40/unit au::1206ce00edb95916e1d74b1c.",
    58: "Generic cross-reference with no concrete independently answerable duty; near four-wheel business-transport TRAIN cases.",
    59: "Near-semantic overlap with TRAIN ambulance equipment/dashcam fact; resolve exact fact distinction.",
    60: "Near-semantic overlap with TRAIN overweight/load-limit facts; resolve exact threshold/fact distinction.",
    73: "PDF passage is legible but source metadata marks unapproved overlay draft/manual review/train-ineligible.",
    74: "PDF passage is legible but source metadata marks unapproved overlay draft/manual review/train-ineligible; amendment target binding also unresolved.",
    77: "Out of road-traffic scope: local-authority/MPS security powers.",
    78: "Out of scope: criminal sentence/prisoner documentation.",
    79: "Out of scope: service-member discharge/hand-off.",
    80: "Out of scope: state-secrets staffing assignments.",
    81: "Out of scope: security/order duties.",
    82: "Out of scope: post-prison-release supervision/social services.",
    83: "Out of scope: prosecutor jurisdiction wording.",
    84: "Out of scope: criminal-enforcement data.",
    85: "Out of scope: police procedure repeal with no road-traffic norm.",
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    if OUT.exists():
        raise SystemExit(f"Refusing to overwrite immutable review receipt: {OUT}")
    candidates = read_jsonl(PACKET)
    pdf_rows = {r["unit_id"]: r for r in read_jsonl(PDF_AUDIT)}
    split_by_component = {r["component_id"]: r["split"] for r in read_jsonl(SPLIT_PROPOSAL)}
    r6_units = read_jsonl(R6_UNITS)
    table_chunks = [r for r in read_jsonl(TABLE_CONTEXT)
                    if r.get("rendering") == "generic full-row with exact column headers, nearest source heading and unit"]
    eligible_table_units = [r for r in r6_units if r.get("type") == "unverified_table_fact" and r.get("disposition") == "eligible"]
    if len(candidates) != 85:
        raise SystemExit(f"unexpected_candidate_row_count:{len(candidates)}")
    if not PASS_ROWS.isdisjoint(HOLD_REASONS):
        raise SystemExit("row_disposition_conflict")
    if PASS_ROWS | set(HOLD_REASONS) != set(range(1, 86)):
        raise SystemExit("review_rows_not_fully_disposed")

    reviewed = []
    unit_records: dict[str, list[dict]] = defaultdict(list)
    topic_counts: Counter[str] = Counter()
    for row_no, candidate in enumerate(candidates, 1):
        row_status = "PASS_SOURCE_CANDIDATE" if row_no in PASS_ROWS else "HOLD"
        corrected_topic, secondary_topic = RECLASSIFIED.get(row_no, (candidate["topic_hypothesis"], None))
        note = HOLD_REASONS.get(row_no, "")
        pdf = pdf_rows.get(candidate["unit_id"], {})
        result = {
            "packet_row": row_no,
            "unit_id": candidate["unit_id"],
            "component_id": candidate["component_id"],
            "instrument_id": candidate["instrument_id"],
            "proposed_topic": candidate["topic_hypothesis"],
            "reviewed_topic": corrected_topic,
            "secondary_topic": secondary_topic,
            "row_disposition": row_status,
            "review_note": note,
            "pdf_binding_status": pdf.get("pdf_binding_status"),
            "pdf_text_status": pdf.get("pdf_text_status"),
            "visual_review": "INDEPENDENT_SHARD_REVIEWED_WHERE_REPORTED",
            "locked_test_content_read": False,
            "question_or_pool_authorized": False,
        }
        reviewed.append(result)
        unit_records[candidate["unit_id"]].append(result)
        if row_status == "PASS_SOURCE_CANDIDATE":
            topic_counts[corrected_topic] += 1

    unique_rows = []
    for unit_id, records in sorted(unit_records.items()):
        topics = sorted({r["reviewed_topic"] for r in records if r["row_disposition"] == "PASS_SOURCE_CANDIDATE"})
        has_hold = any(r["row_disposition"] == "HOLD" for r in records)
        # Conflicting topic hypotheses, duplicate weaker rows, and semantic
        # holds stay quarantined until a single source-family disposition exists.
        if has_hold:
            final = "HOLD_DUPLICATE_OR_REVIEW_CONFLICT" if len(records) > 1 else "HOLD"
        else:
            final = "PASS_SOURCE_CANDIDATE"
        final_topic = topics[0] if len(topics) == 1 else ("MULTI_TOPIC_REVIEW_REQUIRED" if topics else "")
        unique_rows.append({
            "unit_id": unit_id, "packet_rows": [r["packet_row"] for r in records],
            "row_verdicts": [r["row_disposition"] for r in records],
            "reviewed_topics": topics, "unique_unit_disposition": final,
            "unique_primary_topic": final_topic,
            "counted_as_source_candidate": final == "PASS_SOURCE_CANDIDATE",
        })

    final_topic_counts = Counter(r["unique_primary_topic"] for r in unique_rows if r["counted_as_source_candidate"])
    accepted_components = {r["component_id"] for r in candidates
                           if r["unit_id"] in {u["unit_id"] for u in unique_rows if u["counted_as_source_candidate"]}}
    component_splits = Counter(split_by_component.get(component, "MISSING") for component in accepted_components)
    # Explicitly collapse cross-hypothesis duplicate/conflict units conservatively.
    summary = {
        "schema": "train431-all-topic-source-review-v1",
        "gate": "HOLD_INSUFFICIENT_TOPIC_COVERAGE_AND_UNFROZEN_SPLIT",
        "passed": False,
        "candidate_rows_reviewed": len(reviewed),
        "unique_candidate_units": len(unique_rows),
        "row_dispositions": dict(Counter(r["row_disposition"] for r in reviewed)),
        "unique_unit_dispositions": dict(Counter(r["unique_unit_disposition"] for r in unique_rows)),
        "unique_source_candidates_after_conservative_dedup": sum(r["counted_as_source_candidate"] for r in unique_rows),
        "source_candidate_topic_counts": dict(sorted(final_topic_counts.items())),
        "accepted_components_by_unfrozen_proposal_split": dict(sorted(component_splits.items())),
        "missing_topics_at_source_candidate_stage": sorted(set(("registration_plates", "inspection_technical", "fees_finance", "road_infrastructure", "transport_business", "sanctions_violations", "licensing_points_training", "traffic_rules_safety", "amendment_validity")) - set(final_topic_counts)),
        "table_row_diagnostic_status": {
            "strict_source_candidates_from_85_row_packet": 0,
            "r6_unverified_table_fact_units": sum(r.get("type") == "unverified_table_fact" for r in r6_units),
            "r6_unverified_table_facts_marked_eligible": len(eligible_table_units),
            "context_v3_exact_table_row_chunks": len(table_chunks),
            "evaluation_source_review": "NOT_DONE_FOR_CONTEXT_V3_TABLE_CHUNKS",
        },
        "candidate_pdf_hash_and_page_bounds": "85/85 PASS",
        "candidate_pdf_text_layer": {"exact_quote": 44, "no_text_layer_visual_review_required": 39, "text_present_quote_mismatch": 2},
        "independent_review": {
            "rows_1_29": {"pass_including_topic_reclassification": 23, "hold": 6, "visual_review": "29 candidate page locators inspected", "exact_family_overlap_with_S431_and_known_eval": 0},
            "rows_30_57": {"pass": 15, "hold": 13, "unique_units": 27, "visual_review": "bound cited page instances reported inspected", "exact_family_overlap_with_S431_and_known_eval": 0},
            "rows_58_85": {"pass": 14, "hold": 14, "visual_review": "19 available bound pages inspected", "exact_family_overlap_with_S431_and_checked_historical_receipt": 0},
        },
        "questions_created": 0, "candidate_pools_created": 0, "optimizer_steps": 0,
        "provider_calls": 0, "locked_test_content_read": False,
        "authoring_authorized": False,
        "remaining_blockers": [
            "registration_plates, sanctions_violations, and licensing_points_training have fewer than five reviewed source candidates",
            "amendment_validity has fewer than five source candidates and is source-relative only",
            "table_row_interpretation has no strict source candidate in this packet; 1,267 generic exact-table chunks exist but have not passed separate source/family/question review",
            "49 accepted source candidates are not questions and have no reviewed 50-candidate pools",
            "candidate source components are concentrated in the proposed TRAIN bucket; split proposal is not frozen",
            "current locked-test component identity remains unavailable without opening or transforming sealed test data",
            "global current-law/effect closure is uncertified",
        ],
        "interpretation": "Source-candidate review only. It neither certifies evaluation-v2 readiness nor grants question/pool authoring. Exact-family checks do not establish exhaustive semantic novelty.",
    }

    OUT.mkdir(parents=True)
    (OUT / "reviewed-candidates.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in reviewed), encoding="utf-8")
    (OUT / "unique-unit-dispositions.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in unique_rows), encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    lines = [
        "# TRAIN431 all-topic source review — 2026-11-05", "",
        "Three independent reviewers assessed the 85-row lexical discovery packet against source context, TRAIN families, known historical evaluation families, and bound PDF pages where available. The review is source-only; it does not authorize question or pool creation.", "",
        f"- Candidate rows: **{len(reviewed)}**; unique source units after deduplication: **{len(unique_rows)}**.",
        f"- Unique units provisionally suitable after topic correction and conservative conflict handling: **{summary['unique_source_candidates_after_conservative_dedup']}**.",
        f"- Topic coverage among those source candidates: `{dict(sorted(final_topic_counts.items()))}`.",
        "- PDF binding audit: 85/85 source hashes and page bounds pass; PDF text-layer search found 44 exact matches, 39 pages without text layer, and 2 text-layer mismatches. Independent visual checks are separately recorded by shard.",
        "- No question, 50-candidate pool, split, TRAIN row, or locked-test content was created/read/changed.", "",
        "## Decision", "",
        "**HOLD.** Source review improved the shortlist, but it did not produce all-topic evaluation readiness. Registration, licensing-points, and sanctions each lack the minimum five reviewed source candidates; amendment/temporal remains source-relative and below target; no strict table-row candidate remains. The proposed split is unfrozen and current locked-test component identity is unavailable.", "",
        "Several rows were reclassified from keyword suggestions: false positives include unrelated ND-184 criminal justice/security provisions; an article enumeration was not a table; some inspection, cargo, infrastructure, and traffic-rule provisions had been assigned to the wrong topic. Duplicate units and reviewer-conflicting candidates remain HOLD. Separately, context-v3 contains 1,267 exact-table chunks, but those chunks have not yet been audited as evaluation sources; R6 has 68 `unverified_table_fact` units and no table case is credited here.", "",
        "No current-law/effect closure, exhaustive semantic novelty, or broad model-quality claim is made. Exact-family overlap checks are not exhaustive semantic deduplication.", "",
        "See `reviewed-candidates.jsonl` for row-level reviewer dispositions and `unique-unit-dispositions.jsonl` for conservative deduplication.", "",
    ]
    (OUT / "STATUS.md").write_text("\n".join(lines), encoding="utf-8")
    output_names = ("reviewed-candidates.jsonl", "unique-unit-dispositions.jsonl", "summary.json", "STATUS.md")
    manifest = {
        "schema": "train431-all-topic-source-review-manifest-v1",
        "input_hashes": {"candidate_packet": sha(PACKET), "pdf_binding_audit": sha(PDF_AUDIT),
                         "component_split_proposal": sha(SPLIT_PROPOSAL), "r6_answer_units": sha(R6_UNITS),
                         "context_v3_table_corpus": sha(TABLE_CONTEXT)},
        "output_hashes": {name: sha(OUT / name) for name in output_names},
        "review_receipts": [
            "independent_pdf_source_review rows 1-29; final response in session",
            "review_eval_topic_candidates rows 30-57; corrected count confirmed in session",
            "validation_taxonomy_review rows 58-85; final response in session",
        ],
        "provider_calls": 0, "optimizer_steps": 0, "locked_test_content_read": False,
        "questions_created": 0, "candidate_pools_created": 0, "authoring_authorized": False,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
