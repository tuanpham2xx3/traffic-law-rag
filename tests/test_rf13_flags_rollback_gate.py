from traffic_eval.gates.rf13_flags_rollback_gate import DECISION_BLOCKED, DECISION_PASS, decide
from traffic_rag.runtime.rf13_flags import RF13Flags
from traffic_rag.runtime.rf13_rollback import rollback_rehearsal


def test_rf13_flags_rollback_decision_passes_all_checks():
    assert decide({"a": True, "b": True}) == DECISION_PASS


def test_rf13_flags_rollback_decision_blocks_any_failure():
    assert decide({"a": True, "b": False}) == DECISION_BLOCKED


def test_rf13_rollback_rehearsal_uses_safe_router():
    rehearsal = rollback_rehearsal(RF13Flags())

    assert rehearsal["passed"] is True
    assert rehearsal["after_kill_switch"]["served_route"] == "bm25_safe_router"
