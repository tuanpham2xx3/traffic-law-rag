"""Regression tests for Phase 2A false refusals, over-clarifications, and transition matches."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from traffic_rag.config import ProductionConfig
from traffic_rag.query_understanding.legal_evidence_profiles import resolve_evidence_profile
from traffic_rag.query_understanding.parser_v2.quantities import extract_quantities
from traffic_rag.query_understanding.parser_v2.schema import QuantityKind
from traffic_rag.query_understanding.rf15_leaf_policy import resolve_leaf_policy
from traffic_rag.query_understanding.rf15_multi_planner import build_legal_answer_plan
from traffic_rag.query_understanding.rf15_planner import plan_situation
from traffic_rag.runtime import ProductionRuntime
from traffic_rag.runtime.legal_candidate_gate import verify_legal_candidate_answer
from traffic_rag.runtime.role_aware_numeric_guard_v2 import apply_numeric_roles
from traffic_rag.runtime.source_verification import forbidden_claim_match, verify_sources


class _StubRetriever:
    def __init__(self, chunk_id: str = "LAW-TEST-2024::dieu_1::0001") -> None:
        self.config = SimpleNamespace(variant="bm25_safe_router", config_version="test")
        self.chunk_id = chunk_id
        self.chunks_by_id = {
            chunk_id: {
                "chunk_id": chunk_id,
                "doc_id": "LAW-TEST-2024",
                "title": "Test Law",
                "text": "Quy định pháp luật về giao thông đường bộ.",
                "validity": {"effective_date": "2025-01-01", "effective_date_verified": True},
            }
        }
        self.retrieve_calls = 0

    def retrieve(self, query: str, *, request_id: str | None = None, **kwargs):
        self.retrieve_calls += 1
        return {
            "retriever_variant": "bm25_safe_router",
            "config_version": "test",
            "top_k": 10,
            "retrieved_chunk_ids": [self.chunk_id],
            "ranked_chunks": [{"rank": 1, "chunk_id": self.chunk_id, "score": 10.0}],
            "filters": {},
            "error": None,
        }


class _StubGemini:
    def __init__(self, chunk_id: str = "LAW-TEST-2024::dieu_1::0001") -> None:
        self.chunk_id = chunk_id
        self.calls: list[dict] = []

    def generate(self, **kwargs):
        self.calls.append(kwargs)
        return {
            "ok": True,
            "answer": "Nội dung được xác minh theo quy định hiện hành.",
            "citations": [self.chunk_id],
            "meta": {"provider_attempts": 1, "model_id": "mock"},
        }


def _runtime(tmp_path: Path, *, retriever=None, gemini=None) -> ProductionRuntime:
    cfg = ProductionConfig(
        chunks_path=Path("data/laws/chunks/corpus_v1_chunks.jsonl"),
        corpus_dir=Path("data/laws/chunks"),
        default_retriever="bm25_safe_router",
        candidate_retriever="bm25_safe_router",
        rollback_retriever="bm25_safe_router",
    )
    return ProductionRuntime(cfg, retriever=retriever or _StubRetriever(), gemini=gemini or _StubGemini())


@pytest.mark.parametrize(
    "query",
    [
        "Vì sao xe mô tô, xe gắn máy không kiểm định toàn bộ an toàn kỹ thuật như ô tô, và chứng nhận kiểm định khí thải được cấp dưới dạng nào?",
        "Khi doanh nghiệp giao ô tô tự lái cho khách, điều kiện GPLX nào vừa ràng buộc bên cho thuê vừa bảo đảm khách đủ điều kiện lái xe tham gia giao thông?",
        "Với giấy phép lái xe tích hợp cả phần không thời hạn cho mô tô và phần có thời hạn cho ô tô, điểm bị trừ vào phần nào khi vi phạm bằng từng loại xe, và có trừ điểm khi phần giấy phép đó đang bị tước quyền sử dụng không?",
    ],
)
def test_non_penalty_conversation_fallback_with_vehicle_is_not_refused_as_unsupported_scope(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, query: str
) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_RF15_ENABLED", "true")
    retriever = _StubRetriever()
    gemini = _StubGemini()
    runtime = _runtime(tmp_path, retriever=retriever, gemini=gemini)

    result = runtime.answer({"request_id": "conv-fallback", "query": query})

    assert result["ok"] is True, result
    assert result["status"] == "completed"
    assert retriever.retrieve_calls == 1
    assert len(gemini.calls) == 1


@pytest.mark.parametrize(
    "query",
    [
        "Mức phí sử dụng đường bộ năm 2026 cho xe con là bao nhiêu?",
        "Không nêu loại phương tiện, có thể xác định một mức phạt duy nhất cho hành vi không có bảo hiểm bắt buộc trách nhiệm dân sự hay không?",
        "Người nước ngoài đổi giấy phép lái xe ở Việt Nam cần thủ tục gì?",
    ],
)
def test_expected_out_of_scope_refusals_remain_blocked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, query: str
) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_RF15_ENABLED", "true")
    retriever = _StubRetriever()
    gemini = _StubGemini()
    runtime = _runtime(tmp_path, retriever=retriever, gemini=gemini)

    result = runtime.answer({"request_id": "expected-oos", "query": query})

    assert result["ok"] is False
    assert result["status"] == "refused"
    assert result["source_verdict"] == "unsupported_scope"
    assert retriever.retrieve_calls == 0
    assert gemini.calls == []


def test_parser_v2_extracts_speed_interval_with_unit_on_lower_bound(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    query = "Người điều khiển ô tô chạy quá tốc độ quy định từ 10 km/h đến 20 km/h bị phạt tiền bao nhiêu theo Nghị định 168/2024/NĐ-CP?"
    quantities = extract_quantities(query)
    intervals = [q for q in quantities if q.kind == QuantityKind.SPEED_EXCESS and q.value is None]
    assert len(intervals) == 1
    assert intervals[0].lower == 10.0
    assert intervals[0].upper == 20.0
    assert intervals[0].lower_inclusive is True
    assert intervals[0].upper_inclusive is True

    monkeypatch.setenv("TRAFFIC_RAG_RF15_ENABLED", "true")
    monkeypatch.setenv("TRAFFIC_RAG_PARSER_V2_MODE", "serve")
    monkeypatch.setenv("TRAFFIC_RAG_PARSER_V2_CANARY_PERCENT", "100")

    chunk_id = "ND-168-2024::dieu_6::khoan_5::diem_dd::0109"
    retriever = _StubRetriever(chunk_id=chunk_id)
    gemini = _StubGemini(chunk_id=chunk_id)
    runtime = _runtime(tmp_path, retriever=retriever, gemini=gemini)

    result = runtime.answer({"request_id": "v2-speed-interval", "query": query})

    assert result["ok"] is True, result
    assert result["status"] == "completed"
    assert result["meta"]["rf15"]["evidence_profile_id"] == "speeding_car_10_to_20"


def test_expired_license_under_year_uses_exact_profile_under_parser_v2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_RF15_ENABLED", "true")
    monkeypatch.setenv("TRAFFIC_RAG_PARSER_V2_MODE", "serve")
    monkeypatch.setenv("TRAFFIC_RAG_PARSER_V2_CANARY_PERCENT", "100")

    chunk_id = "ND-168-2024::dieu_18::khoan_8::diem_a::0456"
    retriever = _StubRetriever(chunk_id=chunk_id)
    gemini = _StubGemini(chunk_id=chunk_id)
    runtime = _runtime(tmp_path, retriever=retriever, gemini=gemini)

    result = runtime.answer({
        "request_id": "v2-expired-license",
        "query": "Lái ô tô với GPLX đã hết hạn dưới 01 năm bị phạt bao nhiêu theo Nghị định 168/2024/NĐ-CP?",
    })

    assert result["ok"] is True, result
    assert result["status"] == "completed"
    assert result["meta"]["rf15"]["evidence_profile_id"] == "expired_license_car_under_one_year"


def test_alcohol_over_80_and_refusal_variants_never_over_clarify() -> None:
    over_80_query = (
        "Theo Nghị định 168/2024/NĐ-CP, người điều khiển xe ô tô có nồng độ cồn "
        "vượt quá 80 miligam/100 mililít máu hoặc vượt quá 0,4 miligam/1 lít khí thở bị phạt tiền bao nhiêu?"
    )
    over_80_policy = resolve_leaf_policy(
        intent="alcohol_violation",
        vehicle_type="car",
        query=over_80_query,
    )
    assert over_80_policy.disposition == "answer"
    assert over_80_policy.evidence_profile_id == "alcohol_car_high"

    for refusal_query in (
        "Ô tô không chấp hành kiểm tra nồng độ cồn bị phạt bao nhiêu?",
        "Người lái ô tô từ chối đo nồng độ cồn bị xử phạt thế nào?",
    ):
        profile = resolve_evidence_profile("alcohol_violation", "car", refusal_query)
        assert profile is not None
        assert profile.profile_id == "alcohol_car_test_refusal"
        decision = resolve_leaf_policy(intent="alcohol_violation", vehicle_type="car", query=refusal_query)
        assert decision.disposition == "answer"
        assert decision.evidence_profile_id == "alcohol_car_test_refusal"


def test_single_leaf_clarification_returns_full_question_sentence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_RF15_ENABLED", "true")
    runtime = _runtime(tmp_path)

    result = runtime.answer({
        "request_id": "single-leaf-missing-slot",
        "query": "Ô tô chạy quá tốc độ trước năm 2025 bị phạt bao nhiêu?",
    })

    assert result["ok"] is True
    assert result["status"] == "needs_clarification"
    assert result["meta"]["rf15"]["plan_decision"] == "single_leaf_clarify"
    assert result["answer"].startswith("Bạn vui lòng cho biết ")
    assert result["answer"].endswith("để mình tra đúng quy định.")
    assert result["clarification"]["question"] == result["answer"]


def test_idp_and_license_validity_queries_do_not_branch_into_car_and_motorcycle() -> None:
    idp_plan = plan_situation(
        "Một người có giấy phép lái xe quốc tế do quốc gia thành viên Công ước Viên cấp muốn lái xe tại Việt Nam thì giấy phép quốc tế được có thời hạn tối đa bao lâu và phải mang kèm giấy tờ gì?"
    )
    assert idp_plan.action == "proceed_with_caveat"
    assert idp_plan.reason_codes == ("international_license_reference",)

    expired_validity_plan = plan_situation(
        "Giấy phép lái xe hết hạn hoặc bị thu hồi còn hiệu lực không, và người lái xe tham gia giao thông có được dùng một trong các giấy phép đó chỉ vì vẫn còn điểm không?"
    )
    assert expired_validity_plan.action == "proceed_with_caveat"
    assert expired_validity_plan.reason_codes == ("validity_evidence_required",)

    multi = build_legal_answer_plan(
        "Giấy phép lái xe hết hạn hoặc bị thu hồi còn hiệu lực không, và người lái xe tham gia giao thông có được dùng một trong các giấy phép đó chỉ vì vẫn còn điểm không?"
    )
    assert multi.decision != "branch_cases"


def test_legal_candidate_number_guard_ignores_list_ordinals_while_preserving_parity() -> None:
    chunk = {
        "chunk_id": "TT-79-2024-BCA::dieu_6::khoan_3::0042",
        "doc_id": "TT-79-2024-BCA",
        "official_symbol": "79/2024/TT-BCA",
        "title": "Circular 79 vehicle registration and plates",
        "text": (
            "Chủ xe nộp phiếu kiểm tra chất lượng xuất xưởng đối với xe sản xuất lắp ráp. "
            "Trường hợp không có bản giấy thì nộp bản in từ hệ thống cơ sở dữ liệu điện tử."
        ),
    }
    good_answer = (
        "1. Đối với xe sản xuất lắp ráp, chủ xe nộp phiếu kiểm tra chất lượng xuất xưởng.\n"
        "2. Nếu không có bản giấy thì nộp bản in từ hệ thống cơ sở dữ liệu điện tử."
    )
    report = verify_legal_candidate_answer(
        answer=good_answer,
        citations=[chunk["chunk_id"]],
        admitted_chunks=[chunk],
    )
    assert report["verdict"] == "passed", report

    bad_answer = good_answer + "\n3. Phạt thêm 2 triệu đồng."
    bad_report = verify_legal_candidate_answer(
        answer=bad_answer,
        citations=[chunk["chunk_id"]],
        admitted_chunks=[chunk],
    )
    assert bad_report["verdict"] == "rejected"
    assert "legal_candidate_number_unsupported" in {i["code"] for i in bad_report["issues"]}
    guarded = apply_numeric_roles(
        bad_report,
        answer=bad_answer,
        citations=[chunk["chunk_id"]],
        admitted_chunks=[chunk],
    )
    assert guarded["numeric_role_audit"]["legacy_parity"] is True
    assert guarded["verdict"] == "rejected"


def test_runtime_forbidden_claim_match_handles_transition_cases_without_false_positive() -> None:
    cert_answer = (
        "Chứng nhận chất lượng an toàn kỹ thuật và bảo vệ môi trường được cấp trước ngày "
        "Luật Trật tự, an toàn giao thông đường bộ 2024 có hiệu lực thi hành thì có giá trị "
        "sử dụng đến hết thời hạn ghi trên giấy chứng nhận đó."
    )
    cert_forbidden = "Mọi giấy chứng nhận cũ hết hiệu lực ngay ngày Luật có hiệu lực."
    assert not forbidden_claim_match(cert_forbidden, cert_answer)["triggered"]
    assert forbidden_claim_match(cert_forbidden, cert_forbidden)["triggered"]

    a1_answer = (
        "Giấy phép lái xe hạng A1 được cấp trước ngày Luật Trật tự, an toàn giao thông đường bộ 2024 "
        "có hiệu lực thi hành nếu chưa thực hiện đổi, cấp lại thì được tiếp tục điều khiển xe mô tô "
        "hai bánh có dung tích xi-lanh từ 50 cm3 đến dưới 175 cm3 hoặc có công suất động cơ điện "
        "từ 04 kW đến dưới 14 kW."
    )
    a1_forbidden = "Giấy phép tự động mất hiệu lực nếu chưa đổi."
    assert not forbidden_claim_match(a1_forbidden, a1_answer)["triggered"]
    assert forbidden_claim_match(a1_forbidden, a1_forbidden)["triggered"]

    report = verify_sources(
        {
            "id": "transition-check",
            "reasoning_type": "single_hop",
            "required_facts": [],
            "forbidden_claims": [cert_forbidden],
        },
        cert_answer,
        citations=["LAW-TTATGTDB-2024::dieu_89::khoan_6::0650"],
        context_chunks=[
            {
                "chunk_id": "LAW-TTATGTDB-2024::dieu_89::khoan_6::0650",
                "text": cert_answer,
            }
        ],
    )
    assert report["verdict"] == "passed"
