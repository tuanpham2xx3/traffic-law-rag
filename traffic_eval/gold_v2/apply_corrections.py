"""Apply reviewed pilot corrections reproducibly and reset affected review gates."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import yaml

from traffic_eval.gold_v2.core import load_yaml, stable_checksum


def apply_corrections(dataset: dict, corrections_doc: dict, pilot: dict) -> tuple[dict, dict]:
    corrections = corrections_doc.get("corrections") or {}
    rename: dict[str, str] = {}
    by_id = {str(case["id"]): case for case in dataset.get("cases") or []}
    for old_id, update in corrections.items():
        if old_id not in by_id:
            raise KeyError(f"missing correction target: {old_id}")
        case = by_id[old_id]
        update = dict(update)
        new_id = str(update.pop("new_id", old_id))
        new_intent_id = update.pop("new_intent_id", None)
        case.update(update)
        if new_id != old_id:
            case["id"] = new_id
            rename[old_id] = new_id
        if new_intent_id:
            case["intent_id"] = str(new_intent_id)
        case["case_version"] = int(case.get("case_version") or 1) + 1
        case["status"] = "drafted"
        case["review"] = {
            "devil_advocate_status": "pending",
            "source_check_status": "pending",
            "human_approval": "pending",
            "reviewer": None,
        }
        case.setdefault("source_provenance", {})["last_correction"] = "pilot-subagent-review-2026-06-24"
        case["draft_checksum"] = stable_checksum({key: value for key, value in case.items() if key != "draft_checksum"})

    for group_id, ids in (corrections_doc.get("intent_groups") or {}).items():
        for case_id in ids:
            resolved = rename.get(str(case_id), str(case_id))
            target = next(case for case in dataset["cases"] if str(case["id"]) == resolved)
            target["intent_group_id"] = str(group_id)
            target["evaluation_layer"] = "answer" if target.get("legacy_dataset") == "rag-answer-gold-set" else "retrieval"

    pilot["case_ids"] = [rename.get(str(case_id), str(case_id)) for case_id in pilot.get("case_ids") or []]
    return dataset, pilot


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gold", type=Path, default=Path("evals/gold/dev.yaml"))
    parser.add_argument("--corrections", type=Path, default=Path("evals/gold/pilot-corrections.yaml"))
    parser.add_argument("--pilot", type=Path, default=Path("evals/gold/pilot-manifest.yaml"))
    parser.add_argument("--manifest", type=Path, default=Path("evals/gold/manifest.json"))
    args = parser.parse_args()
    dataset, pilot = apply_corrections(load_yaml(args.gold), load_yaml(args.corrections), load_yaml(args.pilot))
    args.gold.write_text(yaml.safe_dump(dataset, allow_unicode=True, sort_keys=False), encoding="utf-8")
    args.pilot.write_text(yaml.safe_dump(pilot, allow_unicode=True, sort_keys=False), encoding="utf-8")
    if args.manifest.exists():
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        manifest["splits"]["dev"]["sha256"] = hashlib.sha256(args.gold.read_bytes()).hexdigest()
        manifest["pilot_manifest"]["sha256"] = hashlib.sha256(args.pilot.read_bytes()).hexdigest()
        args.manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

