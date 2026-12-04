# Independent source-candidate review

Scope: all 44 candidate rows; source-only audit, no authoring.

- Reviewed: 44/44; remaining: 0.
- Candidate-topic disagreements: 28.
- Source adequacy: 41 PASS / 3 HOLD.
- TRAIN431 overlap: 34 PASS / 10 HOLD.
- Candidate suitability: 16 PASS / 28 HOLD.
- Risk: {'R1': 1, 'R2': 26, 'R3': 10, 'R4': 7}; difficulty: {'D1': 7, 'D2': 21, 'D3': 16, 'D4': 0}.

Major finding: the lexical shortlist is not a reliable topic allocation. Many ND-184-2025 clauses concern criminal justice, immigration, drug treatment, or public-security administration; several proposed registration/licensing rows are vehicle safety, technical inspection, or unrelated administrative registration. One proposed amendment row is a normal road-infrastructure duty.

TRAIN comparison used all 431 positive safeTRAIN431 pairs and inspected close lexical/phrase candidates. HOLD means a plausible same-topic/fact-family relationship needs resolution before using a source as a new training coverage gap; it is not a confirmed duplicate.

Limits: no primary PDF page was opened; source review relies on hash-bound answer-unit quote/context. This is not exhaustive legal-semantic novelty certification. No locked-test content read, provider calls, questions, candidate pools, optimizer steps, or source/train/evaluation mutations. R4 judgments are source-relative only; current legal effect and amendment closure remain HOLD.

See `candidate-review.jsonl` for per-unit details and `manifest.json` for input/output hashes.
