"""Merge reviewed intake draft files into Gold v2 split files without silent replacement."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import yaml

from traffic_eval.gold_v2.core import load_yaml


def merge_datasets(target: dict, incoming: dict, *, expected_split: str) -> dict:
    existing = {str(case["id"]) for case in target.get("cases") or []}
    incoming_cases = incoming.get("cases") or []
    incoming_ids = [str(case["id"]) for case in incoming_cases]
    if len(incoming_ids) != len(set(incoming_ids)):
        raise ValueError("incoming dataset has duplicate ids")
    overlap = sorted(existing & set(incoming_ids))
    if overlap:
        raise ValueError(f"merge would replace existing ids: {overlap[:5]}")
    for case in incoming_cases:
        if case.get("split") != expected_split:
            raise ValueError(f"case {case.get('id')} has split {case.get('split')}, expected {expected_split}")
        if (case.get("source_provenance") or {}).get("origin") != "synthetic-gap-fill":
            raise ValueError(f"case {case.get('id')} must retain synthetic-gap-fill provenance")
        if (case.get("review") or {}).get("human_approval") != "pending":
            raise ValueError(f"case {case.get('id')} cannot be pre-approved")
    target.setdefault("cases", []).extend(incoming_cases)
    return target


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--incoming", type=Path, required=True)
    parser.add_argument("--split", choices=["dev", "validation", "test"], required=True)
    parser.add_argument("--manifest", type=Path, default=Path("evals/gold/manifest.json"))
    args = parser.parse_args()
    merged = merge_datasets(load_yaml(args.target), load_yaml(args.incoming), expected_split=args.split)
    args.target.write_text(yaml.safe_dump(merged, allow_unicode=True, sort_keys=False), encoding="utf-8")
    if args.manifest.exists():
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        manifest["splits"][args.split] = {
            **manifest["splits"].get(args.split, {}),
            "path": str(args.target),
            "entries": len(merged.get("cases") or []),
            "sha256": hashlib.sha256(args.target.read_bytes()).hexdigest(),
        }
        args.manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

