# End-flow execution ledger — 2026-10-05

User instruction: run the full improvement/acceptance flow without asking after each step. This ledger follows `docs/06-campaigns/end-to-end-final-acceptance-plan-2026-10-04.md`; it does not replace its gates or lower targets.

## Frozen starting point

- Remote current directly checked: `/home/daytona/traffic-rag/app/releases/rag-v83-retention-pdf-map-v1`.
- Daytona sandbox: `75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7`; disk checked 10G total, 7.5G used, 2.6G available. This is disk usage, not measured CPU/RAM capacity.
- Live runtime source downloaded read-only to `live-baseline/runtime.py`; no deploy/restart performed.
- Local branch: `wip/pre-demo-no-auth-ip-history`, unrelated dirty files preserved.
- Full local tests last completed: 3625/3625. Not proof of live legal accuracy.
- Frozen source-proof baseline: legacy69/90, candidate date proof one additional supported statement; original canary1/12 proof, completed citations2. Citation completion is reported separately, never retrospectively credited to the original answer.

## Work tracks

| Step | Work | Status at start | Required evidence |
| --- | --- | --- | --- |
| F0 | Confirm live source, freeze protocol/cases/hash | IN PROGRESS | inventory, manifest, original scores |
| F1 | Complete date intent coverage + exam source/scenario proof | IN PROGRESS | source-derived checks, negative/omission controls, tests |
| F2 | Matched frozen90/12 and new controls; maximum two rounds/root cause | TODO | raw outputs, denominators, citation repairs separate |
| F3 | Safe runtime adapter/provider failure/retry budgets | CONDITIONAL | F2 gates passed, bounded flag-off adapter and rollback |
| F4 | Staging/live FE–BE–PDF/security/session/load acceptance | CONDITIONAL | actual deployed artifact identity and raw results |
| F5 | Clean research/release snapshot, thesis report, final verdict | TODO | verified copy, limitations, reproducibility |

Independent workers: exam proof implementation and frozen-block triage. Main: date/query coverage, composition/replay, integration and conclusions. Reviewer cannot approve deployment by advisory vote.

## Decision rules

- Keep legacy validation and unknown states; never substitute AI approval for source proof.
- Source-relative support, answer completeness, current applicability and serving acceptance are distinct metrics.
- Do not infer the user's licence class or absence of a fatal-question error from missing context. Conditional/general answers are permitted only with explicit source scope.
- Query coverage uses independently parsed input, not the model's rewritten obligation list as its own oracle.
- Any known wrong-accept blocks promotion. After two ineffective rounds, record the failure/alternative and retain the safe release; do not silently relax thresholds.
- Existing90 are development regression, synthetic60 are development, never independent legal Gold.
- At most500 provider calls this flow, no account-rotation workaround. Prefer zero-call replay. Retain initial failures, no best-of selection.
- Promotion requires the existing full90 gates and additional acceptance gates from the parent plan. If they fail, F3/F4 are not marked DONE, no live deploy just to finish a checklist.
- Never deploy the older dirty local tree over livev83. The actual rollback target is the checked retention/PDF-map release, not a similarly named older v83 archive.
- No unrelated cleanup/deletion or blanket commit. Secrets/browser profiles/private histories are excluded from snapshots.

Completion means either an evidenced accepted release or an explicit failed/limited-demo research outcome with next direction, not pretending every conditional gate was run.
