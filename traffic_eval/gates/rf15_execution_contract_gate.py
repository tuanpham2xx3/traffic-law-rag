"""Offline gate for RF15 v2 fixture execution contracts."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_eval.rf15_coverage.execution_contract import load_jsonl, validate_contract_rows


DEFAULT_FIXTURE = Path("data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.jsonl")
DEFAULT_CONTRACT = Path("data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.contract.jsonl")


def build_report(*, fixture: Path = DEFAULT_FIXTURE, contract: Path = DEFAULT_CONTRACT) -> dict[str, object]:
    if not contract.is_file():
        return {"decision": "rf15_execution_contract_blocked", "failure_count": 1, "failures": ["contract_sidecar_missing"]}
    failures = validate_contract_rows(load_jsonl(fixture), load_jsonl(contract))
    return {
        "decision": "rf15_execution_contract_pass" if not failures else "rf15_execution_contract_blocked",
        "failure_count": len(failures),
        "failures": failures,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--contract", type=Path, default=DEFAULT_CONTRACT)
    args = parser.parse_args(argv)
    report = build_report(fixture=args.fixture, contract=args.contract)
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0 if report["decision"] == "rf15_execution_contract_pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
