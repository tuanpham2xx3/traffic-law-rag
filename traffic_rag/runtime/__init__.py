"""Production runtime singleton and verified-answer contract."""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Protocol

from traffic_rag.runtime.gemini import GeminiRuntime, MockGeminiProvider, config_from_env as gemini_config_from_env
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig
from traffic_rag.runtime.router import route_query
from traffic_rag.runtime.source_verification import VERIFIER_VERSION, verify_sources

from traffic_rag.corpus_release import sha256_file
from traffic_rag.config import ProductionConfig


RUNTIME_VERSION = "traffic-rag-production-runtime-v2"
PROMPT_VERSION = "traffic-rag-production-prompt-v1"


class RetrieverLike(Protocol):
    def retrieve(self, query: str, *, request_id: str | None = None) -> dict[str, Any]:
        ...


def sha256_text(value: str) -> str:
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


def manifest_fingerprint(manifest: dict[str, Any]) -> str:
    return sha256_text(json.dumps(manifest, sort_keys=True, ensure_ascii=False))


class AnswerResult(dict):
    @property
    def refused(self) -> bool:
        return not bool(self.get("ok"))

    @property
    def source_verdict(self) -> str:
        verdict = str(self.get("source_verdict") or "")
        if verdict == "passed":
            return "verified"
        if verdict == "source_verification_failed":
            return "citation_rejected"
        return verdict

    @property
    def citations(self) -> list[Any]:
        return [SimpleNamespace(chunk_id=str(item)) for item in self.get("citations", [])]

    def to_dict(self) -> dict[str, Any]:
        return dict(self)


class ProductionRuntime:
    def __init__(
        self,
        config: ProductionConfig,
        *,
        state: Any | None = None,
        retriever: RetrieverLike | None = None,
        gemini: GeminiRuntime | None = None,
        corpus_manifest: dict[str, Any] | None = None,
    ) -> None:
        self.config = config.validate()
        self.state = state
        self._retriever = retriever
        self.gemini = gemini or GeminiRuntime(
            config=gemini_config_from_env({"GEMINI_PROVIDER": "mock", "GEMINI_API_KEYS": "mock-key"}),
            provider=MockGeminiProvider([{"answer": "Mock verified answer.", "citations": ["mock-chunk"]}]),
        )
        self.corpus_manifest = corpus_manifest or {
            "schema_version": "corpus-v1",
            "required_files": [str(self.config.chunks_path)],
            "runtime_version": RUNTIME_VERSION,
        }
        self.started_at = time.time()
        self._retrievers: dict[str, RetrieverLike] = {}
        if retriever is not None:
            variant = str(getattr(getattr(retriever, "config", None), "variant", "") or self.config.default_retriever)
            self._retrievers[variant] = retriever
        self.retrieval_build_count = 1 if retriever is not None else 0
        self.ready = retriever is not None
        self._answer_cache: dict[str, dict[str, Any]] = {}

    @classmethod
    def build(cls, config: ProductionConfig) -> "ProductionRuntime":
        return create_runtime(config)

    @property
    def retriever(self) -> RetrieverLike:
        return self._retriever_for_variant(self.config.default_retriever)

    def _retriever_for_variant(self, variant: str) -> RetrieverLike:
        if variant in self._retrievers:
            return self._retrievers[variant]
        retriever = RuntimeRetriever(
            RuntimeRetrieverConfig(
                variant=variant,
                chunks_path=self.config.chunks_path,
            )
        )
        self._retrievers[variant] = retriever
        if self._retriever is None and variant == self.config.default_retriever:
            self._retriever = retriever
            self.retrieval_build_count += 1
        elif variant != self.config.default_retriever:
            self.retrieval_build_count += 1
        return retriever

    @property
    def corpus_fingerprint(self) -> str:
        return manifest_fingerprint(self.corpus_manifest)

    def warm(self) -> dict[str, Any]:
        retriever = self.retriever
        getattr(retriever, "chunks", None)
        getattr(retriever, "index", None)
        if self.retrieval_build_count == 0:
            self.retrieval_build_count = 1
        self.ready = True
        return self.health()

    def health(self) -> dict[str, Any]:
        nested = {
            "ready": self.ready,
            "runtime": {
                "version": RUNTIME_VERSION,
                "retriever_variant": self.config.retriever_variant,
                "candidate_retriever_variant": self.config.candidate_retriever,
                "rollback_retriever_variant": self.config.rollback_retriever,
                "router_variant": self.config.router_variant,
                "source_verifier_version": VERIFIER_VERSION,
                "corpus_fingerprint": self.corpus_fingerprint,
                "retrieval_build_count": self.retrieval_build_count,
            },
        }
        return {**nested, "retrieval_build_count": self.retrieval_build_count}

    def answer(
        self,
        payload: dict[str, Any] | str,
        *,
        request_id: str | None = None,
        context: list[dict[str, Any]] | None = None,
    ) -> AnswerResult:
        if isinstance(payload, dict):
            request_id = str(payload.get("request_id") or request_id or uuid.uuid4())
            query = str(payload.get("query") or payload.get("message") or "")
            context = payload.get("context") if isinstance(payload.get("context"), list) else (context or [])
        else:
            request_id = str(request_id or uuid.uuid4())
            query = str(payload or "")
            context = context or []
        if not self.ready:
            return self._refusal(request_id, "runtime_not_ready")
        if not query.strip():
            return self._refusal(request_id, "bad_request")
        route_decision_obj = route_query(query, router_variant=self.config.router_variant)
        route_decision = route_decision_obj.to_dict()
        selected_retriever = str(route_decision_obj.selected_retriever_variant or self.config.rollback_retriever)
        cache_key = sha256_text(
            json.dumps(
                {
                    "query": query.strip().casefold(),
                    "context": context[-6:],
                    "corpus": self.corpus_fingerprint,
                    "model": self.config.model_id,
                    "retriever": selected_retriever,
                    "router": self.config.router_variant,
                    "route": route_decision,
                    "verifier": VERIFIER_VERSION,
                    "prompt": PROMPT_VERSION,
                },
                ensure_ascii=False,
                sort_keys=True,
            )
        )
        if cache_key in self._answer_cache:
            cached = dict(self._answer_cache[cache_key])
            cached["request_id"] = request_id
            cached["meta"] = {**cached.get("meta", {}), "cache_hit": True}
            return AnswerResult(cached)

        selected_runtime_retriever = self._retriever_for_variant(selected_retriever)
        retrieval = selected_runtime_retriever.retrieve(query, request_id=request_id)
        allowed_citations = tuple(str(item) for item in (retrieval.get("retrieved_chunk_ids") or [])[:10])
        generation = self.gemini.generate(
            prompt=_prompt(query=query, allowed_citations=allowed_citations, context=context),
            query=query,
            request_id=request_id,
            retriever_variant=selected_retriever,
            answer_generator_variant=RUNTIME_VERSION,
            cache_key_sha256=cache_key,
        )
        generation_meta = dict(generation.get("meta") or {})
        if not generation.get("ok"):
            return self._refusal(
                request_id,
                str((generation.get("error") or {}).get("class") or "provider_error"),
                route_decision=route_decision,
                generation_meta=generation_meta,
            )
        citations = tuple(str(item) for item in generation.get("citations") or [])
        if not citations or any(item not in set(allowed_citations) for item in citations):
            return self._refusal(
                request_id,
                "source_verification_failed",
                route_decision=route_decision,
                generation_meta=generation_meta,
            )
        source_report = self._verify_answer(
            query=query,
            answer=str(generation.get("answer") or ""),
            citations=citations,
            retrieval=retrieval,
            retriever=selected_runtime_retriever,
        )
        if source_report["verdict"] != "passed":
            return self._refusal(
                request_id,
                "source_verification_failed",
                route_decision=route_decision,
                generation_meta=generation_meta,
                source_report=source_report,
            )
        result = AnswerResult({
            "ok": True,
            "request_id": request_id,
            "status": "completed",
            "answer": str(generation.get("answer") or ""),
            "citations": list(citations),
            "source_verdict": "passed",
            "retriever_variant": selected_retriever,
            "router_variant": self.config.router_variant,
            "safe_trace_id": sha256_text(f"{request_id}:{self.corpus_fingerprint}")[:24],
            "meta": {
                "cache_hit": False,
                "query_sha256": sha256_text(query),
                "cache_key_sha256": cache_key,
                "prompt_version": PROMPT_VERSION,
                "runtime_version": RUNTIME_VERSION,
                "source_verifier_version": VERIFIER_VERSION,
                "route_decision": route_decision,
                "retrieved_chunk_ids": list(allowed_citations),
                "rollback_retriever_variant": self.config.rollback_retriever,
                "rollback_used": False,
                "source_verification": _safe_source_report(source_report),
                "gemini": _safe_generation_meta(generation_meta),
            },
            "error": None,
        })
        self._answer_cache[cache_key] = result
        return result

    def _verify_answer(
        self,
        *,
        query: str,
        answer: str,
        citations: tuple[str, ...],
        retrieval: dict[str, Any],
        retriever: RetrieverLike,
    ) -> dict[str, Any]:
        context_chunks = self._context_chunks(retrieval, citations, retriever=retriever)
        return verify_sources(
            {
                "id": sha256_text(query)[:16],
                "required_facts": [],
                "forbidden_claims": [],
            },
            answer,
            citations=citations,
            context_chunks=context_chunks,
        )

    def _context_chunks(
        self,
        retrieval: dict[str, Any],
        citations: tuple[str, ...],
        *,
        retriever: RetrieverLike,
    ) -> list[dict[str, Any]]:
        chunks_by_id = getattr(retriever, "chunks_by_id", {}) or {}
        ranked = retrieval.get("ranked_chunks") or []
        chunk_ids = list(dict.fromkeys([*(retrieval.get("retrieved_chunk_ids") or []), *citations]))
        context: list[dict[str, Any]] = []
        for chunk_id in chunk_ids:
            chunk = chunks_by_id.get(str(chunk_id))
            if isinstance(chunk, dict):
                context.append(dict(chunk))
        if context:
            return context
        for row in ranked:
            if isinstance(row, dict) and row.get("chunk_id"):
                context.append({"chunk_id": str(row["chunk_id"]), **row})
        if context:
            return context
        return [{"chunk_id": str(chunk_id)} for chunk_id in chunk_ids if str(chunk_id)]

    def _refusal(
        self,
        request_id: str,
        error_class: str,
        *,
        route_decision: dict[str, Any] | None = None,
        generation_meta: dict[str, Any] | None = None,
        source_report: dict[str, Any] | None = None,
    ) -> AnswerResult:
        return AnswerResult({
            "ok": False,
            "request_id": request_id,
            "status": "failed" if error_class != "bad_request" else "refused",
            "answer": "",
            "citations": [],
            "retriever_variant": self.config.rollback_retriever,
            "source_verdict": error_class,
            "safe_trace_id": sha256_text(f"{request_id}:{error_class}")[:24],
            "meta": {
                "runtime_version": RUNTIME_VERSION,
                "source_verifier_version": VERIFIER_VERSION,
                "rollback_retriever_variant": self.config.rollback_retriever,
                "rollback_used": True,
                "route_decision": route_decision or {},
                "source_verification": _safe_source_report(source_report or {}),
                "gemini": _safe_generation_meta(generation_meta or {}),
            },
            "error": {"class": error_class},
        })


def load_corpus_manifest(corpus_dir: Path, supported_versions: tuple[str, ...]) -> dict[str, Any]:
    manifest_path = corpus_dir / "corpus-manifest.json"
    if not manifest_path.exists():
        return {"schema_version": supported_versions[0], "required_files": ["corpus_v1_chunks.jsonl"]}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if str(manifest.get("schema_version") or "") not in supported_versions:
        raise ValueError("unsupported corpus schema version")
    required = manifest.get("required_files") or []
    if not isinstance(required, list) or not all(isinstance(item, str) for item in required):
        raise ValueError("invalid corpus required_files")
    for name in required:
        if not (corpus_dir / name).is_file():
            raise ValueError(f"missing required corpus file: {name}")
    records = manifest.get("files")
    if isinstance(records, list):
        by_path = {str(item.get("path")): item for item in records if isinstance(item, dict)}
        for name in required:
            expected = str((by_path.get(name) or {}).get("sha256") or "")
            if expected and sha256_file(corpus_dir / name) != expected:
                raise ValueError(f"corpus checksum mismatch: {name}")
    return manifest


def create_runtime(config: ProductionConfig, *, retriever: RetrieverLike | None = None, gemini: GeminiRuntime | None = None) -> ProductionRuntime:
    runtime = ProductionRuntime(
        config,
        retriever=retriever,
        gemini=gemini,
        corpus_manifest=load_corpus_manifest(config.corpus_dir, config.supported_corpus_schema_versions),
    )
    runtime.warm()
    return runtime


def _prompt(*, query: str, allowed_citations: tuple[str, ...], context: list[dict[str, Any]]) -> str:
    safe_context = [
        {"role": item.get("role"), "content_sha256": sha256_text(str(item.get("content") or ""))}
        for item in context[-6:]
        if isinstance(item, dict) and item.get("role") in {"user", "assistant"}
    ]
    return (
        "Return strict JSON only with keys answer and citations. "
        "Cite only allowed chunk ids. "
        f"Allowed citation ids: {', '.join(allowed_citations)}. "
        f"Context hashes: {json.dumps(safe_context, sort_keys=True)}. "
        f"Question: {query}"
    )


def _safe_generation_meta(meta: dict[str, Any]) -> dict[str, Any]:
    return {
        "model_id": meta.get("model_id"),
        "config_version": meta.get("config_version"),
        "provider_error_class": meta.get("provider_error_class"),
        "key_rotation_count": meta.get("key_rotation_count"),
        "provider_attempts": meta.get("provider_attempts"),
        "latency_ms_by_stage": meta.get("latency_ms_by_stage") or {},
    }


def _safe_source_report(report: dict[str, Any]) -> dict[str, Any]:
    metrics = report.get("metrics") if isinstance(report, dict) else {}
    issues = report.get("issues") if isinstance(report, dict) else []
    if not isinstance(issues, list):
        issues = []
    return {
        "verdict": report.get("verdict") if isinstance(report, dict) else None,
        "verifier_version": report.get("verifier_version") if isinstance(report, dict) else VERIFIER_VERSION,
        "metrics": metrics if isinstance(metrics, dict) else {},
        "issue_codes": [str(item.get("code")) for item in issues if isinstance(item, dict) and item.get("code")],
    }
