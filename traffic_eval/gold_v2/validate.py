"""CLI validator for Gold Question v2 datasets."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_eval.gold_v2.core import (
    SCHEMA_PATH,
    TAXONOMY_PATH,
    corpus_chunk_ids,
    duplicate_issues,
    load_cases,
    load_yaml,
    review_log_issues,
    summarize_dataset,
    validate_case,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", type=Path, nargs="+", default=[Path("evals/gold/dev.yaml")])
    parser.add_argument("--require-approval", action="store_true")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--review-log", type=Path, default=Path("evals/gold/review-log.yaml"))
    args = parser.parse_args()

    schema = load_yaml(SCHEMA_PATH)
    taxonomy = load_yaml(TAXONOMY_PATH)
    known = corpus_chunk_ids()
    cases = load_cases(args.paths)
    issues = []
    for case in cases:
        issues.extend(validate_case(case, schema=schema, taxonomy=taxonomy, known_chunk_ids=known, require_approval=args.require_approval))
    issues.extend(duplicate_issues(cases))
    issues.extend(review_log_issues(cases, load_yaml(args.review_log)))
    report = {
        "summary": summarize_dataset(cases),
        "issue_count": len(issues),
        "critical_count": sum(issue.severity == "critical" for issue in issues),
        "issues": [issue.to_dict() for issue in issues],
    }
    rendered = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
    print(rendered)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered, encoding="utf-8")
    return 1 if report["critical_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
