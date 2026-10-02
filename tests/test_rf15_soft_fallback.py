from traffic_rag.query_understanding.rf15_multi_planner import build_legal_answer_plan


def test_unclassified_natural_language_uses_soft_fallback_instead_of_empty_clarification():
    plan = build_legal_answer_plan("bốc đầu phạt mấy")

    assert plan.decision == "direct"
    assert plan.reason_codes == ("soft_intent_fallback",)
    assert plan.issues[0].family == "conversation_fallback"
    assert plan.issues[0].mode == "direct"
    assert plan.issues[0].retrieval_query == "bốc đầu phạt mấy"


def test_explicit_procedure_queries_keep_their_dedicated_route():
    plan = build_legal_answer_plan("thủ tục đăng ký xe cần giấy tờ gì")

    assert plan.decision == "direct"
    assert plan.reason_codes == ("procedure_direct",)
    assert plan.issues[0].family == "procedure_direct"
