from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "tools/eval/export_live_gold_playwright_cases.py"
SPEC = importlib.util.spec_from_file_location("live_gold_export", MODULE_PATH)
assert SPEC and SPEC.loader
EXPORTER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EXPORTER)


def test_export_is_pinned_approved_and_redaction_safe(tmp_path: Path) -> None:
    output = tmp_path / "fixture.json"
    payload = EXPORTER.export_cases(EXPORTER.ALLOWED_SOURCES, output)

    assert payload["counts"]["total"] == 15
    assert payload["counts"]["answerable"] == 12
    assert payload["counts"]["refusal"] == 3
    assert [case["id"] for case in payload["cases"]] == list(EXPORTER.PINNED)
    forbidden = {
        "expected_answer", "required_facts", "forbidden_claims", "expected_citations",
        "relevant_chunk_ids", "review", "source_provenance",
    }
    assert all(not (forbidden & set(case)) for case in payload["cases"])
    assert output.exists()


def test_export_rejects_sealed_or_test_input(tmp_path: Path) -> None:
    for forbidden in (ROOT / "evals/gold/test.yaml", ROOT / "evals/gold/sealed"):
        with pytest.raises(EXPORTER.GoldExportError, match="forbidden"):
            EXPORTER.export_cases([*EXPORTER.ALLOWED_SOURCES, forbidden], tmp_path / "fixture.json")
