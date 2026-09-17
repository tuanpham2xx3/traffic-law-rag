"""Backfill expected_doc_ids deterministically from citation IDs."""

from __future__ import annotations

import argparse
from pathlib import Path

import yaml


def backfill(raw: dict) -> dict:
    for case in raw.get("cases") or []:
        docs = list(dict.fromkeys(str(cid).split("::", 1)[0] for cid in case.get("expected_citations") or []))
        if docs and not case.get("expected_doc_ids"):
            case["expected_doc_ids"] = docs
    return raw


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    raw = yaml.safe_load(args.path.read_text(encoding="utf-8")) or {}
    args.path.write_text(yaml.safe_dump(backfill(raw), allow_unicode=True, sort_keys=False), encoding="utf-8")


if __name__ == "__main__":
    main()
