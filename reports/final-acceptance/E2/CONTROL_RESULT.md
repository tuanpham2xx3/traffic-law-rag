# Narrow draft-control replay results

These are development component controls, not full chatbot accuracy or acceptance.
No serving guard was removed; live v83 remains unchanged.

| Run | Evaluated | Matched labels | Wrong drafts accepted |
| --- | ---: | ---: | ---: |
| Deterministic partition + source support v1 | 80/80 | 79/80 | 0/32 |
| Same drafts + context-grounding policy v2 | 80/80 | 80/80 | 0/32 |
| Independent intent/completeness | 80/80 | 80/80 | 0/8 omissions judged complete |
| Prior novel20 regression, new support policy | 20/20 | 20/20 | 0/10 |

The v1 mismatch was a source-supported draft missing the independently requested
exam duration. The support reviewer conflated missing information with a false
written claim. The general v2 policy separates these tasks while retaining actor,
condition, exception, comparator and numeric-role checks. No case-specific waiver
or label correction was used. All prompts and raw responses remain preserved.

The 80 controls consist of 40 query families: 40 full drafts, 32 contradictory
substitutions and eight supported-but-incomplete drafts. They use ten topical
families and six documents. They do NOT cover all ten planned behavioral groups,
unseen holdout, live routing, actual retrieved evidence, session or user journeys.
Many positive answers copy source wording and are easier than natural dialogue.

The intent extraction audit found all requested facets but retained two scope
wording warnings (cases 37/38). Support/completeness contract validity and exact
quotes are not proof of legal truth or current-law validity. Full90 quality and
20 actual dialogue journeys are still pending. No release approval follows from
these small perfect scores.

Artifacts: `support-deterministic-v1/report.json`, `support-scope-v2/report.json`,
`completeness-shadow-v1/report.json`, `novel20-scope-v1/report.json`,
`scope-candidate-independent-audit-v1.json`, `support-disagreement-audit-v1.json`.
