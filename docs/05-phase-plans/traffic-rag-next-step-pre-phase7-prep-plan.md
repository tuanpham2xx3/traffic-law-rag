# Next Step Plan — Pre-Phase 7 Preparation

Date: 2026-06-28

Status: `complete`

This plan is intentionally not Phase 7. It prepares the project for a future
API/Gemini runtime step without implementing or deploying that runtime now.

## 1. Current state

Completed gates:

- H3 final retrieval gate: `final_retrieval_pass`
- A2 answer gate: `answer_gate_pass`
- R2 runtime contract smoke: `runtime_contract_pass`

Current default remains:

```text
RETRIEVER_VARIANT=bm25_safe_router
```

Candidate available behind feature flag:

```text
RETRIEVER_VARIANT=routed_intent_rerank
```

No production/API default has been changed.

## 2. Objective of the next step

Prepare release and credential groundwork so a future Phase 7/API integration
can start cleanly.

This step should produce:

- release-candidate inventory;
- Gemini credential file template;
- API-key rotation policy draft;
- safety rules for secrets and logs;
- checklist of what must be verified before Phase 7 starts.

This step should not:

- implement FastAPI/Next/API runtime;
- call Gemini;
- tune prompts or model settings on H3 holdout;
- switch default retriever;
- remove BM25 rollback.

## 3. Gemini credential configuration

Local secret file:

```text
config/gemini.keys.env
```

Tracked example file:

```text
config/gemini.keys.env.example
```

The real key file is ignored by git via `.gitignore`.

Primary model requested for the future API runtime:

```text
GEMINI_PRIMARY_MODEL=gemini-3.1-flash-lite
```

Before implementation, the exact provider model ID should be verified against
the official Gemini API documentation. Until then, the project stores the model
name as the intended primary model requested by the owner.

Multiple keys are stored as a comma-separated pool:

```text
GEMINI_API_KEYS=KEY_1,KEY_2,KEY_3
```

Initial rotation policy:

- use key 1 by default;
- rotate to next key on rate-limit or quota-exceeded error;
- retry at most `GEMINI_MAX_RETRIES_PER_KEY` per key;
- fail closed if all keys are exhausted;
- do not silently fall back to a different model unless explicitly configured.

## 4. Secret safety requirements

Never log:

- raw Gemini API keys;
- full prompt by default;
- full user query in observability payload unless an explicit debug mode is
  enabled and scrubbed.

Allowed logs:

- request ID;
- retriever variant;
- model name;
- config version;
- latency per stage;
- retrieved chunk IDs;
- citation IDs;
- error class;
- fallback/rotation event;
- hash of query, not raw query.

## 5. Release-candidate inventory to confirm

Required artifacts:

- `docs/06-campaigns/traffic-rag-campaign-completion-status.md`
- `data/laws/eval/research/h3_final_retrieval_gate/official_holdout/`
- `data/laws/eval/research/a2_answer_gate/official_holdout/`
- `data/laws/eval/research/r2_runtime_integration/`
- `research/retriever_runtime.py`
- `research/answer_generation.py`
- `research/a2_answer_gate.py`
- `research/h3_final_retrieval_gate.py`

Required tests:

```powershell
python -m pytest tests/test_retriever_runtime.py tests/test_answer_generation.py -q
```

Recommended broader smoke:

```powershell
python -m pytest tests/test_retriever_runtime.py tests/test_answer_generation.py tests/test_h2_final_retrieval_gate.py tests/test_phase4_targeted_rerank.py -q
```

## 6. Phase 7 entry criteria

Only start Phase 7 when all are true:

- Gemini key pool is available locally;
- exact Gemini model ID is verified;
- API runtime scope is approved;
- logging policy is approved;
- rollback policy remains `bm25_safe_router`;
- no prompt/model tuning uses H3 holdout;
- owner explicitly approves starting Phase 7.

## 7. Next action

Fill local keys in:

```text
config/gemini.keys.env
```

Then stop. Do not start Phase 7 until explicitly approved.

## 8. Completion record

Completed on: 2026-06-28

Artifacts:

- `data/laws/eval/research/pre_phase7_prep/pre-phase7-prep-summary.yaml`
- `data/laws/eval/research/pre_phase7_prep/pre-phase7-prep-summary.md`
- `config/gemini.keys.env`
- `config/gemini.keys.env.example`

Gemini credential status:

- local key file exists and is gitignored;
- active Gemini key count: `10`;
- dead keys were removed from the active pool;
- key values were not logged in reports;
- primary model configured: `gemini-3.1-flash-lite`.

Verification:

```powershell
python -m pytest tests/test_retriever_runtime.py tests/test_answer_generation.py -q
```

Result: `11 passed`

```powershell
python -m pytest tests/test_retriever_runtime.py tests/test_answer_generation.py tests/test_h2_final_retrieval_gate.py tests/test_phase4_targeted_rerank.py -q
```

Result: `26 passed`

Final posture:

- Phase 7/API runtime has not been started.
- Production/default retriever remains `bm25_safe_router`.
- Candidate remains available behind `RETRIEVER_VARIANT=routed_intent_rerank`.
- Phase 7 remains blocked until explicit owner approval.
