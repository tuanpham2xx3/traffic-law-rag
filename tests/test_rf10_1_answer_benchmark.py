import json
from pathlib import Path

from traffic_eval.gates.rf10_1_answer_benchmark_gate import DECISION_PASS, build_report
from traffic_rag.eval_ablation.answer_benchmark import (
    CONTROL_VARIANT,
    PROMPT_VARIANT_FACT_SLOT_PLANNER_V4,
    _fact_covered,
    build_prompt,
    evaluate_answer,
    run_benchmark,
)
from traffic_rag.runtime.gemini import GeminiRuntime, GeminiRuntimeConfig, MockGeminiProvider


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")


def test_rf10_1_answer_benchmark_uses_model_lock_and_writes_artifacts(tmp_path: Path) -> None:
    eval_cases = tmp_path / "cases.json"
    retrieval = tmp_path / "retrieval.jsonl"
    chunks = tmp_path / "chunks.jsonl"
    env = tmp_path / "gemini.env"
    env.write_text("GEMINI_PRIMARY_MODEL=gemini-3.1-flash-lite\n", encoding="utf-8")
    _write_json(
        eval_cases,
        [
            {
                "case_id": "case-1",
                "query": "Xe máy vượt đèn đỏ bị phạt theo căn cứ nào?",
                "query_group": "natural_scenario",
                "expected_citations": ["DOC::dieu_1::0001"],
                "expected_required_facts": ["Xe máy vượt đèn đỏ bị phạt."],
                "expected_refusal": False,
            }
        ],
    )
    _write_jsonl(
        retrieval,
        [
                {
                    "case_id": "case-1",
                    "variant": CONTROL_VARIANT,
                    "hit_at_k": True,
                    "retrieved_citations": ["DOC::dieu_1::0001"],
                }
        ],
    )
    _write_jsonl(
        chunks,
        [
            {
                "chunk_id": "DOC::dieu_1::0001",
                "doc_id": "DOC",
                "enriched_text": "Xe máy vượt đèn đỏ bị phạt.",
            }
        ],
    )
    runtime = GeminiRuntime(
        GeminiRuntimeConfig(provider="mock", model_id="gemini-3.1-flash-lite"),
        provider=MockGeminiProvider([{"answer": "Xe máy vượt đèn đỏ bị phạt.", "citations": ["DOC::dieu_1::0001", "BAD"]}]),
    )

    report = run_benchmark(
        eval_cases_path=eval_cases,
        retrieval_results_path=retrieval,
        chunks_path=chunks,
        gemini_env=env,
        out_dir=tmp_path / "out",
        max_cases=1,
        context_chunks=1,
        context_chars=200,
        runtime=runtime,
    )

    assert report["model_id"] == "gemini-3.1-flash-lite"
    assert report["summary"]["cases"] == 1
    assert report["results"][0]["citations"] == ["DOC::dieu_1::0001"]
    assert report["results"][0]["removed_citations"] == ["BAD"]
    assert (tmp_path / "out" / "rf10_1_answer_benchmark_report.json").is_file()
    gate = build_report(
        tmp_path / "out" / "rf10_1_answer_benchmark_report.json",
        min_cases=1,
        min_ok_rate=1.0,
        min_citation_faithfulness=0.0,
        min_expected_citation_hit=1.0,
    )
    assert gate["decision"] == DECISION_PASS


def test_fact_coverage_normalizes_vietnamese_and_structured_dates() -> None:
    assert _fact_covered(
        "Mức phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng đối với xe máy vượt đèn đỏ.",
        "Nguoi dieu khien xe may khong chap hanh hieu lenh cua den tin hieu giao thong bi phat tien tu 4.000.000 den 6.000.000 dong.",
    )


def test_expected_citation_hit_uses_canonical_location_not_sequence_suffix() -> None:
    result = evaluate_answer(
        {"expected_citations": ["LAW-X-P1::dieu_9::khoan_23::0090"]},
        {"retrieved_citations": ["LAW-X-P1::dieu_9::khoan_23::0089"]},
        {"answer": "Nội dung.", "citations": ["LAW-X-P1::dieu_9::khoan_23::0089"]},
        ok=True,
    )
    assert result["expected_citation_hit"] is True
    assert _fact_covered(
        "Luật Đường bộ 2024 có hiệu lực từ ngày 01 tháng 01 năm 2025.",
        '{"effective_date": "2025-01-01", "effective_date_verified": true, "status_hint": "in_force"}',
    )


def test_fact_slot_planner_prompt_includes_context_slots() -> None:
    prompt = build_prompt(
        {
            "case_id": "case-1",
            "query": "GPLX A1 cũ khi đổi cấp lại thành hạng nào?",
        },
        {"retrieved_citations": ["LAW::001"]},
        {
            "LAW::001": {
                "chunk_id": "LAW::001",
                "doc_id": "LAW",
                "enriched_text": "Từ ngày 01 tháng 01 năm 2025, giấy phép lái xe hạng A1 được tiếp tục sử dụng. Khi đổi, cấp lại thì thực hiện theo hạng tương ứng.",
            }
        },
        context_chunks=1,
        context_chars=500,
        prompt_variant=PROMPT_VARIANT_FACT_SLOT_PLANNER_V4,
    )
    payload = json.loads(prompt)

    assert payload["prompt_variant"] == PROMPT_VARIANT_FACT_SLOT_PLANNER_V4
    assert payload["answer_plan"]["fact_slots"]
    assert payload["answer_plan"]["fact_slots"][0]["citation"] == "LAW::001"
