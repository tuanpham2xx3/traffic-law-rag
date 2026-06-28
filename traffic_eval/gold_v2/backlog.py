"""Create deterministic intake slots for the remaining Gold v2 coverage gaps."""

from __future__ import annotations

import argparse
import csv
from collections import Counter, deque
from pathlib import Path

import yaml

from traffic_eval.gold_v2.core import load_cases, load_yaml
from traffic_eval.gold_v2.workbook import coverage_report


DOMAIN_PRIORITY = [
    "driver_license",
    "validity_action_required",
    "validity_license",
    "validity_repeal",
    "validity_replacement",
    "inspection",
    "traffic_rules",
    "validity_transition",
    "vehicle_registration",
    "road_infrastructure",
    "sanctions",
    "license_points_recovery",
    "validity_effective_date",
]


def expand_counts(rows: dict[str, dict[str, int]], key: str) -> list[str]:
    values: list[str] = []
    for name, summary in rows.items():
        values.extend([name] * int(summary[key]))
    return values


def build_slots(report: dict) -> list[dict]:
    splits = deque(expand_counts(report["splits"], "remaining"))
    reasoning = deque(expand_counts(report["reasoning"], "remaining"))
    if len(splits) != len(reasoning):
        raise ValueError("split and reasoning gaps must have the same total")
    slots = []
    for index in range(1, len(splits) + 1):
        slots.append(
            {
                "slot_id": f"gqv2_slot_{index:03d}",
                "status": "awaiting_real_question",
                "split": splits.popleft(),
                "reasoning_type": reasoning.popleft(),
                "domain_priority": DOMAIN_PRIORITY[(index - 1) % len(DOMAIN_PRIORITY)],
                "question": None,
                "origin": None,
                "submitted_by": None,
                "submitted_at": None,
                "notes": None,
            }
        )
    return slots


def write_outputs(slots: list[dict], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "question-backlog.yaml").write_text(
        yaml.safe_dump({"version": "1.0", "slots": slots}, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    fields = list(slots[0].keys()) if slots else []
    with (out_dir / "question-intake.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(slots)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gold", type=Path, default=Path("evals/gold/dev.yaml"))
    parser.add_argument("--out-dir", type=Path, default=Path("evals/gold"))
    args = parser.parse_args()
    report = coverage_report(load_cases([args.gold]), load_yaml(Path("evals/gold/taxonomy.yaml")))
    slots = build_slots(report)
    write_outputs(slots, args.out_dir)
    print(yaml.safe_dump({"slots": len(slots), "by_split": dict(Counter(row["split"] for row in slots)), "by_reasoning": dict(Counter(row["reasoning_type"] for row in slots))}, sort_keys=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

