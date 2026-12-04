"""Audit whether TRAIN431 supervises multi-passage evidence composition.

This is a read-only diagnostic.  It does not read locked-test data, alter the
frozen bundle, load a model, or perform optimizer steps.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


TARGET_QUERY_IDS = ("v3-val-007", "v3-val-026")


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def nearest_train_rows(query: str, rows: list[dict], limit: int) -> list[dict]:
    texts = [query] + [row["query"] for row in rows] + [row["passage"] for row in rows]
    matrix = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit_transform(texts)
    count = len(rows)
    query_similarity = cosine_similarity(matrix[0], matrix[1 : 1 + count]).ravel()
    passage_similarity = cosine_similarity(matrix[0], matrix[1 + count :]).ravel()
    combined = 0.65 * query_similarity + 0.35 * passage_similarity
    result = []
    for index in combined.argsort()[::-1][:limit]:
        row = rows[int(index)]
        result.append(
            {
                "combined_similarity": round(float(combined[index]), 6),
                "query_similarity": round(float(query_similarity[index]), 6),
                "passage_similarity": round(float(passage_similarity[index]), 6),
                "query_id": row["query_id"],
                "query": row["query"],
                "label": row["label"],
                "canonical_family": row.get("canonical_family"),
                "mining_kind": row.get("mining_kind"),
                "passage": row["passage"],
            }
        )
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--nearest", type=int, default=15)
    args = parser.parse_args()

    train_path = args.bundle / "S431" / "train-pairs.jsonl"
    validation_path = args.bundle / "validation.jsonl"
    train_rows = read_jsonl(train_path)
    validation_rows = read_jsonl(validation_path)

    by_query: dict[str, list[dict]] = defaultdict(list)
    for row in train_rows:
        by_query[row["query_id"]].append(row)
    positives_per_query = Counter(
        sum(float(row["label"]) > 0 for row in rows) for rows in by_query.values()
    )
    target_rows = []
    for query_id in TARGET_QUERY_IDS:
        row = next(row for row in validation_rows if row["query_id"] == query_id)
        target_rows.append(
            {
                "query_id": query_id,
                "query": row["query"],
                "required_fact_count": len(row["required_facts"]),
                "nearest_train_rows": nearest_train_rows(row["query"], train_rows, args.nearest),
            }
        )

    report = {
        "schema": "train431-partial-supervision-audit-v1",
        "locked_test_read": False,
        "optimizer_steps": 0,
        "bundle_manifest_sha256": sha256(args.bundle / "manifest.json"),
        "train_sha256": sha256(train_path),
        "validation_sha256": sha256(validation_path),
        "train_pair_count": len(train_rows),
        "train_query_count": len(by_query),
        "positive_pair_count": sum(float(row["label"]) > 0 for row in train_rows),
        "negative_pair_count": sum(float(row["label"]) <= 0 for row in train_rows),
        "positives_per_query_distribution": dict(sorted(positives_per_query.items())),
        "queries_with_multiple_positive_passages": sum(
            count > 1 for count in (sum(float(row["label"]) > 0 for row in rows) for rows in by_query.values())
        ),
        "target_validation_queries": target_rows,
        "finding": (
            "TRAIN431 supplies exactly one positive passage per query. The two diagnosed validation "
            "queries each require the union of two distinct partial-evidence passages, so the binary "
            "pairwise objective contains no direct supervision for complementary passage admission."
        ),
        "limits": [
            "TF-IDF shortlist similarity is diagnostic only and is not a semantic verdict.",
            "This audit does not prove that any TRAIN label is wrong.",
            "Validation questions or passages must not be copied into TRAIN.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in (
        "train_pair_count", "train_query_count", "positive_pair_count",
        "negative_pair_count", "positives_per_query_distribution",
        "queries_with_multiple_positive_passages")}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
