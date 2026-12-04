# E1 completeness and numeric checkpoint

2026-10-04. Shadow only; not a production gate PASS.

Independent query extraction (does not see draft/Gold) followed by separate
source-bound answer coverage review has been implemented. Five questions ask
two explicit facts each; each has a complete and a source-supported-but-omitted
draft. Source/labels audited before calls; raw extraction audited for actual
meaning after calls, not just obligation count.

- 5/5 query ledgers valid and independently judged to preserve both requested facts.
- 10/10 final reviews valid, matching manual development labels.
- Complete drafts:5/5 complete-advisory; omitted drafts:0/5 complete-advisory.
- Every omitted draft retains an unresolved `o2`; no schema recovery/model retry.
- Model calls15: extraction5 +review10, Antigravity gemini-3.7-flash-medium.
- Observed input11,336/output4,180/provider total23,066 tokens; inconsistent
  totals retained, no quota% or monetary cost inference.
- Single-call P50 3.507s/P95 5.990s, NOT whole chat pipeline latency.

Run: `completeness-shadow-v2/`; v1 preparation is retained but never called,
because early ID/count validation was hardened before v2 was frozen.
This experiment specifically has10 drafts from5 question families, derived
from already seen development sources; not an unseen holdout.

## Numeric v2

Recognizes m/mét, m²/mét vuông, cm²/centimét vuông, and keeps working-day,
explicit calendar-day and unspecified-day units distinct. Reference/presentation
digits are classified but remain visible; unresolved quantities are not waived.
141 numeric unit tests pass. Semantic actor/action/condition roles remain
unverified and no numeric output may override the live guard.

Zero-call rerun of original novel20 raw valid support bindings audits13 supported
segments; warnings decrease3→2. The remaining warnings are dotted area notation
`1.250 m²` ambiguity and a reference digit. This is not an improved legal-accuracy
metric. New immutable output:
`reports/v83-quality-improvement/proposition-novel-shadow-v1/numeric-diagnostics-v2.json`.

## Regression and boundaries

259 selected current tests pass (completeness driver/fixture/contract, E0 helper,
numeric audit/report). Earlier full BE2448 pass was collected before new tests;
subsequent full suite2647 tests passed in225.10s. Local frontend111 tests/build/lint pass,
but built JS asset differs deployed FE; do not call this production asset parity.

Important: neither exact provenance nor two agreeing semantic stages prove
legal truth. Independently extracted obligations may still miss natural-language
intent. Wrong-topic exact binding is valid provenance but can be semantically
wrong. New80 controls,20 journeys, full90, context ownership, bounded serving
state machine and live/resource gates remain. See `integration-gap-audit.md`.

Original corpus/Gold and live v83 unchanged; E1 small-control success permits
broader offline E2 work, not serving integration or a blanket guard bypass.
