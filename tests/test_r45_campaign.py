from __future__ import annotations

import json
from pathlib import Path

import pytest

from traffic_eval.campaigns.r45_campaign import (
    benchmark_controls,
    load_frozen_backlog,
    sha256_file,
    validate_round_zero_gold,
)


def test_round_zero_rejects_legacy_test_split() -> None:
    with pytest.raises(ValueError, match="must not load"):
        validate_round_zero_gold([Path("evals/gold/dev.yaml"), Path("evals/gold/test.yaml")])


def test_sha256_file_is_stable(tmp_path: Path) -> None:
    path = tmp_path / "input.txt"
    path.write_text("traffic-rag\n", encoding="utf-8")
    assert sha256_file(path) == sha256_file(path)
    assert len(sha256_file(path)) == 64


def test_load_frozen_backlog(tmp_path: Path) -> None:
    path = tmp_path / "triage.json"
    path.write_text(
        json.dumps(
            {
                "rows": [
                    {"case_id": "p4", "final_action": "phase4_rerank_candidate"},
                    {"case_id": "p5", "final_action": "phase5_graph_validity_candidate"},
                    {"case_id": "skip", "final_action": "none"},
                ]
            }
        ),
        encoding="utf-8",
    )
    assert load_frozen_backlog(path) == {"phase4": ["p4"], "phase5": ["p5"]}


def test_benchmark_controls_uses_safe_router_as_production_control(
    tmp_path: Path,
) -> None:
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(
        json.dumps(
            {
                "chunk_id": "LAW-DUONGBO-2024::dieu_2::0001",
                "doc_id": "LAW-DUONGBO-2024",
                "text": "Luat Duong bo quy dinh duong bo bao gom cong trinh duong bo.",
                "topic": "road_infrastructure",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    gold = tmp_path / "dev.yaml"
    gold.write_text(
        """
cases:
  - id: case-1
    question: Luat Duong bo quy dinh duong bo bao gom gi?
    expected_doc_ids: [LAW-DUONGBO-2024]
    relevant_chunk_ids: [LAW-DUONGBO-2024::dieu_2::0001]
""".lstrip(),
        encoding="utf-8",
    )

    report = benchmark_controls(chunks_path=chunks, gold_paths=[gold], top_k=10)

    assert report["production_control"] == "bm25_safe_router"
    assert report["research_reference"] == "bm25_baseline"
    assert set(report["summary"]) == {"bm25_safe_router", "bm25_baseline"}
