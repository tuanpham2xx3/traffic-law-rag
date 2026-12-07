"""Verify curated v1.1 evaluation receipts and canonical ONNX package integrity."""

from __future__ import annotations

import json
from pathlib import Path

from tools.deploy.build_v1_1_release_bundle import verify_onnx_manifest


REPO_ROOT = Path(__file__).resolve().parents[1]
REPORTS_V1_1_DIR = REPO_ROOT / "reports" / "v1.1"
CANONICAL_MODEL_DIR = REPO_ROOT / "models" / "legal-reranker-int8"


def test_canonical_onnx_manifest_verifies_cleanly() -> None:
    info = verify_onnx_manifest(CANONICAL_MODEL_DIR, require_weights=False)
    assert info["model_id"] == "legal-reranker-int8"
    assert info["model_file"] == "model-int8.onnx"
    assert info["file_count"] == 6
    assert info["verified_count"] >= 4
    assert info["model_size_bytes"] == 118235028
    assert info["model_sha256"] == "6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052"
    if (CANONICAL_MODEL_DIR / "model-int8.onnx").is_file() and (CANONICAL_MODEL_DIR / "tokenizer.json").is_file():
        full_info = verify_onnx_manifest(CANONICAL_MODEL_DIR, require_weights=True)
        assert full_info["verified_count"] == 6


def test_curated_v1_1_reports_presence_and_non_regression_gates() -> None:
    expected_files = (
        "FINAL_E2E_REPORT.md",
        "expanded90_v1_0_summary.json",
        "expanded90_v1_1_summary.json",
        "live_gemini_summary.json",
        "live_gemini_report.md",
        "p5_v2_verified_summary.json",
        "p5_v2_t4_summary.json",
        "locked_test_selection.json",
        "locked_test_receipt.json",
        "p6_vps_benchmark.json",
    )
    for name in expected_files:
        path = REPORTS_V1_1_DIR / name
        assert path.is_file(), f"Missing curated v1.1 artifact: {path}"

    v10 = json.loads((REPORTS_V1_1_DIR / "expanded90_v1_0_summary.json").read_text(encoding="utf-8"))
    v11 = json.loads((REPORTS_V1_1_DIR / "expanded90_v1_1_summary.json").read_text(encoding="utf-8"))

    v10_p4 = v10["expanded90"]["v1_0_p4"]
    v11_p4 = v11["expanded90"]["v1_0_p4"]
    assert v11_p4["reranker_applied_count"] == 87
    assert v11_p4["reranker_fallback_count"] == 0
    assert v11_p4["exceeded_5000ms_count"] == 0
    assert v11_p4["latency_ms_p95"] < v10_p4["latency_ms_p95"]
    assert v11_p4["unit_mrr_at_10"] >= v10_p4["unit_mrr_at_10"]

    gates = v11["expanded90"]["phase2_gates"]
    assert gates["answerable_completed"] == 87
    assert gates["answerable_total"] == 87
    assert gates["expected_refusal_preserved"] == 3
    assert gates["transition_forbidden_claim_triggered"] == 0

    unseen = v11["unseen_slang_suite"]
    assert unseen["passed"] == unseen["total"] == 16


def test_locked_test_receipt_and_p6_vps_benchmark_contracts() -> None:
    receipt = json.loads((REPORTS_V1_1_DIR / "locked_test_receipt.json").read_text(encoding="utf-8"))
    assert receipt["test_open_count"] == 1
    assert receipt["query_count"] == 100
    assert receipt["locked_test_gate_vs_canonical"]["passed"] is True
    assert receipt["locked_test_gate_vs_base"]["passed"] is False

    p6 = json.loads((REPORTS_V1_1_DIR / "p6_vps_benchmark.json").read_text(encoding="utf-8"))
    assert len(p6["results"]) == 4
    assert all(row["p6_gates"]["all_p6_pass"] is True for row in p6["results"])
