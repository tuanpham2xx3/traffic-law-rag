# Gemini 3.5 Flash Lite local evaluation — 2026-09-20

## Setup

- Model: `gemini-3.5-flash-lite`
- Keys: 3 Google AI Studio keys, identified only by SHA-256 prefixes
- Safe quota: 450 requests/key/provider-day (provider limit: 500)
- Gold sample: 30 balanced answerable cases
- Repetitions: 3 identical runs, 90 provider calls total
- Prompt: `gemini_answer_fact_slot_planner_v4`
- Context: 18 chunks, up to 1,200 characters per chunk

## Results

All three runs produced the same quality scores:

| Metric | Run 1 | Run 2 | Run 3 |
| --- | ---: | ---: | ---: |
| Cases | 30 | 30 | 30 |
| OK rate | 100% | 100% | 100% |
| Citation faithfulness | 100% | 100% | 100% |
| Expected citation hit | 93.33% | 93.33% | 93.33% |
| Required-fact coverage | 97.22% | 97.22% | 97.22% |
| Refusal rate | 3.33% | 3.33% | 3.33% |
| Average latency | 2.924 s | 2.075 s | 1.980 s |
| P95 latency | 7.262 s | 3.522 s | 2.766 s |

The identical quality outcome across three runs indicates stable model behavior on this sample. Latency improved after the first warm run.

## Daily usage

The persistent benchmark ledger recorded exactly 30 calls for each redacted key, confirming round-robin distribution. The ledger therefore leaves 420 benchmark calls per key inside the 450-call safe budget. A few direct preflight probes made before the ledger run must still be treated as additional provider usage, so the ledger is not presented as Google's authoritative remaining-quota value.

## Remaining failures

The same three cases were imperfect in all runs, so they are systematic retrieval/context issues rather than random model instability:

1. `synthetic_8b5d4f593413`: retrieval omitted the target Điều 13 chunks; the model correctly abstained.
2. `synthetic_03f5a551ea46`: retrieval returned only part of the Điều 21 sibling-point set, so the answer lacked the complete legal branches and expected citations.
3. `synthetic_a5df9fdc0737`: retrieval omitted `khoan_2::0042`; the answer covered most facts but missed one required step/citation.

## Recommended fix

Improve deterministic structural expansion before changing the prompt or weakening source verification:

- when a query names an exact article/clause/point, inject the exact structural anchor;
- expand sibling points/clauses needed by exhaustive-list and cross-reference questions;
- follow amendment references to the target provision;
- keep fail-closed verification when the required source is absent;
- rerun these three cases first, then rerun the 30-case regression and finally the larger gold set.
