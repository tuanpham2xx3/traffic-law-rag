"""Export the approved 90-case Gold set for offline/live benchmark planning.

Only the approved dev and validation sources are accepted.  Evaluator-only
fields (answers, required facts, and citations) are intentionally excluded
from the browser-facing fixture; they remain in the canonical YAML sources.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from traffic_eval.gold_v2.core import load_cases

ROOT = Path(__file__).resolve().parents[2]
SOURCES = (ROOT / "evals/gold/dev.yaml", ROOT / "evals/gold/validation.yaml")
SAFE_FIELDS = (
    "id", "split", "domain", "reasoning_type", "difficulty", "answerable",
    "question", "as_of_date",
)


def export(output: Path) -> dict:
    paths = tuple(p.resolve() for p in SOURCES)
    cases = list(load_cases(paths))
    if len(cases) != 90:
        raise ValueError(f"expected 90 approved cases, got {len(cases)}")
    for case in cases:
        review = case.get("review") or {}
        if case.get("status") != "human_approved":
            raise ValueError(f"not human approved: {case.get('id')}")
        for key, expected in (("human_approval", "approved"),
                              ("devil_advocate_status", "passed"),
                              ("source_check_status", "passed")):
            if review.get(key) != expected:
                raise ValueError(f"review incomplete for {case.get('id')}: {key}")
    rows = [{k: c.get(k) for k in SAFE_FIELDS} for c in cases]
    source_hash = hashlib.sha256()
    for p in paths:
        source_hash.update(p.read_bytes())
    counts = {
        "total": len(rows),
        "answerable": sum(bool(r["answerable"]) for r in rows),
        "refusal": sum(not bool(r["answerable"]) for r in rows),
        "by_split": dict(Counter(r["split"] for r in rows)),
        "by_reasoning_type": dict(Counter(r["reasoning_type"] for r in rows)),
        "by_domain": dict(Counter(r["domain"] for r in rows)),
    }
    payload = {
        "schema_version": 1,
        "artifact": "expanded-approved-gold-v1",
        "source": [str(p.relative_to(ROOT)).replace("\\", "/") for p in paths],
        "source_sha256": source_hash.hexdigest(),
        "review_gate": {"status": "human_approved", "human_approval": "approved",
                        "devil_advocate_status": "passed", "source_check_status": "passed"},
        "counts": counts,
        "cases": rows,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path,
                        default=ROOT / "data/laws/eval/gold-expanded-approved-v1/cases.json")
    args = parser.parse_args()
    payload = export(args.output)
    print(json.dumps({"output": str(args.output), "counts": payload["counts"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
