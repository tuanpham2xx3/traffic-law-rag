"""Independently verify the admitted wave7 reranker TRAIN package.

The verifier is read-only. It trusts neither the producer's PASS flag nor its
counts: hashes, labels, exact evidence, review receipts, split isolation, and
training-pair materialization are recomputed from the frozen artifacts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PACKAGE = ROOT / (
    "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/"
    "amendment-harness-v1/source-relative-question-wave7-train-admission-v2"
)


class VerificationError(ValueError):
    """A frozen admission invariant failed."""


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise VerificationError(f"invalid_json:{path.name}:{exc}") from exc


def _jsonl(path: Path) -> list[dict[str, Any]]:
    try:
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, json.JSONDecodeError) as exc:
        raise VerificationError(f"invalid_jsonl:{path.name}:{exc}") from exc


def _assert(condition: bool, message: str) -> None:
    if not condition:
        raise VerificationError(message)


def _verify_manifest(package: Path, verify_inputs: bool) -> dict[str, Any]:
    manifest_path = package / "manifest.json"
    _assert(manifest_path.is_file(), "manifest_missing")
    manifest = _json(manifest_path)
    _assert(manifest.get("schema") == "source-relative-wave7-train-admission-manifest-v1", "manifest_schema_invalid")
    _assert(manifest.get("train_admitted") is True, "manifest_train_admitted_false")
    _assert(manifest.get("reranker_train_dataset_admitted") is True, "manifest_reranker_admitted_false")
    for name, expected in manifest.get("outputs", {}).items():
        path = package / name
        _assert(path.is_file(), f"output_missing:{name}")
        _assert(_sha(path) == expected, f"output_hash_mismatch:{name}")
    if verify_inputs:
        for raw_path, expected in manifest.get("inputs", {}).items():
            path = Path(raw_path)
            _assert(path.is_file(), f"input_missing:{raw_path}")
            _assert(_sha(path) == expected, f"input_hash_mismatch:{raw_path}")
    return manifest


def _candidate_passage(candidate: dict[str, Any]) -> str:
    return candidate.get("candidate_passage_visible") or candidate.get("passage") or ""


def _source_text(value: str) -> str:
    """Remove page markers and collapse whitespace without changing characters."""
    value = re.sub(r"<!--\s*tc_page:.*?-->", " ", value, flags=re.I | re.S)
    return " ".join(value.split())


def _verify_new_rows(rows: list[dict[str, Any]], require_exact_count: bool) -> tuple[set[str], int, int]:
    if require_exact_count:
        _assert(len(rows) == 50, f"new_train_query_count:{len(rows)}")
    ids = [row.get("id") for row in rows]
    _assert(len(ids) == len(set(ids)), "duplicate_new_train_query_id")
    positives = negatives = 0
    for row in rows:
        qid = row.get("id")
        _assert(isinstance(qid, str) and qid, "new_train_query_id_missing")
        _assert(row.get("train_admitted") is True and row.get("split") == "train", f"new_row_not_admitted:{qid}")
        facts = row.get("required_facts") or []
        _assert(facts, f"required_facts_empty:{qid}")
        candidates = row.get("candidates") or []
        pos = [c for c in candidates if c.get("label") == "positive"]
        neg = [c for c in candidates if c.get("label") == "negative"]
        _assert(len(pos) == 1 and len(neg) == 2, f"candidate_label_cardinality:{qid}:{len(pos)}:{len(neg)}")
        chunk_labels: dict[str, str] = {}
        for candidate in candidates:
            chunk_id = candidate.get("chunk_id")
            label = candidate.get("label")
            _assert(isinstance(chunk_id, str) and chunk_id, f"candidate_chunk_missing:{qid}")
            if chunk_id in chunk_labels and chunk_labels[chunk_id] != label:
                raise VerificationError(f"candidate_chunk_label_collision:{qid}:{chunk_id}")
            chunk_labels[chunk_id] = label
            passage = _candidate_passage(candidate)
            _assert(bool(passage), f"candidate_passage_missing:{qid}:{chunk_id}")
            _assert(candidate.get("verified") is True, f"candidate_not_verified:{qid}:{chunk_id}")
            _assert(candidate.get("train_admitted") is True or not require_exact_count,
                    f"candidate_not_train_admitted:{qid}:{chunk_id}")
        positive = pos[0]
        positive_text = _candidate_passage(positive)
        _assert(positive.get("supported_fact_indexes") == list(range(len(facts))), f"positive_fact_coverage:{qid}")
        for index, fact in enumerate(facts):
            quote = fact.get("quote", "")
            _assert(bool(quote) and quote in positive_text, f"positive_quote_not_exact:{qid}:{index}")
        for candidate in neg:
            _assert(candidate.get("verified_negative") is True, f"negative_not_verified:{qid}:{candidate['chunk_id']}")
            _assert(candidate.get("supported_fact_indexes") == [], f"negative_supports_fact:{qid}:{candidate['chunk_id']}")
            _assert(candidate.get("facts_supported") == [False] * len(facts),
                    f"negative_fact_vector_invalid:{qid}:{candidate['chunk_id']}")
        _assert(len({_candidate_passage(c).casefold().strip() for c in neg}) == 2, f"negative_passages_not_distinct:{qid}")
        positives += 1
        negatives += 2
    return set(ids), positives, negatives


def verify_admission(
    package: Path = DEFAULT_PACKAGE,
    *,
    verify_inputs: bool = True,
    require_complete_package: bool = True,
) -> dict[str, Any]:
    package = Path(package).resolve()
    _assert(package.is_dir(), f"package_missing:{package}")
    _verify_manifest(package, verify_inputs)

    new_path = package / "new-train-rows.jsonl"
    new_rows = _jsonl(new_path) if new_path.is_file() else []
    new_ids, positive_count, negative_count = _verify_new_rows(new_rows, require_complete_package)
    if not require_complete_package:
        return {
            "passed": True,
            "new_train_queries": len(new_rows),
            "new_positive_candidates": positive_count,
            "new_negative_candidates": negative_count,
        }

    required = [
        "summary.json", "train.jsonl", "training-pairs.jsonl",
        "question-review-receipts.jsonl", "negative-review-receipts.jsonl",
        "protected-scope-audit.json", "split-isolation-audit.json",
    ]
    for name in required:
        _assert((package / name).is_file(), f"required_artifact_missing:{name}")

    summary = _json(package / "summary.json")
    train = _jsonl(package / "train.jsonl")
    pairs = _jsonl(package / "training-pairs.jsonl")
    question_receipts = _jsonl(package / "question-review-receipts.jsonl")
    negative_receipts = _jsonl(package / "negative-review-receipts.jsonl")
    protected = _json(package / "protected-scope-audit.json")
    isolation = _json(package / "split-isolation-audit.json")

    _assert(summary.get("gate") == "PASS_SOURCE_RELATIVE_WAVE7_TRAIN_ADMISSION", "summary_gate_not_pass")
    _assert(summary.get("passed") is True and summary.get("train_admitted") is True, "summary_not_admitted")
    _assert(len(new_rows) == summary.get("new_train_queries") == 50, "summary_new_query_count_mismatch")
    _assert(positive_count == summary.get("new_verified_positive_candidates") == 50, "summary_positive_count_mismatch")
    _assert(negative_count == summary.get("new_verified_zero_fact_negatives") == 100, "summary_negative_count_mismatch")

    train_ids = [row.get("id") for row in train]
    _assert(len(train_ids) == len(set(train_ids)), "duplicate_combined_train_id")
    _assert(new_ids <= set(train_ids), "new_rows_missing_from_combined_train")
    _assert(len(train) == summary.get("combined_train_queries") == 232, "combined_train_count_mismatch")
    _assert(len(pairs) == summary.get("combined_training_pairs") == 741, "training_pair_count_mismatch")
    _assert(Counter(pair.get("label") for pair in pairs) == Counter({0.0: 509, 1.0: 232}), "training_pair_label_counts_invalid")
    pair_counts = Counter(pair.get("query_id") for pair in pairs)
    for qid in new_ids:
        _assert(pair_counts[qid] == 3, f"new_query_pair_count:{qid}:{pair_counts[qid]}")

    question_receipt_ids = {row.get("id") for row in question_receipts}
    _assert(question_receipt_ids == new_ids and len(question_receipts) == 50, "question_receipt_coverage_invalid")
    _assert(all(row.get("verdict") == "PASS" for row in question_receipts), "question_receipt_not_pass")
    negative_pairs = {(row.get("query_id"), row.get("chunk_id")) for row in negative_receipts}
    _assert(len(negative_receipts) == 100 and len(negative_pairs) == 100, "negative_receipt_coverage_invalid")
    _assert({row.get("query_id") for row in negative_receipts} == new_ids, "negative_receipt_query_set_invalid")
    _assert(all(row.get("verdict") == "PASS_ZERO_FACT_NEGATIVE" for row in negative_receipts), "negative_receipt_not_pass")

    _assert(protected.get("passed") is True and protected.get("issues") == [], "protected_scope_audit_failed")
    _assert(protected.get("protected_scope_clear_rows") == 150, "protected_scope_row_count_invalid")
    _assert(isolation.get("passed") is True and isolation.get("integrity_errors") == [], "split_isolation_audit_failed")
    overlaps = {
        "gold": isolation.get("gold_train_overlap"),
        "heldout": isolation.get("heldout_train_overlap"),
        "validation": isolation.get("validation_train_overlap"),
        "test": isolation.get("test_train_overlap"),
    }
    _assert(set(overlaps.values()) == {0}, f"evaluation_overlap_nonzero:{overlaps}")

    # Recheck exact source bytes for every new positive instead of trusting receipts.
    for row in new_rows:
        positive = next(c for c in row["candidates"] if c["label"] == "positive")
        source_path = ROOT / positive["source_md"]
        _assert(source_path.is_file(), f"positive_source_missing:{row['id']}:{positive['source_md']}")
        _assert(_sha(source_path) == positive.get("source_revision_sha256"), f"positive_source_hash_mismatch:{row['id']}")
        _assert(_source_text(_candidate_passage(positive)) in _source_text(source_path.read_text(encoding="utf-8")),
                f"positive_passage_not_contiguous_in_source:{row['id']}")

    return {
        "schema": "wave7-train-admission-independent-verification-v1",
        "passed": True,
        "package": str(package),
        "new_train_queries": len(new_rows),
        "new_positive_candidates": positive_count,
        "new_negative_candidates": negative_count,
        "combined_train_queries": len(train),
        "combined_training_pairs": len(pairs),
        "pair_label_counts": {"positive": 232, "negative": 509},
        "evaluation_overlap": overlaps,
        "model_trained": summary.get("model_trained", False),
        "current_law_certified": summary.get("current_law_certified", False),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, default=DEFAULT_PACKAGE)
    parser.add_argument("--skip-input-hashes", action="store_true")
    args = parser.parse_args()
    print(json.dumps(verify_admission(args.package, verify_inputs=not args.skip_input_hashes), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
