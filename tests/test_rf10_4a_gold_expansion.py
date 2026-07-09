import json
from pathlib import Path

from traffic_rag.eval_ablation.gold_expansion import DECISION_READY, build_report, write_artifacts


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")


def test_rf10_4a_expands_missing_required_facts_from_citation_chunks(tmp_path: Path) -> None:
    cases = tmp_path / "cases.json"
    retrieval = tmp_path / "retrieval.jsonl"
    chunks = tmp_path / "chunks.jsonl"
    _write_json(
        cases,
        [
            {
                "case_id": "case-1",
                "query": "Đăng ký xe online có phải đưa xe đến kiểm tra không?",
                "query_group": "natural_scenario",
                "expected_citations": ["DOC::001"],
                "expected_required_facts": [],
                "expected_refusal": False,
                "missing_gold_fields": ["expected_required_facts"],
                "expected_issues": [{"issue_id": "issue_1", "required_facts": [], "expected_citations": ["DOC::001"]}],
            }
        ],
    )
    _write_jsonl(
        retrieval,
        [
            {
                "case_id": "case-1",
                "variant": "B_parser_only_router_guard",
                "hit_at_k": True,
                "retrieved_citations": ["DOC::001"],
            }
        ],
    )
    _write_jsonl(
        chunks,
        [
            {
                "chunk_id": "DOC::001",
                "enriched_text": "Chủ xe sử dụng tài khoản định danh điện tử mức độ 2 để làm thủ tục đăng ký xe trực tuyến toàn trình. Không phải đưa xe đến cơ quan đăng ký xe để kiểm tra.",
            }
        ],
    )

    report = build_report(
        eval_cases=cases,
        retrieval_results=retrieval,
        chunks_path=chunks,
        target_eligible=1,
        max_facts_per_case=2,
    )
    write_artifacts(tmp_path / "out", report)

    expanded = json.loads((tmp_path / "out" / "eval_cases_expanded.json").read_text(encoding="utf-8"))
    assert report["decision"] == DECISION_READY
    assert report["before"]["eligible"] == 0
    assert report["after"]["eligible"] == 1
    assert expanded[0]["expected_required_facts"]
    assert expanded[0]["expected_issues"][0]["required_facts"]


def test_rf10_4a_prefers_chunk_text_and_filters_validity_metadata(tmp_path: Path) -> None:
    cases = tmp_path / "cases.json"
    retrieval = tmp_path / "retrieval.jsonl"
    chunks = tmp_path / "chunks.jsonl"
    _write_json(
        cases,
        [
            {
                "case_id": "case-1",
                "query": "Xe máy vượt đèn đỏ phạt bao nhiêu?",
                "query_group": "natural_scenario",
                "expected_citations": ["DOC::001"],
                "expected_required_facts": [],
                "expected_refusal": False,
                "missing_gold_fields": ["expected_required_facts"],
            }
        ],
    )
    _write_jsonl(
        retrieval,
        [{"case_id": "case-1", "variant": "B_parser_only_router_guard", "hit_at_k": True, "retrieved_citations": ["DOC::001"]}],
    )
    _write_jsonl(
        chunks,
        [
            {
                "chunk_id": "DOC::001",
                "text": "7. Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng đối với người điều khiển xe máy vượt đèn đỏ.",
                "enriched_text": "DOC | heading\n7. Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng.\nValidity metadata: unrelated transition rule.",
            }
        ],
    )

    report = build_report(
        eval_cases=cases,
        retrieval_results=retrieval,
        chunks_path=chunks,
        target_eligible=1,
        max_facts_per_case=2,
    )

    facts = report["expanded_cases"][0]["expected_required_facts"]
    assert facts == ["Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng đối với người điều khiển xe máy vượt đèn đỏ."]
    assert "Validity metadata" not in facts[0]
