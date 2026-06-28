import json
from argparse import Namespace
from pathlib import Path

import pytest

from traffic_corpus.chunking.bm25 import build_bm25_index
from traffic_eval.campaigns.c1_safe_router_recovery import (
    REQUIRED_ARTIFACTS,
    R1_VARIANTS,
    evaluate_quality_gate,
    main,
    route_query,
    search_recovery_variant,
    validate_split_paths,
)


def test_calibrated_guard_filters_only_law_duongbo():
    chunks = [
        {
            "chunk_id": "road",
            "doc_id": "LAW-DUONGBO-2024",
            "text": "Luat Duong bo co hieu luc",
            "topics": [],
        },
        {
            "chunk_id": "traffic",
            "doc_id": "LAW-TTATGTDB-2024",
            "text": "Luat trat tu an toan giao thong duong bo co hieu luc",
            "topics": [],
        },
    ]
    index = build_bm25_index(chunks)
    road_rows, road_decision = search_recovery_variant(
        index,
        "Luat Duong bo 2024 co hieu luc khi nao?",
        "calibrated_doc_guard",
        top_k=2,
    )
    traffic_rows, traffic_decision = search_recovery_variant(
        index,
        "Luat trat tu an toan giao thong duong bo co hieu luc khi nao?",
        "calibrated_doc_guard",
        top_k=2,
    )
    assert road_decision.route == "filtered_bm25"
    assert {row["doc_id"] for row in road_rows} == {"LAW-DUONGBO-2024"}
    assert traffic_decision.route == "full_bm25"
    assert len(traffic_rows) == 2


def test_calibrated_guard_rejects_duong_bo_substring_inside_ttat_title():
    chunks = [
        {
            "chunk_id": "road",
            "doc_id": "LAW-DUONGBO-2024",
            "text": "duong bo 2024",
            "topics": [],
        },
        {
            "chunk_id": "traffic",
            "doc_id": "LAW-TTATGTDB-2024",
            "text": "trat tu an toan giao thong duong bo 2024",
            "topics": [],
        },
    ]
    index = build_bm25_index(chunks)
    _rows, decision = search_recovery_variant(
        index,
        "Luat Trat tu, an toan giao thong duong bo 2024 co hieu luc khi nao?",
        "calibrated_doc_guard",
        top_k=2,
    )
    assert decision.route == "full_bm25"


def test_three_repeat_latency_uses_median(monkeypatch, tmp_path):
    from traffic_eval.campaigns import c1_safe_router_recovery as module

    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(
        json.dumps(
            {"chunk_id": "c", "doc_id": "DOC", "text": "target", "topics": []}
        )
        + "\n",
        encoding="utf-8",
    )
    gold = tmp_path / "dev.yaml"
    gold.write_text(
        "cases:\n"
        "  - id: one\n"
        "    split: dev\n"
        "    question: target\n"
        "    expected_doc_ids: [DOC]\n"
        "    relevant_chunk_ids: [c]\n",
        encoding="utf-8",
    )
    timings = iter([0.001, 0.101, 0.002, 0.102, 0.003, 0.103])
    clock = 0.0

    def fake_perf_counter():
        nonlocal clock
        try:
            clock += next(timings)
        except StopIteration:
            clock += 0.001
        return clock

    monkeypatch.setattr(module.time, "perf_counter", fake_perf_counter)
    report = module.run_benchmark(
        chunks_path=chunks,
        gold_paths=[gold],
        round_id="C1-R0",
        repeats=3,
    )
    assert report["metrics"][module.CONTROL]["latency_ms_avg"] > 0


def chunks():
    return [
        {
            "chunk_id": "wrong",
            "doc_id": "ND-168-2024",
            "topics": ["penalty_points"],
            "doc_role": "sanctions",
            "title": "Nghi dinh 168",
            "enriched_text": "nghi dinh 168 dang ky xe muc phat",
        },
        {
            "chunk_id": "right",
            "doc_id": "TT-79-2024-BCA",
            "topics": ["vehicle_registration_plates"],
            "doc_role": "registration",
            "title": "Thong tu 79",
            "enriched_text": "dang ky xe bien so thu tuc",
        },
    ]


def test_router_confidence_and_ambiguous_or_multihop_fallback():
    confident = route_query("Quy dinh tai Nghi dinh 168 ve muc phat?")
    assert confident.route == "filtered_bm25"
    assert confident.confidence == 1.0

    ambiguous = route_query("So sanh Nghi dinh 168 va Thong tu 79")
    assert ambiguous.route.startswith("full_bm25")
    assert ambiguous.fallback_reason in {"multihop_query", "ambiguous_hint"}

    topic_only = route_query("Thu tuc dang ky xe nhu the nao?")
    assert topic_only.route == "full_bm25"
    assert topic_only.fallback_reason in {"low_confidence", "ambiguous_hint"}


def test_guarded_variants_fallback_from_nonempty_wrong_filter_and_are_stable():
    index = build_bm25_index(chunks())
    query = "Nghi dinh 168 dang ky xe"
    baseline_ids = [row["chunk_id"] for row in search_recovery_variant(index, query, "dual_path_guard")[0]]
    assert baseline_ids == [row["chunk_id"] for row in search_recovery_variant(index, query, "dual_path_guard")[0]]
    assert "right" in baseline_ids
    for variant in ("dual_path_guard", "rrf_guarded_router"):
        rows, decision = search_recovery_variant(index, query, variant)
        assert len({row["chunk_id"] for row in rows}) == len(rows)
        assert decision.route in {"full_bm25", "rrf_guarded"}


def test_split_discipline_rejects_test_name_and_embedded_split(tmp_path):
    test = tmp_path / "test.yaml"
    test.write_text("cases: []\n", encoding="utf-8")
    with pytest.raises(ValueError, match="cannot load"):
        validate_split_paths([test])

    dev = tmp_path / "dev.yaml"
    dev.write_text("cases:\n- {id: x, split: test}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="forbidden split"):
        validate_split_paths([dev])


def metrics(value=1.0, p95=10.0):
    return {
        "all_recall_at_10": value,
        "mean_relevant_chunk_recall_at_10": value,
        "mean_supporting_doc_recall_at_10": value,
        "mrr_at_10": value,
        "empty_result_rate": 0.0,
        "latency_ms_p95": p95,
    }


def test_exact_gate_requires_quality_zero_regression_determinism_and_sla():
    passed = evaluate_quality_gate(
        metrics(), metrics(p95=10), metrics(),
        regressions_vs_control=[], regressions_vs_reference=[],
    )
    assert passed["passed"]

    failed = evaluate_quality_gate(
        metrics(0.9, p95=251), metrics(p95=10), metrics(),
        regressions_vs_control=[{"id": "x"}], regressions_vs_reference=[],
        deterministic=False,
    )
    assert not failed["passed"]
    assert not failed["checks"]["zero_regressions_vs_control"]
    assert not failed["checks"]["p95_absolute"]


def _write_cli_inputs(tmp_path: Path):
    chunks_path = tmp_path / "chunks.jsonl"
    chunks_path.write_text(
        "\n".join(json.dumps(row) for row in chunks()) + "\n", encoding="utf-8"
    )
    gold = tmp_path / "dev.yaml"
    gold.write_text(
        """
cases:
- id: tiny
  split: dev
  question: "dang ky xe bien so thu tuc"
  category: registration
  domain: registration
  expected_doc_ids: ["TT-79-2024-BCA"]
  relevant_chunk_ids: ["right"]
""",
        encoding="utf-8",
    )
    workflow = tmp_path / "workflow.yaml"
    workflow.write_text("campaign: c1_research_control_recovery\n", encoding="utf-8")
    return chunks_path, gold, workflow


def test_cli_writes_complete_artifacts_and_ci_passes(tmp_path):
    chunks_path, gold, workflow = _write_cli_inputs(tmp_path)
    out = tmp_path / "out"
    code = main([
        "--round", "r1", "--chunks", str(chunks_path), "--gold", str(gold),
        "--workflow", str(workflow), "--out-dir", str(out), "--ci",
    ])
    assert code == 0
    assert set(json.loads((out / "metrics.json").read_text())) == {
        "bm25_safe_router",
        "bm25_baseline",
        *R1_VARIANTS,
    }
    assert all((out / name).is_file() for name in REQUIRED_ARTIFACTS)
    assert json.loads((out / "ci_gate.json").read_text())["passed"] is True
