"""Merge privacy-safe refusal benchmark checkpoints and score the 100-case fixture."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_eval.gates.refusal_taxonomy_gate import load_cases, score_predictions, validate_cases


def _read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", action="append", type=Path, required=True)
    parser.add_argument("--cases", type=Path, default=Path("evals/refusal/refusal-taxonomy-v1.json"))
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    fixture = validate_cases(args.cases)
    if not fixture["valid"]:
        raise SystemExit("invalid fixture")
    by_id: dict[str, dict] = {}
    provenance: dict[str, str] = {}
    for path in args.predictions:
        for row in _read(path):
            case_id = str(row["case_id"])
            by_id[case_id] = row
            provenance[case_id] = path.as_posix()
    _, cases = load_cases(args.cases)
    report = score_predictions(cases, by_id.values())
    report["fixture"] = fixture
    report["inputs"] = [path.as_posix() for path in args.predictions]
    report["prediction_count"] = len(by_id)
    report["raw_queries_stored"] = False
    report["raw_answers_stored"] = False

    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "predictions.jsonl").write_text(
        "".join(json.dumps(by_id[case["id"]], ensure_ascii=False, sort_keys=True) + "\n" for case in cases if case["id"] in by_id),
        encoding="utf-8",
    )
    (args.output_dir / "provenance.json").write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (args.output_dir / "summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if report["decision"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
