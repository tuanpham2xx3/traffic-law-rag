# COVERAGE checkpoint V1 — 2026-11-01

## Verdict

**PENDING; not train-ready.** The bounded artifacts pass integrity checks, but this is not a whole-corpus coverage certificate and several semantic/source-unit issues remain open.

## Reconciled scope

- Pinned Silver ledger: **613 units**, 530 distinct `body_sha256` values, 531 source chunk IDs, 92 canonical families, 555 source bindings, 102 packets.
- The source ledger itself has `denominator: null` and `semantic_denominator_verified: false`; therefore this bounded 613-unit set is not claimed to be the complete corpus denominator.
- The complete structural source inventory has 10,403 bodies; 531 match the bounded Silver ledger by its configured source identity (5.10%). This is only body-level reconciliation, not legal-answer coverage. See `../question-pool-source-universe-reconciliation-v1/report.md`.
- V72 controller: **66 current `train` questions** among 661 dispositions. The older registry state `retained_current_train_not_recertified` counts 132; it is historical registry membership and must not be read as current TRAIN membership.
- The 66 active train questions contain **96 required facts**. All 96 quotes are visible in the exact selected positive passages.

## Source unit review and question mapping

- V39–V53 explicit unit review artifacts cover 581 distinct unit IDs. The remaining **32** LAW-DUONGBO-2024 units were reviewed in the Codex overlay against their exact hash-verified Silver quote and body hash.
- Current bounded review result: **605 source-supported unit facts; 8 unsupported facts requiring a new fact revision**. Existing Silver rows remain unchanged.
- Required-fact mapping: **92 mapped to supported bounded units; 2 map to a quote in a unit whose broader fact is unsupported and remain revision-pending; 2 have no unit in the bounded ledger**. No ambiguous exact-quote mapping remains after query-scope adjudication.
- The 2 bounded-ledger gaps are facts in `authoring-v3-12`, ND-156-2024, Điều 8 khoản 2. The selected positive source file's SHA-256 matches the pinned source revision; each quote is present in that file and passage. They are proposals only; the pinned 613-unit ledger was not edited.

## Classification and extracted-field population

See [`taxonomy-matrix.json`](taxonomy-matrix.json). This is descriptive metadata coverage, not proof that each field is correct or that the corpus is complete. The bounded unit classes are {"normative": 471, "administrative": 69, "validity": 18, "amendment": 55}. Model-field counts are {"subject": 613, "action": 613, "conditions": 430, "topic": 613, "vehicle": 311, "exceptions": 38, "thresholds": 195}.

## Verification and limits

- `py -X utf8 reports/question-pool-coverage-stage-v1/verify_coverage.py` — PASS for bounded artifact identity, hashes, row counts, source quote visibility, V72 membership, gap-source hash, and no-training-mutation assertions.
- `py -X utf8 reports/question-pool-label-token-split-v72/verify_v72.py` — PASS; 66/66 exact TRAIN-positive bindings, protected split, 198 tokenizer pairs <=384, zero pending controller dispositions.
- Provider calls: **0**. TRAIN rows added: **0**. `controller_train_ready`: **false**.
- This checkpoint does not certify current legal validity, entire-document OCR quality, the complete source corpus denominator, or model training readiness.

## Next locked actions

1. Verify the complete core + expansion source-edition inventory and establish a hash-pinned normative answer-unit denominator; keep existing 613-unit ledger immutable.
2. Review the 8 fact-revision proposals and create a new derivative only after source/hash/schema checks; re-map the 2 active train facts that currently touch unsupported units.
3. Add the 2 `authoring-v3-12` facts as proposed new units in a separate derivative, then run the complete receipt-ledger verifier; do not append them to V1 or promote to TRAIN.
4. Reconcile taxonomy, protected/Gold registries and all question-to-unit links against that complete denominator. Only when all coverage links are evidenced may GAP_FILL, independent validation/test, learning curve and training-readiness gates proceed.
