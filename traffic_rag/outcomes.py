"""Stable public outcome taxonomy for API, UI, and evaluation consumers."""

from __future__ import annotations

from typing import Any, Literal, TypedDict


OutcomeCategory = Literal["refusal", "operational_error"]


class PublicOutcome(TypedDict):
    category: OutcomeCategory
    type: str
    reason_code: str
    retryable: bool
    user_action: str
    user_message: str


SOURCE_MESSAGES = {
    "retrieval_no_relevant_evidence": "Mình chưa tìm được điều khoản phù hợp trong bộ dữ liệu hiện tại. Bạn có thể nêu rõ loại xe hoặc hành vi để mình tra lại.",
    "retrieval_wrong_topic": "Nguồn tìm được chưa khớp với tình huống bạn hỏi. Bạn có thể mô tả rõ loại xe và hành vi để mình đối chiếu lại.",
    "provider_empty_citations": "Mình chưa xác minh được nguồn cho câu trả lời này. Bạn có thể hỏi lại rõ hơn một chút.",
    "provider_citation_outside_context": "Nguồn trả về không khớp dữ liệu đã truy xuất nên mình chưa thể kết luận.",
    "source_required_fact_unsupported": "Mình chưa xác minh đủ căn cứ pháp lý cho kết luận này.",
    "source_validity_metadata_missing": "Mình chưa xác minh đủ thông tin hiệu lực của văn bản được trích dẫn.",
    "rf15_validity_metadata_required": "Mình chưa xác minh được mốc hiệu lực cần thiết để trả lời chính xác.",
}


def public_outcome(error_class: str, subclass: str | None = None) -> PublicOutcome:
    """Map internal failure detail to a bounded, user-safe public contract."""
    reason = str(subclass or error_class or "internal_error")
    if error_class == "security_refusal":
        return {
            "category": "refusal",
            "type": "security_refusal",
            "reason_code": reason,
            "retryable": False,
            "user_action": "ask_safe_legal_question",
            "user_message": "Mình không thể hỗ trợ yêu cầu này. Bạn vẫn có thể tiếp tục hỏi về quy định giao thông đường bộ theo hướng an toàn và hợp pháp.",
        }
    if error_class == "source_verification_failed":
        return {
            "category": "refusal",
            "type": "source_abstention",
            "reason_code": reason,
            "retryable": True,
            "user_action": "rephrase_or_add_details",
            "user_message": SOURCE_MESSAGES.get(reason, "Mình chưa xác minh đủ căn cứ pháp lý để trả lời chắc chắn. Bạn có thể bổ sung chi tiết hoặc hỏi theo cách khác."),
        }
    if error_class == "out_of_scope":
        if reason == "unsupported_domain":
            return {
                "category": "refusal",
                "type": "scope_redirect",
                "reason_code": reason,
                "retryable": False,
                "user_action": "ask_vietnam_road_law",
                "user_message": "Mình chỉ tư vấn pháp luật giao thông đường bộ Việt Nam. Bạn có thể hỏi về xử phạt, giấy phép lái xe, đăng ký xe hoặc quy định đường bộ.",
            }
        if reason in {"foreign_jurisdiction", "unsupported_jurisdiction"}:
            return {
                "category": "refusal",
                "type": "jurisdiction_gap",
                "reason_code": reason,
                "retryable": False,
                "user_action": "ask_vietnam_road_law",
                "user_message": "Hiện mình chỉ tư vấn pháp luật giao thông đường bộ Việt Nam.",
            }
        if reason in {"live_data_required", "personal_data_required"}:
            return {
                "category": "refusal",
                "type": "live_data_gap",
                "reason_code": reason,
                "retryable": True,
                "user_action": "provide_source_or_details",
                "user_message": "Câu hỏi này cần dữ liệu cá nhân hoặc dữ liệu thời gian thực mà hệ thống hiện không truy cập được.",
            }
        return {
            "category": "refusal",
            "type": "corpus_gap",
            "reason_code": reason,
            "retryable": True,
            "user_action": "rephrase_or_view_scope",
            "user_message": "Nội dung này thuộc lĩnh vực giao thông nhưng bộ tài liệu hiện tại chưa đủ căn cứ để kết luận.",
        }
    if error_class == "bad_request":
        return {
            "category": "refusal",
            "type": "invalid_request",
            "reason_code": reason,
            "retryable": True,
            "user_action": "send_valid_question",
            "user_message": "Nội dung câu hỏi chưa hợp lệ. Bạn vui lòng gửi lại câu hỏi rõ hơn.",
        }
    return {
        "category": "operational_error",
        "type": error_class or "internal_error",
        "reason_code": reason,
        "retryable": True,
        "user_action": "retry_later",
        "user_message": "Hệ thống tạm thời chưa xử lý được yêu cầu. Bạn vui lòng thử lại sau.",
    }


def validate_public_outcome(value: dict[str, Any]) -> PublicOutcome:
    required = {"category", "type", "reason_code", "retryable", "user_action", "user_message"}
    if set(value) != required:
        raise ValueError("invalid public outcome fields")
    if value["category"] not in {"refusal", "operational_error"}:
        raise ValueError("invalid public outcome category")
    if not isinstance(value["retryable"], bool):
        raise ValueError("invalid public outcome retryable")
    for field in required - {"retryable"}:
        if not isinstance(value[field], str) or not value[field].strip():
            raise ValueError(f"invalid public outcome {field}")
    return PublicOutcome(**value)
