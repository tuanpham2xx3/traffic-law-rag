"""Artifact IO helpers for RF11 legal indexes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .schema import BuildResult


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def write_legal_index_artifacts(out_dir: Path, result: BuildResult) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "legal_unit_index.json", result.unit_index)
    _write_json(out_dir / "legal_parent_child_index.json", result.parent_child_index)
    _write_json(out_dir / "legal_location_index.json", result.location_index)
    _write_json(out_dir / "legal_sibling_index.json", result.sibling_index)
    _write_json(out_dir / "legal_index_manifest.json", result.manifest)
    _write_json(out_dir / "legal_index_validation_report.json", result.validation_report)
    _write_jsonl(out_dir / "legal_index_warnings.jsonl", [warning.as_dict() for warning in result.warnings])

