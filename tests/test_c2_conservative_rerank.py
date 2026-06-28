from __future__ import annotations

import json
from pathlib import Path

import pytest

from traffic_eval.campaigns.c2_conservative_rerank import (
    PromotionConfig,
    build_exact_gate,
    load_frozen_c1_control,
    main,
    promote_one_chunk,
    route_query,
    run_from_snapshot,
    stable_sha256,
    write_artifacts,
)


def _row(rank: int, text: str | None = None, *, article: str | None = None) -> dict:
    return {
        "chunk_id": f"chunk-{rank:02d}",
        "doc_id": "LAW-DUONGBO-2024",
        "control_rank": rank,
        "text": text or f"noise {rank}",
        "article_path": {"article": f"Dieu {article}"} if article else {},
    }


def _rows(target_rank: int = 11) -> list[dict]:
    rows = [_row(rank) for rank in range(1, 51)]
    rows[target_rank - 1] = _row(target_rank, "ket cau ha tang duong bo bao gom cong trinh duong bo")
    return rows


def _snapshot(cases: list[dict] | None = None) -> dict:
    cases = cases or [{"id": "case-1", "dataset": "validation", "query": "Ket cau ha tang duong bo bao gom nhung gi?", "control_rows": _rows()}]
    return {
        "dependency": "c1_research_control_recovery",
        "terminal_decision": "promote_recovered_research_control",
        "frozen_control": {
            "name": "c1_recovered_control",
            "config_hash": "config-hash",
            "corpus_hash": "corpus-hash",
            "hardware_fingerprint": "hardware-a",
        },
        "triage": {
            "source": "c1_research_control_recovery",
            "artifact_hash": "triage-hash",
            "backlog_hash": "backlog-hash",
            "actionable_case_ids": ["case-1", "case-2"],
        },
        "cases": cases,
        "cases_sha256": stable_sha256(cases),
    }


def test_load_frozen_control_requires_c1_dependency_hash_and_terminal_decision(tmp_path: Path):
    path = tmp_path / "control.json"
    path.write_text(json.dumps(_snapshot()), encoding="utf-8")
    assert load_frozen_c1_control(path)["frozen_control"]["name"] == "c1_recovered_control"

    bad = _snapshot()
    bad["cases_sha256"] = "tampered"
    path.write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(ValueError, match="hash mismatch"):
        load_frozen_c1_control(path)


def test_router_confidence_and_exclusions():
    routed = route_query("Ket cau ha tang duong bo bao gom nhung gi?")
    assert routed["routed"] is True
    assert routed["confidence"] >= 0.8
    assert route_query("Quy dinh chuyen tiep co hieu luc khi nao?")["routed"] is False
    assert route_query("So sanh luat va thong tu nay")["routed"] is False


@pytest.mark.parametrize("variant", ["phrase_margin", "location_margin", "combined_margin"])
def test_one_chunk_promotion_preserves_rank1_9_and_uses_rank11_50(variant: str):
    rows = _rows()
    if variant == "location_margin":
        rows[10] = _row(11, "target", article="2")
        query = "Luat Duong bo Dieu 2 dinh nghia ket cau ha tang?"
    else:
        query = "Ket cau ha tang duong bo bao gom nhung gi?"
    output, decision = promote_one_chunk(
        query=query,
        control_rows=rows,
        config=PromotionConfig(variant=variant, margin_threshold=0.0),
    )
    assert [row["chunk_id"] for row in output[:9]] == [row["chunk_id"] for row in rows[:9]]
    assert len(output) == 10
    assert decision["candidate_control_rank"] in range(11, 51)
    assert decision["promoted_chunk_id"] == output[9]["chunk_id"]
    assert decision["replaced_chunk_id"] == rows[9]["chunk_id"]


def test_unrouted_output_is_identical_not_merely_equivalent():
    rows = _rows()
    output, decision = promote_one_chunk(
        query="Quy dinh chuyen tiep co hieu luc khi nao?",
        control_rows=rows,
        config=PromotionConfig(),
    )
    assert output == rows[:10]
    assert decision["promoted_chunk_id"] is None


def test_margin_boundary_is_inclusive_and_stable_tie_uses_control_rank():
    rows = _rows()
    rows[11] = dict(rows[10], chunk_id="aaa", control_rank=12)
    query = "Ket cau ha tang duong bo bao gom nhung gi?"
    output, decision = promote_one_chunk(
        query=query,
        control_rows=rows,
        config=PromotionConfig(variant="phrase_margin", margin_threshold=0.0),
    )
    assert decision["candidate_control_rank"] == 11
    assert output[9]["chunk_id"] == "chunk-11"

    blocked, blocked_decision = promote_one_chunk(
        query=query,
        control_rows=rows,
        config=PromotionConfig(variant="phrase_margin", margin_threshold=999.0),
    )
    assert blocked == rows[:10]
    assert blocked_decision["fallback_reason"] == "margin_below_threshold"


def test_split_discipline_blocks_test_and_marks_opt_in_diagnostic():
    snapshot = _snapshot([{"id": "case", "dataset": "test", "query": "plain", "control_rows": _rows()}])
    with pytest.raises(ValueError, match="explicit diagnostics"):
        run_from_snapshot(snapshot, PromotionConfig(), allow_legacy_test=False)
    _outputs, decisions = run_from_snapshot(snapshot, PromotionConfig(), allow_legacy_test=True)
    assert decisions[0]["promotion_eligible"] is False


def test_exact_gate_enforces_quality_invariants_backlog_and_sla():
    metrics = {
        "all_recall_at_10": 1.0,
        "mean_relevant_chunk_recall_at_10": 1.0,
        "mean_supporting_doc_recall_at_10": 1.0,
        "mrr_at_10": 1.0,
        "empty_result_rate": 0.0,
        "latency_ms_p95": 100.0,
    }
    rows = [
        {
            "case_key": "validation::case",
            "domain": "definitions",
            "category": "definition",
            "domain_delta": 0.0,
            "category_delta": 0.0,
            "control_passed": True,
            "candidate_passed": True,
            "rank1_9_preserved": True,
            "routed": False,
            "output_identical": True,
            "replacement_count": 0,
        }
    ]
    gate = build_exact_gate(
        control_metrics=metrics,
        candidate_metrics=metrics,
        case_rows=rows,
        backlog_size=3,
        newly_fixed_count=2,
        control_hardware_fingerprint="same",
        candidate_hardware_fingerprint="same",
    )
    assert gate["required_fixes"] == 2
    assert gate["passed"] is True

    rows[0]["candidate_passed"] = False
    failed = build_exact_gate(
        control_metrics=metrics,
        candidate_metrics={**metrics, "mrr_at_10": 0.9},
        case_rows=rows,
        backlog_size=3,
        newly_fixed_count=2,
        control_hardware_fingerprint="same",
        candidate_hardware_fingerprint="other",
    )
    assert failed["zero_case_regression"] is False
    assert failed["mrr_not_lower"] is False
    assert failed["sla_gate"] is False
    assert failed["passed"] is False


def test_artifact_contract_is_complete_and_log_is_append_only(tmp_path: Path):
    snapshot = _snapshot()
    config = PromotionConfig()
    gate = {
        "passed": False,
        "regression_cases": [],
        "latency_p95_ms": 10.0,
        "latency_ratio": 1.0,
        "sla_gate": True,
    }
    for _ in range(2):
        write_artifacts(
            out_dir=tmp_path,
            snapshot=snapshot,
            config=config,
            decisions=[],
            gate=gate,
            command=["test"],
        )
    expected = {
        "run_manifest.json",
        "experiment_registry.jsonl",
        "hypothesis.md",
        "promotion_decisions.jsonl",
        "metrics.json",
        "cases.csv",
        "regressions.md",
        "latency.json",
        "ci_gate.json",
        "decision.md",
        "campaign.log",
    }
    assert expected <= {path.name for path in tmp_path.iterdir()}
    assert len((tmp_path / "campaign.log").read_text(encoding="utf-8").splitlines()) == 2


def test_cli_runs_exact_gate_and_ci_returns_nonzero_for_failing_fixture(tmp_path: Path):
    frozen = tmp_path / "control.json"
    frozen.write_text(json.dumps(_snapshot()), encoding="utf-8")
    out = tmp_path / "out"
    assert main(["--frozen-control", str(frozen), "--out-dir", str(out), "--ci"]) == 1
    gate = json.loads((out / "ci_gate.json").read_text(encoding="utf-8"))
    assert gate["passed"] is False
    assert gate["gate"]["backlog_gate"] is False
    assert "control_metrics" in gate["gate"]
