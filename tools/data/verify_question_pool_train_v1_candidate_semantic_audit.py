from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from tokenizers import Tokenizer

from tools.data.build_question_pool_train_v1_dataset import _protected_families
from tools.data.question_pool_train_v1_dataset import classify_candidate_support


ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "reports/question-pool-train-v1-candidate-semantic-audit-v3"
QUESTIONS = ROOT / "reports/question-pool-train-v1-questions-v3/questions.jsonl"
POOLS = ROOT / "reports/question-pool-train-v1-candidate-mining-v1/candidate-pools.jsonl"
CORPUS = Path(r"C:\PROJECT\GP-corpus-clean-v2\data\laws\workspace_v2\build\base\corpus_v1_chunks.jsonl")
ADMITTED = ROOT / "reports/question-pool-train-v1-split-v4/admitted-source-units.jsonl"
COMPONENTS = ROOT / "reports/question-pool-train-v1-split-v4/component-registry.json"
TOKENIZER_PATH = Path(r"C:\PROJECT\GP-corpus-clean-v2\models\legal-reranker-v2-int8\tokenizer.json")
TOKENIZER_SHA256 = "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7"
TRANCHES = ("a", "b", "c")


class AuditGateError(ValueError):
    pass


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def _json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def summary_output_hash(summary: dict[str, Any], tranche: str) -> str | None:
    value = summary.get("output_sha256")
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return value.get(f"tranche_{tranche}_decisions_jsonl")
    return summary.get("decisions_sha256")


def _admission_status(
    candidate: MappingLike,
    chunk: MappingLike,
    admitted: MappingLike | None,
    *,
    train_groups: set[str],
    protected_families: set[str],
) -> str:
    family = admitted.get("canonical_family") if admitted else candidate.get("canonical_family")
    if family in protected_families:
        return "protected_family"
    if not admitted:
        return "not_admitted_exact_source_match"
    if (
        admitted.get("train_admitted") is not True
        or admitted.get("source_review_state") != "verified"
        or admitted.get("source_group_id") not in train_groups
        or admitted.get("doc_id") != candidate.get("doc_id")
        or admitted.get("source_content_hash") != candidate.get("source_content_hash")
        or admitted.get("text") != chunk.get("text")
    ):
        return "not_admitted_exact_source_match"
    return "train_admitted_verified"


MappingLike = dict[str, Any]


def reconcile_decisions(
    *,
    questions: list[dict[str, Any]],
    candidate_pools: list[dict[str, Any]],
    corpus_chunks: list[dict[str, Any]],
    admitted_units: list[dict[str, Any]],
    components: list[dict[str, Any]],
    protected_families: set[str],
    decisions: list[dict[str, Any]],
    tokenizer: Tokenizer | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    question_by_id = {row.get("id"): row for row in questions}
    pool_by_id = {row.get("question_id"): row for row in candidate_pools}
    chunk_by_id = {row.get("chunk_id"): row for row in corpus_chunks}
    admitted_by_chunk = {row.get("chunk_id"): row for row in admitted_units}
    component_by_group = {row.get("source_group_id"): row for row in components}
    if len(question_by_id) != len(questions) or len(pool_by_id) != len(candidate_pools):
        raise AuditGateError("duplicate_question_or_pool_id")
    if len(chunk_by_id) != len(corpus_chunks) or len(admitted_by_chunk) != len(admitted_units):
        raise AuditGateError("duplicate_chunk_or_admitted_id")
    train_groups = {
        group_id for group_id, row in component_by_group.items()
        if row.get("train_admitted") is True
        and row.get("protected_family_overlap_count") == 0
        and set(row.get("prior_split_history", [])) == {"train"}
    }

    seen: set[tuple[str, str]] = set()
    output: list[dict[str, Any]] = []
    labels: Counter[str] = Counter()
    strict_labels: Counter[str] = Counter()
    source_states: Counter[str] = Counter()
    pair_ready: set[str] = set()
    partial_preserved: set[str] = set()
    label_mismatch = 0
    token_overflow = 0
    for decision in decisions:
        qid = decision.get("question_id")
        chunk_id = decision.get("chunk_id")
        question = question_by_id.get(qid)
        pool = pool_by_id.get(qid)
        chunk = chunk_by_id.get(chunk_id)
        if question is None or pool is None or chunk is None:
            raise AuditGateError(f"unknown_question_pool_or_chunk:{qid}:{chunk_id}")
        key = (qid, chunk_id)
        if key in seen:
            raise AuditGateError(f"duplicate_decision:{qid}:{chunk_id}")
        seen.add(key)
        label = decision.get("label")
        if label not in {"positive", "partial", "unlabeled"}:
            raise AuditGateError(f"invalid_disposition:{qid}:{chunk_id}")
        if decision.get("source_split_checked") is not False or decision.get("provider_calls") != 0:
            raise AuditGateError(f"provenance_or_split_flag_invalid:{qid}:{chunk_id}")
        reviewer = decision.get("reviewer")
        if not isinstance(reviewer, str) or not reviewer.strip():
            raise AuditGateError(f"reviewer_missing:{qid}:{chunk_id}")
        facts = question.get("required_facts", [])
        indexes = decision.get("supported_fact_indices")
        if not isinstance(indexes, list) or indexes != sorted(set(indexes)):
            raise AuditGateError(f"fact_indexes_invalid:{qid}:{chunk_id}")
        if any(not isinstance(i, int) or isinstance(i, bool) or i < 0 or i >= len(facts) for i in indexes):
            raise AuditGateError(f"fact_index_out_of_range:{qid}:{chunk_id}")

        rank = decision.get("rank")
        ids = pool.get("candidate_pool_ids", [])
        if not isinstance(rank, int) or isinstance(rank, bool) or rank < 1 or rank > len(ids) or ids[rank - 1] != chunk_id:
            raise AuditGateError(f"candidate_rank_mismatch:{qid}:{chunk_id}")
        candidate_meta = pool.get("candidate_pool", [])
        if rank > len(candidate_meta) or candidate_meta[rank - 1].get("chunk_id") != chunk_id:
            raise AuditGateError(f"candidate_metadata_rank_mismatch:{qid}:{chunk_id}")

        passage = chunk.get("text")
        if not isinstance(passage, str) or not passage or decision.get("exact_quote") != passage:
            raise AuditGateError(f"candidate_quote_not_exact_full_passage:{qid}:{chunk_id}")
        passage_sha = sha256_bytes(passage.encode("utf-8"))
        if candidate_meta[rank - 1].get("text_sha256") != passage_sha:
            raise AuditGateError(f"candidate_text_hash_mismatch:{qid}:{chunk_id}")

        strict_label, strict_indexes = classify_candidate_support(question, {"passage": passage})
        if label != strict_label:
            label_mismatch += 1
        source_state = _admission_status(
            candidate_meta[rank - 1],
            chunk,
            admitted_by_chunk.get(chunk_id),
            train_groups=train_groups,
            protected_families=protected_families,
        )
        pair_tokens = len(tokenizer.encode(question["query"], passage).ids) if tokenizer else None
        under_limit = pair_tokens is not None and pair_tokens <= 384
        if pair_tokens is not None and not under_limit:
            token_overflow += 1
        eligible = source_state == "train_admitted_verified" and label == strict_label == "positive" and under_limit
        partial_ok = source_state == "train_admitted_verified" and label == strict_label == "partial" and under_limit
        if eligible:
            pair_ready.add(qid)
        if partial_ok:
            partial_preserved.add(qid)
        labels[label] += 1
        strict_labels[strict_label] += 1
        source_states[source_state] += 1
        output.append({
            **decision,
            "candidate_text_sha256": passage_sha,
            "strict_quote_label": strict_label,
            "strict_quote_fact_indices": strict_indexes,
            "source_admission": source_state,
            "canonical_family_from_source_registry": (
                admitted_by_chunk.get(chunk_id, {}).get("canonical_family")
                if source_state == "train_admitted_verified" else None
            ),
            "pair_tokens": pair_tokens,
            "current_binary_pair_eligible": eligible,
            "current_partial_pair_preserved": partial_ok,
        })

    summary = {
        "schema": "question-pool-train-v1-semantic-audit-reconciliation-v1",
        "gate": "PASS_REVIEW_ARTIFACT_INTEGRITY",
        "review_decision_count": len(output),
        "reviewed_question_count": len({row["question_id"] for row in output}),
        "semantic_disposition_counts": dict(sorted(labels.items())),
        "strict_quote_label_counts": dict(sorted(strict_labels.items())),
        "source_admission_counts": dict(sorted(source_states.items())),
        "semantic_vs_strict_label_mismatch_count": label_mismatch,
        "token_overflow_count": token_overflow if tokenizer else None,
        "current_binary_pair_eligible_count": sum(row["current_binary_pair_eligible"] for row in output),
        "questions_with_current_binary_pair_candidate": len(pair_ready),
        "current_partial_pair_preserved_count": sum(row["current_partial_pair_preserved"] for row in output),
        "questions_with_current_partial_pair": len(partial_preserved),
        "train_promoted": 0,
        "provider_calls": 0,
        "sealed_test_gold_contents_opened": False,
        "legal_validity_certified": False,
        "interpretation": (
            "This reconciliation verifies only the reviewed candidate subset. Unlisted top-50 candidates remain unlabeled, "
            "not negative. Semantic dispositions are not promoted to TRAIN; binary eligibility additionally requires "
            "the exact quote contract, exact current train admission and pair length <=384."
        ),
    }
    return output, summary


def load_inputs() -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, str]]:
    questions = _jsonl(QUESTIONS)
    pools = _jsonl(POOLS)
    chunks = _jsonl(CORPUS)
    admitted = _jsonl(ADMITTED)
    components = _json(COMPONENTS)
    protected = _protected_families()
    decisions: list[dict[str, Any]] = []
    expected_qids: set[str] = set()
    input_hashes = {
        "questions": sha256_file(QUESTIONS),
        "candidate_pools": sha256_file(POOLS),
        "corpus_chunks": sha256_file(CORPUS),
        "admitted_units": sha256_file(ADMITTED),
        "components": sha256_file(COMPONENTS),
        "tokenizer": sha256_file(TOKENIZER_PATH),
    }
    if input_hashes["tokenizer"] != TOKENIZER_SHA256:
        raise AuditGateError("tokenizer_hash_mismatch")
    for tranche in TRANCHES:
        decisions_path = REPORT / f"tranche-{tranche}-decisions.jsonl"
        summary_path = REPORT / f"tranche-{tranche}-summary.json"
        summary = _json(summary_path)
        expected = summary_output_hash(summary, tranche)
        actual = sha256_file(decisions_path)
        if expected != actual:
            raise AuditGateError(f"tranche_hash_mismatch:{tranche}")
        if summary.get("provider_calls") != 0 or summary.get("source_split_checked") is not False:
            raise AuditGateError(f"tranche_provenance_invalid:{tranche}")
        decisions.extend(_jsonl(decisions_path))
        ids = summary.get("question_ids") or summary.get("question_ids_with_records") or []
        if not ids and summary.get("question_id_range"):
            first, last = summary["question_id_range"]
            start, end = int(first[-4:]), int(last[-4:])
            ids = [f"train_v1_{i:04d}" for i in range(start, end + 1)]
        expected_qids.update(ids)
        tranche_inputs = summary.get("input_sha256") or summary.get("inputs") or {}
        canonical_inputs = {
            "questions": input_hashes["questions"],
            "candidate_pools": input_hashes["candidate_pools"],
            "corpus": input_hashes["corpus_chunks"],
        }
        for name, digest in tranche_inputs.items():
            normalized = name.lower()
            if "sha256" not in normalized:
                continue
            expected_input = (
                canonical_inputs["candidate_pools"] if "candidate_pool" in normalized
                else canonical_inputs["questions"] if "question" in normalized
                else canonical_inputs["corpus"] if "corpus" in normalized
                else None
            )
            if expected_input is not None and digest != expected_input:
                raise AuditGateError(f"tranche_input_hash_mismatch:{tranche}:{name}")
            input_hashes[f"tranche_{tranche}:{name}"] = digest
        for key, value in summary.get("inputs", {}).items():
            if "sha256" in key.lower() and isinstance(value, str) and len(value) == 64:
                input_hashes[f"tranche_{tranche}:{key}"] = value
    data = {
        "questions": questions,
        "candidate_pools": pools,
        "corpus_chunks": chunks,
        "admitted_units": admitted,
        "components": components,
        "protected_families": protected,
        "decisions": decisions,
        "expected_question_ids": expected_qids,
    }
    return data, decisions, input_hashes


def run(*, write_report: bool = False) -> dict[str, Any]:
    data, decisions, input_hashes = load_inputs()
    tokenizer = Tokenizer.from_file(str(TOKENIZER_PATH))
    reconciled, summary = reconcile_decisions(
        questions=data["questions"],
        candidate_pools=data["candidate_pools"],
        corpus_chunks=data["corpus_chunks"],
        admitted_units=data["admitted_units"],
        components=data["components"],
        protected_families=data["protected_families"],
        decisions=decisions,
        tokenizer=tokenizer,
    )
    reviewed_ids = {row["question_id"] for row in reconciled}
    if reviewed_ids != data["expected_question_ids"]:
        raise AuditGateError("tranche_question_coverage_mismatch")
    summary["expected_question_count"] = len(data["expected_question_ids"])
    summary["input_sha256"] = input_hashes
    summary["review_source"] = "Codex semantic review tranches A/B/C"
    summary["decision_files"] = [f"tranche-{t}-decisions.jsonl" for t in TRANCHES]

    output_path = REPORT / "reconciled-decisions.jsonl"
    summary_path = REPORT / "reconciliation-summary.json"
    manifest_path = REPORT / "reconciliation-manifest.json"
    output_bytes = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in reconciled).encode("utf-8")
    summary["reconciled_decisions_sha256"] = sha256_bytes(output_bytes)
    summary_bytes = (json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    manifest = {
        "schema": "question-pool-train-v1-semantic-audit-reconciliation-manifest-v1",
        "inputs": input_hashes,
        "outputs": {
            "reconciled-decisions.jsonl": sha256_bytes(output_bytes),
            "reconciliation-summary.json": sha256_bytes(summary_bytes),
        },
        "provider_calls": 0,
        "sealed_test_gold_contents_opened": False,
    }
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    outputs_exist = [path.exists() for path in (output_path, summary_path, manifest_path)]
    if write_report and not any(outputs_exist):
        output_path.write_bytes(output_bytes)
        summary_path.write_bytes(summary_bytes)
        manifest_path.write_bytes(manifest_bytes)
    elif any(outputs_exist):
        if not all(outputs_exist):
            raise AuditGateError("partial_reconciliation_artifact_set")
        expected = ((output_path, output_bytes), (summary_path, summary_bytes), (manifest_path, manifest_bytes))
        for path, content in expected:
            if path.read_bytes() != content:
                raise AuditGateError(f"reconciliation_artifact_drift:{path.name}")
        summary["gate"] = "PASS_RECONCILIATION_VERIFY"
    elif write_report:
        raise AuditGateError("reconciliation_artifact_write_failed")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify or materialize a hash-bound candidate semantic audit derivative.")
    parser.add_argument("--write-report", action="store_true", help="Write a new v3 reconciliation derivative; never alters inputs.")
    args = parser.parse_args()
    try:
        print(json.dumps(run(write_report=args.write_report), ensure_ascii=False, indent=2, sort_keys=True))
    except (AuditGateError, OSError, KeyError, TypeError, ValueError) as exc:
        print(json.dumps({"gate": "STOP_NOT_MET_AUDIT_INTEGRITY", "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
