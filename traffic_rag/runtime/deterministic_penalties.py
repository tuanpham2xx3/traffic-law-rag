"""Deterministic grounded answers for common penalty questions."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any

from traffic_rag.runtime.evidence_gate import TRAFFIC_LIGHT_INTENT, TRAFFIC_LIGHT_TARGET_CHUNK_IDS
from traffic_rag.runtime.retriever import infer_vehicle_type
from traffic_rag.query_understanding.legal_evidence_profiles import PROFILES


TRAFFIC_LIGHT_TARGET_BY_VEHICLE = {
    str(profile.vehicle_type): profile.target_chunk_ids[0]
    for profile in PROFILES
    if profile.intent == TRAFFIC_LIGHT_INTENT and profile.vehicle_type and len(profile.target_chunk_ids) == 1
}
VEHICLE_LABELS = {
    "car": "ô tô",
    "motorcycle": "xe máy/mô tô",
    "specialized": "xe máy chuyên dùng",
    "bicycle": "xe đạp/xe thô sơ",
}
MONEY_RANGE_RE = re.compile(
    r"Phạt\s+ti[ềe]n\s+từ\s+([0-9][0-9\.\s]*\s*đồng)\s+đến\s+([0-9][0-9\.\s]*\s*đồng)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class DeterministicAnswer:
    answer: str
    citations: tuple[str, ...]
    meta: dict[str, Any]


def traffic_light_answer(
    *,
    query: str,
    retrieval: dict[str, Any],
    context_chunks: list[dict[str, Any]],
    allowed_citations: tuple[str, ...],
) -> DeterministicAnswer | None:
    filters = retrieval.get("filters") if isinstance(retrieval.get("filters"), dict) else {}
    if str(filters.get("intent") or "") != TRAFFIC_LIGHT_INTENT:
        return None
    vehicle_type = str(filters.get("vehicle_type") or "") or infer_vehicle_type(query)
    target_chunk_id = TRAFFIC_LIGHT_TARGET_BY_VEHICLE.get(vehicle_type)
    if not target_chunk_id or target_chunk_id not in set(allowed_citations):
        return None
    chunk = next((item for item in context_chunks if str(item.get("chunk_id") or "") == target_chunk_id), None)
    if not isinstance(chunk, dict):
        return None
    text = str(chunk.get("text") or chunk.get("content") or chunk.get("enriched_text") or "")
    if not _has_signal_violation_text(text):
        return None
    money_range = _extract_money_range(text)
    if money_range is None:
        return None
    article_path = _article_label(chunk)
    vehicle_label = VEHICLE_LABELS.get(vehicle_type, "phương tiện này")
    answer = (
        f"Với {vehicle_label}, hành vi không chấp hành hiệu lệnh của đèn tín hiệu giao thông "
        f"bị phạt tiền {money_range}. Căn cứ: {article_path}."
    )
    return DeterministicAnswer(
        answer=answer,
        citations=(target_chunk_id,),
        meta={
            "path": "traffic_light_violation_v1",
            "vehicle_type": vehicle_type,
            "source": "retrieved_chunk",
            "target_chunk_id": target_chunk_id,
        },
    )


def _has_signal_violation_text(text: str) -> bool:
    # Official-source OCR occasionally inserts a quote or stray character between
    # words (for example, "hiệu lệnh 'của").  The evidence remains the same legal
    # sentence, so normalize separators before deciding whether the deterministic
    # path is safe to use.
    folded = _ascii_fold(text)
    compact = re.sub(r"[^a-z0-9]+", " ", folded)
    return "den tin hieu giao thong" in compact and "khong chap hanh hieu lenh" in compact


def _extract_money_range(text: str) -> str | None:
    normalized = " ".join(text.split())
    match = MONEY_RANGE_RE.search(normalized)
    if not match:
        # Be tolerant of corpus OCR accents in "tiền" / "đồng" while still
        # requiring the statute's explicit from/to numeric range.
        folded = _ascii_fold(normalized)
        match = re.search(
            r"phat\s+\w+\s+tu\s+([0-9][0-9.\s]*)\D+?den\s+([0-9][0-9.\s]*)",
            folded,
            re.IGNORECASE,
        )
        if not match:
            return None
        return f"từ {match.group(1).strip()} đồng đến {match.group(2).strip()} đồng"
    return f"từ {match.group(1).strip()} đến {match.group(2).strip()}"


def _ascii_fold(text: str) -> str:
    folded = unicodedata.normalize("NFD", text.casefold()).replace("đ", "d")
    return "".join(char for char in folded if not unicodedata.combining(char))


def _article_label(chunk: dict[str, Any]) -> str:
    symbol = str(chunk.get("official_symbol") or chunk.get("doc_id") or "").strip()
    article_path = chunk.get("article_path")
    if isinstance(article_path, dict):
        parts = [
            str(article_path.get("article") or "").strip(),
            f"Khoản {article_path.get('clause')}" if article_path.get("clause") else "",
            f"Điểm {article_path.get('point')}" if article_path.get("point") else "",
        ]
        path = " ".join(part for part in parts if part)
        return f"{path} {symbol}".strip()
    chunk_id = str(chunk.get("chunk_id") or "")
    if chunk_id in TRAFFIC_LIGHT_TARGET_CHUNK_IDS:
        return f"{chunk_id} {symbol}".strip()
    return symbol or chunk_id
