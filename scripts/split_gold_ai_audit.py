"""Write AI-pass and risk subsets without promoting or modifying source Gold."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import yaml


def split_cases(gold: dict, decisions: list[dict]) -> tuple[dict, dict]:
    cases = gold.get("cases") or []
    by_id = {str(row["id"]): row for row in decisions}
    if len(by_id) != len(decisions) or any(str(c["id"]) not in by_id for c in cases):
        raise ValueError("Audit IDs missing or duplicated")
    passed = [dict(case) for case in cases if by_id[str(case["id"])].get("verdict") == "pass"]
    risks = [{"id": case["id"], "question_type": case.get("question_type"),
              "verdict": by_id[str(case["id"])].get("verdict"),
              "severity": by_id[str(case["id"])].get("severity"),
              "analysis": by_id[str(case["id"])].get("analysis"),
              "suggested_action": by_id[str(case["id"])].get("suggested_action")}
             for case in cases if by_id[str(case["id"])].get("verdict") != "pass"]
    return {"schema_version": "ai-audited-provisional-v1", "cases": passed}, {
        "schema_version": "gold-ai-risk-backlog-v1", "counts": dict(Counter(x["verdict"] for x in risks)), "cases": risks
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--decisions", type=Path, required=True)
    parser.add_argument("--out-prefix", type=Path, required=True)
    args = parser.parse_args()
    gold = yaml.safe_load(args.gold.read_text(encoding="utf-8"))
    decisions = [json.loads(line) for line in args.decisions.read_text(encoding="utf-8").splitlines() if line.strip()]
    passed, risks = split_cases(gold, decisions)
    args.out_prefix.parent.mkdir(parents=True, exist_ok=True)
    args.out_prefix.with_suffix(".ai_pass.yaml").write_text(
        yaml.safe_dump(passed, allow_unicode=True, sort_keys=False), encoding="utf-8")
    args.out_prefix.with_suffix(".risk.json").write_text(
        json.dumps(risks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"AI pass: {len(passed['cases'])}; risk: {len(risks['cases'])}")


if __name__ == "__main__":
    main()
