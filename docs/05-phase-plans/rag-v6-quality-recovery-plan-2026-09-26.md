# RAG v6 quality recovery plan — false refusal, citation coverage, RF15 gates

Date: 2026-09-26  
Production baseline: `reports/benchmark/public_gold150_rag_v6_after_quota_clear_2026-09-26.json`

## 1. Current evidence

### Public Gold-150

- Outcome pass: 114/150 (76.0%).
- Failed outcome: 36/150.
  - 29 `source_verification_failed` responses ended in refusal.
  - 7 `unsupported_scope` responses completed with no citation and did not answer the legal question.
- Citation-any: 104/150 (69.3%).
- Citation-all: 70/150 (46.7%).
- There are 34 cases that hit at least one Gold location but do not cover every Gold location.
- Retrieval funnel has already shown candidate/reranker recall near or at 100% in the latest controlled runs. The dominant loss is therefore after retrieval: scope decision, evidence selection, verification, and claim-to-citation coverage.

### Failure concentration by query type

| Group | Total | Outcome pass | Citation-any | Citation-all | Refused |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct | 40 | 33 | 30 | 29 | 4 |
| Penalty by vehicle | 38 | 34 | 32 | 23 | 1 |
| Exhaustive list | 25 | 15 | 12 | 7 | 9 |
| Cross-reference | 20 | 13 | 11 | 1 | 7 |
| Amendment/effective | 15 | 11 | 11 | 6 | 4 |
| Insufficient context | 12 | 8 | 8 | 4 | 4 |

The highest-value targets are `exhaustive_list`, `cross_reference`, and multi-claim vehicle/amendment questions.

### Six failing repository gates

1. Two framework preflight tests are blocked by one dirty fail-closed case.
2. `rf15_2_missing_policy_gate` has 26 failures, all generated alcohol/unit threshold variants. This is one systematic parser/policy defect, not 26 independent defects.
3. RF15 coverage recovers expected citations for 49/63 candidate-answerable cases (77.8%), but two unanswerable cases (`gqv2_slot_056`, `gqv2_slot_057`) incorrectly reach the candidate route.
4. RF15 WP0 now reports `candidate_answerable=63`, while the old test contract expects 45. The expectation must not be updated until the 18 newly admitted cases are audited and intentionally accepted.

## 2. Research-backed direction

The implementation should be a bounded corrective pipeline, not a global relaxation of the verifier.

1. **Corrective retrieval only when evidence is incomplete.** CRAG evaluates retrieval quality and triggers corrective actions rather than always accepting or always refusing. In this project the corrective action must stay inside the reviewed legal corpus: re-query by missing claim, lock document/article where possible, and expand legal neighbors. Do not use open-web evidence in final legal answers.
2. **Claim-level planning and citation.** Multi-passage regulatory QA degrades sharply on questions requiring several related provisions. Split the question into atomic legal claims, retrieve evidence for every claim, and score coverage before generation.
3. **Hierarchical legal relations.** Preserve and traverse document → article → clause → point plus amendment, repeal, guidance and sibling relations. Cross-reference retrieval must return an evidence path, not just the highest-scoring isolated chunk.
4. **Post-generation reference audit with targeted rewrite.** Extract answer claims and citations, verify each citation against the selected fragment, then rewrite only unsupported claims once. Do not regenerate from unrestricted context.
5. **Fine-grained evaluation.** Report retrieval recall, selector recall, verifier admission, claim coverage, citation precision/recall and refusal precision separately. A single aggregate pass rate cannot identify the failing stage.

Primary references:

- Corrective Retrieval Augmented Generation (CRAG): https://arxiv.org/abs/2401.15884
- Self-RAG: https://arxiv.org/abs/2310.11511
- RAGChecker: https://arxiv.org/abs/2408.08067
- Grounded Answers from Multi-Passage Regulations: https://aclanthology.org/2025.nllp-1.10/
- Towards Reliable Retrieval in RAG Systems for Large Legal Datasets: https://aclanthology.org/2025.nllp-1.3/
- Retrieval-Augmented Generation and Knowledge Graphs in Portuguese-Language Legal Documents: https://aclanthology.org/2026.propor-1.1/
- Grounded in Law — reference auditing and targeted rewrites: https://aclanthology.org/2026.propor-2.9/

## 3. Target architecture

```text
User query
  → scope/intake decision
  → atomic claim plan
  → retrieve per claim
  → expand legal neighbors and amendment edges
  → claim-to-evidence matrix
  → bounded corrective retrieval for uncovered claims
  → generate only from admitted evidence
  → citation audit
  → one targeted rewrite or partial verified answer
```

Critical policy:

- `unsupported_scope` is allowed only for clearly non-traffic questions or unsupported legal domains.
- A traffic-law question with legal anchors and relevant reviewed candidates cannot be converted to `unsupported_scope` merely because a specialized profile is absent.
- `source_verification_failed` must distinguish:
  - zero usable evidence → safe refusal;
  - partial verified evidence → answer the verified portion and name the unresolved portion;
  - relevant but incomplete evidence → one corrective retrieval pass, then decide.
- No generic lowering of verifier thresholds.

## 4. Implementation work packages

### WP0 — Freeze and improve diagnostics

Deliverables:

- Freeze the current 150-case report and the three router failures.
- Add per-case trace fields: `scope_reason`, planned claims, candidate IDs per claim, selected IDs, rejected IDs with reason, verifier decision per claim, final citation IDs.
- Add automatic labels: `scope_false_negative`, `selector_miss`, `coverage_gap`, `verifier_false_negative`, `valid_refusal`, `generation_citation_drop`.
- Audit the 18-case `candidate_answerable` delta (63 versus legacy 45) before changing any expected metric.

Gate:

- Every one of the 36 outcome failures receives exactly one primary stage label and optional secondary labels.

### WP1 — Fix scope false negatives and false refusals

Implementation:

- Add a legal-anchor override for reviewed traffic-law candidates after hard unsupported-domain checks.
- Separate hard out-of-scope from “no specialized profile”; profile absence must fall back to generic legal candidate routing.
- For `source_verification_failed`, run one bounded recovery using missing claim terms and structural anchors.
- Permit a partial verified answer when at least one requested claim is supported, with an explicit limitation for unsupported claims.
- Keep prompt injection, unrelated domains, nonexistent provisions and unverified historical requests fail-closed.

Tests:

- Convert the 29 refused Gold cases into a targeted regression catalog.
- Add negative controls for cooking, music, secrets, nonexistent provisions and unsupported historical law.
- Run an ablation: current policy versus scope fix versus scope + corrective retrieval.

Gate:

- False refusal/unsupported-scope failures: from 36 to at most 12.
- Negative-control refusal precision: at least 95%.
- No unsupported legal claim may be emitted merely to improve answer rate.

### WP2 — Complete multi-claim citations

Implementation:

- Decompose each question into atomic claims such as violation, subject/vehicle, monetary penalty, supplementary penalty, point deduction, exception, effective date, and amendment relation.
- Retrieve and rerank per claim; retain provenance from claim to candidate.
- Expand only bounded legal neighbors:
  - sibling points/clauses for exhaustive lists;
  - referenced article/document for cross-reference;
  - amended target plus amending provision and effective-date provision for amendments.
- Select evidence as a constrained set-cover problem: maximize claim coverage, then relevance, while capping context size.
- Require a claim-to-citation matrix before generation.
- Add a post-generation citation auditor and at most one targeted rewrite for unsupported or uncited claims.

Tests:

- Target all 34 citation-partial cases.
- Add deterministic fixtures for exhaustive lists, multi-penalty answers, cross-document references and amendments.
- Measure citation precision as well as recall so extra irrelevant citations cannot game the gate.

Gate:

- Citation-any at least 80%.
- Citation-all at least 65%.
- Citation precision at least 95% on reviewed claims.
- P95 no higher than 10 seconds on the 150-case development benchmark.

### WP3 — Repair the six RF15/preflight gates honestly

Implementation order:

1. Reproduce and name the single dirty framework preflight case; fix its actual fail-closed cause before updating snapshots.
2. Diagnose the shared alcohol threshold/unit parser failure across the 26 generated cases. Fix decimal/unit normalization once and rerun all generated variants.
3. Block `gqv2_slot_056` and `gqv2_slot_057` before candidate generation, or relabel them only if human review proves they are answerable.
4. Audit the 18 newly admitted RF15 cases behind the 63-versus-45 contract change.
5. Update the WP0 expected count only after the audit artifact is committed and reviewed.

Gate:

- Full repository suite: 1,764/1,764 pass.
- RF15 missing-policy: 81/81 pass.
- RF15 coverage: zero unanswerable cases in candidate route.
- Framework preflight: zero dirty fail-closed case and zero surface leak.

### WP4 — Evaluation and promotion

Run in this order:

1. Unit and targeted deterministic tests.
2. Offline Gold-150 retrieval funnel at candidate, rerank, selector and claim-coverage stages.
3. Public router/security catalog.
4. Public Gold-150 development benchmark.
5. Sealed holdout not used during implementation.
6. Canary deployment with rollback release preserved.

Promotion gates:

| Metric | Current | Target |
| --- | ---: | ---: |
| Outcome pass | 76.0% | ≥ 85% |
| Citation-any | 69.3% | ≥ 80% |
| Citation-all | 46.7% | ≥ 65% |
| False refusal/unsupported outcome failures | 36 | ≤ 12 |
| Router/security unique pass | 22/25 | 25/25 |
| Repository tests | 1,758/1,764 | 1,764/1,764 |
| P95 latency | 8.78 s | ≤ 10 s |
| HTTP/timeout/rate-limit failures | 0 | 0 |

Stop conditions:

- Do not promote if answer recall rises by weakening hard safety controls.
- Do not promote if citation precision falls below 95%.
- Do not tune on the sealed holdout.
- Roll back if public P95 exceeds 12 seconds or any unsupported claim reaches the response surface.

## 5. Resource fit

- Keep BM25/E5/reranker and graph traversal local; no additional always-on large model is required.
- Invoke Gemini only for intake assistance and final grounded generation/audit where deterministic rules are insufficient.
- Corrective retrieval and targeted rewrite run only on incomplete cases, preventing every request from paying a second generation cost.
- Cache claim plans and evidence bundles by normalized query plus corpus fingerprint.

## 6. Recommended execution order

1. WP0 diagnostics and failure catalog.
2. WP3 alcohol/parser and two unanswerable-route defects, because these also unblock repository gates.
3. WP1 scope/refusal recovery.
4. WP2 claim-level citation completeness.
5. WP4 full evaluation and canary promotion.

This order avoids treating every failure as a retriever problem and provides measurable attribution for each improvement.
