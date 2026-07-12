"""Load the checked-in, reviewed RF15 disposition manifest."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


DEFAULT_MANIFEST = Path("data/laws/eval/rf15/fixtures/rf15_disposition_coverage.jsonl")


def load_cases(path: Path = DEFAULT_MANIFEST) -> tuple[dict[str, Any], ...]:
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not isinstance(row.get("query"), str):
            raise ValueError(f"invalid RF15 coverage row at line {line_number}")
        rows.append(row)
    return tuple(rows)
