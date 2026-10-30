# Semantic reviewer checkpoint

Task3 worker artifacts only; no semantic-stage PASS or TRAIN admission.

- Implemented `tools/data/question_pool_semantic_review.py`: exact offline query + canonical passage pair384 token capture, exact quote visibility, fact/source/packet hashes, strict raw-backed review schema, no prose-answer requirement, persistent bounded provider reservations, schema/family pilot selection, independent false-accept wave lock.
- Protocol `question-pool-offline-pair384-v1`; no claim of live query normalization capture. Full canonical passage is scope context only; invisible quotes cannot justify positive labels.
- Test command: `py -m pytest --confcutdir=tests tests/test_question_pool_semantic_review.py -q`:9 PASS.
- Provider campaign used exactly3 tiny probes. 3.6-flash-high and3.1-pro-low returned HTTP404; this is not evidence of exhausted quota. `ag/gemini-3-flash` returned valid JSON with reported2043 tokens. Persistent request/raw receipts and shared probe ledger retained. No more probes authorized in this campaign.
- `packets-v1` is a superseded preparation against source-rebind-v2, not a semantic review. It contains638 packets and588 pending rows:565 missing source revision metadata,23 nonunique/unbound;3 exact quote visibility failures overlap metadata rows. These counts do not prove OCR defects. Source worker is issuing a corrected immutable binding revision.
- Await final source binding metadata before actual12-packet, <=6-request pilot. Parent independently reviews all pilot decisions before any further batch. The three probes count toward the shared60-request/2,000,000 conservative reservation cap.

Do not treat provider probes, packet export, or historical accepted flags as semantic acceptance. Keep protected families out of TRAIN regardless of semantic correctness.

## Actual pilot checkpoint (2026-10-30)

- Final active packet export `packets-v2` uses actual source-rebind-v3 (661 inputs,639 uniquely-bound packets,25 pending rows:22 unbound/nonunique and3 quote visibility failures). Unknown split/group metadata remains explicit and does not halt content-only review; every packet retains `train_admitted=false`.
- Root offline protocol ruling uses exact raw canonical passage, except existing132 preserve verified actual admitted passage. Heading metadata is not synthesized into model evidence. Split correctness and training admission remain independent gates.
- Schema/family stratified pilot12:2 synthetic500 +2 coverage87 +8 current132. Six actual `ag/gemini-3-flash` requests completed, all12 strict schemas valid and all12 model-positive verdicts. This is Silver only; entire wave remains locked pending root independent audit of all12. No full batch started.
- Total campaign:9 reservations/completions =3 probes +6 pilot requests; reported usage72,252 tokens (70,274 prompt +1,978 completion). Actual usage/provenance is `usage-checkpoint.json`; no Gemini usage is attributed to Codex.
- Source-v4 equivalence report verifies all12 actual pilot binding rows unchanged, while four other v3/v4 row digests differ. Prior packet/source manifests remain unchanged; no silent source pin update.
- Updated regression command above:10 PASS, including strict booleans/indices, stale raw/fact revisions, persistent failures and cross-model shared probe cap, interrupted reservations, false-accept wave locking, and unknown split metadata blocking TRAIN while allowing semantic content review.
- Next locked action: parent independently reviews all12. Any false accept locks the affected wave and expands review; only an evidence-backed independent pilot gate may allow further explicitly bounded review jobs.

## Approved remaining review execution

Root independently reviewed all12 pilot packets with per-ID reasons in `packets-v2/root-independent-audit.json`; `root-independent-gate.json` explicitly unlocked the pilot. A separate `remaining-execution-gate.json` preserves the original gate and pins its review/raw/equivalence proofs.

The adapter reconstructed pilot decisions from current packet, prompt, raw and fact revisions, verified packet manifest/input/output bytes and exact eligible source-binding equivalence to v4. Eligible235 includes132 existing controls;8 eligible pilot rows reuse verified review,4 protected pilot rows remain outside TRAIN. Remaining227 are reviewed serially in38 batches of at most6. Batch4 would exceed60 requests; batch5 would exceed2,000,000 conservative token reservation. Approved batch6 preflight:47 total requests and1,984,871 total reservation, within original cap; no budget reset. Actual progress/results are in `remaining-results.json`, written after every batch.

Regression suite now13 PASS. Model content review never certifies negative labels, split, current law or TRAIN admission. Independent failure review and stratified accepted audit remain mandatory before any semantic-stage certificate.

## False-accept incident and strict review revision

Root independently found three initial false accepts, then independently confirmed ten rejections across the full235 diagnostic subject/generic-fact screen. Source text was not shown wrong. V1 model-positive labels cannot certify this wave; all235 are locked (`packets-v2/falseaccept-wave-lock.json`). Schema/raw fidelity verification remains true but is not semantic truth. Original47 requests,1,984,871 reservation and all raw responses remain preserved.

Root explicitly extended the SAME campaign cumulative cap to100 requests/4,000,000 conservative reservation; prior usage/reservations were carried forward, never reset. V2 uses a slim prompt projection excluding token IDs/offset arrays while retaining full immutable packet hashes locally. It demands direct runtime subject quotes, per-fact concrete answer content, and enumeration completeness. Three bad plus three independently approved good controls were sent in three real Gemini requests.

All six model decisions match root expectations. A validator defect initially demanded a missing subject quote even for an explicit valid rejection; observed RED regression, corrected to allow empty evidence when rejecting subject support, then19 focused tests PASS. Initial results/raw remain unchanged; corrected no-API revalidation is `strict-v2-control-pilot/revalidated-results.json` (6/6 valid matched controls). Root independent gate is still required before full strict rejudge. Ten known-bad original packet expectations are pinned separately in `known-bad-regressions.json`, never inserted as expected labels into the model prompt. Any accepted/missing/stale known-bad control locks a full review wave.

Repair drafts produced by the source worker are separate revisions. They must not replace original235 packets before independent source/fact review; the strict full original-packet review must reject known bad rows.

## Strict full original-packet review

Root inspected all six strict controls and created `strict-v2-control-pilot/root-independent-gate.json`. The full review starts from original235 eligible packets, never source-worker repair drafts; nine missing-authority queries carry explicitly identified required authority strings from the diagnostic screen, while expected rejection labels remain outside the prompt. All ten known bad packet hashes are local regression checks.

Preflight under the authorized cumulative100-request/4m-reservation extension:50 existing calls,40 planned batches of at most6,90 total calls,2,910,115 total projected reservation. No old request/usage counters reset. The full packet prompt projection excludes tokenizer IDs/offsets; exact original token capture remains hash verified locally. `strict-v2-full-review/preflight.json` pins source/packet/screen/gate hashes.

Two malformed/empty-evidence validation regressions were observed RED then fixed;20 focused tests PASS. Strict full raw is preserved as received. Early output exposed an overly strict subject-label substring check: exact evidence quotes were present but descriptive subject labels were paraphrased. Those results remain held pending a documented validator ruling/revalidation; no text/source edits or model-response rewriting.
