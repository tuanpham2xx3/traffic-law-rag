# Amendment Corpus Train-Readiness Design

## Intent

Turn the reviewed 18-PDF/15-instrument OCR expansion into a create-only,
auditable reranker dataset candidate. The system must say exactly why data is
or is not ready to train; it must never infer readiness from old `PASS`,
`qualified`, or human-review flags.

## Goals

- Preserve every pinned historical artifact and produce a new source edition.
- Keep literal NĐ236 `Điều 12` because official PDF and saved TVPL agree;
  current-law applicability remains a separate concern.
- Materialize the accepted NĐ151 `đ -> d` revision and any independently
  verified lexical corrections with exact provenance.
- Rechunk the new edition and map old chunks without recycling stale IDs.
- Rebuild source-family split decisions, with Gold/heldout taking precedence
  over TRAIN.
- Invalidate and rejudge every label affected by source/fact revisions.
- Audit the exact query/passage pair seen by tokenizer v2 at 384 tokens.
- Require verified positives, explicit partials, and at least two distinct
  verified negatives per train query.
- Emit a create-only report with one truthful terminal gate.

## Non-goals

- No production corpus/index/model deployment.
- No claim that the corpus represents all current Vietnamese road law.
- No rewriting a legal reference because another article appears more logical.
- No use of user appendix acceptance as independent table-layout fidelity.
- No generation of new questions merely to hit a numeric target.

## Chosen approach

Use a staged fail-closed harness over immutable inputs. Each stage emits a
hash-pinned artifact and can advance only if the preceding contract passes.
This is preferred over a monolithic cleanup script because a failed label,
split, or token gate remains diagnosable and rerunnable without mutating prior
evidence. A report-only checklist was rejected because it cannot prevent stale
labels from entering training. Reusing the old candidate-v5 flags was rejected
because those artifacts predate this OCR/source revision.

## Gate model

1. `PASS_SOURCE_ACCEPTANCE`: 18 source pairs and human decisions are pinned;
   NĐ236 source-fidelity resolution is explicit.
2. `PASS_SOURCE_EDITION`: accepted edits are materialized create-only; blocked
   text is quarantined rather than deleted.
3. `PASS_CHUNK_REVISION`: every eligible source unit has a new chunk ID and
   mapping; headings and page provenance are retained.
4. `PASS_SPLIT_ISOLATION`: connected source families are assigned once;
   Gold/heldout/validation/test never leak into TRAIN.
5. `PASS_LABEL_REJUDGE`: facts, positives, partials and negatives use the same
   current fact revision; affected old verdicts are invalidated.
6. `PASS_PAIR384_VISIBILITY`: every positive quote is visible in the exact
   runtime pair under tokenizer v2, maximum 384 tokens.
7. `PASS_DATASET_CONTRACT`: natural query, required facts/quotes, source
   metadata, review provenance, >=2 distinct verified negatives, and
   independent validation/test are complete.
8. `PASS_TRAIN_READY`: all prior gates pass, manifest hashes reproduce, no
   unresolved integrity error remains, and `train_admitted` is still false
   until an explicit freeze action.

The harness reports `ERROR_INTEGRITY` for missing/drifted pinned inputs and
`STOP_NOT_MET_<STAGE>` for an honest incomplete stage. A normal incomplete
stage is not an exception and must include exact blockers and next action.

## Outputs

Under `reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/
amendment-harness-v1/train-readiness-v1/`:

- `contract.json`: paths, hashes, tokenizer contract and required stages.
- `source-resolution.json`: source-fidelity decisions, including NĐ236.
- `audit.json`: all gate results and blockers.
- `summary.json`: terminal status and counts.
- `manifest.json`: hashes of every input and generated artifact.
- `REPORT.md`: concise human-readable status.

Later successful stages add `source-revision.jsonl`, `chunks.jsonl`,
`chunk-mapping.json`, `family-decisions.json`, `affected-labels.json`,
`pair384-audit.jsonl`, and `negative-audit.jsonl` without rewriting this
revision.

## Done condition

The harness itself is done when tests prove fail-closed behavior and the real
run emits a reproducible controlled gate. The corpus is train-ready only when
the real run reaches `PASS_TRAIN_READY`; a harness implementation pass is not
a data-readiness pass.
