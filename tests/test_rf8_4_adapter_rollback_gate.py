from traffic_rag.runtime import langgraph_production_adapter as adapter


def test_rf8_4_rollback_keeps_primary_and_emergency_paths_separate():
    rehearsal = adapter.rollback_rehearsal_report()
    report = adapter.evaluate_rollback(rehearsal)

    assert report["decision"] == "adapter_rollback_pass"
    assert report["checks"]["primary_rollback_framework_pass"] is True
    assert report["checks"]["emergency_rollback_safe_router_pass"] is True
    assert report["checks"]["bm25_safe_router_not_replaced_by_framework"] is True
