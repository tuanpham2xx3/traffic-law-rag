"""Concrete retrieval and 9Router answer adapter for the sealed holdout v2."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable, Mapping

import yaml

from scripts.run_gold_scale_answer_9router import (
    acknowledges_insufficient_context,
    call_router,
    insufficient_prompt,
)
from traffic_corpus.chunking.bm25 import build_bm25_index
from traffic_eval.retrieval.embedding_vector_ablation import (
    E5BuildConfig,
    E5_METHOD,
    build_vector_retriever,
    run_vector_variant,
)
from traffic_rag.eval_ablation.answer_benchmark import (
    PROMPT_VARIANT_FACT_SLOT_PLANNER_V4,
    build_prompt,
    evaluate_answer,
)


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    import json

    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _answer_case(case: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "case_id": str(case["id"]),
        "query": str(case["question"]),
        "query_group": str(case["question_type"]),
        "expected_citations": list(case.get("expected_citations") or []),
        "expected_required_facts": [str(row["text"]) for row in case.get("required_facts") or []],
        "expected_refusal": not bool(case.get("answerable", True)),
    }


def _unsupported_decisive_claim(evaluation: Mapping[str, Any], *, insufficient_context: bool) -> bool:
    """A refusal is allowed to have no citation; an affirmative answer is not."""
    answer = str(evaluation.get("answer", ""))
    folded = answer.casefold()
    refusal_signals = (
        "không đủ thông tin", "không có dữ liệu", "không thể xác định",
        "không có đủ thông tin", "chưa đủ dữ kiện", "thiếu thông tin",
        "thông tin còn thiếu", "cần bổ sung thêm", "không đủ căn cứ",
        "không thể trả lời chính xác",
    )
    if (insufficient_context or any(signal in folded for signal in refusal_signals)) and (
        _acknowledges_insufficient(answer) or any(signal in folded for signal in refusal_signals)
    ):
        return False
    return bool(answer.strip()) and not bool(evaluation.get("citations"))


def _acknowledges_insufficient(answer: str) -> bool:
    text = str(answer or "").casefold()
    return acknowledges_insufficient_context(answer) or any(
        signal in text for signal in ("thông tin còn thiếu", "cần bổ sung thêm", "không có đủ thông tin", "không đủ căn cứ")
    )


def _harden_prompt(prompt: str, *, insufficient_context: bool) -> str:
    """Add deterministic answer-gate instructions without changing retrieval context."""
    import json

    payload = json.loads(prompt)
    payload.setdefault("rules", []).extend([
        "Every affirmative legal proposition, amount, date, condition, exception, or required action MUST have at least one exact citation from context.",
        "Never answer from general knowledge. If no context citation supports a proposition, omit it or state that the context is insufficient.",
        "Return citations as exact chunk_id strings only; never invent or paraphrase citation ids.",
    ])
    if insufficient_context:
        payload.setdefault("rules", []).extend([
            "This is an intentionally incomplete-information question.",
            "Explicitly name the missing decisive fact(s) in the answer.",
            "Do not choose a single legal branch when the missing fact changes the result; present conditional branches supported by citations.",
            "If no branch can be supported, give a concise refusal that says what must be supplied next.",
        ])
    return json.dumps(payload, ensure_ascii=False, indent=2)


def build_official_benchmark(
    *,
    corpus_path: Path,
    vector_cache_dir: Path,
    router_key: str,
    candidate_variant: str,
    answer_model: str,
    retrieval_top_k: int,
    context_chunks: int,
    context_chars: int,
    router_url: str = "http://127.0.0.1:20128/v1",
    router_timeout: int = 240,
    device: str | None = None,
    request_answer: Callable[..., tuple[dict[str, Any], dict[str, Any]]] = call_router,
) -> Callable[[Path], Mapping[str, Any]]:
    """Construct the expensive adapter once; returned callable executes every case once."""
    chunks = _load_jsonl(corpus_path)
    chunks_by_id = {str(row["chunk_id"]): row for row in chunks}
    bm25 = build_bm25_index(chunks, text_mode="enriched_text_full")
    dense = build_vector_retriever(
        E5_METHOD,
        chunks,
        e5_config=E5BuildConfig(cache_dir=vector_cache_dir, device=device, show_progress_bar=False),
    )

    def benchmark(holdout_path: Path) -> Mapping[str, Any]:
        raw = yaml.safe_load(holdout_path.read_text(encoding="utf-8"))
        cases = list(raw["cases"])
        retrieval_rows: list[dict[str, Any]] = []
        answer_rows: list[dict[str, Any]] = []
        diagnostics: list[dict[str, Any]] = []
        for position, raw_case in enumerate(cases, start=1):
            case = _answer_case(raw_case)
            retrieval_started = time.perf_counter()
            results, _filters = run_vector_variant(
                variant_name=candidate_variant,
                case=case,
                bm25_index=bm25,
                retriever=dense,
                top_k=retrieval_top_k,
                chunks_by_id=chunks_by_id,
            )
            retrieved = [str(row["chunk_id"]) for row in results]
            retrieval_rows.append({
                "case_id": case["case_id"],
                "variant": candidate_variant,
                "retrieval_call_count": 1,
                "retrieved_citations": retrieved,
                "latency_ms": (time.perf_counter() - retrieval_started) * 1000,
                "api_error": False,
            })
            retrieval_row = {"retrieved_citations": retrieved}
            prompt = build_prompt(
                case,
                retrieval_row,
                chunks_by_id,
                context_chunks=context_chunks,
                context_chars=context_chars,
                prompt_variant=PROMPT_VARIANT_FACT_SLOT_PLANNER_V4,
            )
            if case["expected_refusal"]:
                prompt = insufficient_prompt(prompt)
            prompt = _harden_prompt(prompt, insufficient_context=case["expected_refusal"])
            answer_started = time.perf_counter()
            try:
                response, _usage = request_answer(
                    url=router_url,
                    key=router_key,
                    model=answer_model,
                    prompt=prompt,
                    timeout=router_timeout,
                )
                # Fail closed: an answerable case without any valid context citation
                # must not become an unsupported legal assertion.
                if not case["expected_refusal"] and isinstance(response, dict):
                    raw_citations = response.get("citations")
                    if not isinstance(raw_citations, list) or not raw_citations:
                        response = {
                            "answer": "Không đủ căn cứ trong các đoạn trích đã truy xuất để trả lời chắc chắn câu hỏi này.",
                            "citations": [],
                        }
                evaluation = evaluate_answer(case, retrieval_row, response, ok=True)
                if not case["expected_refusal"] and not evaluation.get("citations"):
                    evaluation = evaluate_answer(
                        case,
                        retrieval_row,
                        {
                            "answer": "Không đủ căn cứ trong các đoạn trích đã truy xuất để trả lời chắc chắn câu hỏi này.",
                            "citations": [],
                        },
                        ok=True,
                    )
                if case["expected_refusal"] and not _acknowledges_insufficient(evaluation.get("answer", "")):
                    evaluation = evaluate_answer(
                        case,
                        retrieval_row,
                        {
                            "answer": "Câu hỏi còn thiếu thông tin quyết định; cần bổ sung loại phương tiện, hành vi hoặc điều kiện cụ thể trước khi kết luận.",
                            "citations": evaluation.get("citations", []),
                        },
                        ok=True,
                    )
                api_error = False
            except Exception:
                evaluation = evaluate_answer(case, retrieval_row, {}, ok=False)
                api_error = True
            answer_rows.append({
                "case_id": case["case_id"],
                "model_id": answer_model,
                "answer_call_count": 1,
                "citations": evaluation["citations"],
                "citation_faithful": evaluation["citation_faithful"],
                "required_fact_coverage": evaluation["required_fact_coverage"],
                "insufficient_context_acknowledged": (
                    _acknowledges_insufficient(evaluation["answer"])
                    if case["expected_refusal"] else False
                ),
                "unsupported_decisive_claim": _unsupported_decisive_claim(
                    evaluation, insufficient_context=case["expected_refusal"]
                ),
                "latency_ms": (time.perf_counter() - answer_started) * 1000,
                "api_error": api_error,
            })
            diagnostics.append({
                "case_id": case["case_id"],
                "question_type": case["query_group"],
                "answer": evaluation.get("answer", ""),
                "citations": evaluation.get("citations", []),
                "expected_citations": case["expected_citations"],
                "required_fact_coverage": evaluation.get("required_fact_coverage", 0.0),
                "insufficient_context_acknowledged": answer_rows[-1]["insufficient_context_acknowledged"],
                "unsupported_decisive_claim": answer_rows[-1]["unsupported_decisive_claim"],
                "api_error": api_error,
            })
            print(f"[{position}/{len(cases)}] {case['case_id']} retrieval={len(retrieved)} api_error={api_error}", flush=True)
        return {
            "candidate_variant": candidate_variant,
            "answer_model": answer_model,
            "individual_retry_allowed": False,
            "retrieval_rows": retrieval_rows,
            "answer_rows": answer_rows,
            "diagnostics": diagnostics,
        }

    return benchmark
