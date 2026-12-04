"""Safe legal citation resolution from the deployed local corpus."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from traffic_rag.corpus_release import CorpusReleaseError, validate_release


_SAFE_CITATION_ID_RE = re.compile(r"^[A-Za-z0-9_.:=()\-]+$")
_LOCAL_PATH_RE = re.compile(
    r"(?:^|[\s\"'])"
    r"(?:[A-Za-z]:\\|\\\\[^\\\s]+\\|/(?:home|root|mnt)/|data/laws/)",
    re.IGNORECASE,
)
_GENERIC_ENGLISH_TITLE_RE = re.compile(
    r"^(?:Decree|Law|Circular|Resolution|Decision)\b.*\b(?:traffic|administrative|sanctions|road|circular|law)\b",
    re.IGNORECASE,
)


class CitationResolutionError(RuntimeError):
    """Raised when the local citation corpus cannot be used safely."""


class MalformedCitationId(ValueError):
    """Raised when a citation ID is not an opaque corpus chunk ID."""


@dataclass(frozen=True)
class CitationDetail:
    id: str
    doc_id: str
    title: str
    official_symbol: str
    provision: str
    article_path: dict[str, Any]
    heading_chain: list[str]
    text: str
    page_start: int | None
    page_end: int | None
    effective_date: str | None
    effective_date_verified: bool
    content_hash: str
    corpus_version: str
    corpus_fingerprint: str
    verifier_status: str = "passed"
    pdf_url: str | None = None
    pdf_page_url: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "doc_id": self.doc_id,
            "title": self.title,
            "official_symbol": self.official_symbol,
            "provision": self.provision,
            "article_path": self.article_path,
            "heading_chain": self.heading_chain,
            "text": self.text,
            "page_start": self.page_start,
            "page_end": self.page_end,
            "effective_date": self.effective_date,
            "effective_date_verified": self.effective_date_verified,
            "content_hash": self.content_hash,
            "corpus_version": self.corpus_version,
            "corpus_fingerprint": self.corpus_fingerprint,
            "verifier_status": self.verifier_status,
            "pdf_url": self.pdf_url,
            "pdf_page_url": self.pdf_page_url,
            "verified": True,
        }


class CitationResolver:
    """Resolve citation IDs against a validated local corpus release."""

    def __init__(self, corpus_dir: Path, *, supported_versions: tuple[str, ...] = ("corpus-v1",)) -> None:
        self.corpus_dir = Path(corpus_dir)
        self.supported_versions = supported_versions
        self._loaded = False
        self._manifest: dict[str, Any] = {}
        self._by_id: dict[str, CitationDetail] = {}

    @property
    def corpus_version(self) -> str:
        self._ensure_loaded()
        return str(self._manifest.get("corpus_version") or "")

    def resolve(self, citation_id: str) -> CitationDetail | None:
        clean = validate_citation_id(citation_id)
        self._ensure_loaded()
        return self._by_id.get(clean)

    def resolve_many(self, citation_ids: Iterable[str]) -> tuple[list[CitationDetail], list[str]]:
        details: list[CitationDetail] = []
        missing: list[str] = []
        for raw_id in citation_ids:
            clean = validate_citation_id(raw_id)
            detail = self.resolve(clean)
            if detail is None:
                missing.append(clean)
            else:
                details.append(detail)
        return details, missing

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        try:
            manifest = validate_release(self.corpus_dir, supported_versions=self.supported_versions)
        except (CorpusReleaseError, OSError, json.JSONDecodeError) as exc:
            raise CitationResolutionError("citation corpus unavailable") from exc
        chunks_path = self.corpus_dir / "corpus_v1_chunks.jsonl"
        by_id: dict[str, CitationDetail] = {}
        corpus_version = str(manifest.get("corpus_version") or "")
        corpus_fingerprint = str(manifest.get("fingerprint") or "")
        try:
            with chunks_path.open("r", encoding="utf-8") as handle:
                for line_number, line in enumerate(handle, start=1):
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError as exc:
                        raise CitationResolutionError(f"invalid citation corpus line {line_number}") from exc
                    if not isinstance(chunk, dict):
                        raise CitationResolutionError(f"invalid citation corpus row {line_number}")
                    detail = _detail_from_chunk(
                        chunk,
                        corpus_version=corpus_version,
                        corpus_fingerprint=corpus_fingerprint,
                    )
                    by_id[detail.id] = detail
        except OSError as exc:
            raise CitationResolutionError("citation corpus unavailable") from exc
        if not by_id:
            raise CitationResolutionError("citation corpus is empty")
        self._manifest = manifest
        self._by_id = by_id
        self._loaded = True


def validate_citation_id(value: str) -> str:
    if not isinstance(value, str):
        raise MalformedCitationId("citation id must be a string")
    clean = value.strip()
    if not clean or len(clean) > 256:
        raise MalformedCitationId("citation id length is invalid")
    if ".." in clean or "/" in clean or "\\" in clean:
        raise MalformedCitationId("citation id contains forbidden path characters")
    if any(ord(char) < 32 for char in clean):
        raise MalformedCitationId("citation id contains control characters")
    if not _SAFE_CITATION_ID_RE.fullmatch(clean):
        raise MalformedCitationId("citation id contains unsupported characters")
    return clean


def _detail_from_chunk(
    chunk: dict[str, Any],
    *,
    corpus_version: str,
    corpus_fingerprint: str,
) -> CitationDetail:
    citation_id = validate_citation_id(str(chunk.get("chunk_id") or ""))
    article_path = _safe_dict(chunk.get("article_path"))
    heading_chain = _safe_string_list(chunk.get("heading_chain"))
    text = _safe_text(chunk.get("text") or chunk.get("enriched_text") or "")
    validity = _safe_dict(chunk.get("validity"))
    if "effective_date" in chunk:
        effective_date = chunk.get("effective_date")
    elif "effective_date" in validity:
        effective_date = validity.get("effective_date")
    else:
        effective_date = chunk.get("effective_from") or chunk.get("valid_from")
    if "effective_date_verified" in chunk:
        effective_date_verified = chunk.get("effective_date_verified") is True
    else:
        effective_date_verified = validity.get("effective_date_verified") is True
    page_start = _optional_int(chunk.get("page_start"))
    pdf_url = _pdf_url_for_chunk(chunk)
    pdf_page_url = f"{pdf_url}#page={page_start}" if pdf_url and page_start else pdf_url
    detail = CitationDetail(
        id=citation_id,
        doc_id=_safe_text(chunk.get("doc_id") or ""),
        title=_public_title(chunk),
        official_symbol=_safe_text(chunk.get("official_symbol") or ""),
        provision=_provision_label(article_path, heading_chain, fallback=citation_id),
        article_path=article_path,
        heading_chain=heading_chain,
        text=text,
        page_start=page_start,
        page_end=_optional_int(chunk.get("page_end")),
        effective_date=_optional_text(effective_date),
        effective_date_verified=effective_date_verified,
        content_hash=_safe_text(chunk.get("content_hash") or ""),
        corpus_version=corpus_version,
        corpus_fingerprint=corpus_fingerprint,
        pdf_url=pdf_url,
        pdf_page_url=pdf_page_url,
    )
    if _contains_local_path(detail.as_dict()):
        raise CitationResolutionError(f"unsafe citation payload for {citation_id}")
    return detail


_PDF_KEYS = {
    "LAW-DUONGBO-2024": "LAW-DUONGBO-2024_bundle/LAW-DUONGBO-2024.pdf",
    "LAW-TTATGTDB-2024": "LAW-TTATGTDB-2024_bundle/LAW-TTATGTDB-2024__phan1.pdf",
    "LAW-TTATGTDB-2024-P1": "LAW-TTATGTDB-2024_bundle/LAW-TTATGTDB-2024__phan1.pdf",
    "LAW-TTATGTDB-2024-P2": "LAW-TTATGTDB-2024_bundle/LAW-TTATGTDB-2024__phan2.pdf",
    "ND-166-2024": "LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf",
    "ND-168-2024": "LAW-TTATGTDB-2024_bundle/ND-168-2024.pdf",
    "TT-45-2024-BGTVT": "LAW-TTATGTDB-2024_bundle/TT-45-2024-BGTVT.pdf",
    "TT-46-2024-BGTVT": "LAW-TTATGTDB-2024_bundle/TT-46-2024-BGTVT.pdf",
    "TT-47-2024-BGTVT": "LAW-TTATGTDB-2024_bundle/TT-47-2024-BGTVT.pdf",
    "TT-50-2024-BGTVT": "LAW-TTATGTDB-2024_bundle/TT-50-2024-BGTVT.pdf",
    "TT-52-2024-BGTVT": "LAW-TTATGTDB-2024_bundle/TT-52-2024-BGTVT.pdf",
    "TT-65-2024-BCA": "LAW-TTATGTDB-2024_bundle/TT-65-2024-BCA.pdf",
    "TT-79-2024-BCA": "LAW-TTATGTDB-2024_bundle/TT-79-2024-BCA.pdf",
    "ND-165-2024": "ND-165-2024/ND-165-2024.pdf",
    "ND-238-2026": "ND-238-2026/ND-238-2026.pdf",
    "ND-241-2026": "amendments/ND-241-2026.pdf",
    "TT-105-2026-BCA": "amendments/TT-105-2026-BCA.pdf",
    "TT-13-2025-BCA": "amendments/TT-13-2025-BCA__phan1.pdf",
    "TT-13-2025-BCA-P1": "amendments/TT-13-2025-BCA__phan1.pdf",
    "TT-13-2025-BCA-P2": "amendments/TT-13-2025-BCA__phan2.pdf",
    "TT-51-2025-BCA": "amendments/TT-51-2025-BCA.pdf",
    "08-VBHN-BTC-2023": "fees/08-VBHN-BTC-2023.pdf",
    "TT-11-2024-BGTVT": "fees/TT-11-2024-BGTVT.pdf",
    "TT-238-2016-TT-BTC": "fees/TT-238-2016-TT-BTC.pdf",
    "TT-40-2025-BXD": "fees/TT-40-2025-BXD.pdf",
    "TT-55-2022-TT-BTC": "fees/TT-55-2022-TT-BTC.pdf",
}


def _pdf_url_for_chunk(chunk: dict[str, Any]) -> str | None:
    base = os.getenv("TRAFFIC_RAG_PDF_BASE_URL", "").strip().rstrip("/")
    if not base:
        return None
    explicit = chunk.get("pdf_url")
    if isinstance(explicit, str) and explicit.startswith(("https://", "http://")):
        return explicit
    doc_id = _safe_text(chunk.get("doc_id") or "")
    key = _PDF_KEYS.get(doc_id)
    source_md = _safe_text(chunk.get("source_md") or "")
    if doc_id == "LAW-TTATGTDB-2024" and "phan2" in source_md.casefold():
        key = "LAW-TTATGTDB-2024_bundle/LAW-TTATGTDB-2024__phan2.pdf"
    return f"{base}/{key}" if key else None


def _contains_local_path(value: Any) -> bool:
    if isinstance(value, str):
        return bool(_LOCAL_PATH_RE.search(value))
    if isinstance(value, dict):
        return any(
            _contains_local_path(key) or _contains_local_path(item)
            for key, item in value.items()
        )
    if isinstance(value, (list, tuple)):
        return any(_contains_local_path(item) for item in value)
    return False


def _safe_dict(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    return {
        str(key): _safe_text(item) if item is not None else None
        for key, item in value.items()
        if isinstance(key, str) and key != "source_md"
    }


def _public_title(chunk: dict[str, Any]) -> str:
    title = _safe_text(chunk.get("title") or "")
    if title and not _GENERIC_ENGLISH_TITLE_RE.search(title):
        return title
    return _safe_text(chunk.get("doc_id") or chunk.get("official_symbol") or title)


def _safe_string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [_safe_text(item) for item in value if item is not None]


def _safe_text(value: Any) -> str:
    text = str(value)
    return "".join(char for char in text if char == "\n" or ord(char) >= 32).strip()


def _optional_text(value: Any) -> str | None:
    text = _safe_text(value) if value is not None else ""
    return text or None


def _optional_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _provision_label(article_path: dict[str, Any], heading_chain: list[str], *, fallback: str) -> str:
    ordered = (
        article_path.get("article"),
        _prefix("khoản", article_path.get("clause")),
        _prefix("điểm", article_path.get("point")),
    )
    label = " ".join(str(item).strip() for item in ordered if item)
    if label:
        return label
    locator = " ".join(
        str(item).strip()
        for item in (article_path.get("appendix"), article_path.get("table"))
        if item
    )
    if locator:
        return locator
    if heading_chain:
        return heading_chain[-1]
    return fallback


def _prefix(prefix: str, value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if not text:
        return ""
    return text if text.casefold().startswith(prefix) else f"{prefix} {text}"
