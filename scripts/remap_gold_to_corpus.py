"""Create a version-aligned Gold view while preserving the reviewed source Gold."""

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml


_ID_FIELDS = {"relevant_chunk_ids", "expected_citations", "supported_by"}


def remap_value(value: Any, mapping: dict[str, str], *, parent_key: str | None = None) -> Any:
    if isinstance(value, dict):
        return {key: remap_value(item, mapping, parent_key=key) for key, item in value.items()}
    if isinstance(value, list):
        return [remap_value(item, mapping, parent_key=parent_key) for item in value]
    if isinstance(value, str) and parent_key in _ID_FIELDS:
        return mapping.get(value, value)
    return deepcopy(value)


def validate_remap(corpus_ids: set[str], mapping: dict[str, str]) -> list[str]:
    errors: list[str] = []
    for old, new in mapping.items():
        if old in corpus_ids:
            errors.append(f"old_id_still_exists:{old}")
        if new not in corpus_ids:
            errors.append(f"new_id_missing:{new}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--mapping", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    raw = yaml.safe_load(args.gold.read_text(encoding="utf-8"))
    mapping = json.loads(args.mapping.read_text(encoding="utf-8"))
    corpus_ids = {json.loads(line)["chunk_id"] for line in args.chunks.read_text(encoding="utf-8").splitlines() if line.strip()}
    errors = validate_remap(corpus_ids, mapping)
    if errors:
        raise SystemExit("; ".join(errors))
    updated = remap_value(raw, mapping)
    updated["corpus_alignment"] = {
        "source_gold": args.gold.as_posix(),
        "mapping_file": args.mapping.as_posix(),
        "mapping_count": len(mapping),
        "policy": "identifier-only; reviewed question and answer text unchanged",
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(yaml.safe_dump(updated, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(json.dumps({"out": str(args.out), "mapping_count": len(mapping)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
