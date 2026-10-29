"""Create-only assembly and hard gates for the amendment TRAIN package."""

from __future__ import annotations

import re
import argparse
import hashlib
import json
from pathlib import Path
from collections import defaultdict
from typing import Any


SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _content_key(value: Any) -> str:
    return " ".join(value.casefold().split()) if isinstance(value, str) else ""


def _negative_label(row: dict[str, Any]) -> bool:
    label = row.get("label")
    return label == 0 and not isinstance(label, bool) or label == "negative"


def _supported_indices(row: dict[str, Any]) -> Any:
    if "supported_fact_indices" in row:
        return row.get("supported_fact_indices")
    return (row.get("verdict") or {}).get("supported_fact_indices", [])


def _uncertain(row: dict[str, Any]) -> Any:
    if "uncertain" in row:
        return row.get("uncertain")
    return (row.get("verdict") or {}).get("uncertain")


def assemble_train_package(
    positives: list[dict[str, Any]],
    existing_negatives: list[dict[str, Any]],
    repaired_negatives: list[dict[str, Any]],
    split_by_chunk: dict[str, dict[str, Any]],
    *,
    eligible_query_ids: set[str],
    tokenizer_sha256: str,
    expected_tokenizer_sha256: str,
    expected_queries: int = 58,
) -> dict[str, Any]:
    """Assemble only TRAIN rows; failures remain auditable and never admitted."""
    issues: list[str] = []
    if tokenizer_sha256 != expected_tokenizer_sha256 or not SHA256_RE.fullmatch(str(tokenizer_sha256)):
        issues.append("tokenizer_hash_mismatch")

    positive_by_id: dict[str, dict[str, Any]] = {}
    for row in positives:
        query_id = row.get("id")
        if query_id in positive_by_id:
            issues.append(f"duplicate_positive_id:{query_id}")
        positive_by_id[query_id] = row
    if set(positive_by_id) != set(eligible_query_ids) or len(positive_by_id) != expected_queries:
        issues.append("eligible_positive_id_set_mismatch")

    for query_id, row in positive_by_id.items():
        split = split_by_chunk.get(row.get("positive_chunk_id")) or {}
        if split.get("split") != "train" or not split.get("canonical_family"):
            issues.append(f"positive_not_train:{query_id}:{row.get('positive_chunk_id')}")
        if not SHA256_RE.fullmatch(str(row.get("fact_revision_sha256"))):
            issues.append(f"positive_fact_revision_invalid:{query_id}")
        audit = row.get("token_audit") or {}
        if audit.get("encoded_pair_tokens", 385) > 384:
            issues.append(f"positive_pair_overflow:{query_id}")
        quote_checks = audit.get("quote_checks") or []
        if audit.get("all_evidence_visible") is not True or any(check.get("visible") is not True for check in quote_checks):
            issues.append(f"positive_evidence_not_visible:{query_id}")

    accepted: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen_content: dict[str, set[str]] = defaultdict(set)
    existing_retained = 0
    repaired_added = 0

    def consider(row: dict[str, Any], origin: str) -> None:
        nonlocal existing_retained, repaired_added
        query_id = row.get("query_id")
        chunk_id = row.get("candidate_chunk_id")
        if query_id not in eligible_query_ids:
            return
        prefix = f"{query_id}:{chunk_id}"
        if not _negative_label(row):
            issues.append(f"non_negative_label:{prefix}")
            return
        if row.get("verified_negative") is not True or _supported_indices(row) != [] or _uncertain(row) is not False:
            issues.append(f"negative_semantics_invalid:{prefix}")
            return
        positive = positive_by_id.get(query_id) or {}
        if row.get("fact_revision_sha256") != positive.get("fact_revision_sha256"):
            issues.append(f"negative_fact_revision_mismatch:{prefix}")
            return
        split = split_by_chunk.get(chunk_id) or {}
        if split.get("split") != "train" or not split.get("canonical_family"):
            issues.append(f"candidate_not_train:{prefix}")
            return
        pair_tokens = row.get("pair_tokens")
        if not isinstance(pair_tokens, int) or isinstance(pair_tokens, bool) or pair_tokens < 1 or pair_tokens > 384:
            issues.append(f"negative_pair_overflow:{prefix}")
            return
        visible = row.get("candidate_passage_visible")
        key = _content_key(visible)
        if not key:
            issues.append(f"negative_visible_passage_missing:{prefix}")
            return
        if key in seen_content[query_id]:
            return
        seen_content[query_id].add(key)
        accepted[query_id].append({
            **row,
            "candidate_family": split["canonical_family"],
            "candidate_split": "train",
            "label": "negative",
            "supported_fact_indices": [],
            "uncertain": False,
            "verified_negative": True,
            "package_origin": origin,
            "train_admitted": False,
        })
        if origin == "frozen_verified_negative":
            existing_retained += 1
        else:
            repaired_added += 1

    for row in existing_negatives:
        consider(row, "frozen_verified_negative")
    for row in repaired_negatives:
        consider(row, "train-negative-repair-v2")

    for query_id in sorted(eligible_query_ids):
        if len(accepted[query_id]) < 2:
            issues.append(f"fewer_than_two_distinct_negatives:{query_id}")

    train_rows = []
    for query_id in sorted(positive_by_id):
        positive = positive_by_id[query_id]
        train_rows.append({
            "schema": "amendment-reranker-train-row-v1",
            "id": query_id,
            "query": positive.get("query"),
            "required_facts": positive.get("required_facts"),
            "fact_revision_sha256": positive.get("fact_revision_sha256"),
            "positive": positive,
            "verified_negatives": accepted[query_id],
            "split": "train",
            "max_length": 384,
            "pair_mode": "query_passage",
            "tokenizer_sha256": tokenizer_sha256,
            "train_admitted": False,
        })

    passed = not issues and len(train_rows) == expected_queries
    negative_counts = [len(row["verified_negatives"]) for row in train_rows]
    return {
        "schema": "amendment-reranker-train-package-v1",
        "gate": "PASS_TRAIN_PACKAGE" if passed else "STOP_NOT_MET_TRAIN_PACKAGE",
        "passed": passed,
        "train_rows": train_rows,
        "issues": sorted(set(issues)),
        "audit": {
            "eligible_queries_expected": expected_queries,
            "train_queries": len(train_rows),
            "existing_negatives_retained": existing_retained,
            "repaired_negatives_added": repaired_added,
            "verified_negatives_total": sum(negative_counts),
            "min_verified_negatives_per_query": min(negative_counts, default=0),
            "max_verified_negatives_per_query": max(negative_counts, default=0),
            "non_train_rows": 0,
            "validation_rows": 0,
            "test_rows": 0,
            "partial_coerced_to_negative": 0,
            "unlabeled_coerced_to_negative": 0,
            "max_length": 384,
            "pair_mode": "query_passage",
            "tokenizer_sha256": tokenizer_sha256,
        },
        "train_admitted": False,
    }


def _sha_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def export_package(*, root: Path, output: Path) -> dict[str, Any]:
    """Reproducibly export the pinned 58-query package without admitting it."""
    if output.exists():
        raise FileExistsError(f"create_only_output_exists:{output}")
    harness = root / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1"
    salvage_path = harness / "frozen299-salvage-v2/audit.json"
    positive_path = root / "reports/reranker-rejudge-20261027/scope-v2/freeze-v1/frozen-draft.jsonl"
    negative_path = root / "reports/reranker-rejudge-20261027/scope-v2/freeze-v1/frozen-negatives.jsonl"
    split_path = root / "reports/reranker-balanced-v1/P1-split-v3/split-decisions.json"
    repair_path = harness / "train-negative-repair-v2/verified-negatives.jsonl"
    tokenizer_path = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")
    expected_tokenizer_hash = "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7"

    salvage = json.loads(salvage_path.read_text(encoding="utf-8"))
    eligible = set(salvage["minimal_reusable_query_ids"] + salvage["missing_negative_query_ids"])
    positives = [row for row in _read_jsonl(positive_path) if row.get("id") in eligible]
    split_rows = json.loads(split_path.read_text(encoding="utf-8"))
    split_by_chunk = {row["chunk_id"]: row for row in split_rows}
    existing = []
    for row in _read_jsonl(negative_path):
        split = split_by_chunk.get(row.get("candidate_chunk_id")) or {}
        verdict = row.get("verdict") or {}
        if (row.get("query_id") in eligible and row.get("verified_negative") is True
                and row.get("label") == 0 and not isinstance(row.get("label"), bool)
                and verdict.get("support") == "none" and verdict.get("uncertain") is False
                and split.get("split") == "train" and split.get("canonical_family")):
            existing.append(row)
    repaired = _read_jsonl(repair_path)
    tokenizer_hash = _sha_file(tokenizer_path)
    result = assemble_train_package(
        positives, existing, repaired, split_by_chunk, eligible_query_ids=eligible,
        tokenizer_sha256=tokenizer_hash, expected_tokenizer_sha256=expected_tokenizer_hash,
        expected_queries=58,
    )
    if not result["passed"]:
        raise RuntimeError("package_gate_failed:" + ",".join(result["issues"]))

    output.mkdir(parents=True)
    train_path = output / "train.jsonl"
    with train_path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in result["train_rows"]:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    audit = {
        "schema": "amendment-reranker-train-package-audit-v1",
        "gate": result["gate"], "passed": result["passed"],
        **result["audit"], "issues": result["issues"], "train_admitted": False,
        "scope": "TRAIN only; validation and test are intentionally excluded",
    }
    audit_path = output / "audit.json"
    audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = {
        "schema": "amendment-reranker-train-package-summary-v1",
        "gate": result["gate"], "passed": result["passed"],
        "queries": len(result["train_rows"]),
        "verified_negatives": result["audit"]["verified_negatives_total"],
        "train_admitted": False,
        "admission_blocker": "dataset contract final is not yet approved",
    }
    summary_path = output / "summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sources = [salvage_path, positive_path, negative_path, split_path, repair_path, tokenizer_path]
    manifest = {
        "schema": "amendment-reranker-train-package-manifest-v1",
        "create_only": True,
        "gate": result["gate"],
        "files": {path.name: {"sha256": _sha_file(path), "bytes": path.stat().st_size}
                  for path in (train_path, audit_path, summary_path)},
        "sources": {str(path.resolve()): {"sha256": _sha_file(path), "bytes": path.stat().st_size}
                    for path in sources},
        "tokenizer_sha256": tokenizer_hash,
        "max_length": 384,
        "pair_mode": "query_passage",
        "train_admitted": False,
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(export_package(root=args.root.resolve(), output=args.output.resolve()),
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
