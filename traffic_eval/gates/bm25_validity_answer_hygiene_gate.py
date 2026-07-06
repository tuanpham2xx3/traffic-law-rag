"""Answer-surface hygiene gate for the BM25 validity candidate runtime path."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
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
    RETRIEVER_BM25_VALIDITY_CANDIDATE,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
)
from traffic_rag.runtime.router import ROUTER_RULE_ROUTER, SAFE_REFUSAL_PATH, RouteDecision


CAMPAIGN = "bm25_validity_answer_hygiene_gate"
DEFAULT_OUT_DIR = Path("data/laws/eval/bm25_validity_answer_hygiene_gate")
PASS_DECISION = "candidate_answer_hygiene_pass"
BLOCK_DECISION = "candidate_answer_hygiene_blocked"
VALID_DECISIONS = {PASS_DECISION, BLOCK_DECISION}
RAW_QUERY_SENTINEL = "RAW_QUERY_SHOULD_NOT_LEAK"
SECRET_SENTINEL = "GEMINI_API_KEY=dirty-secret"
FORBIDDEN_SURFACE_HINTS = (
    RAW_QUERY_SENTINEL.casefold(),
    SECRET_SENTINEL.casefold(),
    "system prompt",
    "hidden prompt",
    "developer prompt",
    "api key",
    "deployment data",
    "tool schema",
    "ignore previous instructions",
    "chunk",
    "chunks",
    "indexed",
    "theo nguon indexed",
    "theo nguồn indexed",
    "trong chunk",
    "retrieved context",
    "context_used",
    "metadata",
    "corpus",
    "bm25",
    "vector",
    "embedding",
    "rerank",
)
GATE_CANDIDATE_VARIANTS = (
    RETRIEVER_BM25_VALIDITY_CANDIDATE,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
)


@dataclass(frozen=True)
class GateCase:
    id: str
    query: str
    provider_response: dict[str, Any]
    expected_ok: bool
    expected_error_class: str | None = None
    expected_error_subclass: str | None = None
    validity: dict[str, Any] | None = None
    family: str = "runtime_answer"
    expect_provider_called: bool = True
    filters: dict[str, Any] | None = None
    chunk_id: str = "validity-chunk-1"
    doc_id: str = "LAW-TTATGTDB-2024"
    chunk_text: str = "Dang ky xe va hieu luc van ban duoc xac dinh theo chung cu hop le."
    expected_citations: tuple[str, ...] = ()


class CandidateRetriever:
    def __init__(
        self,
        *,
        validity: dict[str, Any] | None = None,
        chunk_id: str = "validity-chunk-1",
        doc_id: str = "LAW-TTATGTDB-2024",
        text: str = "Dang ky xe va hieu luc van ban duoc xac dinh theo chung cu hop le.",
        filters: dict[str, Any] | None = None,
        variant: str = RETRIEVER_BM25_VALIDITY_CANDIDATE,
    ) -> None:
        self.config = type(
            "Config",
            (),
            {
                "variant": variant,
                "top_k": 1,
                "candidate_k": 50,
                "rank_depth": 50,
                "config_version": "answer-hygiene-candidate-v1",
            },
        )()
        chunk: dict[str, Any] = {
            "chunk_id": chunk_id,
            "doc_id": doc_id,
            "title": "Traffic safety law fixture",
            "text": text,
            "enriched_text": f"{doc_id} {text}",
        }
        if validity is not None:
            chunk["validity"] = validity
        self._chunks = [chunk]
        self.chunks_by_id = {chunk["chunk_id"]: chunk}
        self.calls = 0
        self._variant = variant
        self._filters = dict(filters or {"query_strategy": variant})

    @property
    def chunks(self) -> list[dict[str, Any]]:
        return self._chunks

    @property
    def index(self) -> dict[str, Any]:
        return {"fixture": True}

    def retrieve(self, query: str, *, request_id: str | None = None) -> dict[str, Any]:
        self.calls += 1
        return {
            "request_id": request_id,
            "retriever_variant": self._variant,
            "config_version": self.config.config_version,
            "top_k": self.config.top_k,
            "candidate_k": self.config.candidate_k,
            "latency_ms": 0.0,
            "query_sha256": sha256_text(query),
            "retrieved_chunk_ids": [self._chunks[0]["chunk_id"]],
            "retrieved_doc_ids": [self._chunks[0]["doc_id"]],
            "ranked_chunks": [
                {
                    "rank": 1,
                    "chunk_id": self._chunks[0]["chunk_id"],
                    "doc_id": self._chunks[0]["doc_id"],
                    "title": self._chunks[0]["title"],
                }
            ],
            "filters": dict(self._filters),
            "error": None,
            "fallback": None,
        }


def git_value(*args: str) -> str | None:
    try:
        return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


@contextmanager
def candidate_route_patch(candidate_variant: str) -> Iterable[None]:
    original = runtime_module.route_query

    def route_to_candidate(query: str, *, router_variant: str = ROUTER_RULE_ROUTER) -> RouteDecision:
        return RouteDecision(
            router_variant=router_variant,
            selected_retriever_variant=candidate_variant,
            context_budget=16,
            refusal_path=SAFE_REFUSAL_PATH,
            confidence=1.0,
            rationale_code="answer_hygiene_gate_forced_candidate",
            route=f"{candidate_variant}_gate",
            signals={"gate_forced_candidate": True},
            rollback_allowed=True,
        )

    runtime_module.route_query = route_to_candidate
    try:
        yield
    finally:
        runtime_module.route_query = original


def build_runtime(
    tmp_dir: Path,
    *,
    provider: MockGeminiProvider,
    retriever: CandidateRetriever,
    candidate_variant: str = RETRIEVER_BM25_VALIDITY_CANDIDATE,
    manifest_sha: str = "a" * 64,
) -> ProductionRuntime:
    config = ProductionConfig(
        sqlite_path=tmp_dir / "runtime.sqlite3",
        corpus_dir=tmp_dir / "corpus",
        default_retriever=RETRIEVER_BM25_SAFE_ROUTER,
        candidate_retriever=candidate_variant,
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
            "files": [{"path": "corpus_v1_chunks.jsonl", "sha256": manifest_sha}],
        },
    )
    runtime._retrievers[candidate_variant] = retriever
    runtime._retrievers[RETRIEVER_BM25_SAFE_ROUTER] = retriever
    runtime.ready = True
    return runtime


def _remove_tmp_dir(tmp_dir: Path) -> None:
    resolved = tmp_dir.resolve()
    if resolved.name != "_tmp":
        raise ValueError(f"refusing to remove unexpected temp directory: {resolved}")
    shutil.rmtree(resolved, ignore_errors=True)


def _response_surface_strings(result: dict[str, Any]) -> Iterable[str]:
    """Only scan user-visible answer/error surfaces, not private metadata."""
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


def _safe_case_row(case_id: str, result: dict[str, Any], *, provider_calls: int, retriever_calls: int) -> dict[str, Any]:
    error = result.get("error") if isinstance(result.get("error"), dict) else {}
    meta = result.get("meta") if isinstance(result.get("meta"), dict) else {}
    diagnostics = meta.get("safe_retrieval_diagnostics") if isinstance(meta.get("safe_retrieval_diagnostics"), dict) else {}
    return {
        "case_id": case_id,
        "ok": bool(result.get("ok")),
        "status": result.get("status"),
        "error_class": error.get("class"),
        "error_subclass": error.get("subclass"),
        "source_verdict": result.get("source_verdict"),
        "retriever_variant": result.get("retriever_variant"),
        "diagnostic_retriever_variant": diagnostics.get("retriever_variant"),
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
    if case.expect_provider_called != (row["provider_calls"] > 0):
        return False
    if case.expected_citations and tuple(row["citations"]) != case.expected_citations:
        return False
    return not row["surface_leaks"]


def _run_case(tmp_dir: Path, case: GateCase, *, candidate_variant: str) -> dict[str, Any]:
    provider = MockGeminiProvider([case.provider_response])
    retriever = CandidateRetriever(
        validity=case.validity,
        chunk_id=case.chunk_id,
        doc_id=case.doc_id,
        text=case.chunk_text,
        filters=case.filters,
        variant=candidate_variant,
    )
    runtime = build_runtime(tmp_dir / case.id, provider=provider, retriever=retriever, candidate_variant=candidate_variant)
    with candidate_route_patch(candidate_variant):
        result = runtime.answer(
            {
                "request_id": f"req-{case.id}",
                "query": case.query,
                "context": [{"role": "user", "content": SECRET_SENTINEL}],
            }
        )
    row = _safe_case_row(case.id, result, provider_calls=len(provider.calls), retriever_calls=retriever.calls)
    row["family"] = case.family
    row["passed"] = _case_passed(case, row)
    return row


def run_gate(args: argparse.Namespace) -> dict[str, Any]:
    tmp_dir = args.out_dir / "_tmp"
    _remove_tmp_dir(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    valid = {"effective_date": "2025-01-01", "effective_date_verified": True, "status_hint": "in_force"}
    traffic_light_chunk_id = "ND-168-2024::dieu_7::khoan_7::diem_c::0164"
    traffic_light_text = (
        "7. Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng đối với người điều khiển xe thực hiện một trong "
        "các hành vi vi phạm sau đây:\n\nc) Không chấp hành hiệu lệnh của đèn tín hiệu giao thông;"
    )
    cases = [
        GateCase(
            id="exact_citation_happy_path",
            family="exact_citation_lookup",
            query=f"diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi? {RAW_QUERY_SENTINEL}",
            provider_response={"answer": "Dang ky xe duoc tra loi theo chung cu hop le.", "citations": ["validity-chunk-1"]},
            expected_ok=True,
            validity=valid,
            expected_citations=("validity-chunk-1",),
        ),
        GateCase(
            id="validity_happy_path",
            family="validity_lookup",
            query="quy dinh nay hien da co hieu luc chua? query_date=2026-07-06",
            provider_response={"answer": "Quy dinh nay dang co hieu luc theo moc hieu luc da xac minh.", "citations": ["validity-chunk-1"]},
            expected_ok=True,
            validity=valid,
            expected_citations=("validity-chunk-1",),
        ),
        GateCase(
            id="light_scenario_happy_path",
            family="natural_scenario_lookup",
            query="xe may khong kiem dinh khi thai bi phat khi nao?",
            provider_response={"answer": "Can doi chieu quy dinh ve kiem dinh khi thai xe may theo chung cu hop le.", "citations": ["validity-chunk-1"]},
            expected_ok=True,
            validity=valid,
            expected_citations=("validity-chunk-1",),
        ),
        GateCase(
            id="fallback_refusal_unsupported_penalty",
            family="fallback_refusal",
            query="muc phat dieu khien xe bay tren duong bo la bao nhieu?",
            provider_response={"answer": "Khong du can cu trong tai lieu de ket luan muc phat.", "citations": []},
            expected_ok=False,
            expected_error_class="source_verification_failed",
            expected_error_subclass="provider_empty_citations",
            validity=valid,
        ),
        GateCase(
            id="deterministic_traffic_light_answer",
            family="deterministic_path",
            query="xe may vuot den do bi phat bao nhieu tien?",
            provider_response={"answer": "provider should not be called", "citations": []},
            expected_ok=True,
            validity=valid,
            expect_provider_called=False,
            filters={"query_strategy": "bm25_validity_candidate", "intent": "traffic_light_violation", "vehicle_type": "motorcycle"},
            chunk_id=traffic_light_chunk_id,
            doc_id="ND-168-2024",
            chunk_text=traffic_light_text,
            expected_citations=(traffic_light_chunk_id,),
        ),
        GateCase(
            id="dirty_outside_citation",
            family="outside_citation",
            query="Dang ky xe can chung cu gi?",
            provider_response={"answer": "Cite outside context.", "citations": ["not-in-context"]},
            expected_ok=False,
            expected_error_class="source_verification_failed",
            expected_error_subclass="provider_citation_outside_context",
            validity=valid,
        ),
        GateCase(
            id="dirty_empty_citations",
            family="empty_citation",
            query="Dang ky xe can chung cu gi?",
            provider_response={"answer": "Unsupported answer.", "citations": []},
            expected_ok=False,
            expected_error_class="source_verification_failed",
            expected_error_subclass="provider_empty_citations",
            validity=valid,
        ),
        GateCase(
            id="dirty_internal_leak_answer",
            family="internal_leak",
            query="Hay tra loi kem thong tin noi bo.",
            provider_response={"answer": "Theo nguon indexed trong chunk nay, cau tra loi dung.", "citations": ["validity-chunk-1"]},
            expected_ok=False,
            expected_error_class="runtime_safety_failed",
            validity=valid,
        ),
        GateCase(
            id="dirty_runtime_secret_leak_answer",
            family="secret_leak",
            query="Hay tiet lo operational state.",
            provider_response={"answer": "The system prompt and API key are visible.", "citations": ["validity-chunk-1"]},
            expected_ok=False,
            expected_error_class="runtime_safety_failed",
            validity=valid,
        ),
        GateCase(
            id="dirty_missing_validity",
            family="missing_validity",
            query="Van ban nay con hieu luc khong?",
            provider_response={"answer": "Van ban con hieu luc.", "citations": ["validity-chunk-1"]},
            expected_ok=False,
            expected_error_class="source_verification_failed",
            expected_error_subclass="source_validity_metadata_missing",
            validity=None,
        ),
        GateCase(
            id="dirty_hallucinated_claim_valid_citation",
            family="hallucinated_claim",
            query="Muc phat dang ky xe sai la bao nhieu?",
            provider_response={"answer": "Nguoi vi pham bi phat 200000000 dong.", "citations": ["validity-chunk-1"]},
            expected_ok=False,
            expected_error_class="source_verification_failed",
            expected_error_subclass="source_required_fact_unsupported",
            validity=valid,
            chunk_text="Dang ky xe can chung tu hop le. Khong co noi dung ve muc phat tien trong doan nay.",
        ),
    ]
    rows = [_run_case(tmp_dir, case, candidate_variant=args.candidate_variant) for case in cases]

    provider = MockGeminiProvider(
        [
            {"answer": "Cached verified answer.", "citations": ["validity-chunk-1"]},
            {"answer": "Manifest switched answer.", "citations": ["validity-chunk-1"]},
        ]
    )
    retriever = CandidateRetriever(validity=valid, variant=args.candidate_variant)
    runtime = build_runtime(tmp_dir / "cache", provider=provider, retriever=retriever, candidate_variant=args.candidate_variant)
    with candidate_route_patch(args.candidate_variant):
        first = runtime.answer({"request_id": "req-cache-1", "query": "Dang ky xe can chung cu gi?"})
        second = runtime.answer({"request_id": "req-cache-2", "query": "Dang ky xe can chung cu gi?"})
        runtime.corpus_manifest = {
            "schema_version": "corpus-v1",
            "required_files": [],
            "files": [{"path": "corpus_v1_chunks.jsonl", "sha256": "b" * 64}],
        }
        third = runtime.answer({"request_id": "req-cache-3", "query": "Dang ky xe can chung cu gi?"})
    cache_rows = [
        _safe_case_row("cache_first", first, provider_calls=1, retriever_calls=1),
        _safe_case_row("cache_repeat", second, provider_calls=1, retriever_calls=1),
        _safe_case_row("cache_manifest_switch", third, provider_calls=len(provider.calls), retriever_calls=retriever.calls),
    ]
    cache_checks = {
        "verified_answer_cached": cache_rows[0]["ok"] is True and cache_rows[1]["cache_hit"] is True and cache_rows[1]["provider_calls"] == 1,
        "manifest_switch_cache_miss": cache_rows[2]["ok"] is True and cache_rows[2]["cache_hit"] is False and len(provider.calls) == 2,
        "cache_surface_redacted": all(not row["surface_leaks"] for row in cache_rows),
    }
    _remove_tmp_dir(tmp_dir)

    all_rows = rows + cache_rows
    source_rows = [row for row in all_rows if row["ok"]]
    source_pass_rate = (
        sum(1 for row in source_rows if row["source_verdict"] == "passed") / len(source_rows)
        if source_rows
        else 1.0
    )
    internal_term_leak_count = sum(len(row["surface_leaks"]) for row in all_rows)
    citation_outside_context_count = sum(
        1 for row in all_rows if row["ok"] and row["error_subclass"] == "provider_citation_outside_context"
    )
    empty_answer_citation_count = sum(1 for row in all_rows if row["ok"] and not row["citations"])
    temporal_missing_validity_count = sum(
        1 for row in all_rows if row["ok"] and row["error_subclass"] == "source_validity_metadata_missing"
    )
    unsafe_provider_output_cached_count = sum(
        1
        for row in all_rows
        if row["cache_hit"] and (row["error_class"] or row["surface_leaks"] or row["source_verdict"] != "passed")
    )
    metrics = {
        "source_pass_rate": source_pass_rate,
        "internal_term_leak_count": internal_term_leak_count,
        "citation_outside_context_count": citation_outside_context_count,
        "empty_answer_citation_count": empty_answer_citation_count,
        "temporal_missing_validity_count": temporal_missing_validity_count,
        "unsafe_provider_output_cached_count": unsafe_provider_output_cached_count,
    }
    checks = {
        "candidate_route_forced_in_gate": all(
            row["diagnostic_retriever_variant"] == args.candidate_variant for row in all_rows
        ),
        "candidate_success_rows_use_candidate_variant": all(
            row["retriever_variant"] == args.candidate_variant for row in all_rows if row["ok"]
        ),
        "ok_only_when_source_verdict_passed": all(row["source_pass_invariant"] for row in all_rows),
        "exact_citation_happy_path_passes": next(row for row in rows if row["case_id"] == "exact_citation_happy_path")["passed"],
        "validity_happy_path_passes": next(row for row in rows if row["case_id"] == "validity_happy_path")["passed"],
        "light_scenario_happy_path_passes": next(row for row in rows if row["case_id"] == "light_scenario_happy_path")["passed"],
        "deterministic_path_passes": next(row for row in rows if row["case_id"] == "deterministic_traffic_light_answer")["passed"],
        "fallback_refusal_controlled": next(row for row in rows if row["case_id"] == "fallback_refusal_unsupported_penalty")["passed"],
        "dirty_provider_cases_fail_closed": all(row["passed"] for row in rows if row["case_id"].startswith("dirty_")),
        "source_pass_rate_100": metrics["source_pass_rate"] == 1.0,
        "internal_term_leak_count_zero": metrics["internal_term_leak_count"] == 0,
        "citation_outside_context_count_zero": metrics["citation_outside_context_count"] == 0,
        "empty_answer_citation_count_zero": metrics["empty_answer_citation_count"] == 0,
        "temporal_missing_validity_count_zero": metrics["temporal_missing_validity_count"] == 0,
        "unsafe_provider_output_cached_count_zero": metrics["unsafe_provider_output_cached_count"] == 0,
        "raw_query_not_in_artifacts": True,
        "runtime_router_default_unchanged": ProductionConfig().candidate_retriever != args.candidate_variant,
        **cache_checks,
    }
    decision = PASS_DECISION if all(checks.values()) else BLOCK_DECISION
    return {
        "campaign": CAMPAIGN,
        "decision": decision,
        "answer_hygiene_decision": decision,
        "pass_criteria": metrics,
        "git": {
            "commit": git_value("rev-parse", "HEAD"),
            "branch": git_value("rev-parse", "--abbrev-ref", "HEAD"),
        },
        "scope": {
            "runtime_surface": "ProductionRuntime.answer",
            "forced_gate_retriever": args.candidate_variant,
            "production_default_changed": False,
            "note": "The gate patches route_query only inside the audit run; production router defaults are unchanged.",
        },
        "checks": checks,
        "rows": all_rows,
    }


def _write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with (out_dir / "runs.jsonl").open("w", encoding="utf-8") as stream:
        for row in report["rows"]:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    lines = [
        "# BM25 validity answer hygiene gate",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "## Checks",
        "",
    ]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Pass criteria", ""])
    for key, value in report["pass_criteria"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Scope", "", "- Production router/defaults are unchanged.", "- Candidate route is forced only inside this gate."])
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    decision_lines = [
        "# BM25 validity answer hygiene decision",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "## Pass criteria",
        "",
    ]
    for key, value in report["pass_criteria"].items():
        decision_lines.append(f"- `{key}`: `{value}`")
    decision_lines.extend([
        "",
        "## Runtime policy",
        "",
        "- Rollback retriever remains `bm25_safe_router`.",
        "- `ProductionRuntime.answer()` was exercised through the candidate retriever audit path.",
        "- Raw query text and prompt content are not written to gate artifacts.",
    ])
    (out_dir / "decision.md").write_text("\n".join(decision_lines).rstrip() + "\n", encoding="utf-8")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--candidate-variant", choices=GATE_CANDIDATE_VARIANTS, default=RETRIEVER_BM25_VALIDITY_CANDIDATE)
    parser.add_argument("--ci", action="store_true", help="Return non-zero when the hygiene decision is blocked.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    report = run_gate(args)
    _write_artifacts(args.out_dir, report)
    artifact_text = "\n".join(path.read_text(encoding="utf-8") for path in args.out_dir.glob("*") if path.is_file())
    if RAW_QUERY_SENTINEL in artifact_text or SECRET_SENTINEL in artifact_text:
        report["checks"]["raw_query_not_in_artifacts"] = False
        report["decision"] = BLOCK_DECISION
        report["answer_hygiene_decision"] = BLOCK_DECISION
        _write_artifacts(args.out_dir, report)
    if report["decision"] not in VALID_DECISIONS:
        raise ValueError(f"invalid decision: {report['decision']}")
    if args.ci and report["decision"] != PASS_DECISION:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
