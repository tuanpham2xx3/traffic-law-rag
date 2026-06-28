"""Production runtime singleton and verified-answer contract."""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Protocol

from research.gemini_runtime import GeminiRuntime, MockGeminiProvider, config_from_env as gemini_config_from_env
from research.retriever_runtime import RuntimeRetriever, RuntimeRetrieverConfig

from traffic_rag.config import ProductionConfig


RUNTIME_VERSION = "traffic-rag-production-runtime-v1"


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
        self.retrieval_build_count = 1 if retriever is not None else 0
        self.ready = retriever is not None
        self._answer_cache: dict[str, dict[str, Any]] = {}

    @classmethod
    def build(cls, config: ProductionConfig) -> "ProductionRuntime":
        return create_runtime(config)

    @property
    def retriever(self) -> RetrieverLike:
        if self._retriever is None:
            self._retriever = RuntimeRetriever(
                RuntimeRetrieverConfig(
                    variant=self.config.retriever_variant,
                    chunks_path=self.config.chunks_path,
                )
            )
            self.retrieval_build_count += 1
        return self._retriever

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
                "router_variant": self.config.router_variant,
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
        cache_key = sha256_text(
            json.dumps(
                {
                    "query": query.strip().casefold(),
                    "context": context[-6:],
                    "corpus": self.corpus_fingerprint,
                    "model": self.config.model_id,
                    "retriever": self.config.retriever_variant,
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

        retrieval = self.retriever.retrieve(query, request_id=request_id)
        allowed_citations = tuple(str(item) for item in (retrieval.get("retrieved_chunk_ids") or [])[:10])
        generation = self.gemini.generate(
            prompt=_prompt(query=query, allowed_citations=allowed_citations, context=context),
            query=query,
            request_id=request_id,
            retriever_variant=self.config.retriever_variant,
            answer_generator_variant=RUNTIME_VERSION,
        )
        if not generation.get("ok"):
            return self._refusal(request_id, str((generation.get("error") or {}).get("class") or "provider_error"))
        citations = tuple(str(item) for item in generation.get("citations") or [])
        if not citations or any(item not in set(allowed_citations) for item in citations):
            return self._refusal(request_id, "source_verification_failed")
        result = AnswerResult({
            "ok": True,
            "request_id": request_id,
            "status": "completed",
            "answer": str(generation.get("answer") or ""),
            "citations": list(citations),
            "source_verdict": "passed",
            "safe_trace_id": sha256_text(f"{request_id}:{self.corpus_fingerprint}")[:24],
            "meta": {
                "cache_hit": False,
                "query_sha256": sha256_text(query),
                "cache_key_sha256": cache_key,
            },
            "error": None,
        })
        self._answer_cache[cache_key] = result
        return result

    def _refusal(self, request_id: str, error_class: str) -> AnswerResult:
        return AnswerResult({
            "ok": False,
            "request_id": request_id,
            "status": "failed" if error_class != "bad_request" else "refused",
            "answer": "",
            "citations": [],
            "retriever_variant": self.config.retriever_variant,
            "source_verdict": error_class,
            "safe_trace_id": sha256_text(f"{request_id}:{error_class}")[:24],
            "error": {"class": error_class},
        })


def load_corpus_manifest(corpus_dir: Path, supported_versions: tuple[str, ...]) -> dict[str, Any]:
    manifest_path = corpus_dir / "corpus-manifest.json"
    if not manifest_path.exists():
        return {"schema_version": supported_versions[0], "required_files": ["corpus_v1_chunks.jsonl"]}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if str(manifest.get("schema_version") or "") not in supported_versions:
        raise ValueError("unsupported corpus schema version")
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
