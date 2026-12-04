# Quality campaign comparison

Matched unique case sets: True

| Metric | Baseline | Candidate | Delta |
|---|---:|---:|---:|
| requiredFactRecall | 0.6830 | 0.7519 | 0.06896551724137934 |
| citationRecall | 0.7050 | 0.7625 | 0.05747126436781602 |
| citationPrecision | 0.6849 | 0.7456 | 0.06072796934865887 |
| successfulAnswerOrRefusalRate | 0.8556 | 0.9222 | 0.06666666666666676 |
| hardFailureCount | 26.0000 | 18.0000 | -8 |
| latencyP95Ms | 14220.0000 | 13188.0000 | -1032.0 |

## Limits

- Sequential observational runs; not a randomized causal experiment.
- Use the same evaluator revision for both summaries; retain original scores separately.
- Exact legal-unit citation matching does not prove semantic citation completeness.
- No security, load, dialogue, or unseen holdout acceptance inferred from Gold runs.

Provider token/cost coverage and cache slices: see accompanying JSON.
