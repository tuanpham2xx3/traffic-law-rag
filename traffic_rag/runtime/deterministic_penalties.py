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


INSPECTION_PRICE_POLICY_CHUNKS = (
    "TT-40-2025-BXD::dieu_3::khoan_1::0007",
    "TT-40-2025-BXD::dieu_3::khoan_2::0008",
)
HELMET_MOTORCYCLE_TARGET = next(
    profile.target_chunk_ids[0]
    for profile in PROFILES
    if profile.profile_id == "helmet_motorcycle" and len(profile.target_chunk_ids) == 1
)


def reviewed_multi_penalty_answer(
    *,
    query: str,
    context_chunks: list[dict[str, Any]],
    allowed_citations: tuple[str, ...],
) -> DeterministicAnswer | None:
    """Combine two reviewed motorcycle offences without recursive retrieval."""

    folded = _ascii_fold(query)
    if not (
        "xe may" in folded
        and any(term in folded for term in ("vuot den do", "den do"))
        and any(term in folded for term in ("khong doi mu", "khong mu bao hiem"))
    ):
        return None

    targets = (
        TRAFFIC_LIGHT_TARGET_BY_VEHICLE["motorcycle"],
        HELMET_MOTORCYCLE_TARGET,
    )
    allowed_by_location = {
        chunk_id.rsplit("::", 1)[0]: chunk_id for chunk_id in allowed_citations
    }
    resolved = tuple(
        allowed_by_location.get(target.rsplit("::", 1)[0], "") for target in targets
    )
    if any(not chunk_id for chunk_id in resolved):
        return None
    by_id = {
        str(chunk.get("chunk_id") or ""): chunk
        for chunk in context_chunks
        if isinstance(chunk, dict)
    }
    chunks = [by_id.get(chunk_id) for chunk_id in resolved]
    if any(not isinstance(chunk, dict) for chunk in chunks):
        return None
    ranges = [
        _extract_money_range(str(chunk.get("text") or chunk.get("content") or ""))
        for chunk in chunks
    ]
    if any(money_range is None for money_range in ranges):
        return None
    answer = (
        "Nếu người điều khiển xe máy đồng thời vượt đèn đỏ và không đội mũ bảo hiểm thì "
        "mỗi hành vi được xem xét riêng:\n"
        f"- Vượt đèn đỏ: phạt tiền {ranges[0]}.\n"
        f"- Không đội mũ bảo hiểm: phạt tiền {ranges[1]}.\n"
        "Cơ quan có thẩm quyền sẽ áp dụng từng mức theo tình tiết thực tế của vụ việc."
    )
    return DeterministicAnswer(
        answer=answer,
        citations=resolved,
        meta={"path": "reviewed_multi_penalty_v1", "source": "retrieved_chunks"},
    )


def inspection_fee_answer(
    *,
    query: str,
    context_chunks: list[dict[str, Any]],
    allowed_citations: tuple[str, ...],
) -> DeterministicAnswer | None:
    """Answer current inspection-price lookups without inventing one flat fee."""

    folded = _ascii_fold(query)
    if not (
        any(term in folded for term in ("phi dang kiem", "gia dang kiem", "phi kiem dinh", "gia kiem dinh"))
        and any(term in folded for term in ("bao nhieu", "muc phi", "muc gia", "hien nay"))
    ):
        return None
    by_id = {
        str(chunk.get("chunk_id") or ""): chunk
        for chunk in context_chunks
        if isinstance(chunk, dict)
    }
    citations = tuple(
        chunk_id
        for chunk_id in INSPECTION_PRICE_POLICY_CHUNKS
        if chunk_id in set(allowed_citations) and chunk_id in by_id
    )
    if len(citations) != len(INSPECTION_PRICE_POLICY_CHUNKS):
        return None
    policy_text = " ".join(str(by_id[chunk_id].get("text") or "") for chunk_id in citations)
    folded_policy = _ascii_fold(policy_text)
    required = (
        "co so dang kiem tu dinh gia",
        "khong cao hon gia toi da",
        "le phi cap giay chung nhan",
    )
    if not all(term in folded_policy for term in required):
        return None
    answer = (
        "Hiện không có một mức giá đăng kiểm chung áp dụng cho mọi ô tô. "
        "Theo Thông tư 40/2025/TT-BXD, cơ sở đăng kiểm tự xác định giá dịch vụ nhưng không được cao hơn "
        "mức giá tối đa do UBND cấp tỉnh quyết định. Giá này chưa gồm thuế giá trị gia tăng và lệ phí cấp "
        "giấy chứng nhận kiểm định. Vì vậy, bạn cần xem bảng giá công khai của cơ sở đăng kiểm và địa phương "
        "nơi thực hiện để biết số tiền chính xác."
    )
    return DeterministicAnswer(
        answer=answer,
        citations=citations,
        meta={"path": "inspection_price_policy_v1", "source": "retrieved_chunks"},
    )


def expired_driver_license_answer(
    *,
    query: str,
    context_chunks: list[dict[str, Any]],
    allowed_citations: tuple[str, ...],
) -> DeterministicAnswer | None:
    """Answer the reviewed expired-car-licence cases without model variance."""

    folded_query = _ascii_fold(query)
    if not (
        any(term in folded_query for term in ("giay phep lai xe", "gplx", "bang lai"))
        and any(term in folded_query for term in ("het han", "het thoi han", "qua han"))
    ):
        return None
    allowed = set(allowed_citations)
    found: dict[str, tuple[str, str]] = {}
    for chunk in context_chunks:
        chunk_id = str(chunk.get("chunk_id") or "")
        if chunk_id not in allowed:
            continue
        text = str(chunk.get("text") or chunk.get("content") or "")
        folded = _ascii_fold(text)
        if "giay phep lai xe khong co hieu luc" in folded and "het thoi han su dung" in folded:
            found["invalid"] = (chunk_id, text)
        elif "het han su dung duoi 01 nam" in folded:
            found["under_year"] = (chunk_id, text)
        elif "het han su dung tu 01 nam tro len" in folded:
            found["year_or_more"] = (chunk_id, text)
    if set(found) != {"invalid", "under_year", "year_or_more"}:
        return None
    under_range = _extract_money_range(found["under_year"][1])
    over_range = _extract_money_range(found["year_or_more"][1])
    if under_range is None or over_range is None:
        return None
    citations = tuple(found[key][0] for key in ("invalid", "under_year", "year_or_more"))
    answer = (
        "Giấy phép lái xe hết thời hạn sử dụng thì không còn hiệu lực, vì vậy không nên tiếp tục lái xe. "
        "Đối với người điều khiển ô tô và các loại xe tương tự ô tô: "
        f"hết hạn dưới 01 năm bị phạt tiền {under_range}; "
        f"hết hạn từ 01 năm trở lên bị phạt tiền {over_range}. "
        "Các căn cứ được truy xuất ở đây xác định hiệu lực và mức phạt; chưa đủ để kết luận hồ sơ đổi/cấp lại cụ thể."
    )
    return DeterministicAnswer(
        answer=answer,
        citations=citations,
        meta={"path": "expired_driver_license_v1", "source": "reviewed_retrieved_chunks"},
    )


def traffic_light_answer(
    *,
    query: str,
    retrieval: dict[str, Any],
    context_chunks: list[dict[str, Any]],
    allowed_citations: tuple[str, ...],
) -> DeterministicAnswer | None:
    filters = retrieval.get("filters") if isinstance(retrieval.get("filters"), dict) else {}
    target_locations = {
        target.rsplit("::", 1)[0]: vehicle
        for vehicle, target in TRAFFIC_LIGHT_TARGET_BY_VEHICLE.items()
    }
    available_targets = [
        chunk_id
        for chunk_id in allowed_citations
        if chunk_id.rsplit("::", 1)[0] in target_locations
    ]
    is_intent_route = str(filters.get("intent") or "") == TRAFFIC_LIGHT_INTENT
    # Exact legal-location routes intentionally bypass the intent router.  If
    # such a route admits exactly one reviewed traffic-light provision, it is
    # still safe to use the deterministic path instead of asking the model to
    # repeat a citation id it already received from retrieval.
    if not is_intent_route and len(available_targets) != 1:
        return None
    vehicle_type = str(filters.get("vehicle_type") or "") or infer_vehicle_type(query)
    target_chunk_id = TRAFFIC_LIGHT_TARGET_BY_VEHICLE.get(vehicle_type)
    if target_chunk_id is not None:
        target_location = target_chunk_id.rsplit("::", 1)[0]
        target_chunk_id = next(
            (chunk_id for chunk_id in allowed_citations if chunk_id.rsplit("::", 1)[0] == target_location),
            target_chunk_id,
        )
    if target_chunk_id is None and len(available_targets) == 1:
        target_chunk_id = available_targets[0]
        vehicle_type = target_locations.get(target_chunk_id.rsplit("::", 1)[0], "")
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
