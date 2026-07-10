from traffic_eval.gates.rf13_inventory_gate import DECISION_PASS, DECISION_PASS_WITH_WARNINGS, decide


def test_rf13_inventory_passes_with_complete_checks():
    checks = {
        "auth_session_path": True,
        "rollback_flag": True,
        "logging_path": True,
        "migration_check": True,
        "code_paths_present": True,
    }

    assert decide(checks, []) == DECISION_PASS


def test_rf13_inventory_warns_when_external_env_missing():
    checks = {
        "auth_session_path": True,
        "rollback_flag": True,
        "logging_path": True,
        "migration_check": True,
        "code_paths_present": True,
    }

    assert decide(checks, ["supabase_production_like_env"]) == DECISION_PASS_WITH_WARNINGS
