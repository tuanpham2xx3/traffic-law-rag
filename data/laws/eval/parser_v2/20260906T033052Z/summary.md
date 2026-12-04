# Parser V2 evaluation

Decision: **BLOCKED_DATA**

- Total score: 89.93/100
- Intent macro-F1: 1.000
- Slot/binding F1: 0.647
- Route accuracy: 1.000
- Numeric exact accuracy: 1.000
- Polarity/exception accuracy: 0.875
- Metamorphic consistency: 1.000
- Latency p50/p95/p99: 0.254/0.588/1.001 ms

## Data readiness

- Count gaps: `{"adversarial": {"actual": 1, "minimum": 100}, "dev": {"actual": 1, "minimum": 300}, "validation": {"actual": 1, "minimum": 150}}`
- Validation problems: `0`
- Unreviewed cases: `5`

## Hard gates

- `false_open_zero`: PASS
- `wrong_exact_citation_bypass_zero`: PASS
- `exact_citation_regression_zero`: PASS
- `validity_regression_zero`: PASS
- `cross_issue_contamination_zero`: PASS
- `under_clarification_zero`: PASS
- `exception_scope_zero`: PASS
- `issue_source_spans`: PASS
- `numeric_source_spans`: FAIL
- `parser_exception_zero`: PASS
- `determinism_100`: PASS
- `latency_p95`: PASS
- `latency_p99`: PASS
