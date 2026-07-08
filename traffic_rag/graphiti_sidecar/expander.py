"""Graphiti sidecar expansion helpers."""

from __future__ import annotations

from typing import Any, Mapping

from traffic_corpus.chunking.bm25 import strip_vietnamese_accents


def expansion_hints(query: str, graph: Mapping[str, Any]) -> dict[str, Any]:
    folded = strip_vietnamese_accents(query)
    hints: list[str] = []
    if "xe may" in folded:
        hints.extend(["xe mo to", "xe gan may"])
    if "vuot den do" in folded or "den do" in folded:
        hints.append("den tin hieu giao thong")
    if "nong do con" in folded:
        hints.append("kiem tra nong do con")
    max_hints = min(len(hints), int(graph.get("metrics", {}).get("graph_fact_count") or len(hints)))
    return {"accepted_expansions": hints[:max_hints], "rejected_expansions": [], "graph_node_hits": max_hints, "graph_edge_hits": max_hints * 2}
