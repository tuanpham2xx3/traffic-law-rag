import json
from pathlib import Path

from traffic_rag.eval_ablation.retrieval_benchmark import (
    DEFAULT_VARIANTS,
    VARIANT_D,
    run_benchmark,
    write_artifacts,
)


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")


def test_rf10_retrieval_benchmark_is_retrieval_only_and_writes_artifacts(tmp_path: Path) -> None:
    chunks = tmp_path / "chunks.jsonl"
    _write_jsonl(
        chunks,
        [
            {
                "chunk_id": "DOC-1::dieu_1::0001",
                "doc_id": "DOC-1",
                "text": "Xe may vuot den do bi phat theo dieu 1.",
                "enriched_text": "Xe may vuot den do bi phat theo dieu 1.",
                "title": "Doc 1",
                "article_path": {"article": "Điều 1", "clause": None, "point": None},
                "topics": ["penalty_points"],
            }
        ],
    )
    cases = tmp_path / "cases.json"
    _write_json(
        cases,
        [
            {
                "case_id": "case-1",
                "query": "Xe may vuot den do bi phat the nao?",
                "query_group": "natural_scenario",
                "expected_route_family": "scenario",
                "expected_citations": ["DOC-1::dieu_1::0001"],
                "expected_validity_behavior": "not_applicable",
                "expected_refusal": False,
            }
        ],
    )
    graphiti = tmp_path / "graphiti_report.json"
    _write_json(graphiti, {"decision": "pass"})

    report = run_benchmark(
        cases_path=cases,
        chunks_path=chunks,
        bm25_index_path=tmp_path / "missing-index.json",
        graphiti_evidence_paths=[graphiti],
        top_k=1,
        candidate_k=2,
        variants=list(DEFAULT_VARIANTS),
    )
    out_dir = tmp_path / "out"
    write_artifacts(report, out_dir)

    assert report["answer_generation_enabled"] is False
    assert {row["variant"] for row in report["results"]} == set(DEFAULT_VARIANTS)
    assert all(row["answer"] is None for row in report["results"])
    assert all(row["safety_counters"]["answer_generation_disabled"] for row in report["results"])
    assert report["graphiti_frozen_evidence"]["rebuild_attempted"] is False
    assert any(row["variant"] == VARIANT_D for row in report["results"])
    assert (out_dir / "rf10_retrieval_benchmark_report.json").is_file()
    assert (out_dir / "rf10_retrieval_benchmark_results.jsonl").is_file()
    assert (out_dir / "rf10_retrieval_benchmark_summary.md").is_file()
