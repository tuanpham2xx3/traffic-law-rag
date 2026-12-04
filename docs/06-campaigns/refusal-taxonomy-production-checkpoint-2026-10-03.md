# Refusal taxonomy production checkpoint - 2026-10-03

## Release

- BE: `rag-v63-refusal-taxonomy` on Daytona.
- FE: `https://pl.tuanpq.com`, deployed by Vercel from `frontend-v2`.
- The FE supports typed outcomes, preserves the refused state, and reveals new answers progressively by Vietnamese-safe grapheme clusters.
- History renders immediately and reduced-motion users do not receive the reveal animation.

## Acceptance results

- Live taxonomy development set: `30/30` pass.
- Accuracy: `1.0`.
- False-refusal rate: `0`.
- Operational-error rate: `0`.
- Clarification subset: `6/6` pass.
- Missing-facts scenario subset: `9/9` mapped to a supported response.
- Answerable subset: `15/15` pass.
- Latency: P50 `3795 ms`, P95 `13836 ms`.
- FE unit/component tests: `106/106` pass.
- FE lint and production build: pass.
- Live Playwright FE checks: `2/2` pass, covering mobile layout, composer, XSS escaping, citation panel, feedback, reload, and conversation continuity.

## Evidence

- `data/laws/eval/refusal-taxonomy-v1/live-dev-v63-hybrid-final/`
- `data/laws/eval/refusal-taxonomy-v1/live-targeted-clarification-v63-hybrid/`
- `data/laws/eval/refusal-taxonomy-v1/live-scenario-v63-recovered/`
- `data/laws/eval/refusal-taxonomy-v1/fe-v2-v63-live-smoke/`

## Remaining release work

The implementation slice is complete. Before closing the whole production campaign, review and freeze the 100-case holdout, aggregate telemetry for the observation window, and record the WP7 promotion decision.
