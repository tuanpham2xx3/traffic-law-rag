# Requirement ledger: shadow result

Status: implemented and evaluated against real Antigravity Gemini outputs, **not promoted**. Live remains v83. This is not full90 acceptance.

## Method

Extract requirements from admitted source paragraphs, independently review each draft requirement, permit at most one source-bounded repair. Gold facts and evaluator reasons are excluded from model prompts. Source/draft spans are validated and the corpus hash is pinned. Numeric, polarity, citation and source guards remain unchanged.

Two preliminary ledger prompts were inadequate: whole paragraphs were too coarse, shorter spans lost cumulative age/health conditions. Version three retains cumulative context; some groups still bundle conjuncts, so this is not formally complete atomic legal reasoning.

## Results

| Probe | Result | Limitation |
| --- | --- | --- |
| Rental question repeated three times | Raw fact recall 0.5/0.5/1.0 -> 1.0/1.0/1.0; two bounded repairs | Tuned development question, not three independent questions |
| Reviewer calibration | 6/6 expected decisions | Manually constructed source requirements, not extraction accuracy |
| Four additional questions | Raw fact recall 1.0/1.0/1.0/0.5; advisory review complete 4/4; zero repairs | Last score has an abstract Gold vs concrete-answer lexical mismatch |
| Parser replay, unchanged answers | Four hard guards 3/4 -> 4/4; rental remains 3/3 | Replay, not fresh generation or live benchmark |

Only **five distinct positive questions**, seven draft observations and six calibration controls. No general 100% system claim is justified.

Parser diagnosis: the actor-free tail “và cần đáp ứng điều kiện gì” lost shared context. A bounded inheritance rule now preserves context only for this form; fully specified second actors/actions remain independent. “Việt Nam” no longer matches bare `nam` as a deadline. No overlap threshold or verifier gate was relaxed. Context recovery cannot prove actor entailment or completeness.

Calibration covers missing health, wrong actor, omitted moped exception, wrong age, negated obligation and a correct control. Exact source quotes/schema do not prove an exhaustive ledger.

The misleading ID `gqv2_val_041_old_a1_optional_exchange` actually asks about two registration 30-day deadlines. Its abstract first expected fact fails lexical scoring against concrete events; raw 0.5 remains unchanged. No Gold correction. Legacy citation recall for expanded four is 1/0/0/0, precision 1/3 /0/0/0; rental exact-ID scores remain zero. Source resolution does not automatically satisfy old Gold IDs.

Expanded four final reviews reuse original outputs after asserting identical job prompts and unchanged drafts; not independent second reviews. Original pre-fix reports are preserved separately from parser replays.

## Execution

- Provider: Antigravity `gemini-3.7-flash-medium`, no AI Studio pool.
- 41 actual model invocations, 40 distinct `(id, prompt_sha256)` records; four copied unchanged reviews excluded from invocation count.
- Deduplicated usage: input 103861, output 11736, provider total 140167, cached 0. Total differs from input + output; no monetary/quota inference.
- Deduplicated call P50 3252 ms, P95 6219 ms nearest-rank. Not end-to-end chat latency; the pipeline adds calls.
- Relevant regression suite: **209 passed**, not full BE/FE/security tests.
- No serving restart, deployment, Gold mutation or unrelated dirty-file cleanup.

## Reproduction

Reports in this folder: `requirement-shadow-v3/report.json`, `requirement-calibration-v2/`, `requirement-expanded4-ledger/report.json`, `requirement-expanded4-parser-replay/report.json`, `requirement-rental-parser-replay/report.json`.

Code: `traffic_rag/runtime/requirement_ledger.py`; `tools/eval/requirement_shadow.py`, `requirement_calibration.py`, `run_shadow_jobs_daytona.py`; requirement, transport and `test_legal_claims_context.py` suites.

## Remaining gates

Follow-up citation audit found rental drafts omit the mapped LAW art56 point_a
ID but cite point_b containing the same governing introduction. This is not proof
of missing semantic support; proposition-level audit remains necessary. Expanded8
exposes source-bridge and abstract-claim issues; see
`requirement-expanded8-result-2026-10-04.md`. Prior scores unchanged. No promotion.

1. Freeze unseen questions; expand actor/vehicle/exception counterexamples and independently measure ledger extraction completeness.
2. Audit Gold IDs against source document/legal location/PDF page; version corrections and retain original scores.
3. Integrate behind a disabled/shadow flag after broader regression; cap repairs and measure complete pipeline latency/tokens in matched trials.
4. Expanded90 quality, security, dialogue/mobile/load and rollback gates before promotion. Keep v83 live until then.
