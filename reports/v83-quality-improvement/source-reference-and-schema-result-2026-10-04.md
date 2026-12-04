# Offline source closure and bounded schema recovery

Implemented shadow prototypes for tasks1 and4 of the source-bound claim plan.
Not a serving integration, quality acceptance or deployment. Live remains v83.

## Explicit legal reference closure

`traffic_rag/runtime/source_reference_closure.py` follows attested same-document
references, not model guesses. `ClosureLimits` bounds nodes, characters, depth
and incoming scans. Each edge retains exact referring span offsets and source
hashes; targets are exact legal paths. Grouped point/clause lists do not produce
a cross-product. Missing/ambiguous targets, outside-law references and amendment
or quoted scope fail closed. Collections are admitted atomically, loops bounded.
No additional chunk has been admitted into a serving answer context.

Pinned-corpus probe: seeds TT65 art6 clause3 points a0022/e0027. Incoming scan
59 chunks/17679 characters; closure4 nodes/2298 characters. It finds the exact
clause5 point_a0028 reference to clause3 points a0022/b0023, retaining the source
bridge and target collection. The b0023 target is additional provenance context,
not an instruction to answer an unrelated licence class.

Clause5 point_b0029 references points c,d,đ,e of clause3 plus clause4. Parser
resolves the grouped syntax, but corpus lacks a separate clause4 target. The
relationship remains unresolved in `incoming_scan_refusals`; text merged into
another chunk is not silently relabelled as a clause4 chunk. This is a chunk
structure/provenance gap requiring original-source verification before repair,
not permission to infer law. Artifact:
`source-reference-closure-v1/motorbike-recovery.json`.

19 module tests pass, including grouped references, missing collections, loops,
budget bounds, cross-document/amendment scope, identity mismatch and exact spans.
CLI `tools/eval/source_reference_probe.py` pins input hashes and refuses overwrite.

## Single technical schema retry

`tools/eval/requirement_schema_retry.py` prepares only length-only invalid ledgers,
using unchanged original source-only prompt plus mechanical schema feedback.
Original corpus, contracts, jobs/results and retry prompt hashes are checked.
Original outputs are immutable; provider failures are not retried by this tool.
No Gold facts, draft text or judge reasons are sent. Quote limit remains160.

Two Gemini calls through Antigravity:

- Overtaking ledger recovered within schema.
- Road-maintenance ledger still has a161-character quote after its only retry;
  retry is exhausted, fail closed. No silent punctuation removal or truncation.

Raw first-attempt counts remain6/8; separate recovered count1/2. Thus at most7/8
have a valid ledger after bounded recovery; **not** a7/8 factual-quality or review
score. Recovered output was not independently reviewed or promoted.
Usage input2536/output1094/provider total6769; total is not input+output.
18 retry tests pass. Artifact: `requirement-expanded8-schema-retry-v1/report.json`.

## Verification and remaining work

Combined relevant suite **261 passed**; module compile checks and real corpus
probe completed. Not the entire BE/FE/security suite. No Gold or serving changes.

Tasks2/3 remain: subject-bound evidence mapping and proposition-level citation
coverage. Task1's corpus clause4 gap must be verified against the original source;
no automatic corpus mutation. Task4 recovery is bounded but does not solve every
schema failure; any protocol change needs separate raw/recovered comparisons.
Broader matched quality and full release gates remain open.
