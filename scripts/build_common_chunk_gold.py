"""Create a retrieval Gold view whose chunk ids exist in every compared corpus."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml


def _chunk_ids(path: Path) -> set[str]:
    return {
        str(json.loads(line)["chunk_id"])
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--chunks", type=Path, nargs="+", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    payload = yaml.safe_load(args.gold.read_text(encoding="utf-8"))
    common = set.intersection(*(_chunk_ids(path) for path in args.chunks))
    kept, excluded = [], []
    for case in payload.get("cases", []):
        required = set(case.get("relevant_chunk_ids") or [])
        if required.issubset(common):
            kept.append(case)
        else:
            excluded.append({"id": case.get("id"), "missing": sorted(required - common)})
    payload["cases"] = kept
    payload["comparison_view"] = {
        "source_gold": args.gold.as_posix(),
        "compared_chunks": [path.as_posix() for path in args.chunks],
        "kept_cases": len(kept),
        "excluded_cases": excluded,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(json.dumps(payload["comparison_view"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
