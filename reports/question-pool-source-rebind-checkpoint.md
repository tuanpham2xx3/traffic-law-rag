# Question pool source rebind checkpoint — 2026-10-30

Author/reviewer: Codex source-binding worker. Scope: Task2 deterministic source
reconstruction only; no semantic review, new questions, label approval, TRAIN
admission or production change.

Current artifact is `reports/question-pool-source-rebind-v4/`. Census remains
`reports/question-pool-reconciliation-v2/`, with 661 selected IDs and all old
editions unchanged. Source ledger SHA256 is
`5a3113dac963c6e43afa030a067ebbac91aaa472e1f0b10cdd2ecc2c75984ecb`.

## Verified results

- 661 rows accounted: 154 source_equal, 81 rebound, 404 protected, 17 ambiguous,
  5 unmatched. The 235 uniquely bound unprotected rows proceed to semantic
  review; they are not new admissions. Ambiguous/unmatched rows remain source
  quarantined individually.
- All 132 existing admitted memberships are source_equal and retained without
  semantic/label recertification. No retained row maps to protected, ambiguous
  or unmatched. This does not certify all current labels or runtime scope.
- Protected means explicit Gold OR frozen validation/test/heldout registry,
  with per-destination registry record/hash or exact Gold-file regex witness.
  The 404 count is not a model-contamination finding.
- Six upstream manifests verified read-only, together with pinned Gold input
  files. Current output manifest verifies. Independent reconstruction into a
  temporary directory reproduces the final source ledger bytes and hash.
- `authoring-wave-manual-04` uses an existing admitted supplemental boundary
  repair, not an invented current-corpus chunk. Its existing exact passage is
  present in the hashed MD source with actual line255 article29 heading. The
  ledger records this supplementary authority and preserves existing page
  metadata as metadata, not a new PDF-page verification.

## Commands and checks

`py -m tools.data.question_pool_source_rebind --output reports/question-pool-source-rebind-v4`

`py -m pytest --confcutdir=tests tests/test_question_pool_source_rebind.py tests/test_question_pool_campaign.py -q`

Combined focused suite: 26 PASS at checkpoint. Tests cover corrected inline
heading/containing article, missing Gold registry, ID without source bytes,
mixed-family ambiguity, retained non-recertification, amount-preserving quote
diagnostics, tampered manifests, unverified heading exclusion, exact source
boundary containment, supplemental source hash/article checks and stable order.
Initial tests were observed failing before implementation; reconstruction also
exposed a real nondeterministic evidence-order defect, fixed by sorting.

## Rulings and prior attempts

- Runtime passage is exact canonical chunk.text; for the 132 retained rows,
  an exact existing admitted passage may be retained after source containment.
  Heading metadata is explicitly `scope_context_unverified_not_runtime`; no
  unverified heading text is prepended to the runtime passage.
- Source identity is verified MD file/hash where available. Otherwise the
  ledger records the actual pinned corpus snapshot path/hash with
  `source_revision_kind=corpus_snapshot`; it does not invent a missing MD hash.
  Missing frozen group/split assignments remain null with explicit flags.
- v1 is preserved as superseded: it assembled canonical heading metadata into
  runtime before the root's raw-passage ruling arrived. v2 applied raw passages
  but lacked the supplemental admitted boundary and source-revision metadata.
  v3 fixed those, then a read-only rebuild found differing mapping_evidence
  ordering. That tempfile comparison differed on three rows; it was initially
  conflated with the later v3-to-v4 comparison. Exact on-disk v3-to-v4 comparison
  shows four ambiguous IDs changed only mapping_evidence order: s500_0013,
  s500_0041, s500_0182, s500_0207. v4 is byte reproducible. All 235 unprotected
  uniquely bound rows are unchanged from v3, as are all 12 semantic pilot rows.
- No upstream manifest was regenerated or edited to make a check pass.

Next action: Task3 exact runtime semantic review for eligible rows and truthful
source quarantine/protected dispositions for the other rows. Stage receipt and
campaign decision integration belong to the root; `audit.json.passed` states
that source accounting completed, not a complete campaign or TRAIN-ready gate.

## Source-stage bridge checkpoint

`tools/data/question_pool_source_stage.py` exported the create-only package
`reports/question-pool-source-stage-v1/`. Its 661-row source-accounting ledger
retains 132 existing memberships without semantic recertification, emits 404
protected and 22 quarantine final-decision receipts, and leaves 103 additional
rows pending semantic review. The controller accepts SOURCE_REBIND and reports
CONTINUE_SEMANTIC_REVIEW, 426 verified final decisions, 235 pending decisions,
no issues and train_ready=false. No final TRAIN receipts were fabricated.

Commands: `py -m tools.data.question_pool_source_stage --output reports/question-pool-source-stage-v1`
and `py -m pytest --confcutdir=tests tests/test_question_pool_source_stage.py tests/test_question_pool_source_rebind.py tests/test_question_pool_campaign.py -q`.
Combined suite: 33 PASS. Read-only reconstruction of controller status equals
the stored status; package manifest verification reports no issues. This bridge
did not modify the campaign module or any input manifest.

Next independent preparation is a read-only audit of current 132 candidate
label reuse under the new packet/source/runtime contract; no relabeling or API
calls are authorized by that preparation.

## Label reuse preparation checkpoint

Final diagnostic: `reports/question-pool-label-reuse-audit-v2/`, generated by
`py -m tools.data.question_pool_label_reuse_audit --output reports/question-pool-label-reuse-audit-v2`.
All 132 existing positives match the new semantic packet's query, facts,
runtime passage, visible bytes, token IDs and pinned tokenizer. All 309 existing
negative records rebind to the claimed canonical families with exact source
spans; none are protected or lack canonical family, split, group or visibility.
Their query, fact strings, visible bytes and pair token counts match. All 132
questions retain at least two content-distinct compatible candidate payloads.

No verdict was transferred or rejudged. Compatible payloads still require the
raw judge lineage/protocol check or a current-protocol rejudge before admitting
new label receipts. 76 negative records omit their own nested query/facts and
are explicitly bound through their exact admitted parent row. Existing negative
fact hashes equal existing row hashes for 233 records; all 132 new positive
packet fact hashes differ from the legacy hash contract despite equal actual
query/facts. Hash-contract differences alone are not stale-content evidence.

Initial audit v1 is preserved as superseded. Its adapter compared 101 legacy
required_facts string arrays directly with modern fact/quote object arrays and
therefore undercounted compatible payloads. An observed failing regression test
now checks this schema; v2 correctly compares exact fact strings. This was an
adapter representation error, not 101 corrupt legal facts.

Output manifest verification has no issues. Independent temporary rebuild
reproduces all five output files byte-for-byte. Combined source/campaign/bridge/
label-reuse focused suite: 37 PASS. API calls=0, labels modified=false,
memberships modified=false, negative verdicts recertified=0. Next Task4 action
is verified judge-lineage reuse or truthful current negative review, including
the newly eligible 103 questions with no admitted negative package.
