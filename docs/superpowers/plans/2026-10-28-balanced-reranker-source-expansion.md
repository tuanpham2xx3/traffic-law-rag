# Balanced reranker source-expansion plan

**Status:** approved next direction after `STOP_NOT_MET_FEASIBILITY_SEMANTIC`.

**Parent edition:** `P2-propositions-v6` remains immutable. It contains 327
accepted Silver propositions from all 59 eligible train families, but only 254
remain under the default cap of six units per article. No query or training
pair has been admitted.

## Decision

Do not train, paraphrase-fill, release Gold families, or raise the per-article
cap on the current edition. Open a separate source-expansion feasibility
edition. The immediate target is at least 140 independently supported raw
propositions from new source components. This gives enough buffer to seek at
least 350 accepted units after semantic review, deduplication and cap checks.

The gap is structural rather than an authoring failure. All current families
from `ND-168-2024`, `TT-65-2024-BCA` and `TT-79-2024-BCA` are Gold-blocked,
while the accepted train propositions contain only registration 2, sanctions
6 and licence-points 0. Reusing those Gold sources would invalidate the heldout
protocol.

## Candidate-source policy

Only official, independently retrievable documents enter discovery. A document
is not train-eligible merely because it is new to the folder. Before OCR or LLM
authoring, verify symbol, issuer, issue/effective dates, source URL and PDF hash;
then run exact/near-duplicate, amendment/repeal/reference and Gold-registry
closure. Consolidations or amendments that reproduce a Gold source remain
blocked with that source group.

The road-law universe is larger than the locked demo corpus. The following is
only an initial discovery seed, still **unapproved for train**, and must not be
treated as an exhaustive document list:

- `12/2025/TT-BCA`: driving tests, issuance and international driving licences.
- `156/2024/ND-CP`: licence-plate auctions and related registration procedures.
- `176/2024/ND-CP`: management of proceeds from road-traffic sanctions and
  licence-plate auctions.
- `67/2023/ND-CP` plus its current amendment lineage: compulsory motor-vehicle
  civil-liability insurance.
- `26/VBHN-BTC-2025`: registration/plate fees; use first as a duplicate and
  relation-control witness because a consolidation may belong to a blocked
  source component.

S1 must also search and disposition every relevant source family, including:

- patrol/control and administrative enforcement (`73/2024/TT-BCA` lineage);
- driving tests, licence issuance/exchange and international licences
  (`12/2025/TT-BCA` lineage);
- driver training and legal-knowledge certificates (`14/2025/TT-BXD` lineage);
- vehicle load, road-size limits, oversized/overweight vehicles and permits
  (`12/2025/TT-BXD` lineage);
- plate auctions (`156/2024/ND-CP` lineage);
- compulsory motor-vehicle insurance (`67/2023/ND-CP` lineage);
- registration, inspection, fees, road infrastructure, transport operations,
  sanctions, licence points, traffic control and their amendments,
  consolidations, replacements and effective-date changes.

Each discovered document receives one disposition: already covered,
independent expansion candidate, Gold/heldout-linked, duplicate/consolidation,
out of product scope, superseded/historical, or unresolved. S1 is not complete
until the domain matrix records searched official source, query/date and a
reason for every disposition; it cannot stop after processing the seed list.

Official discovery pages:

- https://vanban.chinhphu.vn/?docid=213022&pageid=27160
- https://vanban.chinhphu.vn/?classid=0&docid=211979&pageid=27160
- https://vanban.chinhphu.vn/?classid=1&docid=212165&orggroupid=2&pageid=27160
- https://vanban.chinhphu.vn/?classid=1&docid=208599&orggroupid=2&pageid=27160
- https://vanban.chinhphu.vn/?classid=2629&docid=214901&pageid=27160

## Execution flow and gates

### S0 — Freeze and reproducibility

Pin the v6 manifest/gate hashes, Gold-blocked registry and current source split.
Use read-only verification; do not regenerate any pinned manifest. Gate:
`PASS_PARENT_PIN` or `STOP_SOURCE_IDENTITY_MISMATCH`.

### S1 — Official-source discovery

Build a source ledger with official URL, symbol, issuer, dates, document type,
PDF URL/hash, amendment lineage and proposed product intent. Exclude expired or
unverifiable candidates. Discovery itself grants no train eligibility. Gate:
`PASS_DISCOVERY_VERIFIED` or `STOP_NO_VERIFIED_SOURCES`.

### S2 — Relation and leakage audit before OCR/LLM

Run document-symbol relations, amendment/repeal closure, exact body hashes,
near-duplicate witnesses and the Gold registry. Assign whole components only.
Any candidate linked to Gold remains Gold-blocked. Gate requires at least three
new independent components and zero Gold/validation/test overlap; otherwise
`STOP_NOT_MET_INDEPENDENT_SOURCE_BREADTH`.

### S3 — Clean corpus intake

Download/copy approved PDFs into a new immutable raw edition, extract text with
the existing OCR-v2 policy, preserve page mapping, separate normative text from
forms/appendices and produce review warnings. No automatic “100% clean” claim.
Gate: all source/page/hash/provenance checks pass and every high-risk page has a
review disposition.

### S4 — Proposition inventory and taxonomy-v2 feasibility

Enumerate proposition candidates before query generation. Derive topics from
fact content and compare them with product intents. Do not force the old seven
topic labels if the verified source inventory does not support them; any change
requires an explicit taxonomy-v2 report and leaves v1 untouched.

Capacity gate:

- at least 140 new raw distinct proposition candidates;
- projected at least 110 accepted units after a conservative 20% loss reserve;
- at least 96 accepted units must survive the six-per-article cap, because the
  current capped edition has 254;
- breadth over at least three independent source components;
- no topic represented only by paraphrases of one proposition.

Failure is `STOP_NOT_MET_SOURCE_EXPANSION_CAPACITY`, followed by either another
source-discovery revision or a separately approved narrower research scope.

### S5 — Bounded semantic pilot

Author/judge a source-diverse pilot first: at least two articles per component,
including numeric, exception, multi-condition and cross-reference cases. PASS
requires at least 90% accepted, zero wrong-source accept and zero incomplete
broad-list accept. One prompt/schema revision is allowed. A second failure is
`STOP_NOT_MET_EXPANSION_PILOT`.

### S6 — Full semantic wave and allocation

Run within an explicit request/token budget and preserve raw responses. Merge by
new revision, perform independent semantic novelty review, pair-384 visibility
audit and constrained allocation. PASS requires at least 350 accepted capped
coverage units total and an independently feasible validation/test allocation.
Only then may Task 5 query authoring resume from the parent plan.

## Conditions for stopping

This plan stops only at a named STOP gate above or after `PASS_EXPANDED_CAPACITY`
with all source, relation, semantic, cap and heldout checks recorded. A download,
OCR smoke test, LLM pilot or raw count alone is not completion.

## OCR acceptance requirement — user checkpoint 2026-10-28

The user requires removal of all garbage characters before manual review.
Every intake page must retain its original PDF page mapping. Audit Unicode
private-use/replacement/control characters, isolated garbage, page furniture,
article/list numbering, numeric units and table row/column meaning. Resolve
flagged content against the source image; never delete uncertain legal text
merely to achieve a zero-warning count. Keep unresolved pages blocked and
visible in the review UI. AI review alone cannot certify 100% correctness.
Deliver a PDF/text comparison HTML with exportable manual decisions; only
approved pages may enter the clean edition. Existing corpus stays unchanged.

Checkpoint: downloaded first 10 instruments/13 PDFs (931 pages), plus five
additional independent-identity candidates/5 PDFs (223 pages). TT40/2025/BXD
was discovered again and excluded from additions because candidate-v5 already
contains its identity. This is an identity preflight, not completed relation
closure. OCR drafts completed for ND176 (6), TT155 (6), ND156 (44), TT73 (41)
and ND67 (126): 223 pages, AI reviewed 0 at this checkpoint. Existing OCR
frontmatter incorrectly claims Gemini review even without a review run; treat
that field as untrusted and use run_manifest reviewed_pages/model instead.
9Router initial 401 resulted from missing bearer authentication in the OCR
invocation; the active local API credential can be read in memory from the
existing router database. Authenticated model discovery succeeded; upstream
preflight is being checked. No secret is stored in these notes.

Latest execution: all18 physical PDFs/1154 pages have raw extraction completed.
Two source-image checked pilot drafts (ND176 and TT155,12 pages total) are in
one manual-review HTML. The other pages are not certified clean. The first
bounded image-review wave covers211 pages (ND156, TT73, ND67),300 requests and
3M token reservations. Recovery v2 carries forward v1 reservations and cached
valid packets; it does not reset counters. See PROGRESS.md and wave checkpoint
for current status. Cleanup of normative text/forms/tables remains before S4;
all new train admission remains locked.

### Bounded line-binding recovery revision

Wavev2 finished at188/211 valid image reviews. The23 missing pages mostly have
free-form original strings that differ from the actual OCR input. Keep legacy
raw responses and exact-quote verdicts unchanged. Try a separate line-binding
contract only on those failed pages: model selects integer line ranges from a
packet bound to PDF/text/image hashes; code derives the exact original span.
Require document/page/packet identity, strict range types/bounds, no overlapping
edits, raw receipts, and numeric-change warnings. Derived originals are labeled
as packet-derived, never claimed as model quotations. A valid packet does not
certify semantic correctness or cleanliness; manual source review stays locked.

Carry all prior wave reservations forward, including unknown usage and
above-reservation reported usage. The cumulative limit remains300 requests/3M
token reservations. Target23 missing pages with at most one schema revision;
do not regenerate the188 valid reviews. PASS permits review drafts only.
Malformed/wrong-source packets remain blocked; budget exhaustion is a controlled
STOP. No query/proposition generation or TRAIN admission is opened by this step.

TT73 is now explicitly held as Gold-linked through TT13 Article11 and cannot
count toward new TRAIN capacity under the frozen registry. Other sources need
their own relation/duplicate/split audit; identity novelty alone is insufficient.

### Remaining-source image-review tranche

The line-bound recovery produced23/23 structurally valid proposals, with no
source/packet identity bypass. This is not a cleanliness/semantic PASS. Preserve
the legacy v1 prompt packets and validate them with their original version.
Prompt v2 additionally directs removal of signature/stamp metadata, preservation
of legal numbers/conditions and real tables, and non-spam blank-form placeholders.

Proceed through the13 remaining physical PDFs/931 pages in S1-discovery-v4.
Read-only preflight must verify all PDF hashes, actual page counts, unique raw
source manifests, raw doc/page identities and931 raw-page bindings. New runner:
`python -m tools.ops.run_remaining_source_ocr_wave` (preflight-only supported).
Carry prior245 requests/2440000 reserved tokens forward. Enlarge the cumulative
review-wave envelope to1500 requests/15M token reservations for this larger
931-page scope; this is an internal reservation budget, not provider quota or
an asserted invoice. The two initial pilot-document usages remain separately
reported. Never reset prior reservations to make a restart pass.

Use3 workers,160dpi,2 attempts per page, packet/raw response receipts and
per-page checkpoints. Three consecutive provider HTTP401/403/429/503 or timeout
failures open the circuit; only a real API success resets that counter. Provider
unavailability does not establish exhausted quota. Source hashes/physical pages
and pending manual review remain mandatory; outputs are proposals, not clean
corpus admission. The next locked stage is residual/source/table/form cleanup,
then a combined full manual-review edition, before S4 or any TRAIN admission.

### Verified recovery and legacy provenance gap

V3 failed at Windows checkpoint replacement (WinError5), not at a proven
provider quota limit. Preserve its receipts and interruption evidence. Use
bounded atomic replacement retries with regression tests; resume v4 with
975 requests/9745225 reserved tokens carried forward. Never overwrite v3.

The prior211-page review set mixes151 legacy raw-response-backed reviews,
37 legacy cache-only reviews without original provider response, and23
line-bound recoveries. A mixed adapter must retain contracts/provenance.
The37 cache-only pages cannot be certified via raw-response revalidation;
derive their exact identity set and perform new source-image review with raw
receipts after v4 completes, within the same1500/15M cumulative envelope.
Do not relabel legacy parsed caches as new line-bound provider responses.
Final source cleanup requires all18 PDFs/1154 physical pages accounted for,
explicit blocked/unresolved ledger, numerical/table/form review and a single
manual-review edition. Structural validator PASS alone cannot open S4.

### Current-draft cleanup execution — 2026-10-29

Freeze the verified18-PDF draft roots separately from raw OCR. Select170
unresolved physical pages (88 remaining-source,82 prior-source); packets must
carry current-draft text while preserving original raw text/hash separately.
Do not apply current-draft offsets to raw OCR. Carry cumulative1242 requests/
12415225 token reservations from the37-page review, including all receipts.

Pilot v2 prompt produced2/3 resolved proposals, with a low-confidence form
kept blocked. Opt-in prompt-v3 strengthens table leaf columns/list grouping
and blank-form rules; oldv1/v2 packets stay immutable. Second3-page pilot
produced3 structurally valid proposals; independent source review still found
presentation issues. Full170-page wave is authorized as proposal generation
only, max240 new requests within the original1500/15M envelope, no automatic
clean admission. Numerical fidelity/content gains do not certify layout.
Source-image Codex revisions supersede difficult form proposals explicitly.

After final wave: verify raw responses and current-draft bindings, overlay
resolved pages into new revisions, retain unresolved pages, apply source-checked
Codex corrections and account for13 formerly empty pages (11 blank/metadata,
2 rotated TT73 forms restored). Re-audit all roots and publish only a clearly
unapproved review artifact with remaining risks; S3 PASS requires high-risk
source dispositions and user manual approval, not merely an empty warning list.
If the existing envelope is exhausted, record STOP_REVIEW_WAVE_BUDGET with
exact remaining pages; do not silently raise the limit or claim all-clean.

## Explicitly deferred

- Query generation, negative mining, reranker training and Colab export.
- Changing the Gold set or using Gold passages as train positives/negatives.
- Declaring current-law completeness; validity timeline remains a separate gate.
- Promoting any model or changing the live demo.
