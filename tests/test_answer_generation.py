import json
from pathlib import Path

import yaml

from research.answer_eval import detect_internal_term_leak, run, write_report_files
from research.answer_generation import (
    SUPPORTED_FACT_VARIANT,
    generate_responses,
    sanitize_citations,
    write_jsonl,
)


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")


def test_sanitize_citations_removes_values_outside_context():
    kept, removed = sanitize_citations(["a", "b", "a", "c"], ["a", "c"])
    assert kept == ["a", "c"]
    assert removed == ["b"]


def test_internal_term_leak_detector_normalizes_terms():
    assert detect_internal_term_leak("Không hiển thị corpus_v1 cho người dùng.")
    assert detect_internal_term_leak("Không nói về indexed data.")
    assert not detect_internal_term_leak("Không đủ căn cứ để trả lời.")


def test_deterministic_answer_generation_uses_retrieved_supported_facts(tmp_path):
    chunks = tmp_path / "chunks.jsonl"
    _write_jsonl(
        chunks,
        [
            {
                "chunk_id": "DOC-1::dieu_1::0001",
                "doc_id": "DOC-1",
                "official_symbol": "1/2026/TT",
                "title": "Doc 1",
                "topics": ["penalty_points"],
                "article_path": {"article": "Điều 1"},
                "text": "Mức phạt là 100 đồng.",
                "enriched_text": "DOC-1 Mức phạt là 100 đồng.",
            }
        ],
    )
    gold = tmp_path / "gold.yaml"
    gold.write_text(
        yaml.safe_dump(
            {
                "cases": [
                    {
                        "id": "answerable",
                        "split": "dev",
                        "question": "Mức phạt là bao nhiêu?",
                        "answerable": True,
                        "domain": "penalty_points",
                        "reasoning_type": "single_hop",
                        "required_facts": [{"text": "Mức phạt là 100 đồng.", "supported_by": ["DOC-1::dieu_1::0001"]}],
                        "expected_citations": ["DOC-1::dieu_1::0001"],
                    },
                    {
                        "id": "unanswerable",
                        "split": "dev",
                        "question": "Phí cầu đường hôm nay là bao nhiêu?",
                        "answerable": False,
                        "domain": "penalty_points",
                        "reasoning_type": "refusal",
                        "required_facts": [],
                        "expected_citations": [],
                    },
                ]
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )

    rows = generate_responses(gold_paths=[gold], chunks_path=chunks, top_k=5, variant=SUPPORTED_FACT_VARIANT)

    assert len(rows) == 2
    assert rows[0]["id"] == "answerable"
    assert rows[0]["refused"] is False
    assert "Mức phạt là 100 đồng." in rows[0]["answer"]
    assert rows[0]["citations"] == ["DOC-1::dieu_1::0001"]
    assert rows[0]["meta"]["retrieved_chunk_ids"] == ["DOC-1::dieu_1::0001"]
    assert rows[1]["id"] == "unanswerable"
    assert rows[1]["refused"] is True
    assert rows[1]["citations"] == []


def test_answer_eval_writes_summary_csv_and_failures(tmp_path):
    gold = tmp_path / "gold.yaml"
    case = {
        "id": "case-1",
        "split": "dev",
        "question": "Mức phạt là bao nhiêu?",
        "answerable": True,
        "domain": "penalty_points",
        "reasoning_type": "single_hop",
        "required_facts": [{"text": "Mức phạt là 100 đồng.", "supported_by": ["DOC-1::dieu_1::0001"]}],
        "forbidden_claims": [{"text": "Mức phạt là 200 đồng."}],
        "expected_citations": ["DOC-1::dieu_1::0001"],
    }
    gold.write_text(yaml.safe_dump({"cases": [case]}, allow_unicode=True), encoding="utf-8")
    responses = tmp_path / "responses.jsonl"
    write_jsonl(
        responses,
        [
            {
                "id": "case-1",
                "answer": "Mức phạt là 100 đồng.",
                "citations": ["DOC-1::dieu_1::0001"],
                "refused": False,
                "meta": {"retrieved_chunk_ids": ["DOC-1::dieu_1::0001"]},
            }
        ],
    )

    report = run([gold], responses)
    out = tmp_path / "answer_eval_report.json"
    write_report_files(report, out)

    assert out.exists()
    assert (tmp_path / "answer_eval_summary.md").exists()
    assert (tmp_path / "answer_eval_cases.csv").exists()
    assert (tmp_path / "answer_eval_failures.md").exists()
    assert report["overall"]["required_fact_recall"] == 1.0
    assert report["results"][0]["failure_buckets"] == []
