from pathlib import Path

from traffic_eval.campaigns.c1_round0_audit import audit_runtime_wiring, router_losses


def test_runtime_audit_fails_closed_without_runtime_directories(tmp_path: Path) -> None:
    (tmp_path / "research").mkdir()
    (tmp_path / "research" / "answer_generation.py").write_text(
        'BM25_BASELINE = Variant("bm25_baseline")\n',
        encoding="utf-8",
    )
    (tmp_path / "pyproject.toml").write_text(
        'include = ["ingestion*", "chunking*", "research*", "embedding*"]\n',
        encoding="utf-8",
    )

    audit = audit_runtime_wiring(tmp_path)

    assert audit["verified"] is False
    assert audit["answer_generation_uses_bm25_baseline"] is True
    assert len(audit["blockers"]) == 3


def test_router_losses_only_include_reference_pass_control_fail() -> None:
    def row(variant: str, case_id: str, passed: bool) -> dict:
        return {
            "variant": variant,
            "dataset": "dev",
            "id": case_id,
            "category": "test",
            "all_relevant_at_10": passed,
            "relevant_chunk_recall_at_10": float(passed),
            "rank": 1 if passed else None,
            "filters": {"router": "singlehop_filter"},
        }

    report = {
        "results": [
            row("bm25_baseline", "lost", True),
            row("bm25_safe_router", "lost", False),
            row("bm25_baseline", "same", True),
            row("bm25_safe_router", "same", True),
        ]
    }

    losses = router_losses(report)

    assert [item["id"] for item in losses] == ["lost"]
