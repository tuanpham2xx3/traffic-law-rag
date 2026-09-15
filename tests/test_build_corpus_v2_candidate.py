from pathlib import Path

import pytest

from scripts.build_corpus_v2_candidate import _validate_workspace


def test_workspace_validation_keeps_forms_and_pending_outside_normative(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace_v2"
    normative = workspace / "documents" / "normative"
    forms = workspace / "documents" / "forms_raw"
    tables = workspace / "documents" / "tables_semantic"
    pending = workspace / "review" / "pending"
    for path in (normative, forms, tables, pending):
        path.mkdir(parents=True, exist_ok=True)

    (normative / "law.md").write_text(
        "---\nallowed_for_normative_index: true\n---\n\n## Điều 1. Nội dung\n",
        encoding="utf-8",
    )
    (forms / "form.md").write_text("[Cần điền thông tin]\n", encoding="utf-8")
    (tables / "approved_table_facts.jsonl").write_text("{}\n", encoding="utf-8")
    (pending / "table_facts_pending.jsonl").write_text("{}\n", encoding="utf-8")

    result = _validate_workspace(workspace)

    assert [path.name for path in result["normative_files"]] == ["law.md"]
    assert [path.name for path in result["form_files"]] == ["form.md"]


def test_workspace_validation_rejects_unapproved_normative_input(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace_v2"
    normative = workspace / "documents" / "normative"
    forms = workspace / "documents" / "forms_raw"
    tables = workspace / "documents" / "tables_semantic"
    pending = workspace / "review" / "pending"
    for path in (normative, forms, tables, pending):
        path.mkdir(parents=True, exist_ok=True)
    (normative / "law.md").write_text("---\nallowed_for_normative_index: false\n---\n", encoding="utf-8")
    (tables / "approved_table_facts.jsonl").write_text("", encoding="utf-8")
    (pending / "table_facts_pending.jsonl").write_text("", encoding="utf-8")

    with pytest.raises(ValueError, match="not approved"):
        _validate_workspace(workspace)
