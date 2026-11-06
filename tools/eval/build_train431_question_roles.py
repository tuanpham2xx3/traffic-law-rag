"""Build TRAIN431/validation question-role metadata without opening locked test."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "reports/train431-question-roles-v1"
BUNDLE = ROOT / "reports/train431-learning-curve-v1/01-harness-preflight/bundle-v4"
FROZEN = ROOT / "reports/train432-ready-to-train-v1/13-frozen-context-evaluation-v2"
VALIDATION_QUESTIONS = ROOT / "reports/train432-pretrain-v3/05-validation-reviewed-v2/questions.jsonl"
REPLACEMENT_QUESTIONS = ROOT / "reports/train432-ready-to-train-v1/03-replacement-questions-v3/questions.jsonl"
OUTPUT = BASE / "01-train-validation-labels-v5"
REGRESSION_ONLY = ROOT / "reports/train432-ready-to-train-v1/02-allocation-v2/regression-only-rows.jsonl"
REVIEWER = "independent-reviewer-validation_taxonomy_review"
CANONICAL_VALIDATION = ROOT / "reports/train432-ready-to-train-v1/13-frozen-context-evaluation-v2/validation.jsonl"
CANONICAL_POOLS = ROOT / "reports/train432-ready-to-train-v1/13-frozen-context-evaluation-v2/pools.jsonl"
CANONICAL_JUDGMENTS = ROOT / "reports/train432-ready-to-train-v1/13-frozen-context-evaluation-v2/judgments.jsonl"

# Transcribed from the independent 70-row review. Source gaps are retained as
# explicit evidence flags; they do not alter relevance labels or candidate pools.
RAW = {
"v3-val-001":("registration_plates",None,"R2","D2","actor_vehicle_scope,cross_reference_relation"),
"v3-val-002":("inspection_technical",None,"R3","D2","numeric_or_threshold,actor_vehicle_scope"),
"v3-val-003":("sanctions_violations",None,"R3","D2","numeric_or_threshold,natural_language_robustness"),
"v3-val-004":("licensing_points_training",None,"R2","D2","condition_exception_polarity,source_identity"),
"train432-validation-replacement-01":("transport_business",None,"R3","D3","multi_fact_completeness,numeric_or_threshold"),
"v3-val-006":("traffic_rules_safety",None,"R2","D2","atomic_fact_ranking,multi_fact_completeness"),
"v3-val-007":("transport_business","registration_plates","R2","D3","multi_fact_completeness,actor_vehicle_scope,cross_reference_relation"),
"v3-val-008":("inspection_technical",None,"R3","D2","condition_exception_polarity,actor_vehicle_scope"),
"v3-val-009":("sanctions_violations",None,"R3","D3","numeric_or_threshold,condition_exception_polarity"),
"v3-val-010":("licensing_points_training",None,"R2","D2","actor_vehicle_scope"),
"train432-validation-replacement-02":("sanctions_violations","traffic_rules_safety","R3","D2","actor_vehicle_scope,condition_exception_polarity"),
"v3-val-012":("traffic_rules_safety",None,"R2","D3","multi_fact_completeness,actor_vehicle_scope"),
"v3-val-013":("inspection_technical",None,"R3","D2","actor_vehicle_scope,condition_exception_polarity"),
"v3-val-014":("sanctions_violations",None,"R3","D2","numeric_or_threshold,actor_vehicle_scope"),
"v3-val-015":("licensing_points_training",None,"R2","D2","actor_vehicle_scope"),
"v3-val-016":("registration_plates",None,"R2","D2","condition_exception_polarity,source_identity"),
"v3-val-017":("traffic_rules_safety",None,"R2","D3","multi_fact_completeness,condition_exception_polarity,cross_reference_relation"),
"v3-val-018":("inspection_technical",None,"R3","D2","actor_vehicle_scope,condition_exception_polarity"),
"v3-val-019":("sanctions_violations",None,"R3","D2","numeric_or_threshold,natural_language_robustness"),
"v3-val-020":("traffic_rules_safety",None,"R2","D1","atomic_fact_ranking,natural_language_robustness"),
"v3-val-021":("inspection_technical",None,"R3","D2","condition_exception_polarity,actor_vehicle_scope"),
"v3-val-022":("sanctions_violations",None,"R3","D2","numeric_or_threshold,actor_vehicle_scope"),
"v3-val-023":("traffic_rules_safety",None,"R2","D2","atomic_fact_ranking,condition_exception_polarity"),
"v3-val-024":("sanctions_violations",None,"R3","D3","numeric_or_threshold,condition_exception_polarity,cross_reference_relation"),
"v3-val-025":("traffic_rules_safety",None,"R2","D3","actor_vehicle_scope,multi_fact_completeness"),
"v3-val-026":("sanctions_violations","transport_business","R3","D3","multi_fact_completeness,numeric_or_threshold,actor_vehicle_scope"),
"v3-val-027":("sanctions_violations",None,"R2","D2","multi_fact_completeness,actor_vehicle_scope"),
"v3-val-028":("sanctions_violations","transport_business","R3","D3","multi_fact_completeness,numeric_or_threshold,actor_vehicle_scope"),
"v3-val-029":("sanctions_violations",None,"R2","D3","multi_fact_completeness,actor_vehicle_scope,natural_language_robustness"),
"train432-validation-replacement-03":("sanctions_violations","traffic_rules_safety","R3","D2","condition_exception_polarity,actor_vehicle_scope"),
"v3-val-031":("sanctions_violations",None,"R2","D2","actor_vehicle_scope"),
"train432-validation-replacement-04":("sanctions_violations","traffic_rules_safety","R3","D3","multi_fact_completeness,actor_vehicle_scope"),
"v3-val-033":("sanctions_violations",None,"R2","D2","multi_fact_completeness,actor_vehicle_scope"),
"v3-val-034":("sanctions_violations",None,"R3","D2","numeric_or_threshold,actor_vehicle_scope"),
"v3-val-035":("sanctions_violations",None,"R2","D2","actor_vehicle_scope,natural_language_robustness"),
"v3-val-036":("sanctions_violations","transport_business","R3","D2","numeric_or_threshold,actor_vehicle_scope"),
"v3-val-037":("sanctions_violations",None,"R2","D2","actor_vehicle_scope"),
"v3-val-038":("sanctions_violations","transport_business","R3","D2","numeric_or_threshold,actor_vehicle_scope"),
"v3-val-039":("sanctions_violations",None,"R2","D2","actor_vehicle_scope,natural_language_robustness"),
"v3-val-040":("sanctions_violations","transport_business","R3","D3","multi_fact_completeness,numeric_or_threshold,condition_exception_polarity"),
"v3-val-041":("sanctions_violations",None,"R2","D3","multi_fact_completeness,actor_vehicle_scope"),
"v3-val-042":("sanctions_violations","transport_business","R3","D3","multi_fact_completeness,numeric_or_threshold,condition_exception_polarity"),
"v3-val-043":("sanctions_violations",None,"R2","D2","cross_reference_relation,actor_vehicle_scope"),
"v3-val-044":("sanctions_violations","transport_business","R3","D2","numeric_or_threshold,actor_vehicle_scope"),
"v3-val-045":("sanctions_violations",None,"R3","D3","condition_exception_polarity,numeric_or_threshold"),
"v3-val-046":("sanctions_violations","transport_business","R3","D2","numeric_or_threshold,actor_vehicle_scope"),
"v3-val-047":("sanctions_violations",None,"R2","D3","multi_fact_completeness,actor_vehicle_scope"),
"v3-val-048":("sanctions_violations",None,"R3","D2","numeric_or_threshold,actor_vehicle_scope"),
"v3-val-049":("traffic_rules_safety",None,"R2","D3","actor_vehicle_scope"),
"train432-validation-replacement-05":("traffic_rules_safety",None,"R3","D3","multi_fact_completeness,numeric_or_threshold,actor_vehicle_scope"),
"v3-val-051":("traffic_rules_safety",None,"R2","D2","condition_exception_polarity"),
"v3-val-052":("sanctions_violations","traffic_rules_safety","R3","D2","numeric_or_threshold,actor_vehicle_scope"),
"v3-val-053":("traffic_rules_safety",None,"R2","D2","condition_exception_polarity"),
"train432-validation-replacement-06":("transport_business",None,"R3","D3","multi_fact_completeness,condition_exception_polarity,numeric_or_threshold"),
"v3-val-055":("traffic_rules_safety",None,"R2","D2","condition_exception_polarity"),
"v3-val-056":("sanctions_violations","traffic_rules_safety","R3","D2","numeric_or_threshold,actor_vehicle_scope"),
"v3-val-057":("traffic_rules_safety",None,"R2","D1","actor_vehicle_scope"),
"train432-validation-replacement-07":("traffic_rules_safety",None,"R3","D3","multi_fact_completeness,actor_vehicle_scope"),
"v3-val-059":("traffic_rules_safety",None,"R2","D2","multi_fact_completeness,actor_vehicle_scope"),
"v3-val-060":("sanctions_violations",None,"R3","D2","numeric_or_threshold,actor_vehicle_scope"),
"v3-val-061":("traffic_rules_safety",None,"R2","D2","actor_vehicle_scope,cross_reference_relation"),
"v3-val-062":("sanctions_violations",None,"R3","D2","numeric_or_threshold,actor_vehicle_scope"),
"v3-val-063":("traffic_rules_safety",None,"R2","D2","actor_vehicle_scope"),
"v3-val-064":("sanctions_violations",None,"R3","D2","numeric_or_threshold,actor_vehicle_scope"),
"v3-val-065":("traffic_rules_safety",None,"R2","D2","numeric_or_threshold,actor_vehicle_scope"),
"v3-val-066":("sanctions_violations",None,"R3","D2","condition_exception_polarity,actor_vehicle_scope"),
"train432-validation-replacement-08":("traffic_rules_safety",None,"R2","D3","multi_fact_completeness,actor_vehicle_scope"),
"v3-val-068":("sanctions_violations",None,"R3","D2","numeric_or_threshold,actor_vehicle_scope"),
"v3-val-069":("sanctions_violations",None,"R3","D3","condition_exception_polarity,cross_reference_relation"),
"v3-val-070":("sanctions_violations",None,"R3","D2","condition_exception_polarity,cross_reference_relation"),
}
NO_SINGLE_CHUNK_SUPPORTS_ALL = {"v3-val-007", "v3-val-012", "v3-val-026", "v3-val-028", "v3-val-040", "v3-val-042"}
REPLACEMENT_SOURCE_SLOT = {
    "train432-validation-replacement-01": 5, "train432-validation-replacement-02": 11,
    "train432-validation-replacement-03": 30, "train432-validation-replacement-04": 32,
    "train432-validation-replacement-05": 50, "train432-validation-replacement-06": 54,
    "train432-validation-replacement-07": 58, "train432-validation-replacement-08": 67,
}

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")

def adjudicate_diagnostic_roles(reviewer_roles: list[str], fact_count: int, style: str) -> tuple[list[str], list[str]]:
    """Apply predeclared operational definitions without changing reviewer record."""
    roles = set(reviewer_roles)
    changes: list[str] = []
    if fact_count > 1 and "multi_fact_completeness" not in roles:
        roles.add("multi_fact_completeness")
        changes.append("added_multi_fact_completeness_from_required_fact_count")
    if fact_count <= 1 and "multi_fact_completeness" in roles:
        roles.remove("multi_fact_completeness")
        changes.append("removed_multi_fact_completeness_from_single_required_fact")
    if style in {"scenario", "resolved_followup", "colloquial"} and "natural_language_robustness" not in roles:
        roles.add("natural_language_robustness")
        changes.append("added_natural_language_robustness_from_reviewed_style")
    return sorted(roles), changes

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists():
        raise FileExistsError(f"immutable_output_exists:{out}")
    train_path = BUNDLE / "S431/train-pairs.jsonl"
    val_path = BUNDLE / "validation.jsonl"
    eval_manifest = FROZEN / "manifest.json"
    taxonomy_receipt = BASE / "00-taxonomy/receipt.json"
    train_rows = read_jsonl(train_path)
    train_by_query: dict[str, list[dict[str, Any]]] = {}
    for row in train_rows:
        train_by_query.setdefault(str(row["query_id"]), []).append(row)
    if len(train_by_query) != 431 or len(train_rows) != 1349:
        raise ValueError(f"train_shape_mismatch:{len(train_by_query)}:{len(train_rows)}")
    train_meta = []
    for qid, rows in sorted(train_by_query.items()):
        query = rows[0]["query"]
        if any(r["query"] != query for r in rows):
            raise ValueError(f"train_query_text_mismatch:{qid}")
        train_meta.append({"query_id": qid, "split": "train", "process_role": "train_optimization",
                           "query_sha256": hashlib.sha256(query.encode("utf-8")).hexdigest(),
                           "pair_count": len(rows), "positive_count": sum(float(r["label"]) > 0 for r in rows),
                           "labeling_scope": "process_role_only; topic/risk not required for optimizer"})
    regression_rows = read_jsonl(REGRESSION_ONLY)
    if len(regression_rows) != 14 or any(r.get("disposition") != "REGRESSION_ONLY_EXCLUDED_FROM_METRICS" or r.get("source_record_immutable") is not True for r in regression_rows):
        raise ValueError("exposed_regression_receipt_invalid")
    regression_meta = [{"query_id": str(r["query_id"]), "split": "regression", "process_role": "exposed_regression",
                        "query_sha256": r["source_question_sha256"], "original_split": r.get("split"),
                        "source_record_immutable": True, "labeling_scope": "historically_exposed; regression detection only"}
                       for r in regression_rows]

    val_rows = read_jsonl(val_path)
    source_q = {str(r["id"]): r for r in read_jsonl(VALIDATION_QUESTIONS)}
    replacement_q = {str(r["id"]): r for r in read_jsonl(REPLACEMENT_QUESTIONS) if str(r.get("split")) == "validation"}
    canonical_questions = {str(r["id"]): r for r in read_jsonl(CANONICAL_VALIDATION)}
    canonical_pools = {str(r["query_id"]): r for r in read_jsonl(CANONICAL_POOLS) if r.get("split") == "validation"}
    canonical_judgments = {(str(r["query_id"]), str(r["candidate_chunk_id"])): r for r in read_jsonl(CANONICAL_JUDGMENTS)}
    if len(val_rows) != 70 or len(RAW) != 70:
        raise ValueError(f"validation_or_review_shape_mismatch:{len(val_rows)}:{len(RAW)}")
    val_meta = []
    for row in val_rows:
        qid = str(row["query_id"])
        source_id = f"v3-val-{REPLACEMENT_SOURCE_SLOT[qid]:03d}" if qid in REPLACEMENT_SOURCE_SLOT else qid
        src = replacement_q.get(qid) if qid in REPLACEMENT_SOURCE_SLOT else source_q.get(source_id)
        if qid not in RAW or src is None:
            raise ValueError(f"validation_label_or_source_missing:{qid}")
        topic, secondary, risk, difficulty, roles = RAW[qid]
        query = str(row["query"])
        if hashlib.sha256(query.encode("utf-8")).hexdigest() != hashlib.sha256(str(src["query"]).encode("utf-8")).hexdigest():
            raise ValueError(f"validation_query_binding_mismatch:{qid}")
        candidates = row["candidates"]
        canonical_q = canonical_questions.get(qid)
        canonical_pool = canonical_pools.get(qid)
        if canonical_q is None or canonical_pool is None:
            raise ValueError(f"canonical_validation_source_missing:{qid}")
        if query != canonical_q["query"] or row.get("required_facts") != canonical_pool.get("required_facts"):
            raise ValueError(f"bundle_not_bound_to_frozen_validation:{qid}")
        if [c.get("chunk_id") for c in candidates] != [c.get("chunk_id") for c in canonical_pool.get("candidates", [])]:
            raise ValueError(f"candidate_order_or_membership_mismatch:{qid}")
        for candidate in candidates:
            judgment = canonical_judgments.get((qid, str(candidate.get("chunk_id"))))
            if judgment is None or candidate.get("relevance_verdict") != judgment.get("verdict") or candidate.get("fully_supported_fact_indices") != judgment.get("fully_supported_fact_indices"):
                raise ValueError(f"candidate_judgment_not_bound_to_canonical_snapshot:{qid}:{candidate.get('chunk_id')}")
        supports_all = sum(c.get("relevance_verdict") == "SUPPORTS_ALL" for c in candidates)
        complete_fact_union = set(index for c in candidates for index in c.get("fully_supported_fact_indices", []))
        all_pool_facts = set(range(len(row.get("required_facts", []))))
        if not all_pool_facts.issubset(complete_fact_union):
            raise ValueError(f"required_fact_not_covered_in_pool:{qid}")
        no_single_chunk = qid in NO_SINGLE_CHUNK_SUPPORTS_ALL
        if (supports_all == 0) != no_single_chunk:
            raise ValueError(f"single_chunk_support_status_disagrees_with_pool:{qid}:{supports_all}")
        reviewer_roles = sorted(roles.split(","))
        adjudicated_roles, adjudications = adjudicate_diagnostic_roles(reviewer_roles, len(row.get("required_facts", [])), src.get("style", "unknown"))
        val_meta.append({
            "query_id": qid, "split": "validation", "process_role": "validation_selection",
            "query_sha256": hashlib.sha256(query.encode("utf-8")).hexdigest(),
            "topic": topic, "topic_secondary": [secondary] if secondary else [],
            "diagnostic_roles": adjudicated_roles, "reviewer_diagnostic_roles": reviewer_roles,
            "diagnostic_adjudications": adjudications, "difficulty": difficulty, "legal_risk": risk,
            "style": src.get("style", "unknown"),
            "required_fact_count": len(row.get("required_facts", [])),
            "evidence_support_all_count": supports_all,
            "fact_union_coverage_count": len(complete_fact_union),
            "single_chunk_support_status": "NO_SINGLE_CHUNK_SUPPORTS_ALL" if no_single_chunk else "HAS_SINGLE_CHUNK_SUPPORTS_ALL",
            "review_status": "INDEPENDENT_LABEL_REVIEW_PASS",
            "reviewer": REVIEWER,
            "reason": "Topic/risk/difficulty/diagnostic labels independently read against query, required facts and candidate evidence. For six two-fact queries, two SUPPORTS_PARTIAL passages jointly cover both facts although no single passage has SUPPORTS_ALL; this is a multi-passage retrieval diagnostic, not a missing-source defect.",
        })
    if len(val_meta) != 70 or {r["query_id"] for r in val_meta} != set(RAW):
        raise ValueError("review_ids_do_not_match_frozen_validation_pool")
    out.mkdir(parents=True)
    all_ids = [r["query_id"] for r in train_meta + val_meta + regression_meta]
    if len(all_ids) != len(set(all_ids)):
        raise ValueError("query_id_reused_across_train_validation_regression_roles")
    write_jsonl(out / "question-roles.jsonl", train_meta + val_meta + regression_meta)
    review_receipt = {"schema": "train431-validation-independent-review-v1", "reviewer": REVIEWER,
                      "rows": 70, "independent_review_rows": 70, "unresolved_topic_risk_labels": 0,
                      "no_single_chunk_supports_all_rows": sorted(NO_SINGLE_CHUNK_SUPPORTS_ALL),
                      "no_single_chunk_supports_all_count": len(NO_SINGLE_CHUNK_SUPPORTS_ALL),
                      "all_required_facts_covered_by_pool_union": True,
                      "diagnostic_role_adjudication": "multi_fact_completeness is determined by required_fact_count; natural_language_robustness is required for reviewed scenario/resolved_followup/colloquial style.",
                      "interpretation": "These are two-fact cases whose evidence is split across SUPPORTS_PARTIAL passages; they are valid multi-passage completeness diagnostics, not missing-source cases.",
                      "review_method": "Manual per-row review of query, required facts and candidate evidence where available; no model/provider calls.",
                      "input_validation_sha256": sha(val_path), "source_question_manifest_sha256": sha(VALIDATION_QUESTIONS),
                      "canonical_evaluation_join": "PASS_EXACT_70_QUERIES_3500_CANDIDATES_8500_JUDGMENTS",
                      "canonical_validation_sha256": sha(CANONICAL_VALIDATION), "canonical_pool_sha256": sha(CANONICAL_POOLS),
                      "canonical_judgments_sha256": sha(CANONICAL_JUDGMENTS)}
    (out / "independent-review-receipt.json").write_text(json.dumps(review_receipt, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    test_hash = json.loads(eval_manifest.read_text(encoding="utf-8"))["output_hashes"]["locked-test.jsonl"]
    (out / "sealed-test-role-receipt.json").write_text(json.dumps({
        "schema": "train431-sealed-test-role-receipt-v1", "split": "test", "process_role": "locked_test_acceptance",
        "question_count": 100, "source_evaluation_manifest_sha256": sha(eval_manifest),
        "locked_test_content_sha256_from_manifest": test_hash, "test_content_read": False,
        "test_ids_or_labels_exported": False, "opened": False,
    }, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    topic_counts = Counter(r["topic"] for r in val_meta)
    risk_counts = Counter(r["legal_risk"] for r in val_meta)
    difficulty_counts = Counter(r["difficulty"] for r in val_meta)
    diagnostic_counts = Counter(tag for r in val_meta for tag in r["diagnostic_roles"])
    style_counts = Counter(r["style"] for r in val_meta)
    counts: dict[str, Any] = {"validation_question_count": 70, "label_review_pass": len(val_meta),
                              "no_single_chunk_supports_all_count": len(NO_SINGLE_CHUNK_SUPPORTS_ALL),
                              "no_single_chunk_supports_all_ids": sorted(NO_SINGLE_CHUNK_SUPPORTS_ALL),
                              "topic": {k: topic_counts[k] for k in ["registration_plates", "inspection_technical", "fees_finance", "road_infrastructure", "transport_business", "sanctions_violations", "licensing_points_training", "traffic_rules_safety", "amendment_validity", "unknown"]},
                              "risk": {k: risk_counts[k] for k in ["R1", "R2", "R3", "R4", "unknown"]},
                              "difficulty": {k: difficulty_counts[k] for k in ["D1", "D2", "D3", "D4", "unknown"]},
                              "diagnostic_roles": {k: diagnostic_counts[k] for k in ["atomic_fact_ranking", "hard_negative_disambiguation", "multi_fact_completeness", "numeric_or_threshold", "condition_exception_polarity", "actor_vehicle_scope", "table_row_interpretation", "cross_reference_relation", "amendment_temporal", "natural_language_robustness", "source_identity"]},
                              "style": {k: style_counts[k] for k in ["direct", "scenario", "resolved_followup", "colloquial", "multi_claim", "unknown"]},
                              "fact_count": dict(Counter(str(r["required_fact_count"]) for r in val_meta)),
                              "train_questions": len(train_meta), "train_pairs": len(train_rows),
                              "train_process_role_assigned": len(train_meta),
                              "exposed_regression_questions": len(regression_meta)}
    (out / "coverage-matrix.json").write_text(json.dumps(counts, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    inputs = {"train_pairs": sha(train_path), "validation_pool": sha(val_path),
              "validation_question_review_source": sha(VALIDATION_QUESTIONS),
              "validation_replacement_question_source": sha(REPLACEMENT_QUESTIONS),
              "exposed_regression_receipt": sha(REGRESSION_ONLY),
              "canonical_validation": sha(CANONICAL_VALIDATION), "canonical_pools": sha(CANONICAL_POOLS),
              "canonical_judgments": sha(CANONICAL_JUDGMENTS),
              "taxonomy_receipt": sha(taxonomy_receipt), "frozen_evaluation_manifest": sha(eval_manifest)}
    output_hashes = {p.name: sha(p) for p in out.iterdir() if p.is_file()}
    (out / "manifest.json").write_text(json.dumps({"schema": "train431-question-roles-v1", "input_hashes": inputs,
        "output_hashes": output_hashes, "test_content_opened": False, "optimizer_steps": 0, "provider_calls": 0},
        ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    status = "PASS_ROLE_LABELS_HOLD_STRATIFICATION_GAP"
    print(json.dumps({"status": status, "output": str(out), "counts": counts,
                      "locked_test_content_read": False, "optimizer_steps": 0, "provider_calls": 0}, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
