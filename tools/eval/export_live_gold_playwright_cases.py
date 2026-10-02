"""Export the pinned, redaction-safe Gold sample consumed by live Playwright.

This exporter intentionally fails closed: routine live runs may only read the
approved dev and validation files. Expected answers and evaluator-only fields
never cross into the browser fixture.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Iterable

from traffic_eval.gold_v2.core import load_cases


REPO_ROOT = Path(__file__).resolve().parents[2]
ALLOWED_SOURCES = (
    REPO_ROOT / "evals/gold/dev.yaml",
    REPO_ROOT / "evals/gold/validation.yaml",
)
DEFAULT_OUTPUT = REPO_ROOT / "frontend/e2e/fixtures/live-gold-cases.json"

PINNED = {
    "gqv2_ret_tt79_online_new_vehicle_registration": ("dev", "single_hop", True),
    "gqv2_rag_tt65_motorbike_restore_points": ("dev", "single_hop", True),
    "gqv2_ret_nd168_speed_20_to_35": ("dev", "single_hop", True),
    "gqv2_ret_tt47_motorbike_emission_over_5_years": ("dev", "single_hop", True),
    "gqv2_ret_law_ttatgtdb_priority_vehicles": ("dev", "single_hop", True),
    "gqv2_mh_license_points_restore_motorbike": ("dev", "multi_hop", True),
    "gqv2_val_035_online_registration_vehicle_check": ("validation", "multi_hop", True),
    "gqv2_val_037_alcohol_car_penalty_levels": ("validation", "multi_hop", True),
    "gqv2_val_033_overtaking_signal_decision": ("validation", "multi_hop", True),
    "gqv2_val_tt65_effective_from_2025": ("dev", "temporal", True),
    "gqv2_val_tt79_old_machine_registration_until_2026": ("dev", "temporal", True),
    "gqv2_val_046_delayed_traffic_rule": ("validation", "temporal", True),
    "gqv2_rag_unanswerable_toll_fee_2026": ("dev", "refusal", False),
    "gqv2_rag_unanswerable_vehicle_insurance": ("dev", "refusal", False),
    "gqv2_rag_unanswerable_foreign_license_conversion": ("dev", "refusal", False),
}

SAFE_FIELDS = ("id", "split", "domain", "reasoning_type", "difficulty", "answerable", "question")


class GoldExportError(ValueError):
    pass


def _resolved(path: Path) -> Path:
    return path.resolve()


def validate_sources(source_paths: Iterable[Path]) -> tuple[Path, ...]:
    sources = tuple(_resolved(path) for path in source_paths)
    allowed = {_resolved(path) for path in ALLOWED_SOURCES}
    if set(sources) != allowed or len(sources) != len(allowed):
        raise GoldExportError(
            "live Gold export accepts exactly evals/gold/dev.yaml and "
            "evals/gold/validation.yaml; sealed, test, and holdout inputs are forbidden"
        )
    return sources


def export_cases(source_paths: Iterable[Path], output_path: Path) -> dict:
    sources = validate_sources(source_paths)
    by_id = {str(case.get("id")): case for case in load_cases(sources)}
    missing = sorted(set(PINNED) - set(by_id))
    if missing:
        raise GoldExportError(f"pinned Gold IDs missing: {missing}")

    exported = []
    for case_id, expected in PINNED.items():
        case = by_id[case_id]
        actual = (case.get("split"), case.get("reasoning_type"), case.get("answerable"))
        review = case.get("review") or {}
        if actual != expected:
            raise GoldExportError(f"{case_id} metadata changed: expected {expected}, got {actual}")
        if case.get("status") != "human_approved" or review.get("human_approval") != "approved":
            raise GoldExportError(f"{case_id} is no longer human approved")
        if review.get("devil_advocate_status") != "passed" or review.get("source_check_status") != "passed":
            raise GoldExportError(f"{case_id} review evidence is incomplete")
        exported.append({field: case[field] for field in SAFE_FIELDS})

    counts = {
        "total": len(exported),
        "answerable": sum(case["answerable"] for case in exported),
        "refusal": sum(not case["answerable"] for case in exported),
        "by_split": dict(Counter(case["split"] for case in exported)),
        "by_reasoning_type": dict(Counter(case["reasoning_type"] for case in exported)),
    }
    expected_counts = {
        "total": 15,
        "answerable": 12,
        "refusal": 3,
        "by_split": {"dev": 11, "validation": 4},
        "by_reasoning_type": {"single_hop": 5, "multi_hop": 4, "temporal": 3, "refusal": 3},
    }
    if counts != expected_counts:
        raise GoldExportError(f"pinned Gold distribution changed: expected {expected_counts}, got {counts}")

    source_hash = hashlib.sha256()
    for path in sources:
        source_hash.update(path.read_bytes())
    payload = {
        "schema_version": 1,
        "source": [str(path.relative_to(REPO_ROOT)).replace("\\", "/") for path in sources],
        "source_sha256": source_hash.hexdigest(),
        "counts": counts,
        "cases": exported,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", action="append", type=Path, dest="sources")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    payload = export_cases(args.sources or ALLOWED_SOURCES, args.output)
    print(json.dumps({"output": str(args.output), "counts": payload["counts"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
