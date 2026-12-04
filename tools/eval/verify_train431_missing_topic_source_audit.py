"""Verify a source-review shortlist without certifying its topic hypotheses."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / "reports/train431-question-roles-v1/03-topic-gap-source-review-v2"

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))

def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", type=Path, default=DEFAULT)
    args = parser.parse_args()
    artifact = args.artifact.resolve()
    manifest = read_json(artifact / "manifest.json")
    for name, digest in manifest.get("output_hashes", {}).items():
        if sha(artifact / name) != digest:
            raise ValueError(f"output_hash_mismatch:{name}")
    rows = read_jsonl(artifact / "candidate-source-review.jsonl")
    if len(rows) != 44 or len({r.get("unit_id") for r in rows}) != len(rows):
        raise ValueError("review_packet_shape_or_identity_invalid")
    if manifest.get("test_content_read") is not False or manifest.get("provider_calls") != 0 or manifest.get("optimizer_steps") != 0:
        raise ValueError("side_effect_or_test_seal_invalid")
    if any(r.get("authoring_authorized") is not False or r.get("train431_exact_family_overlap") is not False or r.get("old_evaluation_exact_family_overlap") is not False for r in rows):
        raise ValueError("candidate_protection_flag_invalid")
    source_units = {r["unit_id"]: r for r in read_jsonl(ROOT / "reports/all33-coverage-v2-r6/02-answer-units/answer-units.jsonl")}
    for row in rows:
        unit = source_units.get(row["unit_id"])
        if not unit or unit.get("quote_sha256") != row.get("quote_sha256") or unit.get("source_sha256") != row.get("source_sha256"):
            raise ValueError(f"source_binding_mismatch:{row['unit_id']}")
    status = read_json(artifact / "STATUS.json")
    if status.get("passed") is not False or status.get("authoring_authorized") is not False or status.get("questions_created") != 0:
        raise ValueError("source_audit_must_remain_non_authorizing")
    print(json.dumps({"gate": "PASS_SOURCE_PACKET_INTEGRITY_HOLD_SEMANTIC_REVIEW",
                      "packet_rows": len(rows), "unique_units": len(rows),
                      "locked_test_content_read": False, "authoring_authorized": False,
                      "question_count": 0, "pool_label_count": 0}, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
