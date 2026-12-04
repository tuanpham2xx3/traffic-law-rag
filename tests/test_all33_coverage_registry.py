import json
from pathlib import Path

import pytest

from tools.data.all33_coverage_registry import RegistryError, build_registry


ROOT = Path(__file__).resolve().parents[1]


def test_build_registry_verifies_real_unified37_sources_and_ledger():
    result = build_registry(
        ROOT / "data/laws/unified37/v1",
        ROOT / "reports/train33-eligibility-ledger-v4/instrument-ledger.json",
    )

    assert len(result.source_files) == 37
    assert len(result.instruments) == 33
    assert sum(row["source_count"] == 2 for row in result.instruments) == 4
    assert all(row["source_count"] == 1 for row in result.instruments if row["source_count"] != 2)
    assert all(row["markdown_sha256"] for row in result.source_files)
    assert all(row["pdf_bindings"] for row in result.source_files)
    assert all(row["disposition"] for row in result.instruments)


def test_registry_rejects_changed_markdown_hash(tmp_path: Path):
    source_root = tmp_path / "unified37"
    (source_root / "sources/markdown").mkdir(parents=True)
    (source_root / "sources/pdfs").mkdir(parents=True)
    (source_root / "sources/markdown/a.md").write_text("actual", encoding="utf-8")
    (source_root / "sources/pdfs/a.pdf").write_bytes(b"pdf")
    docs = [{"instrument_id": "A", "source_ids": ["A"], "source_approval": "not assessed", "current_legal_validity": "not assessed"}]
    sources = [{
        "source_id": "A", "doc_id": "A", "instrument_id": "A", "canonical_instrument_id": "A",
        "markdown_path": "sources/markdown/a.md", "markdown_sha256": "0" * 64,
        "part_id": None, "origin": "base_normative", "frontmatter_page_metadata": {"page_count": 1},
        "pdf_bindings": [{"path": "sources/pdfs/a.pdf", "sha256": ""}],
    }]
    (source_root / "documents.jsonl").write_text(json.dumps(docs[0]) + "\n", encoding="utf-8")
    (source_root / "sources.jsonl").write_text(json.dumps(sources[0]) + "\n", encoding="utf-8")
    (source_root / "source-manifest.json").write_text(json.dumps({"schema": "unified37-source-manifest-v1"}), encoding="utf-8")
    ledger = [{
        "instrument": "A", "source_ids": ["A"], "disposition": "protected_or_relation_protected",
        "relation_component": "A", "new_question_quota": 0, "protected_policy_changed": False,
        "sources": [{"markdown_path": "sources/markdown/a.md", "markdown_sha256": "0" * 64, "pdf_sha256s": []}],
    }]
    ledger_path = tmp_path / "ledger.json"
    ledger_path.write_text(json.dumps(ledger), encoding="utf-8")

    with pytest.raises(RegistryError, match="markdown_hash_mismatch"):
        build_registry(source_root, ledger_path, expected_source_count=1, expected_instrument_count=1)


def test_registry_rejects_duplicate_source_identity(tmp_path: Path):
    source_root = tmp_path / "unified37"
    source_root.mkdir()
    row = {"source_id": "A", "doc_id": "A", "instrument_id": "A", "canonical_instrument_id": "A"}
    (source_root / "documents.jsonl").write_text(
        json.dumps({"instrument_id": "A", "source_ids": ["A"], "source_approval": "not assessed", "current_legal_validity": "not assessed"}) + "\n",
        encoding="utf-8",
    )
    (source_root / "sources.jsonl").write_text(json.dumps(row) + "\n" + json.dumps(row) + "\n", encoding="utf-8")
    (source_root / "source-manifest.json").write_text(json.dumps({"schema": "unified37-source-manifest-v1", "files": []}), encoding="utf-8")
    ledger_path = tmp_path / "ledger.json"
    ledger_path.write_text(json.dumps([{"instrument": "A", "source_ids": ["A"]}]), encoding="utf-8")

    with pytest.raises(RegistryError, match="duplicate_source_id:A"):
        build_registry(source_root, ledger_path, expected_source_count=2, expected_instrument_count=1)


def test_registry_rejects_missing_pinned_markdown(tmp_path: Path):
    source_root = tmp_path / "unified37"
    source_root.mkdir()
    docs = [{"instrument_id": "A", "source_ids": ["A"], "source_approval": "not assessed", "current_legal_validity": "not assessed"}]
    source = {
        "source_id": "A", "doc_id": "A", "instrument_id": "A", "canonical_instrument_id": "A",
        "markdown_path": "sources/markdown/a.md", "markdown_sha256": "0" * 64,
        "part_id": None, "origin": "base_normative", "frontmatter_page_metadata": {"page_count": 1},
        "pdf_bindings": [],
    }
    (source_root / "documents.jsonl").write_text(json.dumps(docs[0]) + "\n", encoding="utf-8")
    (source_root / "sources.jsonl").write_text(json.dumps(source) + "\n", encoding="utf-8")
    (source_root / "source-manifest.json").write_text(
        json.dumps({"schema": "unified37-source-manifest-v1", "files": []}), encoding="utf-8"
    )
    ledger_path = tmp_path / "ledger.json"
    ledger_path.write_text(json.dumps([{
        "instrument": "A", "source_ids": ["A"], "disposition": "protected_or_relation_protected",
        "relation_component": "A", "new_question_quota": 0, "protected_policy_changed": False,
        "sources": [{"markdown_path": "sources/markdown/a.md", "markdown_sha256": "0" * 64, "pdf_sha256s": []}],
    }]), encoding="utf-8")

    with pytest.raises(RegistryError, match="markdown_missing:A"):
        build_registry(source_root, ledger_path, expected_source_count=1, expected_instrument_count=1)
