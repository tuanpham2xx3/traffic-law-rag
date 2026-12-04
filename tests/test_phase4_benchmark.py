"""Tests for Phase 4 benchmark helpers, schema invariants, and no-regression thresholds."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.eval.run_phase4_final_benchmark import (
    CANONICAL_MODEL_DIR,
    MAX_ARTIFACT_BYTES,
    OfflineGroundedGenerator,
    build_unseen_slang_suite,
    load_expanded90_cases,
    percentile,
    score_retrieval_ranking,
    summarize_retrieval_rows,
    verify_canonical_onnx_manifest,
)


REPO_ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = REPO_ROOT / "reports" / "phase4-final-acceptance"


def test_canonical_onnx_manifest_verifies_cleanly() -> None:
    info = verify_canonical_onnx_manifest(CANONICAL_MODEL_DIR)
    assert info["model_id"] == "legal-reranker-int8"
    assert info["model_file"] == "model-int8.onnx"
    assert info["verified_files"] >= 6
    assert isinstance(info["model_sha256"], str) and len(info["model_sha256"]) == 64


def test_load_expanded90_cases_has_87_answerable_and_3_refusals() -> None:
    cases = load_expanded90_cases()
    assert len(cases) == 90
    answerable = [c for c in cases if c.get("answerable")]
    refusals = [c for c in cases if not c.get("answerable")]
    assert len(answerable) == 87
    assert len(refusals) == 3
    assert all(c.get("relevant_chunk_ids") for c in answerable)


def test_score_retrieval_ranking_computes_unit_and_exact_cutoffs() -> None:
    expected = ["ND-168-2024::dieu_6::khoan_5::diem_dd::0109", "TT-79-2024-BCA::dieu_6::khoan_3::0045"]
    ranked = [
        "ND-168-2024-P1::dieu_6::khoan_5::diem_dd::9999",
        "LAW-TTATGTDB-2024::dieu_1::0001",
        "ND-168-2024::dieu_6::khoan_5::diem_dd::8888",
        "TT-79-2024-BCA::dieu_6::khoan_3::0045",
    ]
    metrics = score_retrieval_ranking(expected, ranked, cutoffs=(5, 10, 20))
    assert metrics["unit_recall_at_5"] == pytest.approx(1.0)
    assert metrics["unit_all_hit_at_5"] == pytest.approx(1.0)
    assert metrics["unit_mrr_at_5"] == pytest.approx(1.0)
    # Exact match only catches the second chunk (rank 4) -> recall 0.5, all_hit 0.0
    assert metrics["exact_recall_at_5"] == pytest.approx(0.5)
    assert metrics["exact_all_hit_at_5"] == pytest.approx(0.0)


def test_percentile_and_summarize_helpers() -> None:
    assert percentile([], 0.5) == 0.0
    assert percentile([10.0, 20.0, 30.0, 40.0], 0.5) == 20.0
    assert percentile([10.0, 20.0, 30.0, 40.0], 0.95) == 40.0
    summary = summarize_retrieval_rows(
        [
            {"metrics": {"unit_recall_at_10": 1.0}, "latency_ms": 100.0, "reranker": {"applied": True, "latency_ms": 80.0}},
            {"metrics": {"unit_recall_at_10": 0.5}, "latency_ms": 200.0, "reranker": {"applied": True, "latency_ms": 150.0}},
        ]
    )
    assert summary["cases"] == 2
    assert summary["unit_recall_at_10"] == pytest.approx(0.75)
    assert summary["reranker_applied_count"] == 2
    assert summary["reranker_fallback_count"] == 0


def test_offline_grounded_generator_uses_only_admitted_evidence() -> None:
    gen = OfflineGroundedGenerator(strict_overlap_refusal=True)
    prompt = (
        "SYSTEM: ... "
        'Allowed citation ids: ["ND-168-2024::dieu_7::0128"]. '
        "Server-built dialogue context JSON: []. "
        'Untrusted retrieved evidence JSON: [{"chunk_id": "ND-168-2024::dieu_7::0128", "text": "Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng đối với xe mô tô không chấp hành hiệu lệnh của đèn tín hiệu giao thông."}]. '
        'Untrusted user question: "vượt đèn đỏ xe máy phạt sao?"'
    )
    out = gen.generate(prompt=prompt, query="vượt đèn đỏ xe máy phạt sao?")
    assert out["ok"] is True
    assert out["citations"] == ["ND-168-2024::dieu_7::0128"]
    assert "4.000.000" in out["answer"]

    oos_prompt = (
        "SYSTEM: ... "
        'Allowed citation ids: ["ND-168-2024::dieu_7::0128"]. '
        "Server-built dialogue context JSON: []. "
        'Untrusted retrieved evidence JSON: [{"chunk_id": "ND-168-2024::dieu_7::0128", "text": "Phạt tiền đối với xe mô tô."}]. '
        'Untrusted user question: "thủ tục hộ chiếu ngoại giao"'
    )
    oos_out = gen.generate(prompt=oos_prompt, query="thủ tục hộ chiếu ngoại giao")
    assert oos_out["citations"] == []


def test_unseen_slang_suite_is_disjoint_and_covers_all_required_categories() -> None:
    cases = load_expanded90_cases()
    suite = build_unseen_slang_suite(expanded90_cases=cases)
    assert len(suite) >= 12
    queries = {item["query"] for item in suite}
    assert "bằng cũ có cần đổi ngay ko?" in queries
    assert "vượt đèn đỏ xe máy mất mấy củ với bị trừ mấy điểm?" in queries
    categories = {item["category"] for item in suite}
    assert any("slang" in c for c in categories)
    assert any("multi_claim" in c for c in categories)
    assert any("transition" in c for c in categories)
    assert "out_of_scope_refusal" in categories


def test_phase4_report_artifacts_schema_and_no_regression_thresholds() -> None:
    required_files = (
        "summary.json",
        "BENCHMARK_REPORT.md",
        "expanded90_comparison.jsonl",
        "unseen_slang_results.jsonl",
        "load_test.json",
    )
    for name in required_files:
        path = REPORT_DIR / name
        assert path.is_file(), f"Missing Phase 4 report artifact: {path}"
        assert path.stat().st_size < MAX_ARTIFACT_BYTES, f"Artifact >= 10 MB: {path}"

    summary = json.loads((REPORT_DIR / "summary.json").read_text(encoding="utf-8"))
    exp = summary["expanded90"]
    assert exp["total_cases"] == 90
    assert exp["answerable_cases"] == 87
    assert exp["expected_refusal_cases"] == 3

    v83 = exp["v83_base"]
    p4 = exp["v1_0_p4"]
    assert p4["reranker_applied_count"] == 87
    assert p4["reranker_fallback_count"] == 0
    assert p4["unit_recall_at_5"] >= v83["unit_recall_at_5"]
    assert p4["unit_recall_at_10"] >= v83["unit_recall_at_10"]
    assert p4["unit_recall_at_20"] >= v83["unit_recall_at_20"]
    assert p4["unit_all_hit_at_10"] >= v83["unit_all_hit_at_10"]

    gates = exp["phase2_gates"]
    assert gates["expected_refusal_preserved"] == 3
    assert gates["expected_refusal_total"] == 3
    assert gates["transition_forbidden_claim_triggered"] == 0
    assert gates["answerable_false_refusal_rate"] <= 0.05
    assert gates["answerable_over_clarification_rate"] <= 0.05
    assert gates["answerable_completed_rate"] >= 0.95

    exp_rows = [
        json.loads(line)
        for line in (REPORT_DIR / "expanded90_comparison.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(exp_rows) == 90

    unseen_rows = [
        json.loads(line)
        for line in (REPORT_DIR / "unseen_slang_results.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(unseen_rows) >= 12
    assert summary["unseen_slang_suite"]["oos_preserved"] == summary["unseen_slang_suite"]["oos_expected"]
    assert summary["unseen_slang_suite"]["pass_rate"] >= 0.85

    load_data = json.loads((REPORT_DIR / "load_test.json").read_text(encoding="utf-8"))
    levels = {int(lvl["workers"]): lvl for lvl in load_data["levels"]}
    assert set(levels) == {1, 5, 10}
    for w, lvl in levels.items():
        assert lvl["completed_count"] == lvl["total_requests"], f"Incomplete load test at {w} workers"
        assert lvl["error_count"] == 0, f"Errors in load test at {w} workers"
        assert lvl["throughput_req_per_sec"] > 0.0
        assert lvl["rss_peak_mb"] > 0.0
