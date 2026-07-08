# RF7.1 Route Matrix

| Field | Value |
| --- | --- |
| `natural_scenario_lookup` | `framework_scenario_candidate` |
| `multi_issue_scenario` | `framework_scenario_candidate` |
| `exception_scenario` | `framework_scenario_candidate` |
| `scenario_validity_lookup` | `framework_scenario_candidate only if safe scenario-validity gate passes; otherwise bm25_validity_location_locked_candidate` |
| `exact_citation_lookup` | `bm25_validity_location_locked_candidate` |
| `validity_lookup` | `bm25_validity_location_locked_candidate` |
| `ambiguous_citation_lookup` | `bm25_safe_router or fail-closed` |
| `low_confidence_scenario` | `bm25_safe_router` |
| `fallback_refusal` | `bm25_safe_router or controlled refusal path` |
