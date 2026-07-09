"""Load RF11 legal index and corpus artifacts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


DEFAULT_CORPUS = Path("data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl")
DEFAULT_INDEX_DIR = Path("data/laws/runtime/legal_index/current")


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                row = json.loads(line)
                if isinstance(row, dict):
                    rows.append(row)
    return rows


def load_corpus_by_chunk_id(corpus_path: Path = DEFAULT_CORPUS) -> dict[str, dict[str, Any]]:
    return {str(row.get("chunk_id")): row for row in load_jsonl(corpus_path) if row.get("chunk_id")}


def load_legal_indexes(index_dir: Path = DEFAULT_INDEX_DIR) -> dict[str, Any]:
    return {
        "unit_index": load_json(index_dir / "legal_unit_index.json"),
        "location_index": load_json(index_dir / "legal_location_index.json"),
        "parent_child_index": load_json(index_dir / "legal_parent_child_index.json"),
        "sibling_index": load_json(index_dir / "legal_sibling_index.json"),
        "manifest": load_json(index_dir / "legal_index_manifest.json"),
    }

