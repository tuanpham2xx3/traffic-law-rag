# RF7.1 Rollback Playbook

Rollback route: `bm25_safe_router`

1. `detect_hard_stop_condition`
2. `enable_rollback_kill_switch`
3. `force_eligible_natural_scenario_traffic_to_bm25_safe_router`
4. `verify_exact_validity_route_remains_bm25_validity_location_locked_candidate`
5. `run_rollback_smoke`
6. `check_redaction_and_safety_counters`
7. `write_rollback_report`
8. `open_fix_campaign_if_confirmed`
