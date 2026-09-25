from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from traffic_eval.gold_v2.core import load_cases
from traffic_eval.gates.rf15_wp0_preflight import DEFAULT_GOLD_PATHS, run_preflight


ROOT = Path(__file__).resolve().parents[1]
CHUNKS = Path("data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl")
METRICS = {
    "corpus_hit", "retrieval_hit_at_10", "retrieval_hit_at_20",
    "retrieval_hit_at_50", "location_hit", "admission_hit_any",
    "admission_hit_all", "admission_proxy_hit", "final_verifier_pass",
}


@pytest.fixture(scope="module")
def wp0(tmp_path_factory: pytest.TempPathFactory):
    out = tmp_path_factory.mktemp("wp0")
    result = run_preflight(
        gold_paths=DEFAULT_GOLD_PATHS, chunks_path=CHUNKS, out_dir=out,
        hmac_key="test-only-key",
        command=f"python -m traffic_eval.gates.rf15_wp0_preflight --out-dir {out} --chunks-path {CHUNKS}",
    )
    return result, out


def test_full_gold_scope_safety_and_metric_contract(wp0) -> None:
    result, out = wp0
    baseline = result["baseline"]
    metrics = baseline["metrics"]
    assert metrics["gold_total"] == 120
    assert metrics["full_gold_unanswerable_total"] == 15
    assert metrics["candidate_answerable"] == 67
    assert baseline["safety"] == {
        "full_gold_unanswerable_total": 15,
        "candidate_route_unanswerable_total": 4,
        "candidate_route_reviewed_negative_ids": [
            "gqv2_rag_unanswerable_foreign_license_conversion",
            "gqv2_rag_unanswerable_vehicle_insurance",
            "gqv2_slot_056",
            "gqv2_slot_057",
        ],
        "unsupported_scope_unanswerable": 7,
        "non_candidate_bypass_or_generic_unanswerable": 4,
        "unknown_total": 0,
        "status": "pass",
    }
    assert METRICS <= set(metrics)
    available = METRICS
    assert all(metrics[name]["denominator"] == 67 for name in available)
    assert metrics["generation_citation_hit"] == {
        "name": "generation_citation_hit",
        "numerator": 0,
        "denominator": 0,
        "rate": None,
        "unavailable": 67,
    }
    assert metrics["retrieval_hit_at_20"]["unavailable"] == 0
    assert metrics["retrieval_hit_at_50"]["unavailable"] == 0
    assert baseline["split_metrics"]["validation"]["expected_citation_total"] == 27
    assert baseline["split_metrics"]["validation"]["recovered_expected_citation_total"] == 13
    assert baseline["split_metrics"]["validation"]["micro_citation_recall"] == 0.481481
    assert {path.name for path in out.iterdir()} == {
        "baseline.json", "manifest.json", "failure_matrix.csv", "summary.md",
    }


def test_deterministic_and_no_raw_query(wp0, tmp_path: Path) -> None:
    result, first = wp0
    second = tmp_path / "second"
    rerun = run_preflight(
        gold_paths=DEFAULT_GOLD_PATHS, chunks_path=CHUNKS, out_dir=second,
        hmac_key="test-only-key", command=result["manifest"]["command"],
    )
    left_baseline = dict(result["baseline"])
    right_baseline = dict(rerun["baseline"])
    # A concurrent source-tree change must produce a new manifest run ID; the
    # normalized decisions and metrics remain deterministic.
    left_baseline.pop("manifest_run_id")
    right_baseline.pop("manifest_run_id")
    assert left_baseline == right_baseline
    with (first / "failure_matrix.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 120
    assert "question" not in rows[0]
    assert "admission_proxy_hit" in rows[0]
    assert rows[0]["generation_citation_hit"] in {"", "None"}
    assert "final_verifier_pass" in rows[0]
    candidate_rows = [row for row in rows if row["scope_disposition"] == "evidence_candidate" and row["answerable"] == "True"]
    assert all(row["retrieval_hit_at_20"] in {"True", "False"} for row in candidate_rows)
    assert all(row["retrieval_hit_at_50"] in {"True", "False"} for row in candidate_rows)
    artifact_text = "\n".join(path.read_text(encoding="utf-8") for path in first.iterdir())
    queries = [str(case.get("question") or "") for case in load_cases(tuple(ROOT / path for path in DEFAULT_GOLD_PATHS))]
    assert all(query not in artifact_text for query in queries if query)
    manifest = json.loads((first / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["worktree_diff_sha256"]
    assert manifest["runtime"]["secrets_redacted"] is True
