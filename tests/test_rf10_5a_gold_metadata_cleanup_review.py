import json
from pathlib import Path

from traffic_rag.eval_ablation.gold_metadata_cleanup_review import DECISION_READY, build_report, write_artifacts


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")


def test_metadata_cleanup_review_exports_only_metadata_fact_cases(tmp_path: Path) -> None:
    triage = tmp_path / "triage.jsonl"
    cases = tmp_path / "cases.json"
    chunks = tmp_path / "chunks.jsonl"
    metadata_fact = json.dumps({"effective_date": "2025-01-01", "status_hint": "in_force"})
    _write_jsonl(
        triage,
        [
            {
                "case_id": "case-1",
                "triage_cause": "gold_metadata_fact_not_answer_requirement",
                "query_group": "scenario_validity",
                "query": "q",
                "expected_citation_hit": True,
                "citation_faithful": True,
                "expected_citations": ["LAW::1"],
                "citations": ["LAW::1"],
                "expected_required_facts": [metadata_fact],
                "answer_excerpt": "Người lái được mang bản sao chứng nhận đăng ký xe có chứng thực. Phải kèm giấy biên nhận còn hiệu lực.",
            },
            {
                "case_id": "case-2",
                "triage_cause": "answer_omitted_required_fact_or_metric_gap",
                "expected_required_facts": ["real fact"],
            },
        ],
    )
    _write_json(cases, [{"case_id": "case-1", "query": "q"}])
    _write_jsonl(chunks, [{"chunk_id": "LAW::1", "text": "Điều luật nguồn. Validity metadata: x"}])

    report = build_report(triage_path=triage, reviewed_cases_path=cases, chunks_path=chunks)
    write_artifacts(tmp_path / "out", report)

    assert report["decision"] == DECISION_READY
    assert report["review_rows"] == 1
    assert report["case_ids"] == ["case-1"]
    assert "bản sao chứng nhận" in report["rows"][0]["proposed_required_facts"]
    assert (tmp_path / "out" / "rf10_5a_metadata_gold_cleanup_review.csv").is_file()
    assert (tmp_path / "out" / "rf10_5a_metadata_gold_cleanup_review.html").is_file()
