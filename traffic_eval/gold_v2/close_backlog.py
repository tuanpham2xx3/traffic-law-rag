"""Mark intake backlog slots as filled from the merged Gold v2 datasets."""

from __future__ import annotations

import argparse
from pathlib import Path

import yaml

from traffic_eval.gold_v2.core import load_cases, load_yaml


def close_backlog(backlog: dict, cases: list[dict]) -> dict:
    new_cases = [case for case in cases if (case.get("source_provenance") or {}).get("origin") == "synthetic-gap-fill"]
    by_slot = {str(case.get("backlog_slot_id")): case for case in new_cases if case.get("backlog_slot_id")}
    remaining_by_split = {
        split: iter(
            sorted(
                [case for case in new_cases if case.get("split") == split and not case.get("backlog_slot_id")],
                key=lambda row: str(row["id"]),
            )
        )
        for split in ("validation", "test")
    }
    for slot in backlog.get("slots") or []:
        case = by_slot.get(str(slot["slot_id"]))
        if case is None and slot.get("split") in remaining_by_split:
            case = next(remaining_by_split[str(slot["split"])], None)
        if case is None:
            continue
        slot["status"] = "source_verified" if case.get("status") == "source_verified" else "drafted"
        slot["case_id"] = case["id"]
        slot["question"] = case["question"]
        slot["origin"] = (case.get("source_provenance") or {}).get("origin")
    return backlog


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--backlog", type=Path, default=Path("evals/gold/question-backlog.yaml"))
    parser.add_argument("--gold", type=Path, nargs="+", default=[Path("evals/gold/dev.yaml"), Path("evals/gold/validation.yaml"), Path("evals/gold/test.yaml")])
    args = parser.parse_args()
    updated = close_backlog(load_yaml(args.backlog), load_cases(args.gold))
    args.backlog.write_text(yaml.safe_dump(updated, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
