"""Schema contract for the RF9 read-only Graphiti sidecar."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
)


GRAPHITI_SIDECAR_ROUTE = "langgraph_graphiti_sidecar_candidate"
GRAPHITI_MODES = {"disabled", "offline_eval", "experimental_sidecar", "production_read_only_sidecar"}
NODE_TYPES = (
    "LegalDocument",
    "Article",
    "Clause",
    "Point",
    "LegalTopic",
    "Violation",
    "Actor",
    "VehicleType",
    "Condition",
    "Exception",
    "Penalty",
    "ValidityPeriod",
    "SourceChunk",
)
EDGE_TYPES = (
    "DOCUMENT_HAS_ARTICLE",
    "ARTICLE_HAS_CLAUSE",
    "CLAUSE_HAS_POINT",
    "POINT_HAS_PENALTY",
    "POINT_APPLIES_TO_ACTOR",
    "POINT_APPLIES_TO_VEHICLE",
    "POINT_HAS_CONDITION",
    "POINT_HAS_EXCEPTION",
    "POINT_HAS_VALIDITY_PERIOD",
    "POINT_EVIDENCED_BY_CHUNK",
    "POINT_SUPERSEDES_POINT",
    "POINT_AMENDS_POINT",
    "TOPIC_RELATED_TO_POINT",
    "VIOLATION_MAPS_TO_POINT",
)
DISALLOWED_TRACE_FIELDS = {
    "raw_query",
    "retrieval_query",
    "full_answer",
    "raw_chunk_text",
    "source_span",
    "prompt",
    "messages",
    "provider_payload",
    "user_id",
    "email",
    "phone",
    "ip_address",
    "access_token",
    "refresh_token",
    "cookie",
    "authorization",
}


@dataclass(frozen=True)
class GraphitiSidecarConfig:
    enabled: bool = False
    mode: str = "disabled"
    route: str = GRAPHITI_SIDECAR_ROUTE
    control_route: str = RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE
    graph_path: Path = Path("data/laws/eval/rf9/graph_build/graphiti_graph")
    trace_dir: Path = Path("data/laws/eval/rf9/sidecar_runtime")
    config_fingerprint: str = ""
    kill_switch: bool = False
    read_only: bool = True
    allow_online_writes: bool = False

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["graph_path"] = str(self.graph_path)
        payload["trace_dir"] = str(self.trace_dir)
        return payload

    def with_fingerprint(self) -> "GraphitiSidecarConfig":
        payload = self.to_dict()
        payload.pop("config_fingerprint", None)
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
        return GraphitiSidecarConfig(
            enabled=self.enabled,
            mode=self.mode,
            route=self.route,
            control_route=self.control_route,
            graph_path=self.graph_path,
            trace_dir=self.trace_dir,
            config_fingerprint=digest,
            kill_switch=self.kill_switch,
            read_only=self.read_only,
            allow_online_writes=self.allow_online_writes,
        )


@dataclass(frozen=True)
class GraphFact:
    fact_id: str
    node_type: str
    relation: str
    target_id: str
    source_doc_id: str
    source_chunk_id: str
    article: str | None = None
    clause: str | None = None
    point: str | None = None
    validity_start: str | None = None
    validity_end: str | None = None
    confidence: float = 1.0
    created_by: str = "offline_graph_build"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def schema_contract() -> dict[str, Any]:
    return {
        "route": GRAPHITI_SIDECAR_ROUTE,
        "node_types": list(NODE_TYPES),
        "edge_types": list(EDGE_TYPES),
        "required_provenance_fields": [
            "source_doc_id",
            "source_chunk_id",
            "article",
            "clause",
            "point",
            "validity_start",
            "validity_end",
            "confidence",
            "created_by",
        ],
        "source_of_truth": "legal_corpus_chunks_and_validity_metadata",
        "graphiti_source_of_truth": False,
        "read_only": True,
        "allow_online_writes": False,
    }


def route_policy() -> dict[str, Any]:
    return {
        "experimental_route": GRAPHITI_SIDECAR_ROUTE,
        "control_route": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
        "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "fallback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "emergency_rollback": RETRIEVER_BM25_SAFE_ROUTER,
        "production_default_unchanged": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
        "graphiti_promoted": False,
        "graphiti_can_answer_directly": False,
        "graphiti_can_generate_citations": False,
        "graphiti_can_override_validity": False,
    }


def validate_config(config: GraphitiSidecarConfig, *, graph_exists: bool = True) -> dict[str, Any]:
    checks = {
        "graphiti_default_off": GraphitiSidecarConfig().enabled is False and GraphitiSidecarConfig().mode == "disabled",
        "mode_valid": config.mode in GRAPHITI_MODES,
        "route_valid": config.route == GRAPHITI_SIDECAR_ROUTE,
        "control_route_valid": config.control_route == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
        "fingerprint_present_when_enabled": (not config.enabled) or bool(config.config_fingerprint),
        "kill_switch_inactive": config.kill_switch is False,
        "read_only": config.read_only is True,
        "online_writes_disabled": config.allow_online_writes is False,
        "graph_path_available_when_enabled": (not config.enabled) or graph_exists,
    }
    return {"checks": checks, "usable": all(checks.values())}


def trace_is_redacted(row: Mapping[str, Any]) -> bool:
    return not (set(row) & DISALLOWED_TRACE_FIELDS)
