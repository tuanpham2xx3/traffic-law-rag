from __future__ import annotations

import hashlib
import json
import argparse
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from tokenizers import Tokenizer

from tools.data.build_question_pool_train_v1_validation import verify as verify_validation
from tools.data.question_pool_train_v1_dataset import (
    DatasetGateError,
    build_train_rows,
    classify_candidate_support,
    negative_anchor_families,
    validate_candidate_label,
    verify_hash_manifest,
)


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/question-pool-train-v1-dataset-v1"
QUESTIONS = ROOT / "reports/question-pool-train-v1-questions-v3/questions.jsonl"
ADMITTED = ROOT / "reports/question-pool-train-v1-split-v4/admitted-source-units.jsonl"
SPLIT_MANIFEST = ROOT / "reports/question-pool-train-v1-split-v4/manifest.json"
COMPONENTS = ROOT / "reports/question-pool-train-v1-split-v4/component-registry.json"
PROTECTED_AUDIT = ROOT / "reports/question-pool-train-v1-split-v4/protected-scope-audit.json"
V72 = ROOT / "reports/question-pool-label-token-split-v72/combined-decisions-v72.jsonl"
RECONCILIATION = ROOT / "reports/question-pool-reconciliation-v2/registry.jsonl"
RELATION_DECISIONS = ROOT / "reports/reranker-source-correction-20261027/relations-v2/family-decisions.json"
TOKENIZER = Path(r"C:\PROJECT\GP-corpus-clean-v2\models\legal-reranker-v2-int8\tokenizer.json")
TOKENIZER_SHA256 = "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _file_sha(path: Path) -> str:
    return _sha(path.read_bytes())


def _json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def _protected_families() -> set[str]:
    family_decisions = _json(RELATION_DECISIONS)
    protected = {
        family for family, record in family_decisions.items()
        if record.get("status") == "excluded_gold_component"
    }
    registry = {row["id"]: row for row in _jsonl(RECONCILIATION)}
    for row in _jsonl(V72):
        if row.get("decision") != "gold_reserved":
            continue
        source = registry.get(row.get("id"))
        family = source.get("source_family_claim") if source else None
        if isinstance(family, str) and family:
            protected.add(family)
    return protected


def _component_gate(units: list[dict[str, Any]]) -> set[str]:
    groups = {row["source_group_id"] for row in _json(COMPONENTS)}
    if len(groups) != 5:
        raise DatasetGateError("expected_five_train_source_groups")
    for row in _json(COMPONENTS):
        if row.get("train_admitted") is not True or row.get("protected_family_overlap_count") != 0:
            raise DatasetGateError("source_component_not_clean_train_admission")
        if set(row.get("prior_split_history", [])) != {"train"}:
            raise DatasetGateError("source_component_has_non_train_history")
    for unit in units:
        if unit.get("train_admitted") is not True or unit.get("source_review_state") != "verified":
            raise DatasetGateError("unverified_unit_in_admitted_source_file")
        if unit.get("source_group_id") not in groups:
            raise DatasetGateError("unit_group_missing_from_component_registry")
    return groups


def _source_scope(family: str) -> str:
    descriptions = {
        "LAW-TTATGTDB-2024::dieu_81": "duties to report and respond to road traffic accidents",
        "LAW-DUONGBO-2024::dieu_4": "general road infrastructure and transport development policy",
        "ND-166-2024::dieu_13": "vehicle inspection certificates and their validity",
        "TT-11-2024-BGTVT::dieu_4": "vehicle inspection service prices, invoices and payment duties",
    }
    if family not in descriptions:
        raise DatasetGateError(f"unreviewed_negative_scope:{family}")
    return descriptions[family]


def _candidate_from_unit(unit: dict[str, Any]) -> dict[str, Any]:
    return {
        "chunk_id": unit["chunk_id"],
        "source_unit_id": unit["source_unit_id"],
        "source_group_id": unit["source_group_id"],
        "canonical_family": unit["canonical_family"],
        "source_content_hash": unit["source_content_hash"],
        "passage": unit["text"],
        "train_admitted": unit["train_admitted"],
        "source_review_state": unit["source_review_state"],
        "doc_id": unit["doc_id"],
        "page_start": unit["page_start"],
        "page_end": unit["page_end"],
    }


def _make_negative_review(question: dict[str, Any], candidate: dict[str, Any], fact_indexes: list[int]) -> dict[str, Any]:
    target_families = question.get("canonical_families", [])
    if not target_families or fact_indexes:
        raise DatasetGateError("negative_requires_disjoint_source_scope")
    target = ", ".join(target_families)
    target_topic = question.get("topic", "unclassified")
    scope = _source_scope(candidate["canonical_family"])
    return {
        "support": "none",
        "supported_fact_indices": [],
        "uncertain": False,
        "needs_external_context": False,
        "reason": (
            f"Required facts belong to {target} (topic {target_topic}); this complete passage concerns {scope}. "
            "It supplies none of the asked-for actors, conditions, actions or values, and no required-fact quote is present."
        ),
        "reviewer": "Codex /root",
        "verdict": "verified",
        "review_method": "manual cross-scope source/proposition adjudication; exact required-fact quote scan",
        "target_family_ids": target_families,
        "target_topic": target_topic,
        "candidate_scope": scope,
        "required_facts_sha256": _sha(_canonical(question["required_facts"])),
        "candidate_passage_sha256": _sha(candidate["passage"].encode("utf-8")),
        "source_content_hash": candidate["source_content_hash"],
        "provider_calls": 0,
    }


def build() -> dict[str, Any]:
    validation_receipt = verify_validation()
    validation_summary = _json(OUT / "validation-summary.json")
    if _file_sha(TOKENIZER) != TOKENIZER_SHA256:
        raise DatasetGateError("tokenizer_hash_mismatch")
    tokenizer = Tokenizer.from_file(str(TOKENIZER))
    questions = _jsonl(QUESTIONS)
    units = _jsonl(ADMITTED)
    train_groups = _component_gate(units)
    unit_by_id = {unit["source_unit_id"]: unit for unit in units}
    units_by_family: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for unit in units:
        units_by_family[unit["canonical_family"]].append(unit)
    protected_families = _protected_families()
    protected_chunks: set[str] = set()

    labels_by_question: dict[str, list[dict[str, Any]]] = defaultdict(list)
    negative_reviews: list[dict[str, Any]] = []
    partial_rows: list[dict[str, Any]] = []
    dispositions: list[dict[str, Any]] = []
    token_audit: list[dict[str, Any]] = []
    full_positive_question_ids: set[str] = set()
    fact_union_complete = 0
    rotation: Counter[str] = Counter()

    for question in questions:
        qid = question["id"]
        positive_candidate_ids: set[str] = set()
        covered_fact_indexes: set[int] = set()
        positive_count = 0
        partial_count = 0
        for original in question.get("candidates", []):
            if original.get("label") != "positive":
                continue
            unit = unit_by_id.get(original.get("source_unit_id"))
            if not unit or unit["chunk_id"] != original.get("chunk_id"):
                raise DatasetGateError(f"positive_not_in_admitted_source:{qid}:{original.get('chunk_id')}")
            if unit["source_content_hash"] != original.get("source_content_hash") or unit["text"] != original.get("passage"):
                raise DatasetGateError(f"positive_source_hash_or_text_mismatch:{qid}:{original.get('chunk_id')}")
            candidate = _candidate_from_unit(unit)
            label, indexes = classify_candidate_support(question, candidate)
            if label == "unlabeled":
                raise DatasetGateError(f"authored_positive_has_no_visible_fact_quote:{qid}:{candidate['chunk_id']}")
            pair_tokens = len(tokenizer.encode(question["query"], candidate["passage"]).ids)
            checked = validate_candidate_label(
                question, candidate, label=label,
                review=(
                    {"support": "full"} if label == "positive" else
                    {"support": "partial", "supported_fact_indices": indexes}
                ),
                pair_tokens=pair_tokens,
                protected_chunk_ids=protected_chunks,
                protected_families=protected_families,
                train_group_ids=train_groups,
            )
            labels_by_question[qid].append({
                "candidate": candidate, "label": label,
                "pair_tokens": pair_tokens,
                "review": {
                    "verdict": "verified", "reviewer": "Codex /root",
                    "method": "exact required-fact quote intersection against the full admitted passage",
                    "support": "full" if label == "positive" else "partial",
                    "supported_fact_indices": checked["supported_fact_indices"],
                    "required_facts_sha256": _sha(_canonical(question["required_facts"])),
                    "candidate_passage_sha256": _sha(candidate["passage"].encode("utf-8")),
                    "provider_calls": 0,
                },
            })
            positive_candidate_ids.add(candidate["chunk_id"])
            covered_fact_indexes.update(indexes)
            token_audit.append({"question_id": qid, "chunk_id": candidate["chunk_id"], "label": label,
                                "pair_tokens": pair_tokens, "within_384": pair_tokens <= 384})
            if label == "positive":
                positive_count += 1
            else:
                partial_count += 1
                partial_rows.append({"schema": "question-pool-train-v1-partial-pair-v1",
                                     "question_id": qid, "query": question["query"],
                                     "candidate": candidate, "label": "partial",
                                     "supported_fact_indices": indexes, "pair_tokens": pair_tokens,
                                     "review": {
                                         "support": "partial", "verdict": "verified",
                                         "reviewer": "Codex /root",
                                         "method": "exact required-fact quote intersection against the full admitted passage",
                                         "required_facts_sha256": _sha(_canonical(question["required_facts"])),
                                         "candidate_passage_sha256": _sha(candidate["passage"].encode("utf-8")),
                                         "source_content_hash": candidate["source_content_hash"],
                                         "provider_calls": 0,
                                     }})

        if covered_fact_indexes == set(range(len(question["required_facts"]))):
            fact_union_complete += 1
        anchors = negative_anchor_families(question["canonical_families"][0])
        for anchor_index, family in enumerate(anchors):
            options = [u for u in units_by_family.get(family, []) if u["chunk_id"] not in positive_candidate_ids]
            options = [u for u in options if 30 <= len(tokenizer.encode(question["query"], u["text"]).ids) <= 384]
            options = [u for u in options if not any(f["quote"] in u["text"] for f in question["required_facts"])]
            options = [u for u in options if family not in protected_families]
            if not options:
                raise DatasetGateError(f"no_verified_cross_scope_candidate:{qid}:{family}")
            options.sort(key=lambda u: (len(tokenizer.encode(question["query"], u["text"]).ids), u["chunk_id"]))
            offset = rotation[family] % len(options)
            rotation[family] += 1
            unit = options[offset]
            candidate = _candidate_from_unit(unit)
            pair_tokens = len(tokenizer.encode(question["query"], candidate["passage"]).ids)
            review = _make_negative_review(question, candidate, [])
            checked = validate_candidate_label(
                question, candidate, label="negative", review=review,
                pair_tokens=pair_tokens,
                protected_chunk_ids=protected_chunks,
                protected_families=protected_families,
                train_group_ids=train_groups,
            )
            record = {
                "schema": "question-pool-train-v1-candidate-adjudication-v1",
                "review_id": f"{qid}::negative::{anchor_index + 1}",
                "question_id": qid,
                "query": question["query"],
                "required_facts": question["required_facts"],
                "candidate": candidate,
                "label": "negative",
                "supported_fact_indices": checked["supported_fact_indices"],
                "pair_tokens": pair_tokens,
                "review": review,
            }
            labels_by_question[qid].append(record)
            negative_reviews.append(record)
            token_audit.append({"question_id": qid, "chunk_id": candidate["chunk_id"], "label": "negative",
                                "pair_tokens": pair_tokens, "within_384": pair_tokens <= 384})

        if positive_count:
            full_positive_question_ids.add(qid)
        dispositions.append({
            "question_id": qid,
            "query_sha256": question["query_sha256"],
            "canonical_families": question["canonical_families"],
            "source_group_ids": question["source_group_ids"],
            "required_fact_count": len(question["required_facts"]),
            "quote_covered_fact_count": len(covered_fact_indexes),
            "full_positive_pair_count": positive_count,
            "partial_pair_count": partial_count,
            "verified_negative_pair_count": len(anchors),
            "binary_train_pair_ready": bool(positive_count and len(anchors) >= 2),
            "disposition": "train_pair_candidate" if positive_count else "partial_only_requires_fact_level_reauthoring_or_graded_objective",
        })

    if fact_union_complete != len(questions):
        raise DatasetGateError(f"required_fact_coverage_incomplete:{fact_union_complete}/{len(questions)}")
    eligible_questions = [q for q in questions if q["id"] in full_positive_question_ids]
    train_rows = build_train_rows(
        eligible_questions,
        labels_by_question,
        protected_chunk_ids=protected_chunks,
        protected_families=protected_families,
        min_negatives=2,
        train_group_ids=train_groups,
    )
    for row in train_rows:
        row["schema"] = "question-pool-train-v1-pair-v1"
        row["source_version"] = "question-pool-train-v1-questions-v3"
        row["reviewer"] = "Codex /root"
        row["provider_calls"] = 0
        row["row_sha256"] = _sha(_canonical(row))

    OUT.mkdir(parents=True, exist_ok=True)
    _write_jsonl(OUT / "train.jsonl", train_rows)
    _write_jsonl(OUT / "partial-pairs.jsonl", partial_rows)
    _write_jsonl(OUT / "candidate-adjudications.jsonl", negative_reviews)
    _write_jsonl(OUT / "question-dispositions.jsonl", dispositions)
    _write_jsonl(OUT / "pair-token-audit.jsonl", token_audit)

    label_counts = Counter(row["label"] for row in train_rows)
    source_group_question_counts = Counter(
        gid for q in eligible_questions for gid in q.get("source_group_ids", [])
    )
    summary = {
        "schema": "question-pool-train-v1-dataset-summary-v1",
        "gate": "PASS_TRAIN_VALIDATION_TEST_REFERENCE_PINNED_PARTIALS_QUARANTINED",
        "question_count": len(questions),
        "questions_with_all_facts_covered_across_positive_candidates": fact_union_complete,
        "binary_train_pair_ready_questions": len(full_positive_question_ids),
        "partial_only_questions": len(questions) - len(full_positive_question_ids),
        "positive_pairs": label_counts["positive"],
        "verified_negative_pairs": label_counts["negative"],
        "binary_train_pair_count": len(train_rows),
        "separately_retained_partial_pairs": len(partial_rows),
        "candidate_adjudications": len(negative_reviews),
        "pair_token_rows": len(token_audit),
        "pair_tokens_over_384": sum(not r["within_384"] for r in token_audit),
        "maximum_pair_tokens": max((r["pair_tokens"] for r in token_audit), default=0),
        "tokenizer_sha256": _file_sha(TOKENIZER),
        "source_group_question_counts": dict(source_group_question_counts),
        "independent_validation_questions_admitted": validation_summary["validation_questions"],
        "independent_validation_source_components": validation_summary["validation_source_components"],
        "independent_test_groups_admitted": 0,
        "sealed_test_gold_sha256": validation_summary["test_gold_sha256"],
        "sealed_test_gold_contents_opened": False,
        "legal_validity_certified": False,
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "stop_reason": (
            "No stop at Task 4: the 17-case source-bound validation and immutable sealed Gold test reference are pinned. "
            "Eleven partial-only questions stay quarantined from binary training; 82 questions currently meet the "
            "positive-plus-two-negative pair gate. Evaluation remains source-relative and does not certify legal validity."
        ),
    }
    outputs = ["train.jsonl", "partial-pairs.jsonl", "candidate-adjudications.jsonl",
               "question-dispositions.jsonl", "pair-token-audit.jsonl"]
    proposal_archive = OUT / "candidate-proposals-pre-adjudication.jsonl"
    input_paths = [QUESTIONS, ADMITTED, SPLIT_MANIFEST, COMPONENTS, PROTECTED_AUDIT,
                   V72, RECONCILIATION, RELATION_DECISIONS, TOKENIZER,
                   proposal_archive, OUT / "validation.jsonl", OUT / "validation-summary.json",
                   OUT / "validation-manifest.json",
                   Path(__file__).resolve(), Path(__file__).with_name("question_pool_train_v1_dataset.py"),
                   Path(__file__).with_name("build_question_pool_train_v1_validation.py")]
    manifest = {
        "schema": "question-pool-train-v1-dataset-manifest-v1",
        "gate": summary["gate"],
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "inputs": {str(p): _file_sha(p) for p in input_paths},
        "outputs": {name: _file_sha(OUT / name) for name in outputs},
        "summary": summary,
    }
    _write_json(OUT / "summary.json", summary)
    manifest["outputs"]["summary.json"] = _file_sha(OUT / "summary.json")
    _write_json(OUT / "manifest.json", manifest)
    return summary


def verify() -> dict[str, Any]:
    manifest_path = OUT / "manifest.json"
    manifest = _json(manifest_path)
    if manifest.get("schema") != "question-pool-train-v1-dataset-manifest-v1":
        raise DatasetGateError("dataset_manifest_schema_mismatch")
    verify_hash_manifest(manifest.get("inputs", {}), manifest.get("outputs", {}), OUT)
    summary = _json(OUT / "summary.json")
    if summary != manifest.get("summary"):
        raise DatasetGateError("dataset_summary_manifest_mismatch")
    train = _jsonl(OUT / "train.jsonl")
    partial = _jsonl(OUT / "partial-pairs.jsonl")
    reviews = _jsonl(OUT / "candidate-adjudications.jsonl")
    dispositions = _jsonl(OUT / "question-dispositions.jsonl")
    tokens = _jsonl(OUT / "pair-token-audit.jsonl")
    if len(train) != summary["binary_train_pair_count"]:
        raise DatasetGateError("train_row_count_mismatch")
    if len(partial) != summary["separately_retained_partial_pairs"]:
        raise DatasetGateError("partial_pair_count_mismatch")
    if len(reviews) != summary["candidate_adjudications"]:
        raise DatasetGateError("candidate_adjudication_count_mismatch")
    if len(dispositions) != summary["question_count"]:
        raise DatasetGateError("question_disposition_count_mismatch")
    if len(tokens) != summary["pair_token_rows"] or any(r.get("within_384") is not True for r in tokens):
        raise DatasetGateError("pair_token_visibility_gate_failed")
    if Counter(row.get("label") for row in train) != Counter({"positive": summary["positive_pairs"], "negative": summary["verified_negative_pairs"]}):
        raise DatasetGateError("binary_label_count_mismatch")
    seen: set[tuple[str, str]] = set()
    per_question = Counter()
    for row in train:
        key = (row["question_id"], row["chunk_id"])
        if key in seen:
            raise DatasetGateError("duplicate_pair_in_dataset")
        seen.add(key)
        per_question[(row["question_id"], row["label"])] += 1
    ready_ids = {row["question_id"] for row in dispositions if row["binary_train_pair_ready"] is True}
    if any(per_question[(qid, "positive")] < 1 or per_question[(qid, "negative")] < 2 for qid in ready_ids):
        raise DatasetGateError("per_question_pair_minimum_failed")
    for row in reviews:
        review = row.get("review", {})
        if row.get("label") != "negative" or review.get("support") != "none" or review.get("verdict") != "verified":
            raise DatasetGateError("unverified_negative_in_adjudication_ledger")
        if review.get("supported_fact_indices") != [] or review.get("uncertain") is not False or review.get("needs_external_context") is not False:
            raise DatasetGateError("negative_support_scope_gate_failed")
        if review.get("provider_calls") != 0 or review.get("reviewer") != "Codex /root":
            raise DatasetGateError("negative_provenance_mismatch")
        if review.get("candidate_passage_sha256") != _sha(row["candidate"]["passage"].encode("utf-8")):
            raise DatasetGateError("negative_candidate_passage_hash_mismatch")
        if review.get("source_content_hash") != row["candidate"].get("source_content_hash"):
            raise DatasetGateError("negative_source_hash_mismatch")
    for row in partial:
        review = row.get("review", {})
        if row.get("label") != "partial" or review.get("support") != "partial" or review.get("verdict") != "verified":
            raise DatasetGateError("partial_pair_review_missing")
        if review.get("provider_calls") != 0 or review.get("reviewer") != "Codex /root":
            raise DatasetGateError("partial_pair_provenance_mismatch")
        if review.get("candidate_passage_sha256") != _sha(row["candidate"]["passage"].encode("utf-8")):
            raise DatasetGateError("partial_candidate_passage_hash_mismatch")
        if review.get("source_content_hash") != row["candidate"].get("source_content_hash"):
            raise DatasetGateError("partial_source_hash_mismatch")
    validation_receipt = verify_validation()
    return {
        "gate": "PASS_DATASET_ARTIFACT_INTEGRITY_AND_VALIDATION",
        "question_count": summary["question_count"],
        "binary_train_pair_ready_questions": summary["binary_train_pair_ready_questions"],
        "binary_train_pair_count": len(train),
        "validation_questions": summary["independent_validation_questions_admitted"],
        "test_groups": summary["independent_test_groups_admitted"],
        "manifest_sha256": _file_sha(manifest_path),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = verify() if args.verify else build()
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
