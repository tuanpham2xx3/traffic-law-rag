# RF10-D Retrieval Decision

Decision: `B_parser_only_router_guard_selected_for_RF10_1`
Selected RF10.1 retrieval control: `B_parser_only_router_guard`

RF10 retrieval-only benchmark indicates `B_parser_only_router_guard` is the best retrieval-only variant. This does not imply removing LangGraph from production orchestration, because RF10 retrieval-only does not evaluate answer generation, monitoring, traceability, rollback, and production guardrails. B should be used as the retrieval control/baseline for RF10.1 answer-generation benchmark.

C/D framework fallback behavior requires follow-up analysis before using framework routing as retrieval ranking default. D does not yet prove Graphiti gain because no concrete graph/facts artifact was consumed by the runner.

## Reasons

- B has best overall Hit@K/MRR in RF10 retrieval-only benchmark.
- B does not regress against C overall.
- B has lower fallback rate than C/D.
- B keeps exact/validity/scenario-validity guard groups above critical threshold.
- C/D fallback behavior is documented and materially higher than B.
- D used frozen evidence only and shows no independent gain over C.
- Stale gold exclusions are documented as non-blocking debt.
