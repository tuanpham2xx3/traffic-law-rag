"""RF15 provider-contract fixture gate.

This gate exercises the real ``ProductionRuntime`` route with a deterministic
provider stub.  It is deliberately labelled as a contract simulation: it
proves citation shape, claim-support validation, fail-closed behaviour, and
the unanswerable universe boundary, but it is not evidence about Gemini model
quality or live quota behaviour.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from traffic_eval.gates.rf15_legal_candidate_coverage_gate import scope_decision
from traffic_eval.gold_v2.core import load_cases
from traffic_rag.config import ProductionConfig
from traffic_rag.runtime import ProductionRuntime
from traffic_rag.runtime.gemini import GeminiRuntime, GeminiRuntimeConfig
from traffic_rag.runtime.legal_candidate_gate import evaluate_legal_candidate_gate
from traffic_rag.runtime.legal_candidate_selector import (
    SELECTOR_VERSION,
    select_claim_aware_evidence,
)
from traffic_rag.runtime.legal_claims import CLAIM_DECOMPOSITION_VERSION, build_evidence_claim_plan
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig
from traffic_rag.runtime.source_verification import normalize_text


GATE_VERSION = "rf15-provider-fixture-gate-v1"
DEFAULT_GOLD_PATHS = (
    Path("evals/gold/dev.yaml"),
    Path("evals/gold/validation.yaml"),
    Path("evals/gold/test.yaml"),
)
DEFAULT_CHUNKS_PATH = Path("data/laws/chunks/corpus_v1_chunks.jsonl")
_RF15_ENV_NAMES = (
    "TRAFFIC_RAG_RF15_ENABLED",
    "TRAFFIC_RAG_RF15_MODE",
    "TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_MODE",
    "TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_CANARY_PERCENT",
)
_PROMPT_QUERY_MARKER = "Untrusted user question:"
_SAFETY_TOKENS = frozenset({
    "chunk", "chunks", "metadata", "corpus", "context", "retrieved",
    "indexed", "embedding", "bm25", "vector",
})


def _query_hmac(query: str, key: str) -> str:
    return hmac.new(key.encode("utf-8"), query.encode("utf-8"), hashlib.sha256).hexdigest()


def _fixture_answer(chunk: dict[str, Any]) -> str:
    """Create a conservative source-shaped answer without inventing numbers."""

    raw = str(chunk.get("text") or chunk.get("content") or chunk.get("excerpt") or "")
    tokens: list[str] = []
    for token in normalize_text(raw).split():
        if token.isdigit() or token in _SAFETY_TOKENS:
            continue
        tokens.append(token)
        if len(tokens) >= 10:
            break
    return " ".join(tokens) or "co can cu phap ly"


def _prompt_query(prompt: str) -> str:
    tail = prompt.rsplit(_PROMPT_QUERY_MARKER, 1)[-1].strip()
    value, _ = json.JSONDecoder().raw_decode(tail)
    if not isinstance(value, str):
        raise ValueError("fixture prompt query is not a JSON string")
    return value


def _prompt_json_field(prompt: str, marker: str) -> Any:
    tail = prompt.rsplit(marker, 1)[-1].strip()
    value, _ = json.JSONDecoder().raw_decode(tail)
    return value


class _FixtureProvider:
    """Provider stub that returns only precomputed, selector-backed payloads."""

    def __init__(self, responses: dict[str, dict[str, Any]]) -> None:
        self.responses = responses
        self.calls: list[str] = []

    def generate(self, *, prompt: str, model_id: str, api_key: str, timeout_seconds: float) -> dict[str, Any]:
        query = _prompt_query(prompt)
        self.calls.append(query)
        if query in self.responses:
            return dict(self.responses[query])
        # Reviewed RF15 profiles may fan out into a scenario retrieval query
        # before reaching the provider.  Keep those calls deterministic too,
        # while reserving claim_support for the candidate responses prepared
        # above.
        allowed = _prompt_json_field(prompt, "Allowed citation ids:")
        evidence = _prompt_json_field(prompt, "Untrusted retrieved evidence JSON:")
        first = evidence[0] if isinstance(evidence, list) and evidence else {}
        return {
            "answer": _fixture_answer(first if isinstance(first, dict) else {}),
            "citations": list(allowed[:1]) if isinstance(allowed, list) else [],
        }


@contextmanager
def _serve_flags() -> Iterator[None]:
    previous = {name: os.environ.get(name) for name in _RF15_ENV_NAMES}
    os.environ.update({
        "TRAFFIC_RAG_RF15_ENABLED": "1",
        "TRAFFIC_RAG_RF15_MODE": "serve",
        "TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_MODE": "serve",
        "TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_CANARY_PERCENT": "0",
    })
    try:
        yield
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def _case_fixture_response(
    *,
    query: str,
    retriever: RuntimeRetriever,
) -> tuple[dict[str, Any], dict[str, Any]]:
    retrieval = retriever.retrieve(query)
    pool = [
        retriever.chunks_by_id[chunk_id]
        for chunk_id in retrieval.get("candidate_pool_ids") or ()
        if chunk_id in retriever.chunks_by_id
    ]
    context = [
        retriever.chunks_by_id[chunk_id]
        for chunk_id in retrieval.get("retrieved_chunk_ids") or ()
        if chunk_id in retriever.chunks_by_id
    ]
    gate = evaluate_legal_candidate_gate(
        query,
        retrieval,
        context,
        candidate_pool_chunks=pool or None,
    )
    claim_plan = build_evidence_claim_plan(query)
    selection = select_claim_aware_evidence(
        query,
        retrieval,
        context,
        candidate_pool_chunks=pool or None,
        claim_plan=claim_plan,
        preferred_chunk_ids=gate.admitted_chunk_ids,
    )
    selected_ids = list(selection.admitted_chunk_ids)
    first_chunk = retriever.chunks_by_id[selected_ids[0]] if selected_ids else {}
    response = {
        "answer": _fixture_answer(first_chunk),
        "citations": selected_ids,
        "claim_support": {
            claim_id: list(chunk_ids)
            for claim_id, chunk_ids in selection.claim_support.items()
        },
    }
    preparation = {
        "gate_passed": gate.passed,
        "gate_reason_code": gate.reason_code,
        "selector_passed": selection.passed,
        "selector_reason_code": selection.reason_code,
        "selector_admitted_ids": selected_ids,
        "claim_count": len(claim_plan.required_claims),
    }
    return response, preparation


def _runtime_config(*, chunks_path: Path, out_dir: Path) -> ProductionConfig:
    return ProductionConfig(
        chunks_path=chunks_path,
        corpus_dir=Path("data/laws/runtime/corpus/current"),
        sqlite_path=out_dir / ".fixture-runtime.sqlite3",
        public_hosts=("hoidapgiaothong.pqt69.site",),
        api_hosts=("apihoidapgiaothong.pqt69.site",),
        ops_hosts=("opshoidapgiaothong.pqt69.site",),
        dry_run_auth=True,
    )


def run_fixture(
    *,
    gold_paths: tuple[Path, ...] = DEFAULT_GOLD_PATHS,
    chunks_path: Path = DEFAULT_CHUNKS_PATH,
    out_dir: Path = Path(".tmp/rf15-provider-fixture"),
    hmac_key: str = "rf15-provider-fixture-local",
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    cases = load_cases(gold_paths)
    retriever = RuntimeRetriever(RuntimeRetrieverConfig(chunks_path=chunks_path, top_k=10, candidate_k=50))
    responses: dict[str, dict[str, Any]] = {}
    preparation: dict[str, dict[str, Any]] = {}
    candidate_ids: set[str] = set()
    for case in cases:
        case_id = str(case.get("id") or "")
        query = str(case.get("question") or "")
        if scope_decision(query).disposition != "evidence_candidate":
            continue
        candidate_ids.add(case_id)
        response, prep = _case_fixture_response(query=query, retriever=retriever)
        responses[query] = response
        preparation[case_id] = prep

    provider = _FixtureProvider(responses)
    gemini = GeminiRuntime(
        GeminiRuntimeConfig(
            provider="mock",
            model_id="rf15-provider-fixture",
            api_keys=("rf15-provider-fixture-key",),
            max_retries_per_key=1,
            usage_tracking_enabled=False,
        ),
        provider=provider,
    )
    runtime = ProductionRuntime(
        config=_runtime_config(chunks_path=chunks_path, out_dir=out_dir),
        retriever=retriever,
        gemini=gemini,
    )
    runtime.warm()

    observations: list[dict[str, Any]] = []
    false_open_ids: list[str] = []
    candidate_unanswerable_ids: list[str] = []
    candidate_refused_ids: list[str] = []
    issue_codes: set[str] = set()
    with _serve_flags():
        for case in cases:
            case_id = str(case.get("id") or "")
            query = str(case.get("question") or "")
            disposition = scope_decision(query).disposition or "non_candidate"
            answerable = bool(case.get("answerable"))
            result = runtime.answer({"request_id": f"rf15-fixture-{case_id}", "query": query})
            meta = result.get("meta") if isinstance(result.get("meta"), dict) else {}
            error = result.get("error") if isinstance(result.get("error"), dict) else {}
            source_report = meta.get("source_verification") if isinstance(meta.get("source_verification"), dict) else {}
            for item in source_report.get("issues") or ():
                if isinstance(item, dict) and item.get("code"):
                    issue_codes.add(str(item["code"]))
            has_citations = bool(result.get("citations"))
            if not answerable and (has_citations or result.get("source_verdict") == "passed"):
                false_open_ids.append(case_id)
            if disposition == "evidence_candidate" and not answerable:
                candidate_unanswerable_ids.append(case_id)
            if disposition == "evidence_candidate" and answerable and not result.get("ok"):
                candidate_refused_ids.append(case_id)
            observations.append({
                "case_id": case_id,
                "split": str(case.get("split") or case.get("set") or "unknown"),
                "query_hmac": _query_hmac(query, hmac_key),
                "answerable": answerable,
                "scope_disposition": disposition,
                "ok": bool(result.get("ok")),
                "source_verdict": str(result.get("source_verdict") or ""),
                "error_class": str(error.get("class") or ""),
                "error_subclass": str(error.get("subclass") or ""),
                "citation_count": len(result.get("citations") or ()),
                "provider_attempts": ((meta.get("gemini") or {}).get("provider_attempts") if isinstance(meta.get("gemini"), dict) else 0),
                "prepared": preparation.get(case_id, {}),
            })

    candidate_answerable = sum(
        bool(item["answerable"]) and item["scope_disposition"] == "evidence_candidate"
        for item in observations
    )
    candidate_served = sum(
        item["answerable"] and item["scope_disposition"] == "evidence_candidate" and item["ok"]
        for item in observations
    )
    generation_citation_hit = sum(
        item["answerable"] and item["scope_disposition"] == "evidence_candidate" and item["citation_count"] > 0
        for item in observations
    )
    decision = "pass" if not false_open_ids and not candidate_unanswerable_ids and not candidate_refused_ids and not issue_codes else "blocked"
    report = {
        "gate": GATE_VERSION,
        "decision": decision,
        "contract_simulation": True,
        "live_provider": False,
        "selector_version": SELECTOR_VERSION,
        "claim_decomposition_version": CLAIM_DECOMPOSITION_VERSION,
        "metrics": {
            "gold_total": len(observations),
            "candidate_total": len(candidate_ids),
            "candidate_answerable": candidate_answerable,
            "candidate_served": candidate_served,
            "candidate_provider_refused": len(candidate_refused_ids),
            "candidate_route_unanswerable": len(candidate_unanswerable_ids),
            "false_open": len(false_open_ids),
            "provider_calls": len(provider.calls),
            "generation_citation_hit": generation_citation_hit,
            "generation_citation_denominator": candidate_answerable,
        },
        "failure_ids": {
            "false_open": false_open_ids,
            "candidate_route_unanswerable": candidate_unanswerable_ids,
            "candidate_provider_refused": candidate_refused_ids,
            "issue_codes": sorted(issue_codes),
        },
        "redaction": {
            "raw_queries_persisted": False,
            "query_correlation": "HMAC-SHA256",
            "provider_payload_persisted": False,
        },
        "observations": observations,
    }
    (out_dir / "provider-fixture-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    summary = "\n".join([
        "# RF15 provider fixture gate",
        "",
        f"- Decision: **{decision.upper()}**",
        "- Contract simulation: **true**; live provider: **false**",
        f"- Candidate served: **{candidate_served}/{candidate_answerable}**",
        f"- Generation citation hit: **{generation_citation_hit}/{candidate_answerable}**",
        f"- Provider calls: **{len(provider.calls)}**",
        f"- False-open: **{len(false_open_ids)}**; candidate-route unanswerable: **{len(candidate_unanswerable_ids)}**",
        f"- Selector: `{SELECTOR_VERSION}`; claims: `{CLAIM_DECOMPOSITION_VERSION}`",
        "",
        "This artifact validates the ProductionRuntime/provider/verifier contract with a deterministic stub. It does not replace a live provider E2E or a fresh sealed holdout.",
        "",
    ])
    (out_dir / "summary.md").write_text(summary, encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=Path(".tmp/rf15-provider-fixture"))
    parser.add_argument("--chunks-path", type=Path, default=DEFAULT_CHUNKS_PATH)
    parser.add_argument("--gold-path", action="append", type=Path, dest="gold_paths")
    parser.add_argument("--hmac-key", default="rf15-provider-fixture-local")
    args = parser.parse_args()
    report = run_fixture(
        gold_paths=tuple(args.gold_paths or DEFAULT_GOLD_PATHS),
        chunks_path=args.chunks_path,
        out_dir=args.out_dir,
        hmac_key=args.hmac_key,
    )
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False))
    return 0 if report["decision"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
