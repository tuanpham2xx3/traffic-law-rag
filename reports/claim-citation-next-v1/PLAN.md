# Claim–citation and conversational response campaign

Start: 2026-10-05 (Asia/Bangkok). Live changes are not authorized by passing an offline metric alone.

## Frozen baseline

- Use role-aware-guard-v1/replay90-v2: 69/90 guard passes, 21 claim-citation issue occurrences.
- Preserve the original questions, answers, citations, corpus and labels.
- Guard pass is not legal accuracy. Prior model reviews are advisory, not adjudication.
- Preserve unrelated dirty files; never deploy the older local runtime over live v83.

## Execution and gates

1. Audit every remaining claim-citation occurrence, including per-source failure reasons, cited-versus-admitted coverage and explicit source-reference paths.
2. Probe joint evidence OFFLINE. Concatenation/lexical coverage is diagnostic only: it cannot prove subject, condition, date, exception or entailment. No guard override.
3. Select a narrow fix only when the audit establishes a cause. Add wrong-subject, number/unit/comparator, exception, polarity and cross-document controls before any override.
4. Separate answerable, conditional/general, partial, evidence-gap, genuine refusal and operational failure. Keep context after all outcomes. Do not pass unsupported prose as an evidence-gap message.
5. Run the old90 as regression, then a new locked 50–100-question natural-language/multiturn suite. Report facts, citation coverage, false refusals, false accepts and latency separately. Development controls are not holdout.
6. Port only reviewed patches into the actual live release, with feature flags, cache separation, canary and rollback. Confirm the live release first.

## Stop/change-direction conditions

- If connected joint evidence does not resolve lexical failures, do not broaden source union or lower thresholds to force scores.
- If an override lets wrong-subject/condition controls pass, reject that override.
- If provider/credentials are unavailable, continue deterministic audit and tests, but do not count unrun semantic/live checks as passes.
- Do not retrain reranker unless trace evidence establishes retrieval/ranking as the remaining cause.
