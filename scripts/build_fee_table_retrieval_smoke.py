"""Build a deterministic, clearly labelled smoke set for newly promoted fee tables.

This set verifies indexability and is not a replacement for human-written Gold.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--facts", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=24)
    args = parser.parse_args()
    rows = [
        json.loads(line)
        for line in args.facts.read_text(encoding="utf-8").splitlines()
        if line.strip() and json.loads(line).get("doc_id") == "08-VBHN-BTC-2023"
    ]
    if not rows:
        raise ValueError("no consolidated fee facts found")
    picks = sorted({round(i * (len(rows) - 1) / (args.limit - 1)) for i in range(args.limit)})
    cases = []
    for position, idx in enumerate(picks, 1):
        row = rows[idx]
        subject = str(row.get("subject") or row.get("fact_text") or "").strip(" .")
        cases.append(
            {
                "id": f"fee_table_smoke_{position:03d}",
                "question": f"Theo biểu phí kiểm định hiện hành, mức áp dụng đối với {subject} là bao nhiêu?",
                "category": "inspection_fee_table",
                "difficulty": "smoke",
                "expected_doc_ids": [row["doc_id"]],
                "relevant_chunk_ids": [f"table::{row['fact_id']}"],
                "expected_fact_text": row.get("fact_text"),
            }
        )
    payload = {
        "schema_version": "fee-table-retrieval-smoke-v1",
        "evaluation_scope": "indexability smoke only; synthetic queries are derived from verified facts",
        "cases": cases,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(json.dumps({"cases": len(cases), "out": args.out.as_posix()}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
