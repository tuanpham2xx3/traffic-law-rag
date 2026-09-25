"""Run a small answer/citation benchmark through the local 9Router API."""

from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import re
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.audit_gold_v2_9router import active_router_key
from scripts.generate_gold_provisional_9router import parse_router_wire
from traffic_corpus.chunking.bm25 import strip_vietnamese_accents
from traffic_rag.eval_ablation.answer_benchmark import (
    CONTROL_VARIANT,
    PROMPT_VARIANT_FACT_SLOT_PLANNER_V4,
    _case_map,
    _load_chunks,
    _retrieval_map,
    acknowledges_insufficient_context,
    build_prompt,
    evaluate_answer,
    insufficient_prompt,
    select_cases,
    summarize,
    write_artifacts,
)


def call_router(*, url: str, key: str, model: str, prompt: str, timeout: int) -> tuple[dict[str, Any], dict[str, Any]]:
    payload = {
        "model": model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": "Chỉ trả về JSON hợp lệ đúng schema được yêu cầu; không dùng kiến thức ngoài context."},
            {"role": "user", "content": prompt},
        ],
    }
    request = urllib.request.Request(
        url.rstrip("/") + "/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return parse_router_wire(response.read().decode("utf-8"))


def balanced_cases(cases: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for case in cases:
        groups[str(case.get("query_group") or "unknown")].append(case)
    if limit <= 0:
        limit = len(cases)
    selected: list[dict[str, Any]] = []
    names = sorted(groups)
    while len(selected) < limit and names:
        remaining = []
        for name in names:
            if groups[name] and len(selected) < limit:
                selected.append(groups[name].pop(0))
            if groups[name]:
                remaining.append(name)
        names = remaining
    return selected


def verify_input_manifest(eval_cases: Path) -> None:
    """Fail closed when generated benchmark inputs no longer match their Gold source."""
    manifest_path = eval_cases.parent / "input_manifest.json"
    if not manifest_path.exists():
        return
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    source_path = Path(str(manifest.get("source_gold_path") or ""))
    expected_hash = str(manifest.get("source_gold_sha256") or "")
    if not source_path.is_file() or not expected_hash:
        raise ValueError(f"Invalid benchmark input manifest: {manifest_path}")
    actual_hash = hashlib.sha256(source_path.read_bytes()).hexdigest()
    if actual_hash != expected_hash:
        raise ValueError(
            f"Stale benchmark inputs: {eval_cases} was generated from an older Gold source; "
            "run prepare_gold_scale_answer_inputs.py again"
        )


def expand_point_siblings(case: dict[str, Any], retrieval_row: dict[str, Any],
                          chunks: dict[str, dict[str, Any]], *, limit: int) -> dict[str, Any]:
    if case.get("query_group") not in {"cross_reference", "exhaustive_list"}:
        return retrieval_row
    citations = [str(value) for value in retrieval_row.get("retrieved_citations") or []]
    clusters: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    for chunk_id in citations:
        chunk = chunks.get(chunk_id) or {}
        path = chunk.get("article_path") or {}
        if path.get("article") and path.get("clause") and path.get("point"):
            clusters[(str(chunk.get("doc_id")), str(path["article"]), str(path["clause"]))].append(chunk_id)
    expanded = list(citations)
    seen = set(expanded)
    for key, members in sorted(clusters.items(), key=lambda item: (-len(item[1]), item[0])):
        if len(members) < 2:
            continue
        doc_id, article, clause = key
        siblings = []
        for chunk in chunks.values():
            path = chunk.get("article_path") or {}
            if (str(chunk.get("doc_id")) == doc_id and str(path.get("article")) == article
                    and str(path.get("clause")) == clause and path.get("point")):
                siblings.append(str(chunk["chunk_id"]))
        for chunk_id in sorted(siblings):
            if chunk_id not in seen and len(expanded) < limit:
                expanded.append(chunk_id)
                seen.add(chunk_id)
    return {**retrieval_row, "retrieved_citations": expanded}


def expand_internal_cross_references(case: dict[str, Any], retrieval_row: dict[str, Any],
                                     chunks: dict[str, dict[str, Any]], *, limit: int) -> dict[str, Any]:
    if case.get("query_group") != "cross_reference":
        return retrieval_row
    folded_query = strip_vietnamese_accents(str(case.get("query") or "")).lower()
    clause_numbers = re.findall(r"\bkhoan\s+(\d+[a-z]?)\b", folded_query)
    article_numbers = re.findall(r"\bdieu\s+(\d+[a-z]?)\b", folded_query)
    if not clause_numbers or not article_numbers:
        return retrieval_row
    target_clause, target_article = clause_numbers[0], article_numbers[0]
    citations = [str(value) for value in retrieval_row.get("retrieved_citations") or []]
    anchor_docs = {
        str(chunk.get("doc_id"))
        for chunk_id in citations
        for chunk in [chunks.get(chunk_id) or {}]
        if str((chunk.get("article_path") or {}).get("article") or "").endswith(target_article)
    }
    if not anchor_docs:
        return retrieval_row
    reference_pattern = re.compile(rf"\bkhoan\s+{re.escape(target_clause)}\s+dieu\s+(?:nay|{re.escape(target_article)})\b")
    additions = []
    for chunk in chunks.values():
        path = chunk.get("article_path") or {}
        if (str(chunk.get("doc_id")) in anchor_docs
                and str(path.get("article") or "").endswith(target_article)
                and reference_pattern.search(strip_vietnamese_accents(str(chunk.get("text") or "")).lower())):
            additions.append(str(chunk["chunk_id"]))
    seen = set(citations)
    for chunk_id in sorted(additions):
        if chunk_id not in seen and len(citations) < limit:
            citations.append(chunk_id)
            seen.add(chunk_id)
    return {**retrieval_row, "retrieved_citations": citations}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eval-cases", type=Path, required=True)
    parser.add_argument("--retrieval-results", type=Path, required=True)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--max-cases", type=int, default=12)
    parser.add_argument("--context-chunks", type=int, default=10)
    parser.add_argument("--context-chars", type=int, default=1200)
    parser.add_argument("--base-url", default="http://127.0.0.1:20128/v1")
    parser.add_argument("--model", default="ag/gemini-3.1-pro-low")
    parser.add_argument("--router-db", type=Path, default=Path(r"C:\Users\phamt\AppData\Roaming\9router\db\data.sqlite"))
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--max-attempts", type=int, default=2)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--case-mode", choices=("answerable", "insufficient"), default="answerable")
    args = parser.parse_args(argv)

    verify_input_manifest(args.eval_cases)
    cases = _case_map(args.eval_cases)
    retrieval = _retrieval_map(args.retrieval_results)
    chunks = _load_chunks(args.chunks)
    if args.case_mode == "answerable":
        eligible = select_cases(cases, retrieval, max_cases=0)
    else:
        eligible = [case for case_id, case in cases.items()
                    if case.get("expected_refusal") and retrieval.get(case_id)
                    and retrieval[case_id].get("retrieved_citations")]
    requested = set(map(str, args.case_id))
    selected = ([case for case in eligible if str(case["case_id"]) in requested]
                if requested else balanced_cases(eligible, args.max_cases))
    key = active_router_key(args.router_db)
    rows = []
    for index, case in enumerate(selected, start=1):
        case_id = str(case["case_id"])
        retrieval_row = expand_internal_cross_references(
            case, retrieval[case_id], chunks, limit=args.context_chunks,
        )
        retrieval_row = expand_point_siblings(case, retrieval_row, chunks, limit=args.context_chunks)
        prompt = build_prompt(
            case, retrieval_row, chunks, context_chunks=args.context_chunks,
            context_chars=args.context_chars, prompt_variant=PROMPT_VARIANT_FACT_SLOT_PLANNER_V4,
        )
        if args.case_mode == "insufficient":
            prompt = insufficient_prompt(prompt)
        started = time.perf_counter()
        usage: dict[str, Any] = {}
        error = None
        evaluation = evaluate_answer(case, retrieval_row, {}, ok=False)
        attempts = 0
        for attempts in range(1, max(1, args.max_attempts) + 1):
            try:
                response, usage = call_router(
                    url=args.base_url, key=key, model=args.model, prompt=prompt, timeout=args.timeout,
                )
                evaluation = evaluate_answer(case, retrieval_row, response, ok=True)
                error = None
                break
            except Exception as exc:  # retain the final failed attempt in benchmark output
                error = f"{type(exc).__name__}: {exc}"
                if attempts < max(1, args.max_attempts):
                    time.sleep(min(2**attempts, 4))
        rows.append({
            "case_id": case_id,
            "query_group": case.get("query_group"),
            "query": case.get("query"),
            "retrieval_variant": CONTROL_VARIANT,
            "model_id": args.model,
            "latency_ms": (time.perf_counter() - started) * 1000,
            "gemini_meta": {"usage": {
                "input_tokens": int(usage.get("prompt_tokens") or 0),
                "output_tokens": int(usage.get("completion_tokens") or 0),
                "total_tokens": int(usage.get("total_tokens") or 0),
            }},
            "error": error,
            "attempts": attempts,
            "expected_citations": case.get("expected_citations") or [],
            "expected_required_facts": case.get("expected_required_facts") or [],
            "retrieved_citations": retrieval_row.get("retrieved_citations") or [],
            **evaluation,
            "acknowledges_insufficient_context": (
                acknowledges_insufficient_context(evaluation["answer"])
                if args.case_mode == "insufficient" else None
            ),
        })
        print(f"[{index}/{len(selected)}] {case_id}: ok={evaluation['ok']} coverage={evaluation['required_fact_coverage']:.2f}", flush=True)

    summary = summarize(rows)
    if args.case_mode == "insufficient":
        summary["insufficient_context_ack_rate"] = (
            sum(bool(row["acknowledges_insufficient_context"]) for row in rows) / len(rows) if rows else 0.0
        )
    report = {
        "campaign": "gold_scale_150_answer_dev_pilot",
        "mode": "answer_generation_9router",
        "decision": "dev_pilot_complete",
        "retrieval_control": CONTROL_VARIANT,
        "model_id": args.model,
        "inputs": {
            "eval_cases_path": str(args.eval_cases),
            "retrieval_results_path": str(args.retrieval_results),
            "chunks_path": str(args.chunks),
            "selected_case_count": len(selected),
            "context_chunks": args.context_chunks,
            "context_chars": args.context_chars,
            "prompt_variant": PROMPT_VARIANT_FACT_SLOT_PLANNER_V4,
        },
        "summary": summary,
    }
    write_artifacts(args.out_dir, report, rows)
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
