# RF10 Eval Set Freeze Report

Decision: `rf10_eval_set_final_ready`
Mode: `retrieval-only`
Case count: `338`
Final benchmark ready: `True`
Smoke usable: `True`

## Query Groups

- `ambiguous`: `8`
- `exact_guard`: `150`
- `exception`: `6`
- `low_confidence`: `2`
- `multi_issue`: `25`
- `natural_scenario`: `96`
- `scenario_validity`: `22`
- `validity_guard`: `29`

## Missing Fields

- `expected_articles`: `103`
- `expected_citations`: `102`
- `expected_required_facts`: `251`
- `issue_level_required_facts`: `27`

## Checks

- `sources_loaded`: `True`
- `no_source_parse_errors`: `True`
- `case_count_gte_min_final`: `True`
- `no_duplicate_case_id`: `True`
- `query_groups_covered_for_final`: `True`
- `citation_gold_gte_min_threshold`: `True`
- `required_fact_gold_gte_min_threshold`: `True`
- `eval_set_frozen`: `True`
