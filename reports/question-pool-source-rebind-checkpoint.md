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

## Ten independently rejected scope/fact repairs — draft checkpoint

`py -m tools.data.question_pool_scope_repair --output reports/question-pool-semantic-repair-drafts-v1`
created ten drafts from the exact root rejection packets. None is current TRAIN.
All original queries are preserved. Nine drafts add verified actual parent
article text from hashed NĐ166 MD: article22/Cục Đăng kiểm Việt Nam at decoded
line417 or article24/Sở Giao thông vận tải at line444. Clause lead and selected
point are independently matched inside that actual article, including the
noncontiguous a/b-point cases; old heading_chain is not used as evidence.

s500_0472 replaces the generic topic fact with five concrete requirements:
compact arrangement, secure restraint, no danger to road users/vehicles,
unobstructed driver view, and no obscuring lights/plate. Each has an exact
visible quote. Its existing source body is unchanged.

All ten drafts pass deterministic source-span and pair384 visibility checks;
pair lengths range131–164 tokens. They remain independent-review-pending,
semantic_verdict=null and train_admitted=false. New source-assembly/fact hashes
invalidate old verdicts and related negative verdicts. This is neither a new
Gold/TRAIN assignment nor a claim of present legal effect.

Evidence: every stored decoded-source character span reproduces exactly from
`Path.read_text(encoding='utf-8-sig')`; input/output manifests verify without
issues; independent temporary regeneration reproduces all files byte-for-byte.
Three adapter tests were observed RED then GREEN. Combined focused suite is
40 PASS. No API call or upstream source/census/label mutation occurred.

Next action: root independent semantic/scope review of all ten draft revisions,
then current-fact negative review and remaining campaign gates. Do not reuse
the prior positive or negative verdict merely because the text repair is small.

## Raw-bound semantic integration checkpoint

Current artifact `reports/question-pool-semantic-current-verdicts-v4/` was built
by `py -m tools.data.question_pool_semantic_finalize --merge-recoveries --output reports/question-pool-semantic-current-verdicts-v4`.
It verifies 235 original packets and every successful model attempt against
exact projected query/facts/visible passage, request prompt/hash, raw response,
model, per-ID verdict, packet/source/fact hashes and named-authority controls.
Subject labels may be descriptive, but quoted evidence must be an exact visible
substring and every required authority must be inside an evidence quote.

Latest schema-valid attempts produce 229 schema-valid model decisions (223
positive, six negative); six invalid model decisions stay visible. Actual
independent Codex decisions override the current semantic disposition without
rewriting Gemini raw: 42 original IDs independently reviewed, 26 positive and
16 negative; 193 model-positive IDs remain pending independent review. The two
root schema reviews and four invalid known-bad controls are bound to exact
packet/fact hashes. All ten known-bad original controls have actual root
negative reviews. Ten root-approved repairs remain separate revision records,
never substituted into the original census. Six failed historical response
rows preserve the real JSONDecodeError provenance; this was not quota proof.

Semantic stage remains locked and no TRAIN admission is emitted. Independent
temporary regeneration reproduces all six output files byte-for-byte; manifests
verify. Combined focused tests: 69 PASS. No API calls were made by this worker.
V1–V3 integration artifacts remain preserved as superseded checkpoints. Next
independent preparation is raw negative-verdict lineage for existing 309
negative records, followed by source-bound draft negative jobs for newly
eligible paths; current positive-scope failures continue to block their rows.

## Existing negative lineage and new path preparation

Final `reports/question-pool-negative-lineage-v2/` verifies all 309 historical
negative reviews: 101 exact LLM prompt/request/raw/model/verdict reconstructions,
60 Codex exact packet/decision/visible-hash records and 148 explicit Codex
parent-candidate reviews. All match the current admitted query/fact strings and
source/visible bytes. This recognizes real Codex provenance without inventing
Gemini responses. No current strict-protocol negative recertification is implied;
changed facts, such as strengthened authoring-v3-02, still invalidate transfer.

`reports/question-pool-new-path-negative-jobs-v1/` uses the exact latest split
resolution v6. Of 32 nonretained inherited TRAIN-component paths, three original
revisions were already held (coverage_309dd7981b2d544d, s500_0098, s500_0472).
Twenty-nine paths received two source-bound candidates each, all explicitly
unlabeled and review-pending. Existing negative labels apply only to their
original parent queries. New jobs keep exact original fact hashes and packet
hashes; no repair revision is silently substituted. Candidates were selected by
word-overlap diagnostic over the verified nonprotected source pool, not a claim
of production retrieval or zero-fact support.

Both final manifests verify and independent temporary reconstruction reproduces
their complete output bytes. Combined focused suite at this point: 70 PASS.
Lineage v1 is superseded because the module acquired the job-generation entry
point after v1 pinned its source hash; v2 pins the final module bytes.

Root then authorized bounded new-candidate Gemini review. Latest independent
all223 audit excludes 14 of the 58 jobs, leaving 44 jobs for 22 independently
accepted original query/fact revisions. Actual preflight: 123 prior shared
requests, 11 planned requests (batch4), total134/180 and reservation3,850,456/6m.
No held positive is converted to a negative. Results remain Silver, require
independent negative review, and never grant TRAIN by themselves.

Completed new-path negative review:
`py -m tools.data.question_pool_negative_review --output reports/question-pool-new-path-negative-review-v1`.
All 44 eligible jobs returned schema-valid zero-fact negative verdicts; 22
queries each have two content-distinct negative candidates. All 14 newly held
jobs remain excluded; no positive rejection was renamed a negative. Eleven
requests were used. Raw/request files remain under the shared semantic budget
directory, with all paths and hashes pinned by the output manifest.

The read-only verifier reconstructed all 44 prompt/raw/model/verdict/fact-hash
decisions and matched the saved decisions exactly; output manifest has no issues.
Negative schema gates reject string booleans, boolean fact indices, stale fact
hashes and changed prompts; partial/full/uncertain remain separate labels.
Combined focused suite is now 72 PASS. Independent negative review remains
pending and TRAIN/semantic-stage approval remains false. No further calls are
needed for this assigned 44-job wave.

The subsequent actual manual semantic read of all 44 candidate packets found
one Gemini false-negative: coverage_59061252bcd15ca6::new-negative-draft::2
explicitly contains theory/practical training contents and therefore partially
supports the curriculum fact. Root was alerted immediately. It is preserved as
partial, excluded from negatives only, not deleted from all data. The other 43
have per-fact concrete zero-support contrasts in
`reports/question-pool-negative-independent-review-v1/reviews.json`.
A replacement from the source-bound insurance-liability50-million/VND clause
was manually read against the exact same curriculum query/facts and supports
zero facts. Replacement/current pair384 provenance is stored separately in
`replacement.json`; the original partial remains visible. This restores two
content-distinct manual negative decisions for22 queries, not TRAIN admission.
Reviewer is truthfully Codex /root/pool_source_rebind, independent of Gemini
verdicts but involved in earlier mining; that limitation is disclosed. No API.
Manifest and all44 packet/fact hash bindings verify, every fact has an actual
manual reason, and the replacement hash matches its reviewed packet.

## Negative-review checkpoint (2026-10-30)

- Historical current-fact review resumed to 266/266 jobs: 88 earlier raw decisions preserved and 178 new jobs processed in 45 calls using the configured Gemini 3.8 route. Summary: 254 negative, 5 partial, 7 unlabeled (including one missing result ID and six non-decisive/invalid outcomes); 111/115 queries currently have at least two negatives. Four query IDs still lack the minimum pair: `s500_0011`, `s500_0046`, `s500_0077`, `s500_0405`. Results remain Silver and require independent review; no TRAIN admission.
- Repair-wave negative review completed 114/114 jobs: 114 schema-valid negatives, two distinct candidates for each of 57 repaired questions, 29 calls. Independent review is still pending; no TRAIN admission.
- Verification: the focused semantic/finalize/split tests passed (35). A broader question-pool suite was blocked at collection because `tests/test_question_pool_current_admission.py` imports the absent module `tools.data.question_pool_current_admission`; this is recorded as a pre-existing suite blocker, not a failure in the focused code path.
- Next: review the historical Silver labels, fill the four negative-pair deficits with source-bound candidates, run independent review, then rerun the label/token/split gate. Training remains locked until all gates pass.
