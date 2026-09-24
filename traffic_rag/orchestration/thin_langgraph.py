"""Bounded LangGraph orchestration for retrieval-only evaluation and canaries."""

from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from traffic_rag.runtime.langgraph_dispatcher_adapter import dispatch_langgraph_default
from traffic_rag.runtime.onnx_reranker import RerankerLike, rerank_with_fallback
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
    RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE,
    RuntimeRetriever,
    RuntimeRetrieverConfig,
    run_variant,
)


class ThinLangGraphState(TypedDict, total=False):
    request_id: str
    query: str
    query_date: str | None
    in_scope: bool
    route: str
    query_type: str
    rationale_code: str
    selected_retriever: str
    underlying_retriever: str
    ranked_rows: list[dict[str, Any]]
    filters: dict[str, Any]
    trace: list[str]
    fallback_used: bool
    model_calls: int
    latency_ms: float
    reranker: dict[str, Any]


class ThinLangGraphRuntime:
    """A loop-free graph: classify -> bounded retrieval -> finalize."""

    def __init__(
        self,
        chunks_path: Path,
        *,
        top_k: int = 10,
        candidate_k: int = 50,
        reranker_enabled: bool = False,
        reranker_model_path: Path = Path("models/legal-reranker-int8/model-int8.onnx"),
        reranker_batch_size: int = 4,
        reranker_max_latency_ms: float = 5000.0,
        reranker_threads: int = 2,
        reranker: RerankerLike | None = None,
    ) -> None:
        self.top_k = top_k
        self.candidate_k = candidate_k
        self._retriever = RuntimeRetriever(
            RuntimeRetrieverConfig(
                variant=RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE,
                chunks_path=chunks_path,
                top_k=top_k,
                candidate_k=candidate_k,
                reranker_enabled=reranker_enabled,
                reranker_model_path=reranker_model_path,
                reranker_candidate_k=candidate_k,
                reranker_batch_size=reranker_batch_size,
                reranker_max_latency_ms=reranker_max_latency_ms,
                reranker_threads=reranker_threads,
            ),
            reranker=reranker,
        )
        builder = StateGraph(ThinLangGraphState)
        builder.add_node("classify", self._classify)
        builder.add_node("retrieve", self._retrieve)
        builder.add_node("rerank", self._rerank)
        builder.add_node("finalize", self._finalize)
        builder.add_edge(START, "classify")
        builder.add_edge("classify", "retrieve")
        builder.add_edge("retrieve", "rerank")
        builder.add_edge("rerank", "finalize")
        builder.add_edge("finalize", END)
        self.graph = builder.compile()

    @staticmethod
    def _underlying_retriever(selected: str) -> str:
        if selected == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE:
            return RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE
        if selected == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE:
            return RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        return RETRIEVER_BM25_SAFE_ROUTER

    def _classify(self, state: ThinLangGraphState) -> dict[str, Any]:
        decision = dispatch_langgraph_default(state["query"])
        underlying = self._underlying_retriever(decision.selected_retriever_variant)
        rationale = decision.rationale_code
        if state.get("in_scope", True):
            # Scope admission happens above this graph. Keep retrieval invariant
            # across parser branches until route-specific variants beat this
            # candidate on the fixed Gold and fee gates.
            underlying = RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE
            rationale = f"{rationale}:admitted_legal_rrf"
        return {
            "route": decision.route,
            "query_type": decision.query_type,
            "rationale_code": rationale,
            "selected_retriever": decision.selected_retriever_variant,
            "underlying_retriever": underlying,
            "fallback_used": underlying == RETRIEVER_BM25_SAFE_ROUTER,
            "trace": ["classify"],
            "model_calls": 0,
        }

    def _retrieve(self, state: ThinLangGraphState) -> dict[str, Any]:
        rows, filters = run_variant(
            variant=state["underlying_retriever"],
            query=state["query"],
            index=self._retriever.index,
            top_k=self.candidate_k if self._retriever.config.reranker_enabled else self.top_k,
            candidate_k=self.candidate_k,
            query_date=state.get("query_date"),
        )
        return {
            "ranked_rows": rows,
            "filters": filters,
            "trace": [*state.get("trace", []), "retrieve"],
        }

    def _rerank(self, state: ThinLangGraphState) -> dict[str, Any]:
        rows = list(state.get("ranked_rows", []))
        metadata = {
            "enabled": self._retriever.config.reranker_enabled,
            "applied": False,
            "fallback": None,
            "latency_ms": 0.0,
        }
        if self._retriever.config.reranker_enabled:
            try:
                active_reranker = self._retriever.reranker
            except Exception as exc:
                active_reranker = None
                metadata["fallback"] = type(exc).__name__
            if active_reranker is not None:
                rows, measured = rerank_with_fallback(
                    query=state["query"],
                    rows=rows,
                    chunks_by_id=self._retriever.chunks_by_id,
                    reranker=active_reranker,
                    top_k=self.top_k,
                    max_latency_ms=self._retriever.config.reranker_max_latency_ms,
                )
                metadata.update(measured)
        else:
            rows = rows[: self.top_k]
        return {
            "ranked_rows": rows,
            "reranker": metadata,
            "trace": [*state.get("trace", []), "rerank"],
        }

    @staticmethod
    def _finalize(state: ThinLangGraphState) -> dict[str, Any]:
        return {"trace": [*state.get("trace", []), "finalize"]}

    def invoke(
        self,
        query: str,
        *,
        request_id: str | None = None,
        query_date: str | None = None,
        in_scope: bool = True,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        result = self.graph.invoke(
            {
                "request_id": request_id or str(uuid.uuid4()),
                "query": query,
                "query_date": query_date,
                "in_scope": in_scope,
                "trace": [],
                "model_calls": 0,
            }
        )
        result["latency_ms"] = (time.perf_counter() - started) * 1000
        return result
