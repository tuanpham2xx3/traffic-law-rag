from traffic_rag.runtime.legal_candidate_selector import _answer_facet_bonus
from traffic_rag.runtime.legal_candidate_selector import select_claim_aware_evidence
from traffic_rag.runtime.legal_claims import build_evidence_claim_plan


def test_format_prefers_representation_not_generic_issuance():
    question = "chung nhan kiem dinh khi thai duoc cap duoi dang nao"
    assert _answer_facet_bonus(question, "chung nhan la ban dien tu") == 700
    assert _answer_facet_bonus(question, "co quan cap chung nhan kiem dinh") == 0


def test_eligibility_prefers_precondition_not_contract_paperwork():
    question = "nguoi thue xe phai dap ung dieu kien gi ve giay phep lai xe"
    assert _answer_facet_bonus(question, "chi duoc cho thue khi giay phep con hieu luc") == 350
    assert _answer_facet_bonus(question, "don vi phai dap ung cac yeu cau sau day ky hop dong kem ban pho to giay phep") == 0


def test_facets_do_not_reward_unrelated_question_shapes():
    assert _answer_facet_bonus("vuot den do phat bao nhieu", "ban dien tu tai noi dang ky") == 0


def test_location_prefers_explicit_geographic_rule():
    assert _answer_facet_bonus("kiem dinh o noi dang ky hay bat ky noi nao", "bat ky co so tren pham vi ca nuoc") == 350


def test_restriction_prefers_explicit_limited_scope():
    assert _answer_facet_bonus("vi sao khong kiem dinh toan bo", "chi thuc hien kiem dinh khi thai") == 350


def test_conditional_question_prefers_its_explicit_negative_predicate():
    question = 'co tru diem khi giay phep dang bi tuoc quyen su dung khong'
    assert _answer_facet_bonus(question, 'khong tru diem giay phep khi dang bi tuoc quyen su dung') == 700
    assert _answer_facet_bonus(question, 'chi ap dung tuoc quyen su dung khi co nhieu vi pham') == 350


def _chunk(number, text, official=True):
    return {"chunk_id": f"TT-47-2024-BGTVT::dieu_27::khoan_{number}::{number:04d}",
            "doc_id": "TT-47-2024-BGTVT" if official else "UNTRUSTED",
            "content_hash": str(number), "text": text}


def test_direct_format_support_cannot_bypass_official_source_guard():
    chunks = [_chunk(1, "Chứng nhận kiểm định khí thải là bản điện tử", official=False)]
    result = select_claim_aware_evidence("Chứng nhận kiểm định khí thải được cấp dưới dạng nào?", {}, chunks)
    assert not result.passed
    assert result.reason_code == "official_legal_location_missing"


def test_format_signal_selects_direct_answer_instead_of_issuance_boilerplate():
    chunks = [_chunk(1, "Cơ quan cấp chứng nhận kiểm định khí thải cho phương tiện."),
              _chunk(2, "Chứng nhận kiểm định khí thải là bản điện tử.")]
    result = select_claim_aware_evidence("Chứng nhận kiểm định khí thải được cấp dưới dạng nào?", {}, chunks)
    assert result.passed
    assert result.claim_support['claim_1'] == (chunks[1]['chunk_id'],)


def test_complementary_format_siblings_both_belong_to_claim_contract():
    chunks = [_chunk(1, 'Chứng nhận kiểm định khí thải lần đầu là bản điện tử theo mẫu 04.'),
              _chunk(2, 'Chứng nhận kiểm định khí thải định kỳ là bản điện tử theo mẫu 05.')]
    result = select_claim_aware_evidence('Chứng nhận kiểm định khí thải được cấp dưới dạng nào?', {}, chunks)
    assert result.passed
    assert set(result.claim_support['claim_1']) == {c['chunk_id'] for c in chunks}


def test_paired_obligations_preserve_shared_licence_subject():
    plan = build_evidence_claim_plan('Điều kiện GPLX nào vừa ràng buộc bên cho thuê vừa bảo đảm người lái đủ điều kiện tham gia giao thông?')
    assert len(plan.required_claims) == 2
    assert all('gplx' in c.normalized_text for c in plan.required_claims)
    assert 'ben cho thue' in plan.required_claims[0].normalized_text
    assert 'nguoi lai' in plan.required_claims[1].normalized_text
