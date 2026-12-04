"""Read-only verifier for the TRAIN-232 to coverage answer-unit audit."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from build_train232_proposition_coverage_v1 import OUT, derive, input_pins


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify() -> list[str]:
    errors: list[str] = []
    if not OUT.is_dir():
        return [f"missing_output_directory:{OUT}"]
    manifest_path = OUT / "manifest.json"
    if not manifest_path.is_file():
        return ["missing_manifest"]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_inputs = input_pins()
    if manifest.get("inputs") != expected_inputs:
        errors.append("input_pins_mismatch")
    summary, expected_outputs = derive()
    for name, data in expected_outputs.items():
        path = OUT / name
        if not path.is_file():
            errors.append(f"missing_output:{name}")
        elif path.read_bytes() != data:
            errors.append(f"derived_content_mismatch:{name}")
        if manifest.get("outputs", {}).get(name) != sha(data):
            errors.append(f"manifest_output_hash_mismatch:{name}")
    if summary.get("required_fact_quotes_exact_in_runtime_positive") != summary.get("required_facts"):
        errors.append("runtime_quote_visibility_gate_failed")
    if summary.get("fact_mapping_dispositions") != {
        "exact_multiple_answer_units": 10,
        "exact_unique_answer_unit": 257,
        "source_family_not_in_inventory": 66,
    }:
        errors.append("fact_mapping_counts_unexpected")
    if summary.get("inventory_article_families_covered") != 174 or summary.get("inventory_article_families_uncovered") != 312:
        errors.append("article_family_coverage_counts_unexpected")
    return errors


if __name__ == "__main__":
    result = verify()
    if result:
        print(json.dumps({"gate": "FAIL_TRAIN232_PROPOSITION_COVERAGE_VERIFY", "errors": result}, ensure_ascii=False))
        sys.exit(1)
    print("PASS_TRAIN232_PROPOSITION_COVERAGE_VERIFY")
