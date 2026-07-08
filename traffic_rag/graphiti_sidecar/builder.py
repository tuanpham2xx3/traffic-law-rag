"""Offline graph builder for the RF9 Graphiti sidecar."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.graphiti_sidecar.schema import GraphFact


def load_chunks(path: Path, *, limit: int = 200) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rows.append(json.loads(line))
        if len(rows) >= limit:
            break
    return rows


def _article_path(row: Mapping[str, Any]) -> Mapping[str, Any]:
    value = row.get("article_path")
    return value if isinstance(value, Mapping) else {}


def facts_from_chunks(chunks: Iterable[Mapping[str, Any]]) -> list[GraphFact]:
    facts: list[GraphFact] = []
    for row in chunks:
        chunk_id = str(row.get("chunk_id") or "")
        doc_id = str(row.get("doc_id") or "")
        if not chunk_id or not doc_id:
            continue
        path = _article_path(row)
        article = str(path.get("article") or "") or None
        clause = str(path.get("clause") or "") or None
        point = str(path.get("point") or "") or None
        target = "::".join(part for part in (doc_id, article, clause, point) if part) or chunk_id
        facts.append(
            GraphFact(
                fact_id=f"fact-{len(facts) + 1}",
                node_type="SourceChunk",
                relation="POINT_EVIDENCED_BY_CHUNK" if article else "DOCUMENT_HAS_ARTICLE",
                target_id=target,
                source_doc_id=doc_id,
                source_chunk_id=chunk_id,
                article=article,
                clause=clause,
                point=point,
                validity_start=str(row.get("effective_date") or row.get("validity", {}).get("effective_date") or "") or None,
                validity_end=None,
                confidence=1.0,
            )
        )
    return facts


def build_graphiti_sidecar_graph(chunks_path: Path = Path("data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl")) -> dict[str, Any]:
    chunks = load_chunks(chunks_path)
    facts = facts_from_chunks(chunks)
    doc_ids = {fact.source_doc_id for fact in facts}
    chunk_ids = {fact.source_chunk_id for fact in facts}
    return {
        "facts": [fact.to_dict() for fact in facts],
        "metrics": {
            "chunk_rows_read": len(chunks),
            "graph_fact_count": len(facts),
            "source_doc_count": len(doc_ids),
            "source_chunk_count": len(chunk_ids),
        },
        "chunks_path": str(chunks_path),
    }
