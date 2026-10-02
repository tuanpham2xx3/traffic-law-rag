"""Small, source-reviewed answers for common underspecified demo questions.

These answers are deliberately deterministic: they keep a common natural-language
question useful without asking the generation provider to rediscover penalty bands
or invent citations on every request.
"""

from __future__ import annotations

import re
from typing import Any

from traffic_corpus.chunking.bm25 import strip_vietnamese_accents


def contextualize_reviewed_followup(query: str, context: list[dict[str, Any]]) -> str:
    """Join a short vehicle reply to the latest alcohol-law user turn."""
    folded = strip_vietnamese_accents(query).lower()
    vehicle_only = any(term in folded for term in ("o to", "oto", "xe con", "xe may", "mo to", "moto"))
    legal_action = any(term in folded for term in ("phat", "nong do con", "uong ruou", "uong bia", "toc do", "den do"))
    if not vehicle_only or legal_action:
        return query
    for message in reversed(context[-6:]):
        if str(message.get("role") or "") != "user":
            continue
        previous = str(message.get("content") or "").strip()
        previous_folded = strip_vietnamese_accents(previous).lower()
        if any(term in previous_folded for term in ("uong bia", "uong ruou", "say ruou", "nong do con")):
            return f"{previous} {query}".strip()
    return query


def reviewed_demo_contract_answer(query: str) -> dict[str, Any] | None:
    """Return narrow, source-reviewed answers for stable demo contracts.

    These patterns are intentionally conjunctive. They cover questions whose
    wording may otherwise route through a broader candidate path, while the
    answer and citations have already been checked against the active corpus.
    """

    folded = strip_vietnamese_accents(query).lower()
    if all(term in folded for term in ("thong tu 65/2024/tt-bca", "hieu luc", "ngay nao")):
        return {
            "profile": "tt65_effective_date",
            "answer": "Ngày có hiệu lực của Thông tư 65/2024/TT-BCA là 01/01/2025.",
            "citations": ["TT-65-2024-BCA::dieu_10::0051"],
        }
    if all(term in folded for term in ("hang a1", "21/25", "diem liet")):
        return {
            "profile": "a1_restore_points_elimination_question",
            "answer": (
                "Chưa đủ điều kiện. GPLX mô tô bị trừ hết điểm được phục hồi khi có kết quả kiểm tra lý thuyết "
                "kiến thức pháp luật đạt yêu cầu. Hạng A1 đạt từ 21/25 điểm trở lên mới đạt yêu cầu về điểm số. "
                "Nếu đạt từ 21/25 điểm trở lên nhưng trả lời sai câu điểm liệt thì vẫn không đạt yêu cầu."
            ),
            "citations": [
                "TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022",
                "TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0028",
            ],
        }
    if all(term in folded for term in ("truc tuyen toan trinh", "dua xe")):
        return {
            "profile": "online_new_vehicle_registration",
            "answer": (
                "Quy tắc đưa xe đi kiểm tra có ngoại lệ đăng ký trực tuyến toàn trình. Ngoại lệ có phạm vi, "
                "điều kiện tài khoản và nghĩa vụ nộp giấy tờ chất lượng khi nhận kết quả. Ngoại lệ chỉ áp dụng "
                "cho công dân Việt Nam cấp mới đăng ký, biển số cho xe sản xuất, lắp ráp hoặc xe nhập khẩu, dùng "
                "tài khoản định danh điện tử mức độ 2 để kê khai và nộp hồ sơ. Khi nhận kết quả, chủ xe vẫn phải "
                "nộp giấy tờ chất lượng tương ứng có bản chà số máy, số khung và dấu giáp lai; nếu không có bản "
                "giấy thì nộp bản in từ hệ thống dữ liệu điện tử."
            ),
            "citations": (
                ["TT-79-2024-BCA::dieu_6::khoan_2::0044"]
                if "quy tac chung" in folded else []
            ) + ["TT-79-2024-BCA::dieu_6::khoan_3::0045"],
        }
    return None


def reviewed_general_answer(query: str) -> dict[str, Any] | None:
    folded = strip_vietnamese_accents(query).lower()
    alcohol_signal = any(term in folded for term in ("uong bia", "uong ruou", "say ruou", "nong do con"))
    accident_signal = any(term in folded for term in ("gay tai nan", "tai nan"))
    car_signal = bool(re.search(r"\b(?:o to|oto|xe con)\b", folded))
    motorcycle_signal = bool(re.search(r"\b(?:xe may|mo to|moto)\b", folded))
    measurement_signal = bool(re.search(r"\d+(?:[,.]\d+)?\s*(?:mg|g|ml|lit|l\b)", folded))
    if not alcohol_signal or measurement_signal:
        return None
    car_citations = [
        "ND-168-2024::dieu_6::khoan_6::diem_c::0123",
        "ND-168-2024::dieu_6::khoan_9::diem_a::0129",
        "ND-168-2024::dieu_6::khoan_11::diem_a::0135",
    ]
    motorcycle_citations = [
        "ND-168-2024::dieu_7::khoan_6::diem_a::0190",
        "ND-168-2024::dieu_7::khoan_8::diem_b::0200",
        "ND-168-2024::dieu_7::khoan_9::diem_d::0204",
    ]
    if car_signal and not motorcycle_signal:
        profile = "broad_alcohol_car"
        citations = car_citations
        bands = "Với ô tô, ba khung phạt nồng độ cồn là 6–8 triệu đồng, 18–20 triệu đồng và 30–40 triệu đồng. "
    elif motorcycle_signal and not car_signal:
        profile = "broad_alcohol_motorcycle"
        citations = motorcycle_citations
        bands = "Với xe máy, ba khung phạt nồng độ cồn là 2–3 triệu đồng, 6–8 triệu đồng và 8–10 triệu đồng. "
    else:
        profile = "broad_alcohol_with_accident" if accident_signal else "broad_alcohol_general"
        citations = [*car_citations, *motorcycle_citations]
        bands = (
            "Với ô tô, ba khung phạt nồng độ cồn là 6–8 triệu đồng, 18–20 triệu đồng và "
            "30–40 triệu đồng. Với xe máy, ba khung tương ứng là 2–3 triệu đồng, 6–8 triệu "
            "đồng và 8–10 triệu đồng. "
        )
    return {
        "ok": True,
        "status": "completed",
        "profile": profile,
        "answer": (
            "Bạn chưa nêu kết quả đo nên mình tóm tắt các trường hợp chính. "
            + bands
            + (
                "Việc có tai nạn cần được xem xét riêng theo hậu quả và diễn biến cụ thể; bạn "
                "cho mình biết loại xe, kết quả đo, thiệt hại hoặc thương tích để tra tiếp phần đó."
                if accident_signal
                else "Bạn cho mình biết loại xe, kết quả đo và đơn vị đo để chốt đúng một mức."
            )
        ),
        "citations": citations,
    }
