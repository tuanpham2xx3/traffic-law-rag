from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STAGE = Path(__file__).resolve().parent


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text or "").casefold()).strip()


def main() -> int:
    errors: list[str] = []
    manifest = json.loads((STAGE / "manifest.json").read_text(encoding="utf-8"))
    summary = json.loads((STAGE / "summary.json").read_text(encoding="utf-8"))
    for rel, expected in manifest.get("inputs", {}).items():
        p = ROOT / rel
        if not p.is_file() or sha(p) != expected:
            errors.append(f"input_hash_mismatch:{rel}")
    for rel, expected in manifest.get("outputs", {}).items():
        p = STAGE / rel
        if not p.is_file() or sha(p) != expected:
            errors.append(f"output_hash_mismatch:{rel}")

    silver_path = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/units.silver.jsonl"
    decisions_path = ROOT / "reports/question-pool-label-token-split-v72/combined-decisions-v72.jsonl"
    silver = rows(silver_path)
    silver_by_id = {u["stable_unit_id"]: u for u in silver}
    unit_rows = rows(STAGE / "coverage-by-unit.jsonl")
    coverage_by_id = {u["stable_unit_id"]: u for u in unit_rows}
    codex_reviews = rows(STAGE / "codex-reviews-v1.jsonl")
    mappings = rows(STAGE / "question-fact-unit-mapping.jsonl")
    gaps = rows(STAGE / "gap-fill-proposals-v1.jsonl")
    revisions = rows(STAGE / "unit-fact-revision-proposals-v1.jsonl")

    if len(silver) != 613 or len({u["stable_unit_id"] for u in silver}) != 613:
        errors.append("pinned_silver_count_or_identity_changed")
    if len(unit_rows) != 613 or {u["stable_unit_id"] for u in unit_rows} != set(silver_by_id):
        errors.append("coverage_unit_identity_not_exactly_613")
    for row in unit_rows:
        src = silver_by_id.get(row["stable_unit_id"])
        if not src:
            continue
        quote = row["quote"].encode("utf-8")
        if hashlib.sha256(quote).hexdigest() != row["quote_sha256"]:
            errors.append(f"unit_quote_hash_mismatch:{row['stable_unit_id']}")
        if hashlib.sha256(src["text"].encode("utf-8")).hexdigest() != src["body_sha256"]:
            errors.append(f"silver_body_hash_mismatch:{row['stable_unit_id']}")
        if row["body_sha256"] != src["body_sha256"] or row["fact"] != src["fact"]:
            errors.append(f"coverage_row_not_source_preserving:{row['stable_unit_id']}")

    if len(codex_reviews) != 32:
        errors.append(f"expected_32_missing_codex_reviews_got_{len(codex_reviews)}")
    for review in codex_reviews:
        src = silver_by_id.get(review["stable_unit_id"])
        if not src:
            errors.append(f"codex_review_unknown_unit:{review['stable_unit_id']}")
            continue
        if review["verdict"] != "supported" or review["provider_calls"] != 0:
            errors.append(f"codex_review_verdict_or_provider_mismatch:{review['stable_unit_id']}")
        if review["exact_hash_pinned_quote"] != src["quote"] or review["body_sha256"] != src["body_sha256"]:
            errors.append(f"codex_review_evidence_mismatch:{review['stable_unit_id']}")

    decision_rows = rows(decisions_path)
    current_train = {r["id"] for r in decision_rows if r.get("decision") == "train"}
    mapped_questions = {m["question_id"] for m in mappings}
    if len(current_train) != 66 or mapped_questions != current_train:
        errors.append("current_v72_train_question_set_mismatch")
    if len(mappings) != 96:
        errors.append(f"required_fact_count_changed:{len(mappings)}")
    for m in mappings:
        if not m["visible_in_selected_positive"]:
            errors.append(f"required_quote_not_visible:{m['question_id']}:{m['fact_index']}")
        if m["mapped_unit_id"]:
            target = silver_by_id.get(m["mapped_unit_id"])
            if not target or m["mapped_unit_id"] not in m["silver_candidate_unit_ids"]:
                errors.append(f"mapping_target_not_candidate:{m['question_id']}:{m['fact_index']}")
            elif norm(m["exact_quote"]) and norm(m["exact_quote"]) not in norm(target["quote"]):
                errors.append(f"mapping_quote_not_in_unit:{m['question_id']}:{m['fact_index']}")
            elif m["mapping_status"] == "covered" and coverage_by_id[m["mapped_unit_id"]]["semantic_disposition"] != "source_supported_bounded_unit":
                errors.append(f"covered_fact_targets_non_supported_unit:{m['question_id']}:{m['fact_index']}")
            elif m["mapping_status"] == "source_quote_match_unit_fact_revision_pending" and coverage_by_id[m["mapped_unit_id"]]["semantic_disposition"] != "unsupported_fact_revision_required":
                errors.append(f"revision_pending_fact_targets_supported_unit:{m['question_id']}:{m['fact_index']}")
    mapping_counts = Counter(m["mapping_status"] for m in mappings)
    if mapping_counts != Counter({"covered": 92, "source_quote_match_unit_fact_revision_pending": 2, "confirmed_bounded_inventory_gap": 2}):
        errors.append(f"unexpected_mapping_disposition_counts:{dict(mapping_counts)}")
    if len(gaps) != 2 or len(revisions) != 8:
        errors.append(f"proposal_count_mismatch:gaps={len(gaps)}:unit_revisions={len(revisions)}")
    for gap in gaps:
        source = ROOT / gap["source_document"]
        if not source.is_file() or sha(source) != gap["source_document_sha256"]:
            errors.append(f"gap_source_document_hash_mismatch:{gap['question_id']}:{gap['fact_index']}")
        if gap["source_document_sha256"] != gap["source_revision_sha256"]:
            errors.append(f"gap_source_revision_hash_mismatch:{gap['question_id']}:{gap['fact_index']}")
        if gap["exact_quote_visible_in_source_document"] is not True or gap["disposition"] != "proposal_only_not_added_to_pinned_denominator":
            errors.append(f"gap_source_quote_not_verified:{gap['question_id']}:{gap['fact_index']}")
    structural = summary.get("structural_source_inventory", {})
    if structural.get("answer_unit_coverage") is not False:
        errors.append("structural_inventory_misreported_as_answer_coverage")
    if structural.get("records") != 10403 or structural.get("distinct_source_bodies_linked_to_silver") != 531:
        errors.append("structural_inventory_reconciliation_changed")
    if summary.get("bounded_scope", {}).get("whole_corpus_denominator_verified") is not False or summary.get("controller_train_ready") is not False:
        errors.append("scope_or_train_ready_overclaim")
    if manifest.get("provider_calls") != 0 or summary.get("provider_calls") != 0:
        errors.append("provider_call_provenance_mismatch")
    if summary.get("train_rows_added") != 0:
        errors.append("unexpected_training_row_mutation_claim")

    if errors:
        print(json.dumps({"status": "FAIL", "errors": errors}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({
        "status": "PASS_BOUNDED_ARTIFACT_INTEGRITY_ONLY",
        "silver_units": len(unit_rows),
        "explicit_missing_codex_reviews": len(codex_reviews),
        "current_v72_train_questions": len(current_train),
        "required_facts": len(mappings),
        "mapping_status_counts": dict(mapping_counts),
        "confirmed_gap_proposals": len(gaps),
        "unit_fact_revision_proposals": len(revisions),
        "provider_calls": 0,
        "train_rows_added": 0,
        "train_ready": False,
        "whole_corpus_denominator_verified": False,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
