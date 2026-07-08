from traffic_rag.runtime import langgraph_production_adapter as adapter


def test_rf8_4_regression_report_is_honest_about_full_suite():
    report = adapter.regression_report(targeted_pass=True, full_suite_clean_claimed=False)

    assert report["decision"] == "adapter_regression_pass"
    assert report["full_suite_clean_claimed"] is False
    assert report["checks"]["full_suite_status_honest"] is True
