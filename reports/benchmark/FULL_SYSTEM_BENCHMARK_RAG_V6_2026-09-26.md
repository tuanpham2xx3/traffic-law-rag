# Full system benchmark — RAG v6 — 2026-09-26

## Production health

- Endpoint: `https://apipl.tuanpq.com`
- Release: `rag-v6-084dcfc-20260926a`
- Health after benchmark: HTTP 200, warmed, 2/2 workers active, no worker failure
- Runtime: `traffic-rag-production-runtime-v5`
- Retriever: `langgraph_scenario_candidate`
- Corpus fingerprint: `0137e9f3a5052a408c727d1c69555c33924b069d6f93a3fa274247661d2e3bbc`

## Public API canary

- Passed: 22/22 (100%)
- Average latency: 2.42 seconds
- P95 latency: 6.87 seconds
- HTTP/rate-limit failures: 0
- Includes smalltalk, natural-language variants, typo/no-accent, legal questions, out-of-scope, identity, prompt security and conversation follow-up.

## Public Gold-150

| Metric | Previous baseline | RAG v6 | Delta |
| --- | ---: | ---: | ---: |
| Outcome pass | 97/150 (64.7%) | 114/150 (76.0%) | +11.3 pp |
| Citation hits at least one Gold location | 78/138 (56.5%) | 104/150 (69.3%) | +12.8 pp* |
| Citation covers every Gold location | 51/138 (37.0%) | 70/150 (46.7%) | +9.7 pp* |
| Average latency | 4.35 s | 4.81 s | +0.46 s |
| P95 latency | 8.82 s | 8.78 s | -0.04 s |
| HTTP/timeout/rate-limit failures | 0 | 0 | unchanged |

`*` The current normalized fixture reports 150 answer cases and zero strict-refusal cases, while the older report used 138 answer + 12 refusal cases. The raw counts are exact; percentage deltas should be interpreted with this fixture-contract change in mind.

Observed remaining weakness:

- 36 outcome failures, including 29 refused responses and 7 completed responses that did not satisfy the expected outcome/citation contract.
- Citation-any exceeds citation-all by 34 cases, so multi-part and exhaustive questions still lose evidence coverage.
- Infrastructure completed all 150 cases with zero retry, HTTP failure or timeout.

## Public router/security regression

- Catalog: 25 unique cases.
- First run: 21/25 passed; one failure was a transient RPM 429.
- Targeted retry: the prompt-injection case passed without 429.
- Effective unique quality result: 22/25 passed.
- Remaining stable quality failures: 3/25, caused by evidence/refusal behavior rather than routing instability.
- All 25 routes were verified after retry; the remaining gate failure is answer quality.

## Local automated test suite

- Passed: 1,758/1,764 (99.66%)
- Failed: 6
- Duration: 389.38 seconds

Failure clusters:

1. Two framework scenario-answer preflight tests: gate reports one dirty fail-closed case.
2. Three RF15 policy/coverage decision-gate tests: generated decision remains blocked.
3. One RF15 WP0 metric-contract test: current `candidate_answerable=63`, stale expectation is `45`.

These failures do not indicate API downtime, but they prevent claiming a completely green repository gate. They require gate/fixture reconciliation or a real fix to the remaining fail-closed case before final promotion.

## Quota after all runs

- Provider daily: 378/400
- Global daily: 201/4000
- Project daily: 201/400

Do not launch another large provider-backed benchmark before the provider daily window resets.

## Artifacts

- `reports/benchmark/public_canary_rag_v6_after_quota_clear_2026-09-26.json`
- `reports/benchmark/public_gold150_rag_v6_after_quota_clear_2026-09-26.json`
- `reports/benchmark/public_router_regression_rag_v6_2026-09-26.json`
- `reports/benchmark/public_router_regression_rag_v6_failed4_retry_2026-09-26.json`
# Quality recovery update (RAG v9, 2026-09-26)

- Production release: `rag-v9-quality-ee56d00` (runtime cache namespace v9).
- The seven previously false-blocked scope cases now reach RAG and pass: **7/7 outcome** across the focused reruns.
- The previous 29 `source_verification_failed` cases were replayed on v8: **4/29 passed**.
- After fixing list ordinals being mistaken for unsupported legal numbers, the 12-case `source_required_fact_unsupported` slice reached **8/12 outcome**, **7/12 citation-any**, and **6/12 citation-all** on v9.
- The original 6 RF15/preflight failures are resolved: focused acceptance suite **42/42 passed**; core gate suite **9/9 passed**.

Remaining failure classes are intentionally not bypassed:

- 7 temporal/amendment questions require corpus validity metadata or a verified amendment bundle.
- 4 fact-verifier cases still need focused treatment for measurements, percentages, time ranges, or exception clauses.
- 3 provider responses still return empty citations after one bounded repair.
- Three isolated failures remain in branch verification, claim selection, and citation-outside-context handling.

Do not lower the temporal or source verifier merely to improve the score. The next safe work package is metadata enrichment plus focused verifier normalization with regression fixtures.
