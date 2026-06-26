# Gold v2 Phase 6.5 failure triage decision

## Status

- Status: `phase6_5_failure_triage_complete`
- Cases triaged: `120`
- Failed cases triaged: `48`
- Rank depth: `50`

## Failed Case Actions

| Final action | Failed cases |
|---|---:|
| `fix_context_formatting_or_prompt` | 11 |
| `gold_case_or_evaluator_review` | 7 |
| `none` | 15 |
| `phase4_rerank_candidate` | 6 |
| `phase5_graph_validity_candidate` | 9 |

## Decision

Prioritize Phase 5 graph/validity because it is the largest confirmed failure group.

Do not move directly to Phase 7 until these confirmed backlogs are either accepted or scheduled.
