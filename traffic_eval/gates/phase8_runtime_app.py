"""Function-based Phase 8 runtime app.

This module is deliberately dependency-free. It provides the same contract a
small API layer would expose, while keeping tests and canary runs local and
deterministic.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from traffic_rag.runtime.gemini import GeminiRuntime, MockGeminiProvider, config_from_env
from traffic_rag.runtime.router import ROUTER_NO_ROUTER, route_query
from traffic_eval.gates.phase8_tracing import build_safe_trace
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_ROUTED_INTENT_RERANK,
    RuntimeRetriever,
    RuntimeRetrieverConfig,
)
from traffic_corpus.provenance import SourcePaths, load_source_provenance
from traffic_rag.runtime.source_verification import VERIFIER_VERSION


PHASE8_RUNTIME_VERSION = "phase8-runtime-app-v1"
MODE_CONTROL = "control"
MODE_CANDIDATE = "candidate"
MODE_SHADOW = "shadow"
SUPPORTED_MODES = {MODE_CONTROL, MODE_CANDIDATE, MODE_SHADOW}


@dataclass(frozen=True)
class Phase8RuntimeConfig:
    mode: str = MODE_CANDIDATE
    router_variant: str = ROUTER_NO_ROUTER
    model_id: str = "gemini-3.1-flash-lite"
    chunks_path: Path = Path("data/laws/chunks/corpus_v1_chunks.jsonl")
    top_k: int = 10
    candidate_k: int = 50
    use_gemini: bool = True
    mock_gemini: bool = True
    source_paths: SourcePaths = field(default_factory=SourcePaths)
    config_version: str = PHASE8_RUNTIME_VERSION


@dataclass(frozen=True)
class RuntimeAppConfig:
    enable_source_verification: bool = True
    model_id: str = "gemini-3.1-flash-lite"
    config_version: str = PHASE8_RUNTIME_VERSION


class RuntimeApp:
    def __init__(
        self,
        *,
        config: RuntimeAppConfig,
        retriever: Any,
        gemini: GeminiRuntime,
        provenance: Any | None,
    ) -> None:
        self.config = config
        self.retriever = retriever
        self.gemini = gemini
        self.provenance = provenance
        self._answer_cache: dict[str, dict[str, Any]] = {}

    def health(self) -> dict[str, Any]:
        return {
            "ok": True,
            "phase": "8",
            "config_version": self.config.config_version,
            "components": {
                "retriever": {
                    "variant": getattr(getattr(self.retriever, "config", None), "variant", ""),
                    "config_version": getattr(getattr(self.retriever, "config", None), "config_version", ""),
                },
                "gemini_runtime": {
                    "provider": self.gemini.config.provider,
                    "model_id": self.gemini.config.model_id,
                    "config_version": self.gemini.config.config_version,
                },
                "source_verification": {
                    "enabled": self.config.enable_source_verification,
                    "version": VERIFIER_VERSION,
                },
            },
        }

    def answer(self, payload: dict[str, Any]) -> dict[str, Any]:
        request_id = str(payload.get("request_id") or uuid.uuid4())
        query = str(payload.get("query") or "")
        if not query.strip():
            return self._error(request_id=request_id, query=query, error_class="bad_request", message="query is required", retryable=False)
        query_sha = _sha256_text(query)
        if query_sha in self._answer_cache:
            cached = dict(self._answer_cache[query_sha])
            cached["request_id"] = request_id
            cached["meta"] = {**cached["meta"], "cache_hit": True, "request_id": request_id}
            return cached
        retrieval = self.retriever.retrieve(query, request_id=request_id)
        prompt = "Return strict JSON only with keys answer, citations, refused."
        generation = self.gemini.generate(
            prompt=prompt,
            query=query,
            request_id=request_id,
            retriever_variant=retrieval.get("retriever_variant"),
            answer_generator_variant="phase8_runtime_app",
        )
        if not generation.get("ok"):
            error_class = str((generation.get("error") or {}).get("class") or "provider_error")
            return self._error(request_id=request_id, query=query, error_class=error_class, message="gemini runtime failed closed", retryable=error_class in {"rate_limit", "quota_exceeded", "all_keys_exhausted"})
        result = {
            "ok": True,
            "status": "ok",
            "request_id": request_id,
            "answer": generation["answer"],
            "citations": generation["citations"],
            "refused": False,
            "source_verdict": "not_evaluated",
            "retriever_variant": retrieval.get("retriever_variant"),
            "model_id": self.gemini.config.model_id,
            "meta": {
                "request_id": request_id,
                "query_sha256": query_sha,
                "cache_hit": False,
                "retrieved_chunk_ids": retrieval.get("retrieved_chunk_ids") or [],
                "provider_error_class": "",
            },
            "error": None,
        }
        self._answer_cache[query_sha] = result
        return result

    def _error(self, *, request_id: str, query: str, error_class: str, message: str, retryable: bool) -> dict[str, Any]:
        return {
            "ok": False,
            "status": "error",
            "request_id": request_id,
            "answer": "",
            "citations": [],
            "refused": True,
            "source_verdict": "error",
            "retriever_variant": RETRIEVER_BM25_SAFE_ROUTER,
            "model_id": self.gemini.config.model_id,
            "meta": {
                "request_id": request_id,
                "query_sha256": _sha256_text(query),
                "cache_hit": False,
                "provider_error_class": error_class,
            },
            "error": {
                "class": error_class,
                "message": message,
                "retryable": retryable,
                "request_id": request_id,
            },
        }


def _sha256_text(value: str) -> str:
    import hashlib

    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


def create_app(
    *,
    config: RuntimeAppConfig,
    retriever: Any,
    gemini: GeminiRuntime,
    provenance: Any | None,
) -> RuntimeApp:
    return RuntimeApp(config=config, retriever=retriever, gemini=gemini, provenance=provenance)


def health(config: Phase8RuntimeConfig | None = None) -> dict[str, Any]:
    runtime_config = config or Phase8RuntimeConfig()
    return {
        "ok": True,
        "phase": "8",
        "config_version": runtime_config.config_version,
        "default_mode": runtime_config.mode,
        "rollback_retriever": RETRIEVER_BM25_SAFE_ROUTER,
    }


def _controlled_error(
    *,
    request_id: str,
    query: str,
    mode: str,
    router_variant: str,
    error_class: str,
    message: str,
) -> dict[str, Any]:
    trace = build_safe_trace(
        request_id=request_id,
        query=query,
        mode=mode,
        retriever_variant=RETRIEVER_BM25_SAFE_ROUTER,
        router_variant=router_variant,
        route_decision={},
        model_id="",
        config_version=PHASE8_RUNTIME_VERSION,
        source_fingerprints={},
        cache_key="",
        cache_hit_by_layer={},
        retrieved_chunk_ids=[],
        expanded_chunk_ids=[],
        citation_ids=[],
        source_verdict="error",
        latency_ms_by_stage={},
        provider_error_class=error_class,
        fallback="controlled_error",
        rollback_used=True,
    )
    return {
        "ok": False,
        "request_id": request_id,
        "answer": "",
        "citations": [],
        "refused": True,
        "source_verdict": "error",
        "retriever_variant": RETRIEVER_BM25_SAFE_ROUTER,
        "model_id": "",
        "cache_hit_by_layer": {},
        "latency_ms_by_stage": {},
        "safe_trace_id": trace["trace_id"],
        "trace": trace,
        "error": {"class": error_class, "message": message},
    }


def _selected_retriever(mode: str, query: str, router_variant: str) -> tuple[str, dict[str, Any]]:
    if mode == MODE_CONTROL:
        decision = route_query(query, router_variant=ROUTER_NO_ROUTER)
        return RETRIEVER_BM25_SAFE_ROUTER, decision.to_dict()
    if mode == MODE_CANDIDATE:
        decision = route_query(query, router_variant=router_variant)
        return str(decision.selected_retriever_variant), decision.to_dict()
    if mode == MODE_SHADOW:
        decision = route_query(query, router_variant=router_variant)
        return str(decision.selected_retriever_variant), decision.to_dict()
    raise ValueError(f"unsupported mode: {mode!r}")


def _context_prompt(query: str, chunks: list[dict[str, Any]]) -> str:
    rows = []
    for chunk in chunks[:5]:
        rows.append(f"- {chunk.get('chunk_id')}: {chunk.get('title')}")
    return (
        "Return strict JSON only with keys answer, citations, refused. "
        "Use only these source ids if citing.\n"
        f"Question hash source query is omitted for logs. Question: {query}\n"
        "Sources:\n"
        + "\n".join(rows)
    )


def answer_request(
    payload: dict[str, Any],
    *,
    config: Phase8RuntimeConfig | None = None,
    gemini_runtime: GeminiRuntime | None = None,
) -> dict[str, Any]:
    runtime_config = config or Phase8RuntimeConfig()
    request_id = str(payload.get("request_id") or uuid.uuid4())
    query = str(payload.get("query") or "")
    mode = str(payload.get("mode") or runtime_config.mode)
    router_variant = str(payload.get("router_variant") or runtime_config.router_variant)
    if not query.strip():
        return _controlled_error(
            request_id=request_id,
            query=query,
            mode=mode,
            router_variant=router_variant,
            error_class="bad_request",
            message="query is required",
        )
    if mode not in SUPPORTED_MODES:
        return _controlled_error(
            request_id=request_id,
            query=query,
            mode=mode,
            router_variant=router_variant,
            error_class="bad_request",
            message="unsupported mode",
        )

    started = time.perf_counter()
    try:
        retriever_variant, route_decision = _selected_retriever(mode, query, router_variant)
        retriever = RuntimeRetriever(
            RuntimeRetrieverConfig(
                variant=retriever_variant,
                chunks_path=runtime_config.chunks_path,
                top_k=runtime_config.top_k,
                candidate_k=runtime_config.candidate_k,
            )
        )
        retrieval = retriever.retrieve(query, request_id=request_id)
        chunks_by_id = retriever.chunks_by_id
        context = [chunks_by_id[chunk_id] for chunk_id in retrieval["retrieved_chunk_ids"] if chunk_id in chunks_by_id]
        gemini = gemini_runtime
        if gemini is None:
            if runtime_config.mock_gemini:
                gemini = GeminiRuntime(
                    config=config_from_env(
                        {
                            "GEMINI_PROVIDER": "mock",
                            "GEMINI_PRIMARY_MODEL": runtime_config.model_id,
                            "GEMINI_API_KEYS": "mock-key",
                        }
                    ),
                    provider=MockGeminiProvider(
                        [
                            {
                                "answer": "Mock Phase 8 answer.",
                                "citations": retrieval["retrieved_chunk_ids"][:1],
                                "refused": False,
                            }
                        ]
                    ),
                )
            else:
                gemini = GeminiRuntime(config_from_env({}))
        prompt = _context_prompt(query, context)
        generation = gemini.generate(
            prompt=prompt,
            query=query,
            request_id=request_id,
            retriever_variant=retriever_variant,
            answer_generator_variant="phase8_runtime_gemini",
        )
        answer = str(generation.get("answer") or "")
        citations = [str(item) for item in generation.get("citations") or []]
        refused = not bool(generation.get("ok")) or not answer.strip()
        provenance = load_source_provenance(runtime_config.source_paths)
        trace = build_safe_trace(
            request_id=request_id,
            query=query,
            mode=mode,
            retriever_variant=retriever_variant,
            router_variant=router_variant,
            route_decision=route_decision,
            model_id=gemini.config.model_id,
            config_version=runtime_config.config_version,
            source_fingerprints=provenance.fingerprints,
            cache_key="",
            cache_hit_by_layer={"retrieval": False, "answer": False},
            retrieved_chunk_ids=retrieval["retrieved_chunk_ids"],
            expanded_chunk_ids=[],
            citation_ids=citations,
            source_verdict="not_evaluated",
            latency_ms_by_stage={
                "retrieval": retrieval["latency_ms"],
                "gemini_generate": (generation.get("meta") or {}).get("latency_ms_by_stage", {}).get("gemini_generate", 0.0),
                "total": (time.perf_counter() - started) * 1000,
            },
            provider_error_class=(generation.get("error") or {}).get("class") if generation.get("error") else "",
            fallback="",
            rollback_used=retriever_variant == RETRIEVER_BM25_SAFE_ROUTER and mode != MODE_CONTROL,
        )
        return {
            "ok": not refused,
            "request_id": request_id,
            "answer": answer,
            "citations": citations,
            "refused": refused,
            "source_verdict": "not_evaluated",
            "retriever_variant": retriever_variant,
            "model_id": gemini.config.model_id,
            "cache_hit_by_layer": trace["cache_hit_by_layer"],
            "latency_ms_by_stage": trace["latency_ms_by_stage"],
            "safe_trace_id": trace["trace_id"],
            "trace": trace,
            "error": generation.get("error"),
        }
    except Exception as exc:
        return _controlled_error(
            request_id=request_id,
            query=query,
            mode=mode,
            router_variant=router_variant,
            error_class=exc.__class__.__name__,
            message="phase8 runtime failed closed",
        )


def shadow_answer(payload: dict[str, Any], *, config: Phase8RuntimeConfig | None = None) -> dict[str, Any]:
    runtime_config = config or Phase8RuntimeConfig(mode=MODE_SHADOW)
    control = answer_request({**payload, "mode": MODE_CONTROL}, config=runtime_config)
    candidate = answer_request({**payload, "mode": MODE_CANDIDATE}, config=runtime_config)
    return {
        "ok": bool(control.get("ok")),
        "returned": "control",
        "control": control,
        "candidate": candidate,
        "candidate_diff": {
            "same_citations": control.get("citations") == candidate.get("citations"),
            "same_refusal": control.get("refused") == candidate.get("refused"),
        },
    }
