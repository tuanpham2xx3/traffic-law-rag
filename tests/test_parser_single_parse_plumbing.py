from __future__ import annotations

import json

from traffic_rag.query_understanding.rf15_flags import RF15Flags
from traffic_rag.query_understanding.rf15_planner import extract_situation
from traffic_rag.query_understanding.situation_parser import parse_situation
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig


QUERY = "xe may vuot den do bi phat bao nhieu"


def test_multi_planner_does_not_reparse_supplied_request_context(monkeypatch) -> None:
    import traffic_rag.query_understanding.rf15_multi_planner as planner

    parsed = parse_situation(QUERY)
    situation = extract_situation(QUERY)

    monkeypatch.setattr(planner, "parse_situation", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("reparsed scenario")))
    monkeypatch.setattr(planner, "extract_situation", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("reparsed situation")))

    plan = planner.build_legal_answer_plan(
        QUERY,
        parse_result=parsed,
        situation=situation,
    )

    assert plan.issues


def test_scenario_router_does_not_reparse_supplied_request_context(monkeypatch) -> None:
    import traffic_rag.query_understanding.scenario_router as router

    parsed = parse_situation(QUERY)
    situation = extract_situation(QUERY)

    monkeypatch.setattr(router, "parse_situation", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("reparsed scenario")))

    route = router.build_scenario_route(
        QUERY,
        rf15_flags=RF15Flags(enabled=True),
        parse_result=parsed,
        situation=situation,
    )

    assert route.decision in {"scenario_decomposed", "rf15_branch_scenarios"}


def test_runtime_retriever_builds_scenario_route_once_for_both_searches(monkeypatch, tmp_path) -> None:
    import traffic_rag.runtime.retriever as retriever_module

    chunks_path = tmp_path / "chunks.jsonl"
    chunks_path.write_text(
        json.dumps(
            {
                "chunk_id": "ND-168-2024::dieu_7::1",
                "doc_id": "ND-168-2024",
                "title": "Nghi dinh 168",
                "text": "xe may khong chap hanh den tin hieu giao thong phat tien",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    original = retriever_module.build_scenario_route
    calls = 0

    def counted(*args, **kwargs):
        nonlocal calls
        calls += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(retriever_module, "build_scenario_route", counted)
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant="framework_scenario_candidate",
            chunks_path=chunks_path,
            top_k=1,
            candidate_k=2,
            bm25_text_mode="text_only",
        )
    )

    retriever.retrieve(QUERY, request_id="single-parse")

    assert calls == 1
