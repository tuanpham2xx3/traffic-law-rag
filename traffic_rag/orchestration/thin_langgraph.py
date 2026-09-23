"""Bounded LangGraph orchestration for retrieval-only evaluation and canaries."""

from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from traffic_rag.runtime.langgraph_dispatcher_adapter import dispatch_langgraph_default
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


class ThinLangGraphRuntime:
    """A loop-free graph: classify -> bounded retrieval -> finalize."""

    def __init__(
        self,
        chunks_path: Path,
        *,
        top_k: int = 10,
        candidate_k: int = 50,
    ) -> None:
        self.top_k = top_k
        self.candidate_k = candidate_k
        self._retriever = RuntimeRetriever(
            RuntimeRetrieverConfig(
                variant=RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE,
                chunks_path=chunks_path,
                top_k=top_k,
                candidate_k=candidate_k,
            )
        )
        builder = StateGraph(ThinLangGraphState)
        builder.add_node("classify", self._classify)
        builder.add_node("retrieve", self._retrieve)
        builder.add_node("finalize", self._finalize)
        builder.add_edge(START, "classify")
        builder.add_edge("classify", "retrieve")
        builder.add_edge("retrieve", "finalize")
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
            top_k=self.top_k,
            candidate_k=self.candidate_k,
            query_date=state.get("query_date"),
        )
        return {
            "ranked_rows": rows,
            "filters": filters,
            "trace": [*state.get("trace", []), "retrieve"],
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
