# AI-only campaign progress — 2026-10-05

Plan: `docs/superpowers/plans/2026-10-05-ai-only-campaign-execution.md`

Ruling: user approved AI-only exploratory evaluation, not independent legal gold and not production promotion. Keep all independence and serving gates unchanged. Cost if mistaken: exploratory results could be misrepresented as generalization; provenance must remain visible.

Task 1: in progress — native adapter and strict rejection tests delegated.
Task 2: read-only transport/ledger investigation in progress; no provider calls authorized by this artifact.

Preflight: adapter produces label-free native cases; protocol freeze consumes balanced cases plus labels. Existing Q/A positives cannot supply negative/unknown strata. Preserve this blocker, do not infer labels from AI review pass.

Ruling: reuse archived balanced 24/48 AI labels for exploratory evaluation; new Q/A candidates remain a separate diagnostic set. Preserve original bytes and development-overlap flags. Cost if mistaken: results apply to archive distribution, not fresh unseen questions.

Transport investigation: existing canary usage is inconsistent (34 input + 5 output versus 162 total). It must not authorize dispatch. Source loader currently retains extra corpus metadata, causing canonical binding mismatch with protocol nine-key sources.

Fresh baseline verification: 78 protocol/budget/transport/report tests passed before changes.

Task 1 implementation: pure AI candidate intake added, 21 focused tests pass;
task review pending. Integration suite with protocol/budget/transport/report:
99 tests passed. Actual inputs are not mislabeled ready: new QA source hashes
do not match archived snapshot, and current corpus lacks required page locators.

Task 2 implementation in progress: native-source locator compatibility.
Verified root cause: all 72 archived case packs reject seven-key article_path
because chapter/section keys are outside the relation locator schema. All 83
archived sources have a nonempty article. Fix source compatibility only; do not
relax governing/target relation validation or change native-source bytes.

Task 1 review found two Important issues: unreferenced projected corpus rows
were not fully schema-validated, and invalid case IDs were echoed as arbitrary
JSON in rejection metadata. Fix tests are RED (9 failures before code fix).

Task 2 first integration verification: 70 native-locator/role-pack/augmentation
tests passed; archived native pack reconstruction now passes 72/72 (previously
0/72). This proves structural source compatibility, not legal accuracy.

Archive canonical projection comparison: all 83 original sources match nine-key
projection of raw frozen corpus exactly; 0 text/identity/locator mismatches.

Ruling: loader must strictly project only original/addition sources needed by
the selected split after authenticating the entire raw corpus hash, scanning
all raw identities/duplicates and text hashes. Raw corpus includes unreferenced
table/header rows with missing official symbols; do not invent metadata or let
them invalidate otherwise verified selected sources. Cost if mistaken: this
loaded map is not a full corpus inventory; any newly requested source must be
projected and verified explicitly before admission.

Full regression during active code edits: 2298 passed, 1 failed, 6 subtests
passed. The failure was code_drift in a pinned fixture after source changed
mid-run. This run is not claimed green; rerun on stable final code is required.

Tasks 1/2 scoped re-review: clean, both Important adapter issues fixed; no
remaining findings. Source-only native compatibility preserves relation schema.

Task 3 real integration: created new `ai-only-native-v2` child under existing
campaign root without overwriting parent or resetting ledger. Both real splits
load successfully: 24 calibration / 48 evaluation, all 72 bound packs, dispatch
false. Frozen corpus/case/protocol bytes remain unchanged. Bound source subsets:
16 calibration chunk IDs, 29 evaluation chunk IDs (controls share source chunks).

No provider evaluation attempts were dispatched in this implementation turn.

Task 3 scoped review: clean. Stable full working-tree regression: **2320 passed,
6 subtests passed in 364.78s**. Original-source comparisons and child artifact
byte/hash audit all passed. Unrelated pre-existing trial/fixture changes remain
unstaged; this is not a clean production release snapshot.

Pure initial-stage preflight: all 216 obligations/independent-intent/partition
inputs constructed across 72 cases without provider calls or reservations.
Prompt character lengths: min=1181, median=1618.5, max=2355. These are not token
measurements and do not certify paired/final-stage worst-case budgets.

Final stable regression after the DTO adapter: **2351 passed, 6 subtests passed
in 391.95s**. The adapter is opt-in and fail-closed: it canonicalizes only the
verified successful worker shape (`response` object, `error_class: null`) in a
deep copy; unknown fields, failure rows, lists, and default-off behavior remain
rejected. The two prior real canary attempts remain immutable transport failures
and were not retried or relabeled.

The next provider benchmark is not claimed here: it requires a new bounded
ledger-backed canary using the corrected worker DTO, then the 24/48 campaign.
No new provider call was made after the two recorded failures in this bounded
repair task.

Follow-up bounded canary after the DTO/accounting fix used a fresh case (`c03`)
and succeeded. The worker returned an object response and a provider total
that exceeded exposed input/output subtotals; raw usage was preserved and the
codec safely downgraded to `observed_total_only` rather than fabricating hidden
tokens. Canary tests are **32 passed**. This smoke remains shadow-only; the
24/48 legal-quality campaign has not been run yet.
