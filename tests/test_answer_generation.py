import json
from pathlib import Path

import yaml

from traffic_eval.answer.eval import detect_internal_term_leak, run, write_report_files
from traffic_eval.answer.generation import (
    EXPANDED_CONTEXT_VARIANT,
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
    RETRIEVER_ROUTED_INTENT_RERANK,
    SUPPORTED_FACT_VARIANT,
    build_article_index,
    chunk_lookup,
    expand_retrieved_context,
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


def test_answer_generation_accepts_retriever_variants_and_records_metadata(tmp_path):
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
                    }
                ]
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )

    control = generate_responses(
        gold_paths=[gold],
        chunks_path=chunks,
        top_k=5,
        variant=SUPPORTED_FACT_VARIANT,
        retriever=RETRIEVER_BM25_SAFE_ROUTER,
    )
    candidate = generate_responses(
        gold_paths=[gold],
        chunks_path=chunks,
        top_k=5,
        variant=SUPPORTED_FACT_VARIANT,
        retriever=RETRIEVER_ROUTED_INTENT_RERANK,
        candidate_k=5,
    )

    assert control[0]["meta"]["retriever"] == RETRIEVER_BM25_SAFE_ROUTER
    assert candidate[0]["meta"]["retriever"] == RETRIEVER_ROUTED_INTENT_RERANK
    assert candidate[0]["meta"]["retriever_config"]["candidate_k"] == 5
    assert candidate[0]["citations"] == ["DOC-1::dieu_1::0001"]


def test_answer_generation_supports_framework_scenario_candidate_metadata(tmp_path):
    red_light = "ND-168-2024::dieu_7::khoan_7::diem_c::0164"
    signal = "ND-168-2024::dieu_7::khoan_3::diem_a::0149"
    chunks = tmp_path / "chunks.jsonl"
    _write_jsonl(
        chunks,
        [
            {
                "chunk_id": red_light,
                "doc_id": "ND-168-2024",
                "official_symbol": "168/2024/ND-CP",
                "title": "Nghi dinh 168",
                "topics": ["penalty_points"],
                "article_path": {"article": "Dieu 7", "clause": "7", "point": "c"},
                "heading_chain": ["Dieu 7"],
                "text": "xe mo to xe gan may khong chap hanh hieu lenh cua den tin hieu giao thong den do phat tien tru diem",
                "enriched_text": "khong chap hanh hieu lenh cua den tin hieu giao thong den do xe may",
            },
            {
                "chunk_id": signal,
                "doc_id": "ND-168-2024",
                "official_symbol": "168/2024/ND-CP",
                "title": "Nghi dinh 168",
                "topics": ["penalty_points"],
                "article_path": {"article": "Dieu 7", "clause": "3", "point": "a"},
                "heading_chain": ["Dieu 7"],
                "text": "xe mo to xe gan may chuyen huong khong co tin hieu bao re bao hieu huong re phat tien",
                "enriched_text": "khong bat tin hieu bao re xi nhan chuyen huong xe may",
            },
        ],
    )
    query = "Toi di xe may re phai khi den do, co bien cho phep re phai nhung khong bat xi nhan thi bi phat khong?"
    gold = tmp_path / "gold.yaml"
    gold.write_text(
        yaml.safe_dump(
            {
                "cases": [
                    {
                        "id": "scenario",
                        "split": "dev",
                        "question": query,
                        "answerable": True,
                        "domain": "penalty_points",
                        "reasoning_type": "multi_hop",
                        "required_facts": [
                            {"text": "Den tin hieu giao thong mau do can duoc xu ly rieng.", "supported_by": [red_light]},
                            {"text": "Tin hieu bao re can duoc xu ly rieng.", "supported_by": [signal]},
                        ],
                        "expected_citations": [red_light, signal],
                    },
                    {
                        "id": "fallback",
                        "split": "dev",
                        "question": "Phat sao?",
                        "answerable": False,
                        "domain": "penalty_points",
                        "reasoning_type": "refusal",
                        "required_facts": [],
                        "expected_citations": [],
                    }
                ]
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )

    rows = generate_responses(
        gold_paths=[gold],
        chunks_path=chunks,
        top_k=5,
        variant=SUPPORTED_FACT_VARIANT,
        retriever=RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        candidate_k=5,
    )

    scenario = next(row for row in rows if row["id"] == "scenario")
    fallback = next(row for row in rows if row["id"] == "fallback")
    assert scenario["citations"] == [red_light, signal]
    assert scenario["refused"] is False
    assert scenario["meta"]["retriever"] == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
    assert scenario["meta"]["retriever_config"]["candidate_k"] == 5
    assert scenario["meta"]["scenario_route"]["decision"] == "scenario_decomposed"
    assert scenario["meta"]["filters"]["scenario_route"]["decision"] == "scenario_decomposed"
    assert scenario["meta"]["scenario_issue_evidence"]
    assert scenario["meta"]["ranked_chunk_issue_support"]
    assert any(row["scenario_supported_issue_ids"] for row in scenario["meta"]["ranked_chunk_issue_support"])
    assert fallback["refused"] is True
    assert fallback["meta"]["scenario_route"]["decision"] == "fallback_safe_router"
    assert fallback["meta"]["ranked_chunk_issue_support"] == []
    payload = json.dumps(scenario, ensure_ascii=False)
    assert query not in payload
    assert '"raw_query"' not in payload
    assert '"retrieval_query"' not in payload
    assert "retrieval_queries" not in payload
    assert '"source_span"' not in payload


def test_expanded_context_adds_same_article_neighbor_and_keeps_baseline_unchanged(tmp_path):
    chunks = tmp_path / "chunks.jsonl"
    _write_jsonl(
        chunks,
        [
            {
                "chunk_id": "DOC::dieu_1::khoan_1::0001",
                "doc_id": "DOC",
                "official_symbol": "1/2026/TT",
                "title": "Doc",
                "topics": ["validity_transition"],
                "article_path": {"article": "Dieu 1", "clause": "1"},
                "text": "Quy tac chung la A.",
                "enriched_text": "Quy tac chung la A.",
            },
            {
                "chunk_id": "DOC::dieu_1::khoan_2::0002",
                "doc_id": "DOC",
                "official_symbol": "1/2026/TT",
                "title": "Doc",
                "topics": ["validity_transition"],
                "article_path": {"article": "Dieu 1", "clause": "2"},
                "text": "Ngoai le la B.",
                "enriched_text": "Ngoai le la B.",
            },
        ],
    )
    gold = tmp_path / "gold.yaml"
    gold.write_text(
        yaml.safe_dump(
            {
                "cases": [
                    {
                        "id": "case-1",
                        "split": "dev",
                        "question": "Ngoai le la gi?",
                        "answerable": True,
                        "domain": "validity_transition",
                        "reasoning_type": "single_hop",
                        "required_facts": [
                            {"text": "Quy tac chung la A.", "supported_by": ["DOC::dieu_1::khoan_1::0001"]},
                            {"text": "Ngoai le la B.", "supported_by": ["DOC::dieu_1::khoan_2::0002"]},
                        ],
                        "expected_citations": ["DOC::dieu_1::khoan_1::0001", "DOC::dieu_1::khoan_2::0002"],
                    }
                ]
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )

    baseline = generate_responses(gold_paths=[gold], chunks_path=chunks, top_k=1, variant=SUPPORTED_FACT_VARIANT)
    expanded = generate_responses(
        gold_paths=[gold],
        chunks_path=chunks,
        top_k=1,
        rank_depth=2,
        max_context_chunks=3,
        variant=EXPANDED_CONTEXT_VARIANT,
    )

    assert baseline[0]["meta"]["retrieved_chunk_ids"] == ["DOC::dieu_1::khoan_2::0002"]
    assert baseline[0]["citations"] == ["DOC::dieu_1::khoan_2::0002"]
    assert expanded[0]["meta"]["initial_retrieved_chunk_ids"] == ["DOC::dieu_1::khoan_2::0002"]
    assert "DOC::dieu_1::khoan_1::0001" in expanded[0]["meta"]["expanded_chunk_ids"]
    assert set(expanded[0]["citations"]) == {"DOC::dieu_1::khoan_1::0001", "DOC::dieu_1::khoan_2::0002"}
    assert expanded[0]["meta"]["context_policy"] == "phase6_7_article_sibling_rank_backfill_v1"


def test_expand_retrieved_context_enforces_budget_and_deduplicates():
    rows = [
        {"chunk_id": f"DOC::dieu_1::khoan_{idx}::{idx:04d}", "doc_id": "DOC", "article_path": {"article": "Dieu 1"}}
        for idx in range(1, 6)
    ]
    chunks_by_id = chunk_lookup(rows)
    article_index = build_article_index(rows)
    packed, expansions = expand_retrieved_context(
        {"domain": "validity_transition", "reasoning_type": "multi_hop", "question": "co ngoai le khong"},
        initial_chunk_ids=["DOC::dieu_1::khoan_3::0003"],
        depth_results=rows,
        chunks_by_id=chunks_by_id,
        article_index=article_index,
        max_context_chunks=3,
    )

    assert packed[0] == "DOC::dieu_1::khoan_3::0003"
    assert len(packed) == 3
    assert len(set(packed)) == len(packed)
    assert len(expansions) == 2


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
