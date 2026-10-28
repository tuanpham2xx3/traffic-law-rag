# Balanced dataset semantic closeout — 2026-10-28

Decision: `STOP_NOT_MET_FEASIBILITY_SEMANTIC`. The current approved source and
split protocol did not achieve the dataset target. The full dataset/model plan
is not complete; training and deployment remain locked.

## Actual end-to-end execution

1. Inventory: all 5,616 rows accounted; 507 canonical article families and
   582 table facts preserved.
2. Relation corrections: source-scoped references, metadata amendment closure,
   Gold/heldout bans, duplicate controls and explicit unresolved quarantine.
3. Source assignment: resolved 54 previously unassigned components (65
   families) after deterministic and independent review. No old split changed;
   all 13,484 relation-edge bytes preserved. Source partition: 59 train,
   12 validation, 17 test, 408 Gold blocked and 11 quarantined families.
4. Structural preflight: PASS with query ceilings354/72/102. This did not certify
   semantic units or permit model training.
5. Actual Gemini author/judge through 9router processed every one of the 59
   train articles; heldout source text was never used as train prompt examples.
6. Two 180s client timeouts required a separate raw-backed recovery edition.
   Recovery changed batch size3->2 and deadline180->600; it retained prior
   counters, unknown usage reservations and failure history. Raw receipts,
   prompts, source hashes and model IDs were checked before reusing results.
7. The initial1M budget stopped after53 articles. User-authorized continued
   execution was implemented as an explicit cumulative budget revision1.3M for
   exactly six remaining articles, not a counter reset or wider source scope.
8. A fresh reconstruction from raw recovered327 Silver propositions,59 processed
   articles, zero unprocessed articles, zero pending authors. All143 declared
   outputs across the six v4-v6 stage manifests match their byte hashes.

## Measured results

- 332 proposals judged;327 accepted Silver,5 rejected.
- 59/59 eligible train articles processed;58 have accepted propositions.
- Current output supplies327 candidate coverage units before independent
  semantic novelty, scope and pair384 audits. It is23 below target350 even
  before those stricter gates.
- Only254 accepted units remain if applying the default maximum6/article;
  19 families exceed that cap and have no automatically approved exception.
- Zero training queries generated; zero training examples admitted; no model
  trained or promoted.

| Content topic from model-reviewed facts | Silver proposals |
|---|---:|
| Traffic rules |173|
| Road infrastructure |77|
| Inspection |53|
| Fees |16|
| Sanctions |6|
| Registration |2|
| Licence points |0|

These are provisional content labels, not a frozen/representative taxonomy.
Topics are derived from facts rather than document-ID heuristics. Merely
inflating question paraphrases cannot create the missing coverage units or
repair the missing business-topic breadth.

## Provider usage and verification

Current proposition campaign across v4-v6:54 requests,54 recorded outcomes,
including two client timeouts;870,845 prompt +181,974 completion =1,052,819
reported total tokens. Timeout usage remains unknown and conservatively
reserved at58,115 proxy tokens; this proxy is not a billed-token measurement.
The recovery finished with zero consecutive provider failures. It did not
establish that any account exhausted quota.

Earlier feasibility/precision/protocol pilots:5 requests,85,224 reported tokens.
Codex token consumption is not exposed by these artifacts and is not estimated.
Separate same-model author/judge calls can share errors; Silver does not mean
legal expert certification or100% correctness. Exact dedup is not semantic
novelty proof. Pair384/query scope, independent heldout authoring, negatives,
benchmark and ONNX parity remain unexecuted.

## Artifacts and next locked action

- `execution-ledger-v4.json`: source assignment and proposition wave attempt.
- `proposition-recovery-ledger-v5.json`: budget stop with reusable raw.
- `proposition-recovery-ledger-v6.json`: completed source wave, semantic STOP.
- `P2-propositions-v6/{propositions.jsonl,review-provenance.jsonl,gate.json}`:
  final Silver output and gate; prior manifests/receipts remain immutable.

The next research decision is source breadth: add independently reviewed
non-Gold sources for registration/licence-points/fees/sanctions, or approve a
new, explicitly narrower study protocol with corresponding targets. Releasing
Gold families, suppressing real dependency edges, raising caps without source
evidence or paraphrasing to fill550 is prohibited. This decision changes the
approved source/evaluation scope; do not silently implement it as a bugfix.
