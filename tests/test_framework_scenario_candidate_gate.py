import json
from pathlib import Path

import yaml

from traffic_eval.gates.framework_scenario_candidate_gate import (
    DECISION_BLOCKED,
    DECISION_PASS,
    main,
    run_gate,
    build_parser,
)


def _write_chunks(path: Path) -> Path:
    chunks = [
        {
            "chunk_id": "ND-168-2024::dieu_7::khoan_7::diem_c::0164",
            "doc_id": "ND-168-2024",
            "official_symbol": "168/2024/ND-CP",
            "title": "Nghị định 168",
            "topics": ["penalty_points"],
            "article_path": {"article": "Dieu 7", "clause": "7", "point": "c"},
            "heading_chain": ["Điều 7"],
            "text": "xe mo to xe gan may khong chap hanh hieu lenh cua den tin hieu giao thong den do phat tien tru diem",
        },
        {
            "chunk_id": "ND-168-2024::dieu_7::khoan_3::diem_a::0149",
            "doc_id": "ND-168-2024",
            "official_symbol": "168/2024/ND-CP",
            "title": "Nghị định 168",
            "topics": ["penalty_points"],
            "article_path": {"article": "Dieu 7", "clause": "3", "point": "a"},
            "heading_chain": ["Điều 7"],
            "text": "xe mo to xe gan may chuyen huong khong co tin hieu bao re bao hieu huong re phat tien",
        },
        {
            "chunk_id": "ND-168-2024::dieu_32::khoan_1::diem_b::0583",
            "doc_id": "ND-168-2024",
            "official_symbol": "168/2024/ND-CP",
            "title": "Nghị định 168",
            "topics": ["inspection_procedures"],
            "article_path": {"article": "Dieu 32", "clause": "1", "point": "b"},
            "heading_chain": ["Điều 32"],
            "text": "kiem dinh khi thai xe may",
            "effective_date": "2025-01-01",
        },
    ]
    path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in chunks) + "\n", encoding="utf-8")
    return path


def _write_gold(path: Path, *, expected_chunk: str = "ND-168-2024::dieu_7::khoan_7::diem_c::0164") -> Path:
    path.write_text(
        f"""
cases:
  - id: scenario
    group: natural_scenario_lookup
    query: "Tôi đi xe máy rẽ phải khi đèn đỏ, có biển cho phép rẽ phải nhưng không bật xi nhan thì bị phạt không?"
    expected:
      scenario_decision: scenario_decomposed
      relevant_chunk_ids:
        - {expected_chunk}
      expected_doc_ids:
        - ND-168-2024
  - id: exact
    group: exact_citation_lookup
    query: "diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi"
    expected:
      scenario_decision: bypass_legal_location
      exact_top1_chunk_id: ND-168-2024::dieu_32::khoan_1::diem_b::0583
""".lstrip(),
        encoding="utf-8",
    )
    return path


def _args(tmp_path: Path, *, expected_chunk: str = "ND-168-2024::dieu_7::khoan_7::diem_c::0164"):
    chunks = _write_chunks(tmp_path / "chunks.jsonl")
    gold = _write_gold(tmp_path / "gold.yaml", expected_chunk=expected_chunk)
    return build_parser().parse_args(
        [
            "--chunks",
            str(chunks),
            "--gold",
            str(gold),
            "--out-dir",
            str(tmp_path / "out"),
            "--top-k",
            "3",
            "--bm25-text-mode",
            "text_only",
        ]
    )


def test_framework_scenario_candidate_gate_passes_tiny_fixture(tmp_path):
    report = run_gate(_args(tmp_path))

    assert report["decision"] == DECISION_PASS
    assert report["checks"]["production_default_unchanged"] is True
    assert report["checks"]["pass_to_fail_vs_safe_zero"] is True
    assert report["checks"]["raw_query_not_in_artifacts"] is True
    assert report["redaction"]["raw_query_not_in_rows"] is True
    assert report["metrics"]["framework_scenario_candidate"]["scenario_decision_accuracy"] == 1.0
    assert report["metrics"]["framework_scenario_candidate"]["scenario_issue_evidence_row_count"] == 1
    assert report["metrics"]["framework_scenario_candidate"]["scenario_issue_supported_row_count"] == 1
    scenario_row = next(
        row
        for row in report["rows"]
        if row["variant"] == "framework_scenario_candidate" and row["case_id"] == "scenario"
    )
    assert scenario_row["scenario_issue_evidence"]
    assert {
        "issue_id",
        "ranked_count",
        "delegated_router",
        "intent",
        "vehicle_type",
        "fallback",
    } <= set(scenario_row["scenario_issue_evidence"][0])
    issue_evidence_payload = json.dumps(scenario_row["scenario_issue_evidence"], ensure_ascii=False)
    assert all(
        forbidden not in issue_evidence_payload
        for forbidden in ("query", "raw_query", "retrieval_query", "source_span")
    )
    assert any(row["scenario_supported_issue_ids"] for row in scenario_row["ranked_chunk_issue_support"])


def test_framework_scenario_candidate_gate_cli_writes_redacted_artifacts(tmp_path):
    args = _args(tmp_path)

    assert main(
        [
            "--chunks",
            str(args.chunks),
            "--gold",
            str(args.gold),
            "--out-dir",
            str(args.out_dir),
            "--top-k",
            "3",
            "--bm25-text-mode",
            "text_only",
            "--ci",
        ]
    ) == 0

    for name in (
        "report.json",
        "metrics.json",
        "runs.jsonl",
        "failures.jsonl",
        "candidate_vs_bm25_safe_router.jsonl",
        "candidate_vs_bm25_location_locked.jsonl",
        "latency_summary.json",
        "summary.md",
        "decision.md",
    ):
        assert (args.out_dir / name).exists()
    rows = [json.loads(line) for line in (args.out_dir / "runs.jsonl").read_text(encoding="utf-8").splitlines()]
    assert rows
    assert "query" not in rows[0]
    assert rows[0]["query_sha256"]
    payload = "\n".join(path.read_text(encoding="utf-8") for path in args.out_dir.iterdir() if path.is_file())
    queries = [case["query"] for case in yaml.safe_load(args.gold.read_text(encoding="utf-8"))["cases"]]
    assert all(query not in payload for query in queries)
    assert '"retrieval_query"' not in payload
    assert "retrieval_queries" not in payload
    assert "source_span" not in payload
    scenario_row = next(
        row
        for row in rows
        if row["variant"] == "framework_scenario_candidate" and row["case_id"] == "scenario"
    )
    assert scenario_row["scenario_issue_evidence"]
    assert scenario_row["ranked_chunk_issue_support"]


def test_framework_scenario_candidate_gate_blocks_missing_relevant_chunk(tmp_path):
    args = _args(tmp_path, expected_chunk="missing::chunk")

    assert main(
        [
            "--chunks",
            str(args.chunks),
            "--gold",
            str(args.gold),
            "--out-dir",
            str(args.out_dir),
            "--top-k",
            "3",
            "--bm25-text-mode",
            "text_only",
            "--ci",
        ]
    ) == 1

    report = json.loads((args.out_dir / "report.json").read_text(encoding="utf-8"))
    failures = [json.loads(line) for line in (args.out_dir / "failures.jsonl").read_text(encoding="utf-8").splitlines()]
    assert report["decision"] == DECISION_BLOCKED
    assert failures[0]["reasons"] == ["missing_relevant_chunk"]
