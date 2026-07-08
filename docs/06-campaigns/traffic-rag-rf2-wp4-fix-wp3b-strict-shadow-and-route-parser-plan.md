# RF2 WP4-FIX / WP3B - Strict Shadow Evidence + Route Parser Hardening

Date: 2026-07-07

Status: `implemented_gate_rerun_blocked_on_remaining_route_and_answer_coverage`

## Objective

Turn the RF2 WP4 blocker from a mixed bucket into separable, debuggable gates:

1. Strict issue-evidence evaluation only checks evidence that the candidate actually emitted/cited.
2. Raw retrieval metadata remains available for audit and debugging.
3. Route/parser mismatches are reported as their own audit lane instead of being mixed into issue-evidence filtering.
4. Clear RF2 scenario action families route through the scenario parser when the query is unambiguous.

This is still evaluation-only. No production default, canary, runtime filtering, LangGraph, or Graphiti promotion is enabled by this work.

## Sub-Agent Review

### Beauvoir - Evidence Filter Critique

Beauvoir found that WP4 was feeding raw candidate top-k `ranked_chunk_issue_support` into WP3. That made uncited retrieval metadata look like answer evidence. The recommended fix was:

- keep `candidate_metadata/responses.jsonl` raw;
- build `candidate_strict_shadow/responses.jsonl`;
- keep response `citations` unchanged so wrong emitted citations are still caught;
- filter only `meta.ranked_chunk_issue_support` to rows whose `chunk_id` appears in emitted `citations`;
- run WP3 issue-evidence on the strict-shadow file, not the raw metadata file.

### Maxwell - Route Parser Critique

Maxwell found that route mismatch is created before answer generation: `generation.py` only copies retriever route metadata. Many fallback mismatches come from parser action detection missing RF2 action families, producing `missing_fields=["actions"]`.

Recommended fix:

- do not force low-confidence parser output into scenario mode;
- add explicit deterministic action patterns for clear RF2 families;
- keep vague cases like `Phạt sao?` fail-closed.

## Implementation Plan

### WP4-FIX.1 - Candidate Strict Shadow

Add `build_strict_shadow_responses(cases, candidate_responses)` in the WP4 gate.

Rules:

- preserve `answer`, `citations`, `refused`, `scenario_route`, and retriever identity;
- do not filter emitted `citations` by gold expected citations;
- filter `ranked_chunk_issue_support` to emitted citations only;
- optionally trim context/audit chunk lists to emitted citations in the strict-shadow artifact;
- record before/after row counts in `meta.strict_shadow_filter`.

Artifacts:

```text
candidate_metadata/responses.jsonl              raw candidate metadata
candidate_metadata/raw_issue_evidence_report.json
candidate_strict_shadow/responses.jsonl         emitted-citation evidence shadow
candidate_strict_shadow/issue_evidence_report.json
route_audit.jsonl
route_mismatches.jsonl
```

### WP4-FIX.2 - Evidence-Only WP3 Mode

Extend WP3 with `enforce_route_match` defaulting to `true`.

Usage:

- standalone WP3 keeps route enforcement enabled;
- WP4 strict-shadow calls WP3 with `enforce_route_match=false`;
- WP4 reports route mismatch from `route_audit.jsonl`.

### WP4-FIX.3 - Parser Action Coverage

Add deterministic parser/decomposer coverage for clear RF2 families:

- no driver license / no GPLX / no driving permit;
- alcohol concentration;
- wrong-way driving;
- entering expressway;
- wrong lane change;
- stopping/parking on carriageway;
- no declaration before vehicle modification.

Also extend scenario issue support phrases so retrieved chunks can be marked against the right issue family.

### WP4-FIX.4 - Tests

Required focused tests:

- WP3 default still blocks route mismatch;
- WP3 evidence-only mode can ignore route mismatch when called by WP4;
- strict shadow drops uncited support rows;
- strict shadow keeps emitted wrong-issue support;
- WP4 writes raw candidate responses and filtered strict-shadow responses separately;
- parser decomposes clear RF2 action families.

### WP4-FIX.5 - Gate Rerun

Run:

```text
python -m pytest tests/test_rf2_issue_evidence_gate.py tests/test_rf2_scenario_answer_gold_gate.py tests/test_situation_parser.py tests/test_answer_generation.py -q
python -m traffic_eval.gates.rf2_issue_evidence_gate --ci --out-dir data/laws/eval/rf2/issue_evidence
python -m traffic_eval.gates.rf2_scenario_answer_gold_gate --out-dir data/laws/eval/rf2/scenario_answer_gold
```

Expected interpretation:

- If strict-shadow evidence still fails, continue WP3B evidence work.
- If strict-shadow passes but route mismatch remains, continue parser route work.
- If route/evidence pass but answer metrics regress, continue WP4 retrieval/answer work.
- Only if all WP4 gates pass can RF2 proceed to WP5 regression gate formalization.

## Promotion Rule

RF2 remains blocked from production, canary, default promotion, LangGraph, and Graphiti until WP4 returns:

```text
decision: rf2_answer_gold_pass
exact_citation_regression_count: 0
validity_regression_count: 0
answer_hygiene_leak_count: 0
redaction_violation_count: 0
unsupported_issue_answer_count: 0
cross_issue_citation_count: 0
route_mismatch_count: 0
```

## Implementation Result

Implemented files:

```text
traffic_eval/gates/rf2_issue_evidence_gate.py
traffic_eval/gates/rf2_scenario_answer_gold_gate.py
traffic_rag/query_understanding/query_decomposer.py
traffic_rag/query_understanding/situation_parser.py
traffic_rag/runtime/retriever.py
tests/test_rf2_issue_evidence_gate.py
tests/test_rf2_scenario_answer_gold_gate.py
tests/test_situation_parser.py
```

Final rerun:

```text
python -m traffic_eval.gates.rf2_issue_evidence_gate --ci --out-dir data/laws/eval/rf2/issue_evidence
decision: rf2_issue_evidence_shadow_pass

python -m traffic_eval.gates.rf2_scenario_answer_gold_gate --out-dir data/laws/eval/rf2/scenario_answer_gold
decision: rf2_answer_gold_needs_evidence_filter_work
candidate_required_fact_recall: 0.94
candidate_citation_recall: 0.94
candidate_citation_precision: 0.96
candidate_refusal_accuracy: 0.96
candidate_latency_p95_ms: 76.895
strict_shadow_ranked_support_rows_before: 190
strict_shadow_ranked_support_rows_after: 24
strict_shadow_ranked_support_rows_dropped: 166
strict_filter_false_negative_count: 5
strict_filter_false_negative_rate: 0.0909
cross_issue_citation_count: 3
route_mismatch_count: 16
case_level_regression_count: 2
exact_citation_regression_count: 2
validity_regression_count: 0
```

Regression:

```text
python -m pytest tests/test_rf2_scenario_answer_gold_gate.py tests/test_rf2_issue_evidence_gate.py tests/test_rf2_wp0_freeze_gate.py tests/test_rf2_gold_integrity_gate.py tests/test_rf2_owner_review_gate.py tests/test_framework_scenario_answer_real_corpus_gate.py tests/test_framework_scenario_answer_offline_gate.py tests/test_framework_scenario_candidate.py tests/test_answer_generation.py tests/test_situation_parser.py tests/test_gold_v2.py tests/test_gold_v2_human_review.py -q
83 passed
```

Remaining blockers:

```text
rf2_draft_017: mixed legal-rule + penalty answer still omits LAW-TTATGTDB red-light rule citation.
rf2_draft_019: GPLX point recovery answer still omits TT-65 article 3 citation and routes through location bypass.
rf2_draft_020: vehicle registration / plate recall case still refuses.
rf2_draft_024: expressway rule/exception case still refuses.
route_mismatch_count: 16, mostly fallback/bypass contracts for validity, registration, inspection, pedestrian, and rule-scope cases.
```
