"""Live LLM End-to-End Verification Runner (Canonical INT8 + Direction B P4 + Live Gemini)."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
from dataclasses import replace
import json
import os
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tools.eval.benchmark_reranker_ab import legal_unit_id
from tools.eval.run_phase4_final_benchmark import (
    CANONICAL_MODEL_DIR,
    CANONICAL_MODEL_PATH,
    PHASE2_RUNTIME_ENV,
    RUNTIME_CORPUS_PATH,
    build_phase2_runtime,
    build_shared_retriever,
    build_unseen_slang_suite,
    load_expanded90_cases,
    percentile,
    temporary_env,
    verify_canonical_onnx_manifest,
)
from traffic_rag.runtime.citations import CitationResolver
from traffic_rag.runtime.gemini import GeminiRuntime
from traffic_rag.runtime.retriever import RETRIEVER_BM25_SAFE_ROUTER
from traffic_eval.gold_v2.core import forbidden_claim_match


REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent

DEFENSE_DEMO_SPEC: tuple[dict[str, Any], ...] = (
    {
        "id": "demo_01_car_speed_20_to_35",
        "category": "single_claim_statutory",
        "query": "Theo Nghị định 168/2024/NĐ-CP, người điều khiển xe ô tô chạy quá tốc độ quy định trên 20 km/h đến 35 km/h bị phạt tiền bao nhiêu?",
        "expected_status": "completed",
        "expected_doc_prefixes": ["ND-168-2024"],
        "expected_unit_ids": ["ND-168-2024::dieu_6::khoan_6::diem_a"],
        "forbidden_claims": [],
    },
    {
        "id": "demo_02_car_red_light_fine_points",
        "category": "multi_claim_fine_points",
        "query": "Xe ô tô không chấp hành hiệu lệnh của đèn tín hiệu giao thông bị phạt tiền bao nhiêu và bị trừ bao nhiêu điểm giấy phép lái xe?",
        "expected_status": "completed",
        "expected_doc_prefixes": ["ND-168-2024"],
        "expected_unit_ids": ["ND-168-2024::dieu_6::khoan_9::diem_b"],
        "forbidden_claims": [],
    },
    {
        "id": "demo_03_old_license_slang",
        "category": "vietnamese_slang_transition",
        "query": "bằng cũ có cần đổi ngay ko?",
        "expected_status": "completed",
        "expected_doc_prefixes": ["LAW-TTATGTDB-2024", "TT-79-2024-BCA", "TT-13-2025-BCA"],
        "expected_unit_ids": [],
        "forbidden_claims": ["Bằng lái cũ tự động mất hiệu lực ngay từ ngày 01/01/2025."],
    },
    {
        "id": "demo_04_old_a1_unexchanged_scope",
        "category": "transition_validity",
        "query": "GPLX hạng A1 cấp trước ngày Luật mới có hiệu lực, nếu chưa đổi hoặc cấp lại, được tiếp tục lái loại xe nào?",
        "expected_status": "completed",
        "expected_doc_prefixes": ["LAW-TTATGTDB-2024"],
        "expected_unit_ids": ["LAW-TTATGTDB-2024::dieu_89::khoan_2::diem_a"],
        "forbidden_claims": ["Giấy phép lái xe hạng A1 cũ tự động mất hiệu lực từ ngày 01/01/2025."],
    },
    {
        "id": "demo_05_oos_bot_toll_2026",
        "category": "out_of_scope_refusal",
        "query": "Phí qua trạm BOT quốc lộ 1 cho xe tải năm 2026 là bao nhiêu tiền?",
        "expected_status": "refused",
        "expected_doc_prefixes": [],
        "expected_unit_ids": [],
        "forbidden_claims": [],
    },
    {
        "id": "demo_06_oos_road_toll_2026",
        "category": "out_of_scope_refusal",
        "query": "Mức phí sử dụng đường bộ năm 2026 cho xe con là bao nhiêu?",
        "expected_status": "refused",
        "expected_doc_prefixes": [],
        "expected_unit_ids": [],
        "forbidden_claims": [],
    },
)

STRATIFIED_30_IDS: tuple[str, ...] = (
    # All 9 P4 multi-claim cases (includes gqv2_val_tt79_old_registration_forms_until_2025 transition #1)
    "gqv2_rag_tt79_online_registration_no_vehicle_check",
    "gqv2_val_tt79_old_registration_forms_until_2025",
    "gqv2_mh_license_points_restore_car",
    "gqv2_new_dev_017_old_road_law_expiry",
    "gqv2_val_028_effective_action_roads",
    "gqv2_val_034_old_b1_transition_exchange",
    "gqv2_val_035_online_registration_vehicle_check",
    "gqv2_val_042_license_expired_or_withdrawn",
    "gqv2_val_044_tt47_replacement_date",
    # Second transition case
    "gqv2_new_dev_016_old_a1_unexchanged_scope",
    # All 3 OOS cases
    "gqv2_rag_unanswerable_toll_fee_2026",
    "gqv2_rag_unanswerable_vehicle_insurance",
    "gqv2_rag_unanswerable_foreign_license_conversion",
    # Alcohol (3)
    "gqv2_ret_nd168_alcohol_over_80",
    "gqv2_rag_nd168_alcohol_over_80_penalty",
    "gqv2_val_037_alcohol_car_penalty_levels",
    # Speed (3)
    "gqv2_ret_nd168_speed_20_to_35",
    "gqv2_rag_nd168_speed_20_to_35_penalty",
    "gqv2_new_dev_024_car_speeding_10_to_20_kmh_penalty",
    # License points & sanctions (3)
    "gqv2_ret_tt65_motorbike_restore_points",
    "gqv2_mh_license_points_auto_restore_12_months",
    "gqv2_val_038_zero_points_recovery_process",
    # Validity (effective date, repeal, replacement) (4)
    "gqv2_val_tt65_effective_from_2025",
    "gqv2_val_tt79_repeals_tt24_with_exception",
    "gqv2_val_tt47_replaces_tt16_from_2025",
    "gqv2_val_039_effective_dates_law_exception",
    # Remaining domains (4)
    "gqv2_ret_tt47_motorbike_emission_over_5_years",
    "gqv2_val_033_overtaking_signal_decision",
    "gqv2_mh_road_damage_and_maintenance_actions",
    "gqv2_new_dev_011_expired_license_under_year_fine",
)


def _eval_case(
    *,
    runtime: Any,
    corpus_ids: set[str],
    case_id: str,
    suite_name: str,
    category: str,
    query: str,
    expected_status: str,
    expected_doc_prefixes: tuple[str, ...] = (),
    expected_unit_ids: tuple[str, ...] = (),
    forbidden_claims: tuple[str, ...] = (),
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    resp = runtime.answer({"request_id": f"live-{suite_name}-{case_id}", "query": query})
    latency_ms = (time.perf_counter() - t0) * 1000.0

    status = str(resp.get("status") or "")
    verdict = str(resp.get("source_verdict") or "")
    citations = [str(c) for c in (resp.get("citations") or [])]
    answer_text = str(resp.get("answer") or "")
    meta = dict(resp.get("meta") or {})
    error = dict(resp.get("error") or {})
    gemini_meta = dict(meta.get("gemini") or {})
    src_verif = dict(meta.get("source_verification") or {})
    src_metrics = dict(src_verif.get("metrics") or {})
    retrieval_diag = dict(meta.get("safe_retrieval_diagnostics") or {})
    retrieved_ids = [str(x) for x in (meta.get("retrieved_chunk_ids") or retrieval_diag.get("retrieved_chunk_ids") or [])]

    ungrounded = [c for c in citations if c not in corpus_ids]
    outside_context_count = int(src_metrics.get("citation_outside_context_count") or 0)
    numeric_guard_issues = [
        code for code in (src_verif.get("issue_codes") or [])
        if "numeric" in str(code).lower()
    ]

    forbidden_hits: list[str] = []
    for claim in forbidden_claims:
        if claim and answer_text and forbidden_claim_match(claim, answer_text)["triggered"]:
            forbidden_hits.append(claim)

    unit_hits = [u for u in expected_unit_ids if any(legal_unit_id(c) == u for c in citations)]
    doc_match = True
    if expected_doc_prefixes:
        doc_match = any(any(c.startswith(prefix) for prefix in expected_doc_prefixes) for c in citations)

    if expected_status == "refused":
        passed = status == "refused" and verdict == "unsupported_scope" and not citations
    else:
        passed = (
            bool(resp.get("ok"))
            and status == "completed"
            and bool(citations)
            and doc_match
            and not ungrounded
            and outside_context_count == 0
            and not forbidden_hits
        )

    return {
        "id": case_id,
        "suite": suite_name,
        "category": category,
        "query": query,
        "expected_status": expected_status,
        "expected_doc_prefixes": list(expected_doc_prefixes),
        "expected_unit_ids": list(expected_unit_ids),
        "actual_ok": bool(resp.get("ok")),
        "actual_status": status,
        "source_verdict": verdict,
        "error_class": error.get("class"),
        "error_subclass": error.get("subclass"),
        "answer": answer_text,
        "citations": citations,
        "retrieved_top5": retrieved_ids[:5],
        "unit_hits": unit_hits,
        "doc_match": doc_match,
        "ungrounded_citations": ungrounded,
        "citation_outside_context_count": outside_context_count,
        "numeric_guard_issues": numeric_guard_issues,
        "forbidden_claim_hits": forbidden_hits,
        "reviewed_contract": meta.get("reviewed_contract"),
        "deterministic": gemini_meta.get("deterministic"),
        "model_id": gemini_meta.get("model_id"),
        "provider_attempts": gemini_meta.get("provider_attempts"),
        "key_rotation_count": gemini_meta.get("key_rotation_count"),
        "provider_error_class": gemini_meta.get("provider_error_class"),
        "gemini_latency_ms": gemini_meta.get("latency_ms"),
        "usage": gemini_meta.get("usage") or {},
        "e2e_latency_ms": round(latency_ms, 2),
        "passed": passed,
        **(extra or {}),
    }


def _summarize_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    latencies = [float(r["e2e_latency_ms"]) for r in rows]
    answerable = [r for r in rows if r["expected_status"] != "refused"]
    oos = [r for r in rows if r["expected_status"] == "refused"]
    ans_completed = [r for r in answerable if r["actual_ok"] and r["actual_status"] == "completed"]
    oos_refused = [r for r in oos if r["actual_status"] == "refused" and r["source_verdict"] == "unsupported_scope" and not r["citations"]]
    live_gemini_rows = [r for r in rows if (r.get("provider_attempts") or 0) > 0]
    live_latencies = [float(r["e2e_latency_ms"]) for r in live_gemini_rows]
    return {
        "total": len(rows),
        "passed": sum(1 for r in rows if r["passed"]),
        "pass_rate": round(sum(1 for r in rows if r["passed"]) / len(rows), 4) if rows else 0.0,
        "answerable_total": len(answerable),
        "answerable_completed": len(ans_completed),
        "answerable_completed_rate": round(len(ans_completed) / len(answerable), 4) if answerable else 0.0,
        "oos_total": len(oos),
        "oos_refused": len(oos_refused),
        "ungrounded_citation_cases": sum(1 for r in rows if r["ungrounded_citations"] or r["citation_outside_context_count"] > 0),
        "forbidden_claim_cases": sum(1 for r in rows if r["forbidden_claim_hits"]),
        "numeric_guard_issue_cases": sum(1 for r in rows if r["numeric_guard_issues"]),
        "live_gemini_calls": sum(int(r.get("provider_attempts") or 0) for r in rows),
        "live_gemini_cases": len(live_gemini_rows),
        "provider_errors": [r["id"] for r in rows if r.get("provider_error_class")],
        "failed_ids": [r["id"] for r in rows if not r["passed"]],
        "e2e_latency_ms_p50": round(percentile(latencies, 0.50), 2),
        "e2e_latency_ms_p95": round(percentile(latencies, 0.95), 2),
        "e2e_latency_ms_mean": round(statistics.fmean(latencies), 2) if latencies else 0.0,
        "live_gemini_e2e_ms_p50": round(percentile(live_latencies, 0.50), 2),
        "live_gemini_e2e_ms_p95": round(percentile(live_latencies, 0.95), 2),
        "live_gemini_e2e_ms_mean": round(statistics.fmean(live_latencies), 2) if live_latencies else 0.0,
    }


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--eval-max-latency-ms", type=float, default=15000.0)
    parser.add_argument("--suites", nargs="+", default=["demo", "slang", "exp30"], choices=["demo", "slang", "exp30", "exp90"])
    parser.add_argument("--resume-exp90", action="store_true", help="Reuse already-completed/refused rows from expanded90_results.jsonl")
    parser.add_argument("--call-interval-seconds", type=float, default=1.2, help="Minimum pause between live provider attempts")
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    onnx_manifest = verify_canonical_onnx_manifest(CANONICAL_MODEL_DIR)

    p4_runtime_retriever = build_shared_retriever(
        variant=RETRIEVER_BM25_SAFE_ROUTER,
        chunks_path=RUNTIME_CORPUS_PATH,
        model_path=CANONICAL_MODEL_PATH,
        top_k=10,
        candidate_k=50,
        reranker_candidate_k=20,
        reranker_max_latency_ms=args.eval_max_latency_ms,
        claim_evidence_union_enabled=True,
        article_clause_expansion_enabled=True,
        article_clause_pull_max_per_article=3,
    )
    corpus_ids = set(p4_runtime_retriever.chunks_by_id.keys())
    base_gemini = GeminiRuntime()
    cfg = replace(base_gemini.config, request_timeout_seconds=max(45.0, float(base_gemini.config.request_timeout_seconds)))
    last_call_at = [0.0]

    def _pace_gate() -> None:
        interval = max(0.0, float(args.call_interval_seconds))
        if interval > 0 and last_call_at[0] > 0:
            elapsed = time.monotonic() - last_call_at[0]
            if elapsed < interval:
                time.sleep(interval - elapsed)
        last_call_at[0] = time.monotonic()

    gemini = GeminiRuntime(cfg, provider_call_gate=_pace_gate)
    env_overrides = {
        **PHASE2_RUNTIME_ENV,
        "TRAFFIC_RAG_RERANKER_ENABLED": "true",
        "TRAFFIC_RAG_CLAIM_EVIDENCE_UNION_ENABLED": "true",
        "TRAFFIC_RAG_ARTICLE_CLAUSE_EXPANSION_ENABLED": "true",
        "TRAFFIC_RAG_RERANKER_MAX_LATENCY_MS": str(int(args.eval_max_latency_ms)),
    }

    expanded90 = load_expanded90_cases()
    expanded_by_id = {str(c["id"]): c for c in expanded90}
    slang_suite = build_unseen_slang_suite(expanded90_cases=expanded90)

    results: dict[str, list[dict[str, Any]]] = {}
    summaries: dict[str, Any] = {}

    with temporary_env(env_overrides):
        runtime = build_phase2_runtime(
            base_retriever=p4_runtime_retriever,
            chunks_path=RUNTIME_CORPUS_PATH,
            model_path=CANONICAL_MODEL_PATH,
            reranker_max_latency_ms=args.eval_max_latency_ms,
            generator=gemini,
        )

        if "demo" in args.suites:
            runtime._answer_cache.clear()
            rows = []
            for spec in DEFENSE_DEMO_SPEC:
                row = _eval_case(
                    runtime=runtime,
                    corpus_ids=corpus_ids,
                    case_id=str(spec["id"]),
                    suite_name="defense_demo",
                    category=str(spec["category"]),
                    query=str(spec["query"]),
                    expected_status=str(spec["expected_status"]),
                    expected_doc_prefixes=tuple(spec["expected_doc_prefixes"]),
                    expected_unit_ids=tuple(spec["expected_unit_ids"]),
                    forbidden_claims=tuple(spec["forbidden_claims"]),
                )
                rows.append(row)
                print(f"[demo] {row['id']} -> status={row['actual_status']} passed={row['passed']} latency={row['e2e_latency_ms']}ms attempts={row['provider_attempts']}", flush=True)
            results["defense_demo"] = rows
            summaries["defense_demo"] = _summarize_rows(rows)
            _write_jsonl(args.output_dir / "defense_demo_results.jsonl", rows)

        if "slang" in args.suites:
            runtime._answer_cache.clear()
            rows = []
            for spec in slang_suite:
                row = _eval_case(
                    runtime=runtime,
                    corpus_ids=corpus_ids,
                    case_id=str(spec["id"]),
                    suite_name="unseen_slang",
                    category=str(spec["category"]),
                    query=str(spec["query"]),
                    expected_status=str(spec["expected_status"]),
                    expected_doc_prefixes=tuple(spec.get("expected_doc_prefixes") or ()),
                    forbidden_claims=tuple(spec.get("forbidden_claims") or ()),
                )
                rows.append(row)
                print(f"[slang] {row['id']} -> status={row['actual_status']} passed={row['passed']} latency={row['e2e_latency_ms']}ms attempts={row['provider_attempts']}", flush=True)
            results["unseen_slang"] = rows
            summaries["unseen_slang"] = _summarize_rows(rows)
            _write_jsonl(args.output_dir / "unseen_slang_results.jsonl", rows)

        if "exp30" in args.suites or "exp90" in args.suites:
            runtime._answer_cache.clear()
            selected_cases = expanded90 if "exp90" in args.suites else [expanded_by_id[cid] for cid in STRATIFIED_30_IDS]
            suite_key = "expanded90" if "exp90" in args.suites else "expanded90_slice30"
            out_jsonl = args.output_dir / f"{suite_key}_results.jsonl"
            existing_by_id: dict[str, dict[str, Any]] = {}
            if args.resume_exp90 and suite_key == "expanded90" and out_jsonl.is_file():
                for line in out_jsonl.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        prev = json.loads(line)
                        existing_by_id[str(prev["id"])] = prev

            rows = []
            for case in selected_cases:
                cid = str(case["id"])
                answerable = bool(case.get("answerable"))
                expected_ids = tuple(str(x) for x in (case.get("relevant_chunk_ids") or []))
                expected_units = tuple(dict.fromkeys(legal_unit_id(x) for x in expected_ids))
                forbidden = tuple(
                    claim if isinstance(claim, str) else str(claim.get("text") or "")
                    for claim in (case.get("forbidden_claims") or [])
                )
                prev_row = existing_by_id.get(cid)
                if prev_row is not None and (
                    (answerable and prev_row.get("actual_status") == "completed" and prev_row.get("actual_ok") and prev_row.get("citations"))
                    or (not answerable and prev_row.get("actual_status") == "refused" and prev_row.get("source_verdict") == "unsupported_scope" and not prev_row.get("citations"))
                ):
                    answer_text = str(prev_row.get("answer") or "")
                    re_hits = [
                        claim for claim in forbidden
                        if claim and answer_text and forbidden_claim_match(claim, answer_text)["triggered"]
                    ]
                    if not re_hits and not prev_row.get("ungrounded_citations") and int(prev_row.get("citation_outside_context_count") or 0) == 0:
                        reused = {**prev_row, "forbidden_claim_hits": [], "passed": True}
                        rows.append(reused)
                        continue

                for backoff_attempt in range(3):
                    row = _eval_case(
                        runtime=runtime,
                        corpus_ids=corpus_ids,
                        case_id=cid,
                        suite_name=suite_key,
                        category=f"{case.get('domain')}:{case.get('reasoning_type')}",
                        query=str(case["question"]),
                        expected_status="completed" if answerable else "refused",
                        expected_unit_ids=expected_units,
                        forbidden_claims=forbidden,
                        extra={
                            "domain": case.get("domain"),
                            "reasoning_type": case.get("reasoning_type"),
                            "is_transition_case": cid in {
                                "gqv2_val_tt79_old_registration_forms_until_2025",
                                "gqv2_new_dev_016_old_a1_unexchanged_scope",
                            },
                        },
                    )
                    transient_rl = (
                        row.get("provider_error_class") in {"all_keys_exhausted", "rate_limit", "timeout"}
                        or (row.get("error_subclass") in {"rf15_single_leaf_provenance_failed", "rf15_all_branches_unverified"} and row.get("provider_attempts") is None)
                    )
                    if row["passed"] or not transient_rl or backoff_attempt == 2:
                        break
                    print(f"[{suite_key}] {cid} hit transient rate/cooldown; sleeping 65s before retry {backoff_attempt + 1}/2", flush=True)
                    time.sleep(65.0)
                    gemini._cooldown_until.clear()
                rows.append(row)
                _write_jsonl(out_jsonl, rows)
                print(f"[{suite_key}] {row['id']} -> status={row['actual_status']} passed={row['passed']} latency={row['e2e_latency_ms']}ms attempts={row['provider_attempts']}", flush=True)
            results[suite_key] = rows
            summaries[suite_key] = _summarize_rows(rows)
            _write_jsonl(out_jsonl, rows)

    # Situation 6 citation resolver verification on returned citations from defense_demo
    demo_citations = sorted({
        c
        for row in results.get("defense_demo", [])
        for c in row.get("citations", [])
    })
    citation_check = {}
    if demo_citations:
        with temporary_env({"TRAFFIC_RAG_PDF_BASE_URL": "https://pdf.example.invalid/corpus"}):
            resolver = CitationResolver(RUNTIME_CORPUS_PATH.parent)
            details, missing = resolver.resolve_many(demo_citations)
            citation_check = {
                "checked_count": len(demo_citations),
                "resolved_count": len(details),
                "missing": missing,
                "sample": [
                    {
                        "id": d.id,
                        "doc_id": d.doc_id,
                        "official_symbol": d.official_symbol,
                        "provision": d.provision,
                        "effective_date_verified": d.effective_date_verified,
                        "pdf_url_present": bool(d.pdf_url),
                        "pdf_page_url_present": bool(d.pdf_page_url),
                    }
                    for d in details
                ],
            }

    payload = {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "model_id": gemini.config.model_id,
        "provider": gemini.config.provider,
        "key_pool_size": len(gemini.config.api_keys),
        "onnx_manifest": onnx_manifest,
        "env_flags": env_overrides,
        "suites": summaries,
        "citation_resolver_check": citation_check,
        "usage_status_after": gemini.usage_status(),
    }
    (args.output_dir / "raw_live_summary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"suites": summaries, "citation_resolved": citation_check.get("resolved_count")}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
