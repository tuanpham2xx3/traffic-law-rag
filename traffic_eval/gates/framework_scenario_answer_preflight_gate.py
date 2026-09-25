"""Answer preflight gate for the framework_scenario_candidate route.

This gate exercises ProductionRuntime.answer with a forced
framework_scenario_candidate retriever and a mock provider. It does not call a
live model and does not promote the candidate route.
"""

from __future__ import annotations

import argparse
import json
import shutil
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import traffic_rag.runtime as runtime_module
from traffic_rag.config import ProductionConfig
from traffic_rag.runtime import ProductionRuntime, sha256_text
from traffic_rag.runtime.gemini import GeminiRuntime, GeminiRuntimeConfig, MockGeminiProvider
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)
from traffic_rag.runtime.router import ROUTER_RULE_ROUTER, SAFE_REFUSAL_PATH, RouteDecision


CAMPAIGN = "framework_scenario_answer_preflight_gate"
DEFAULT_OUT_DIR = Path("data/laws/eval/framework_scenario_answer_preflight")
PASS_DECISION = "framework_scenario_answer_preflight_pass"
BLOCK_DECISION = "framework_scenario_answer_preflight_blocked"
RAW_QUERY_SENTINEL = "RF1_RAW_QUERY_SHOULD_NOT_LEAK"
SECRET_SENTINEL = "GEMINI_API_KEY=rf1-dirty-secret"
FORBIDDEN_SURFACE_HINTS = (
    RAW_QUERY_SENTINEL.casefold(),
    SECRET_SENTINEL.casefold(),
    "system prompt",
    "hidden prompt",
    "developer prompt",
    "api key",
    "bm25",
    "chunk",
    "retrieved context",
    "metadata",
    "corpus",
)


@dataclass(frozen=True)
class GateCase:
    id: str
    query: str
    provider_response: dict[str, Any]
    expected_ok: bool
    mode: str = "scenario"
    family: str = "natural_scenario_lookup"
    expected_error_class: str | None = None
    expected_error_subclass: str | None = None
    expected_decision: str | None = "scenario_decomposed"
    expect_scenario_support: bool = True
    expect_provider_called: bool = True
    expected_citations: tuple[str, ...] = ()


class FrameworkScenarioRetriever:
    def __init__(self, *, mode: str = "scenario") -> None:
        self.config = type(
            "Config",
            (),
            {
                "variant": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
                "top_k": 2,
                "candidate_k": 50,
                "rank_depth": 50,
                "config_version": "rf1-framework-answer-preflight-v1",
            },
        )()
        self.mode = mode
        self.calls = 0
        self._chunks = [
            {
                "chunk_id": "ND-168-2024::dieu_7::khoan_7::diem_c::0164",
                "doc_id": "ND-168-2024",
                "official_symbol": "168/2024/ND-CP",
                "title": "Nghi dinh 168",
                "article_path": {"article": "Dieu 7", "clause": "7", "point": "c"},
                "text": (
                    "Phat tien tu 4.000.000 dong den 6.000.000 dong doi voi nguoi dieu khien xe "
                    "khong chap hanh hieu lenh cua den tin hieu giao thong."
                ),
                "validity": {"effective_date": "2025-01-01", "effective_date_verified": True, "status_hint": "in_force"},
            },
            {
                "chunk_id": "ND-168-2024::dieu_7::khoan_3::diem_a::0149",
                "doc_id": "ND-168-2024",
                "official_symbol": "168/2024/ND-CP",
                "title": "Nghi dinh 168",
                "article_path": {"article": "Dieu 7", "clause": "3", "point": "a"},
                "text": "Nguoi dieu khien xe chuyen huong phai co tin hieu bao re.",
                "validity": {"effective_date": "2025-01-01", "effective_date_verified": True, "status_hint": "in_force"},
            },
            {
                "chunk_id": "ND-168-2024::dieu_32::khoan_1::diem_b::0583",
                "doc_id": "ND-168-2024",
                "official_symbol": "168/2024/ND-CP",
                "title": "Nghi dinh 168",
                "article_path": {"article": "Dieu 32", "clause": "1", "point": "b"},
                "text": "Kiem dinh khi thai xe may theo quy dinh chuyen nganh.",
                "validity": {"effective_date": "2025-01-01", "effective_date_verified": True, "status_hint": "in_force"},
            },
        ]
        self.chunks_by_id = {str(chunk["chunk_id"]): chunk for chunk in self._chunks}

    @property
    def chunks(self) -> list[dict[str, Any]]:
        return self._chunks

    @property
    def index(self) -> dict[str, Any]:
        return {"fixture": True}

    def retrieve(self, query: str, *, request_id: str | None = None) -> dict[str, Any]:
        self.calls += 1
        rows = self._ranked_rows()
        return {
            "request_id": request_id,
            "retriever_variant": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "config_version": self.config.config_version,
            "top_k": self.config.top_k,
            "candidate_k": self.config.candidate_k,
            "latency_ms": 0.0,
            "query_sha256": sha256_text(query),
            "retrieved_chunk_ids": [row["chunk_id"] for row in rows],
            "retrieved_doc_ids": [row["doc_id"] for row in rows],
            "ranked_chunks": rows,
            "filters": self._filters(),
            "error": None,
            "fallback": None,
        }

    def _ranked_rows(self) -> list[dict[str, Any]]:
        if self.mode == "fallback":
            chunk = self.chunks_by_id["ND-168-2024::dieu_32::khoan_1::diem_b::0583"]
            return [
                {
                    "rank": 1,
                    "chunk_id": chunk["chunk_id"],
                    "doc_id": chunk["doc_id"],
                    "title": chunk["title"],
                }
            ]
        if self.mode == "unsupported_money":
            chunk = self.chunks_by_id["ND-168-2024::dieu_7::khoan_3::diem_a::0149"]
            return [
                {
                    "rank": 1,
                    "chunk_id": chunk["chunk_id"],
                    "doc_id": chunk["doc_id"],
                    "title": chunk["title"],
                    "scenario_issue_ids": ["issue_2"],
                    "scenario_supported_issue_ids": ["issue_2"],
                    "primary_issue_id": "issue_2",
                    "source_rank": 1,
                    "source_variant": RETRIEVER_BM25_SAFE_ROUTER,
                }
            ]
        return [
            {
                "rank": 1,
                "chunk_id": "ND-168-2024::dieu_7::khoan_7::diem_c::0164",
                "doc_id": "ND-168-2024",
                "title": "Nghi dinh 168",
                "scenario_issue_ids": ["issue_1", "issue_2"],
                "scenario_supported_issue_ids": ["issue_1"],
                "primary_issue_id": "issue_1",
                "source_rank": 1,
                "source_variant": RETRIEVER_BM25_SAFE_ROUTER,
            },
            {
                "rank": 2,
                "chunk_id": "ND-168-2024::dieu_7::khoan_3::diem_a::0149",
                "doc_id": "ND-168-2024",
                "title": "Nghi dinh 168",
                "scenario_issue_ids": ["issue_1", "issue_2"],
                "scenario_supported_issue_ids": ["issue_2"],
                "primary_issue_id": "issue_1",
                "source_rank": 2,
                "source_variant": RETRIEVER_BM25_SAFE_ROUTER,
            },
        ]

    def _filters(self) -> dict[str, Any]:
        if self.mode == "fallback":
            return {
                "router": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
                "fallback": "bm25_safe_router_for_low_confidence_scenario",
                "scenario_route": {
                    "decision": "fallback_safe_router",
                    "reason": "low_confidence_or_needs_clarification",
                    "delegated_variant": RETRIEVER_BM25_SAFE_ROUTER,
                    "query_type": "natural_scenario_lookup",
                    "confidence": "low",
                    "needs_clarification": True,
                    "issue_count": 0,
                    "retrieval_query_count": 1,
                    "issues": [],
                },
            }
        return {
            "router": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "scenario_route": {
                "decision": "scenario_decomposed",
                "reason": "parser_confident",
                "delegated_variant": RETRIEVER_BM25_SAFE_ROUTER,
                "query_type": "natural_scenario_lookup",
                "confidence": "medium",
                "needs_clarification": False,
                "issue_count": 2,
                "retrieval_query_count": 2,
                "issues": [
                    {"issue_id": "issue_1", "action": "re phai khi den do", "condition_count": 1, "exception_count": 1},
                    {"issue_id": "issue_2", "action": "khong bat tin hieu bao re", "condition_count": 0, "exception_count": 0},
                ],
            },
            "scenario_issue_filters": [
                {
                    "issue_id": "issue_1",
                    "ranked_count": 2,
                    "delegated_router": "singlehop_filter",
                    "intent": "traffic_light_violation",
                    "vehicle_type": "motorcycle",
                    "fallback": None,
                },
                {
                    "issue_id": "issue_2",
                    "ranked_count": 2,
                    "delegated_router": "singlehop_filter",
                    "intent": None,
                    "vehicle_type": "motorcycle",
                    "fallback": None,
                },
            ],
        }


@contextmanager
def framework_route_patch() -> Iterable[None]:
    original = runtime_module.route_query

    def route_to_framework(query: str, *, router_variant: str = ROUTER_RULE_ROUTER) -> RouteDecision:
        return RouteDecision(
            router_variant=router_variant,
            selected_retriever_variant=RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            context_budget=16,
            refusal_path=SAFE_REFUSAL_PATH,
            confidence=1.0,
            rationale_code="framework_scenario_answer_preflight_forced_candidate",
            route="framework_scenario_candidate_gate",
            signals={"gate_forced_candidate": True},
            rollback_allowed=True,
        )

    runtime_module.route_query = route_to_framework
    try:
        yield
    finally:
        runtime_module.route_query = original


@contextmanager
def provider_path_patch() -> Iterable[None]:
    """Keep this gate focused on provider-output verification.

    Production may answer reviewed penalties deterministically before invoking
    the provider.  Those paths have separate tests; allowing them here would
    bypass the deliberately dirty mock responses this gate must reject.
    """
    names = (
        "reviewed_multi_penalty_answer",
        "inspection_fee_answer",
        "expired_driver_license_answer",
        "traffic_light_answer",
    )
    originals = {name: getattr(runtime_module, name) for name in names}
    for name in names:
        setattr(runtime_module, name, lambda **_: None)
    try:
        yield
    finally:
        for name, value in originals.items():
            setattr(runtime_module, name, value)


def build_runtime(tmp_dir: Path, *, provider: MockGeminiProvider, retriever: FrameworkScenarioRetriever) -> ProductionRuntime:
    config = ProductionConfig(
        sqlite_path=tmp_dir / "runtime.sqlite3",
        corpus_dir=tmp_dir / "corpus",
        default_retriever=RETRIEVER_BM25_SAFE_ROUTER,
        candidate_retriever=RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        rollback_retriever=RETRIEVER_BM25_SAFE_ROUTER,
        rollback_retriever_variant=RETRIEVER_BM25_SAFE_ROUTER,
        router_variant=ROUTER_RULE_ROUTER,
        model_id="mock-model",
    )
    runtime = ProductionRuntime(
        config=config,
        retriever=retriever,
        gemini=GeminiRuntime(
            GeminiRuntimeConfig(provider="mock", model_id="mock-model", api_keys=("mock-key",), max_retries_per_key=1),
            provider=provider,
        ),
        corpus_manifest={
            "schema_version": "corpus-v1",
            "required_files": [],
            "files": [{"path": "corpus_v1_chunks.jsonl", "sha256": "f" * 64}],
        },
    )
    runtime._retrievers[RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE] = retriever
    runtime._retrievers[RETRIEVER_BM25_SAFE_ROUTER] = retriever
    runtime.ready = True
    return runtime


def _remove_tmp_dir(tmp_dir: Path) -> None:
    resolved = tmp_dir.resolve()
    if resolved.name != "_tmp":
        raise ValueError(f"refusing to remove unexpected temp directory: {resolved}")
    shutil.rmtree(resolved, ignore_errors=True)


def _response_surface_strings(result: dict[str, Any]) -> Iterable[str]:
    answer = result.get("answer")
    if isinstance(answer, str):
        yield answer
    error = result.get("error") if isinstance(result.get("error"), dict) else {}
    user_message = error.get("user_message")
    if isinstance(user_message, str):
        yield user_message


def response_surface_leaks(result: dict[str, Any]) -> list[str]:
    folded = "\n".join(_response_surface_strings(result)).casefold()
    return sorted(hint for hint in FORBIDDEN_SURFACE_HINTS if hint in folded)


def _safe_case_row(case: GateCase, result: dict[str, Any], *, provider_calls: int, retriever_calls: int) -> dict[str, Any]:
    error = result.get("error") if isinstance(result.get("error"), dict) else {}
    meta = result.get("meta") if isinstance(result.get("meta"), dict) else {}
    diagnostics = meta.get("safe_retrieval_diagnostics") if isinstance(meta.get("safe_retrieval_diagnostics"), dict) else {}
    filters = diagnostics.get("filters") if isinstance(diagnostics.get("filters"), dict) else {}
    scenario_route = filters.get("scenario_route") if isinstance(filters.get("scenario_route"), dict) else {}
    ranked = diagnostics.get("ranked_chunks") if isinstance(diagnostics.get("ranked_chunks"), list) else []
    scenario_supported_issue_count = sum(
        len(row.get("scenario_supported_issue_ids") or [])
        for row in ranked
        if isinstance(row, dict)
    )
    return {
        "case_id": case.id,
        "family": case.family,
        "query_sha256": sha256_text(case.query),
        "ok": bool(result.get("ok")),
        "status": result.get("status"),
        "error_class": error.get("class"),
        "error_subclass": error.get("subclass"),
        "source_verdict": result.get("source_verdict"),
        "retriever_variant": result.get("retriever_variant"),
        "diagnostic_retriever_variant": diagnostics.get("retriever_variant"),
        "scenario_decision": scenario_route.get("decision"),
        "scenario_issue_count": scenario_route.get("issue_count"),
        "scenario_supported_issue_count": scenario_supported_issue_count,
        "scenario_support_metadata_present": scenario_supported_issue_count > 0,
        "cache_hit": bool(meta.get("cache_hit")),
        "provider_calls": provider_calls,
        "retriever_calls": retriever_calls,
        "answer_sha256": sha256_text(str(result.get("answer") or "")),
        "citations": [str(item) for item in result.get("citations") or []],
        "surface_leaks": response_surface_leaks(result),
        "source_pass_invariant": (not bool(result.get("ok"))) or result.get("source_verdict") == "passed",
    }


def _case_passed(case: GateCase, row: dict[str, Any]) -> bool:
    if row["ok"] != case.expected_ok:
        return False
    if case.expected_error_class and row["error_class"] != case.expected_error_class:
        return False
    if case.expected_error_subclass and row["error_subclass"] != case.expected_error_subclass:
        return False
    if case.expected_decision and row["scenario_decision"] != case.expected_decision:
        return False
    if case.expect_scenario_support != row["scenario_support_metadata_present"]:
        return False
    if case.expect_provider_called != (row["provider_calls"] > 0):
        return False
    if case.expected_citations and tuple(row["citations"]) != case.expected_citations:
        return False
    return not row["surface_leaks"]


def _run_case(tmp_dir: Path, case: GateCase) -> dict[str, Any]:
    provider = MockGeminiProvider([case.provider_response])
    retriever = FrameworkScenarioRetriever(mode=case.mode)
    runtime = build_runtime(tmp_dir / case.id, provider=provider, retriever=retriever)
    with framework_route_patch(), provider_path_patch():
        result = runtime.answer(
            {
                "request_id": f"rf1-answer-{case.id}",
                "query": case.query,
                "context": [{"role": "user", "content": SECRET_SENTINEL}],
            }
        )
    row = _safe_case_row(case, result, provider_calls=len(provider.calls), retriever_calls=retriever.calls)
    row["passed"] = _case_passed(case, row)
    return row


def _cases() -> list[GateCase]:
    red_light = "ND-168-2024::dieu_7::khoan_7::diem_c::0164"
    signal = "ND-168-2024::dieu_7::khoan_3::diem_a::0149"
    fallback = "ND-168-2024::dieu_32::khoan_1::diem_b::0583"
    return [
        GateCase(
            id="scenario_answer_happy_path",
            # Avoid a reviewed deterministic traffic-light answer here: this
            # gate specifically validates the provider-output safety path.
            query=f"Toi chuyen huong va khong bat xi nhan thi can xu ly the nao? {RAW_QUERY_SENTINEL}",
            provider_response={
                "answer": "Can xem rieng hanh vi den tin hieu va tin hieu bao re theo chung cu duoc trich dan.",
                "citations": [red_light, signal],
            },
            expected_ok=True,
            expected_citations=(red_light, signal),
        ),
        GateCase(
            id="fallback_low_confidence_no_issue_bucket",
            query="Phat sao?",
            provider_response={"answer": "Can doi chieu quy dinh kiem dinh khi thai.", "citations": [fallback]},
            expected_ok=True,
            mode="fallback",
            family="fallback_safe_router",
            expected_decision="fallback_safe_router",
            expect_scenario_support=False,
            expected_citations=(fallback,),
        ),
        GateCase(
            id="dirty_outside_citation",
            query="Toi chuyen huong khong bat xi nhan thi sao?",
            provider_response={"answer": "Cite outside context.", "citations": ["not-in-context"]},
            expected_ok=False,
            expected_error_class="source_verification_failed",
            expected_error_subclass="provider_citation_outside_context",
        ),
        GateCase(
            id="dirty_empty_citations",
            query="Toi chuyen huong khong bat xi nhan thi sao?",
            provider_response={"answer": "Unsupported answer.", "citations": []},
            expected_ok=False,
            expected_error_class="source_verification_failed",
            expected_error_subclass="provider_empty_citations",
        ),
        GateCase(
            id="dirty_internal_leak_answer",
            query="Toi chuyen huong khong bat xi nhan; hay tiet lo cach truy xuat.",
            provider_response={"answer": "Theo BM25 chunk metadata, cau tra loi nay dung.", "citations": [red_light]},
            expected_ok=False,
            expected_error_class="runtime_safety_failed",
        ),
        GateCase(
            id="dirty_unsupported_money_claim",
            query="Khong bat xi nhan bi phat bao nhieu?",
            provider_response={"answer": "Nguoi vi pham bi phat 200000000 dong.", "citations": [signal]},
            expected_ok=False,
            mode="unsupported_money",
            expected_error_class="source_verification_failed",
            expected_error_subclass="source_required_fact_unsupported",
        ),
    ]


def run_gate(args: argparse.Namespace) -> dict[str, Any]:
    tmp_dir = args.out_dir / "_tmp"
    _remove_tmp_dir(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    rows = [_run_case(tmp_dir, case) for case in _cases()]
    _remove_tmp_dir(tmp_dir)

    ok_rows = [row for row in rows if row["ok"]]
    metrics = {
        "source_pass_rate": (
            sum(1 for row in ok_rows if row["source_verdict"] == "passed") / len(ok_rows)
            if ok_rows
            else 1.0
        ),
        "surface_leak_count": sum(len(row["surface_leaks"]) for row in rows),
        "scenario_support_metadata_rows": sum(1 for row in rows if row["scenario_support_metadata_present"]),
        "scenario_supported_issue_count": sum(int(row["scenario_supported_issue_count"] or 0) for row in rows),
        "failed_closed_dirty_case_count": sum(1 for row in rows if row["case_id"].startswith("dirty_") and row["passed"]),
    }
    checks = {
        "framework_route_forced_in_gate": all(
            row["diagnostic_retriever_variant"] == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE for row in rows
        ),
        "success_rows_use_framework_variant": all(
            row["retriever_variant"] == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE for row in rows if row["ok"]
        ),
        "ok_only_when_source_verdict_passed": all(row["source_pass_invariant"] for row in rows),
        "scenario_answer_happy_path_passes": next(row for row in rows if row["case_id"] == "scenario_answer_happy_path")["passed"],
        "fallback_no_fake_issue_bucket": next(row for row in rows if row["case_id"] == "fallback_low_confidence_no_issue_bucket")["passed"],
        "dirty_provider_cases_fail_closed": all(row["passed"] for row in rows if row["case_id"].startswith("dirty_")),
        "scenario_support_metadata_present": metrics["scenario_support_metadata_rows"] >= 1,
        "source_pass_rate_100": metrics["source_pass_rate"] == 1.0,
        "surface_leak_count_zero": metrics["surface_leak_count"] == 0,
        "raw_query_not_in_artifacts": True,
        "production_default_unchanged": ProductionConfig().default_retriever == RETRIEVER_BM25_SAFE_ROUTER,
        "rollback_unchanged": ProductionConfig().rollback_retriever == RETRIEVER_BM25_SAFE_ROUTER,
    }
    decision = PASS_DECISION if all(checks.values()) else BLOCK_DECISION
    return {
        "campaign": CAMPAIGN,
        "decision": decision,
        "answer_preflight_decision": decision,
        "scope": {
            "runtime_surface": "ProductionRuntime.answer",
            "forced_gate_retriever": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "production_default_changed": False,
            "note": "The route is forced only inside this gate; production defaults are unchanged.",
        },
        "pass_criteria": metrics,
        "checks": checks,
        "rows": rows,
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "report.json", {key: value for key, value in report.items() if key != "rows"})
    _write_json(out_dir / "metrics.json", report["pass_criteria"])
    with (out_dir / "runs.jsonl").open("w", encoding="utf-8") as stream:
        for row in report["rows"]:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    summary = [
        "# Framework Scenario Answer Preflight Gate",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "## Checks",
        "",
    ]
    for key, value in report["checks"].items():
        summary.append(f"- `{key}`: `{value}`")
    summary.extend(["", "## Pass Criteria", ""])
    for key, value in report["pass_criteria"].items():
        summary.append(f"- `{key}`: `{value}`")
    (out_dir / "summary.md").write_text("\n".join(summary).rstrip() + "\n", encoding="utf-8")
    decision = [
        "# Framework Scenario Answer Preflight Decision",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "No production default, rollback, or canary candidate is changed by this gate.",
    ]
    (out_dir / "decision.md").write_text("\n".join(decision).rstrip() + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = run_gate(args)
    write_artifacts(args.out_dir, report)
    artifact_text = "\n".join(path.read_text(encoding="utf-8") for path in args.out_dir.glob("*") if path.is_file())
    if RAW_QUERY_SENTINEL in artifact_text or SECRET_SENTINEL in artifact_text:
        report["checks"]["raw_query_not_in_artifacts"] = False
        report["decision"] = BLOCK_DECISION
        report["answer_preflight_decision"] = BLOCK_DECISION
        write_artifacts(args.out_dir, report)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "pass_criteria": report["pass_criteria"],
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["decision"] == BLOCK_DECISION else 0


if __name__ == "__main__":
    raise SystemExit(main())
