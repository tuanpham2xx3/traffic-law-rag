from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.promote_fee_six_to_workspace import promote


def _write_jsonl(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def test_promote_merges_without_duplicates(tmp_path: Path) -> None:
    source = tmp_path / "source"
    workspace = tmp_path / "workspace"
    for section in ("normative", "forms_raw"):
        path = source / "documents" / section / f"{section}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(section, encoding="utf-8")
    _write_jsonl(source / "documents/tables_semantic/approved_table_facts.jsonl", [{"fact_id": "new"}])
    _write_jsonl(workspace / "documents/tables_semantic/approved_table_facts.jsonl", [{"fact_id": "old"}])

    report = promote(source, workspace)
    assert report["table_facts_added"] == 1
    assert report["table_facts_total"] == 2
    assert (workspace / "documents/normative/normative.md").read_text() == "normative"


def test_promote_refuses_document_conflict(tmp_path: Path) -> None:
    source = tmp_path / "source"
    workspace = tmp_path / "workspace"
    source_doc = source / "documents/normative/doc.md"
    target_doc = workspace / "documents/normative/doc.md"
    source_doc.parent.mkdir(parents=True)
    target_doc.parent.mkdir(parents=True)
    source_doc.write_text("new", encoding="utf-8")
    target_doc.write_text("old", encoding="utf-8")
    (source / "documents/forms_raw").mkdir(parents=True)
    _write_jsonl(source / "documents/tables_semantic/approved_table_facts.jsonl", [])
    _write_jsonl(workspace / "documents/tables_semantic/approved_table_facts.jsonl", [])

    with pytest.raises(ValueError, match="refusing to overwrite"):
        promote(source, workspace)
