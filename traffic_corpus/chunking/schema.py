"""Shared dataclasses and small catalog helpers for chunking."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class ArticlePath:
    chapter: str | None = None
    section: str | None = None
    article: str | None = None
    clause: str | None = None
    point: str | None = None
    table: str | None = None
    appendix: str | None = None

    def as_dict(self) -> dict[str, str | None]:
        return asdict(self)


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    official_symbol: str | None
    title: str | None
    source_md: str
    article_path: ArticlePath
    level: str
    heading_chain: list[str]
    topics: list[str]
    implements_laws: list[str]
    text: str
    enriched_text: str
    content_hash: str
    extract_method: str | None = None
    page_start: int | None = None
    page_end: int | None = None

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["article_path"] = self.article_path.as_dict()
        return data


@dataclass
class ChunkStats:
    files: int = 0
    chunks: int = 0
    chunks_by_doc_id: dict[str, int] = field(default_factory=dict)
    chunks_by_level: dict[str, int] = field(default_factory=dict)
    articles_by_doc_id: dict[str, int] = field(default_factory=dict)
    chunks_without_article: int = 0
    table_blocks: int = 0
    warnings: list[str] = field(default_factory=list)

    def add_chunk(self, chunk: Chunk) -> None:
        self.chunks += 1
        self.chunks_by_doc_id[chunk.doc_id] = self.chunks_by_doc_id.get(chunk.doc_id, 0) + 1
        self.chunks_by_level[chunk.level] = self.chunks_by_level.get(chunk.level, 0) + 1
        if not chunk.article_path.article:
            self.chunks_without_article += 1
        if chunk.article_path.table:
            self.table_blocks += 1

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


CATALOG: dict[str, dict[str, list[str] | str]] = {
    "LAW-TTATGTDB-2024": {
        "doc_role": "primary_law",
        "topics": ["rules_of_road", "penalty_points"],
        "implements_laws": ["LAW-TTATGTDB-2024"],
    },
    "LAW-DUONGBO-2024": {
        "doc_role": "primary_law",
        "topics": ["road_infrastructure"],
        "implements_laws": ["LAW-DUONGBO-2024"],
    },
    "ND-165-2024": {
        "doc_role": "implementing_decree",
        "topics": ["road_infrastructure", "procedures"],
        "implements_laws": ["LAW-DUONGBO-2024", "LAW-TTATGTDB-2024"],
    },
    "ND-241-2026": {
        "doc_role": "amending_decree",
        "topics": ["road_infrastructure", "procedures"],
        "implements_laws": ["LAW-DUONGBO-2024", "LAW-TTATGTDB-2024"],
    },
    "ND-168-2024": {
        "doc_role": "sanctions_administrative",
        "topics": ["penalty_points"],
        "implements_laws": ["LAW-TTATGTDB-2024"],
    },
    "ND-238-2026": {
        "doc_role": "amending_decree",
        "topics": ["penalty_points"],
        "implements_laws": ["LAW-TTATGTDB-2024"],
    },
    "TT-47-2024-BGTVT": {
        "doc_role": "administrative_procedures",
        "topics": ["inspection_procedures"],
        "implements_laws": ["LAW-TTATGTDB-2024", "LAW-DUONGBO-2024"],
    },
    "TT-65-2024-BCA": {
        "doc_role": "sanctions_administrative",
        "topics": ["penalty_points", "license_points_recovery"],
        "implements_laws": ["LAW-TTATGTDB-2024"],
    },
    "TT-105-2026-BCA": {
        "doc_role": "amending_circular",
        "topics": ["penalty_points", "license_points_recovery"],
        "implements_laws": ["LAW-TTATGTDB-2024"],
    },
    "TT-79-2024-BCA": {
        "doc_role": "vehicle_registration_plates",
        "topics": ["vehicle_registration_plates"],
        "implements_laws": ["LAW-TTATGTDB-2024"],
    },
    "TT-13-2025-BCA": {
        "doc_role": "amending_circular",
        "topics": ["vehicle_registration_plates", "penalty_points"],
        "implements_laws": ["LAW-TTATGTDB-2024"],
    },
    "TT-51-2025-BCA": {
        "doc_role": "amending_circular",
        "topics": ["vehicle_registration_plates"],
        "implements_laws": ["LAW-TTATGTDB-2024"],
    },
    "08-VBHN-BTC-2023": {
        "doc_role": "consolidated_fee_schedule",
        "topics": ["inspection_procedures"],
        "implements_laws": ["LAW-TTATGTDB-2024", "LAW-DUONGBO-2024"],
    },
    "ND-166-2024": {
        "doc_role": "implementing_decree",
        "topics": ["inspection_procedures", "procedures"],
        "implements_laws": ["LAW-TTATGTDB-2024", "LAW-DUONGBO-2024"],
    },
    "TT-11-2024-BGTVT": {
        "doc_role": "fee_circular",
        "topics": ["inspection_procedures"],
        "implements_laws": ["LAW-TTATGTDB-2024", "LAW-DUONGBO-2024"],
    },
    "TT-238-2016-TT-BTC": {
        "doc_role": "fee_circular",
        "topics": ["inspection_procedures"],
        "implements_laws": ["LAW-TTATGTDB-2024", "LAW-DUONGBO-2024"],
    },
    "TT-40-2025-BXD": {
        "doc_role": "fee_circular",
        "topics": ["inspection_procedures"],
        "implements_laws": ["LAW-TTATGTDB-2024", "LAW-DUONGBO-2024"],
    },
    "TT-55-2022-TT-BTC": {
        "doc_role": "amending_circular",
        "topics": ["inspection_procedures"],
        "implements_laws": ["LAW-TTATGTDB-2024", "LAW-DUONGBO-2024"],
    },
}


def topics_for(doc_id: str) -> list[str]:
    raw = CATALOG.get(doc_id, {}).get("topics", [])
    return list(raw) if isinstance(raw, list) else []


def implements_laws_for(doc_id: str) -> list[str]:
    raw = CATALOG.get(doc_id, {}).get("implements_laws", [])
    return list(raw) if isinstance(raw, list) else []


def doc_role_for(doc_id: str) -> str | None:
    raw = CATALOG.get(doc_id, {}).get("doc_role")
    return str(raw) if raw else None
