"""Rescore saved answer rows after evaluator-only corrections, without model calls."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_rag.eval_ablation.answer_benchmark import evaluate_answer, summarize


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    rescored = []
    for line in args.results.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        score = evaluate_answer(
            {
                "expected_citations": row.get("expected_citations") or [],
                "expected_required_facts": row.get("expected_required_facts") or [],
            },
            {"retrieved_citations": row.get("retrieved_citations") or []},
            {"answer": row.get("answer") or "", "citations": row.get("citations") or []},
            ok=bool(row.get("ok")),
        )
        rescored.append({**row, **score})

    payload = {"summary": summarize(rescored), "rows": rescored}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload["summary"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
