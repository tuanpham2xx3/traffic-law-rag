"""Diagnose retrieval vs context-packing coverage without reading Gold answers.

Only run this on development data. This is an evidence-oracle diagnostic, not
an end-to-end answer-quality measurement.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml


def read_jsonl(path: Path) -> dict[str, dict]:
    with path.open(encoding="utf-8") as handle:
        return {str(row["id"]): row for line in handle if line.strip() for row in [json.loads(line)]}


def classify(case: dict, response: dict) -> dict:
    meta = response.get("meta") or {}
    initial = set(map(str, meta.get("initial_retrieved_chunk_ids") or []))
    packed = set(map(str, meta.get("retrieved_chunk_ids") or []))
    facts = [fact for fact in case.get("required_facts") or [] if isinstance(fact, dict)]
    stages = Counter()
    for fact in facts:
        support = set(map(str, fact.get("supported_by") or []))
        if not support:
            stages["missing_gold_support"] += 1
        elif support & initial:
            stages["initial_retrieval"] += 1
        elif support & packed:
            stages["context_expansion_rescue"] += 1
        else:
            stages["evidence_missing"] += 1
    if not bool(case.get("answerable")):
        stages["refusal_case"] += 1
    return dict(stages)


def summarize(cases: list[dict], responses: dict[str, dict]) -> dict:
    totals = Counter()
    by_domain: dict[str, Counter] = defaultdict(Counter)
    missing_responses = []
    for case in cases:
        case_id = str(case["id"])
        response = responses.get(case_id)
        if response is None:
            missing_responses.append(case_id)
            continue
        counts = classify(case, response)
        totals.update(counts)
        by_domain[str(case.get("domain") or "unknown")].update(counts)
    denominator = sum(totals[key] for key in ("initial_retrieval", "context_expansion_rescue", "evidence_missing"))
    return {
        "schema_version": "corpus-v2-evidence-diagnosis-v1",
        "metric_scope": "gold_support_presence_only_not_answer_quality",
        "case_count": len(cases),
        "evaluated_case_count": len(cases) - len(missing_responses),
        "missing_response_ids": missing_responses,
        "fact_count_with_gold_support": denominator,
        "totals": dict(totals),
        "initial_support_coverage": (totals["initial_retrieval"] / denominator if denominator else None),
        "packed_support_coverage": ((totals["initial_retrieval"] + totals["context_expansion_rescue"]) / denominator if denominator else None),
        "by_domain": {key: dict(value) for key, value in sorted(by_domain.items())},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", required=True, type=Path)
    parser.add_argument("--responses", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    payload = yaml.safe_load(args.gold.read_text(encoding="utf-8")) or {}
    if payload.get("sealed") or "holdout" in args.gold.as_posix().casefold():
        parser.error("sealed holdout is not permitted for case-level diagnosis")
    report = summarize(list(payload.get("cases") or []), read_jsonl(args.responses))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
