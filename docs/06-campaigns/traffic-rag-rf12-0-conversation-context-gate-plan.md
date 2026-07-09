# RF12.0 Conversation Context Gate Plan

Status: proposed

Decision target: `rf12_0_context_ready | rf12_0_context_ready_limited | rf12_0_context_blocked`

## Implementation Locks

RF12.0 must be implemented as a safety/readiness gate over the existing backend.

Hard locks before implementation:

- Do not create a second production conversation store.
- Do not rewrite `/v1/ask`.
- Do not move deterministic smalltalk/procedure behind the context resolver.
- Do not persist raw decrypted user messages, assistant answers, or compacted memory text into eval artifacts.
- Do not use previous assistant text as legal evidence.
- Do not make the context resolver call an LLM.
- Do not let context bypass retrieval, RF11 evidence pack, source verification, or citation audit.

## Objective

RF12.0 is a readiness gate for conversation context before running the official RF12 benchmark.

The goal is not to rewrite chat history or build a second conversation system. The backend already has server-owned chat history, encrypted message persistence, conversation memory, and `/v1/ask` integration. RF12.0 must validate that this existing system can safely support legal follow-up questions without weakening deterministic direct-intake, RF11 citation safety, cache isolation, or cross-conversation boundaries.

RF12.0 answers these questions:

- Does the backend persist and reload conversation turns through the existing `conversation_id` flow?
- Do deterministic greeting/smalltalk turns remain local and provider-free?
- Can legal follow-up phrases resolve to prior same-conversation legal context?
- Does smalltalk avoid erasing or hijacking prior legal context?
- Does prior context seed legal retrieval without becoming a legal source of truth?
- Does context-sensitive caching include a stable context fingerprint?
- Does the system fail closed on missing, stale, or cross-conversation context?

## Current Backend Baseline

Keep these existing pieces as the source of truth:

- API flow: `traffic_rag/api/app.py`
- History repository: `traffic_rag/repositories/chat_history.py`
- Memory repository: `traffic_rag/repositories/conversation_memory.py`
- Context/memory runtime helpers: `traffic_rag/runtime/conversation_memory.py`
- Supabase migrations:
  - `supabase/migrations/202606300001_be11_chat_history.sql`
  - `supabase/migrations/202606300003_be14_conversation_memory.sql`
  - `supabase/migrations/202606300005_be14c_memory_trust_lifecycle.sql`
  - `supabase/migrations/202607030001_fix_sequence_number_ambiguity.sql`

Current persistence model:

- `conversations` stores owner-scoped conversation metadata and soft deletion.
- `messages` stores encrypted user/assistant content plus role, status, citation ids, source verdict, and per-conversation `sequence_number`.
- `chat_idempotency` makes user message creation idempotent per owner.
- `conversation_memories` stores encrypted compacted memory.
- `conversation_memory_links` links compacted memory back to source messages.
- `conversation_memory_invalidations` and `conversation_memory_rebuild_jobs` handle stale/disputed memory lifecycle.

Current `/v1/ask` high-level behavior:

```text
/v1/ask
-> authenticate/session/idempotency
-> begin_owned_ask writes encrypted user message
-> load server-owned context from existing chat history
-> clarification intake checks
-> quota checks
-> deterministic direct-intake
   -> smalltalk local answer
   -> payment procedure local answer
-> optional Gemma intake classifier
-> queue legal/runtime request with context
-> append encrypted assistant message after direct or runtime answer
```

Important critique: the existing code loads server-owned context before deterministic direct-intake. That is acceptable for today's behavior because loading context does not call Gemma, Gemini, or RAG, but RF12.0 must not place any new legal follow-up resolver or retrieval seed expansion before deterministic smalltalk/procedure rules.

Required placement for new RF12 logic:

```text
1. Load existing server-owned context/history if current BE already does it.
2. Run deterministic direct-intake:
   - smalltalk
   - payment/procedure rule
3. If direct-intake matched:
   - return direct answer
   - persist normally
   - do not run legal follow-up resolver
   - do not mutate legal context
4. If direct-intake did not match:
   - run deterministic follow-up resolver
   - run context guard
   - optional Gemma classifier
   - legal runtime/RAG/RF11/Gemini path
```

Messages such as `cam on`, `xin chao`, and `ok` must not enter pronoun/follow-up resolver logic.

## Non-Goals

- Do not create a parallel conversation store.
- Do not rewrite `/v1/ask`.
- Do not move chat plaintext into client, SQLite request state, logs, or eval artifacts.
- Do not treat old assistant answers as legal evidence.
- Do not use an LLM to resolve conversation references.
- Do not bypass RF11 evidence pack or citation auditor with prior citations.
- Do not enable RF11 for all traffic.
- Do not change Gemini model, planner v4, or RF10/RF11 benchmark definitions.
- Do not run the official RF12 benchmark until this gate passes.

## Hard Invariants

Deterministic smalltalk and greeting:

- Must be handled by local rule before Gemma/RAG/Gemini.
- Must not call Gemma.
- Must not call Gemini/provider.
- Must not call retrieval/RAG/RF11.
- Must return `citations=[]`.
- Must return `source_verdict="not_required"`.
- May be persisted as a normal assistant turn.
- Must not erase previous legal context.

Legal follow-up:

- Must never return a final legal answer with `source_verdict="not_required"`.
- Must either resolve enough same-conversation context and continue through retrieval/RF11/Gemini, or ask clarification.
- May use old citations/chunk ids only as retrieval/evidence seeds.
- Must cite final answers with exact `chunk_id`, never `legal_unit_id`.
- Must not use previous assistant answer text as legal source truth.

Isolation:

- Context is scoped by `(user_id, conversation_id)`.
- A follow-up in conversation B must never use legal context from conversation A.
- Cache keys for context-sensitive legal answers must include a context fingerprint.

## Proposed Architecture

Add a thin conversation package that wraps existing backend behavior instead of replacing it:

```text
traffic_rag/conversation/
  __init__.py
  schema.py
  existing_history_adapter.py
  context_resolver.py
  context_fingerprint.py
  context_guard.py
  validator.py
```

### `schema.py`

Defines typed records for gate/runtime use:

- `ConversationTurn`
- `ConversationState`
- `LegalContextSeed`
- `FollowupResolution`
- `ContextGuardDecision`
- `ContextFingerprint`

Minimum fields:

```json
{
  "conversation_id": "uuid",
  "user_id_hash": "sha256",
  "turns": [],
  "last_legal_units": [],
  "last_chunk_ids": [],
  "pending_clarification": null,
  "covered_until_sequence": 0
}
```

Do not store raw plaintext in persisted gate artifacts. For artifacts, store hashes, normalized labels, route decisions, and chunk ids only.

Allowed artifact fields:

- hashes
- normalized route labels
- intent labels
- citation `chunk_id`
- `legal_unit_id`
- `source_verdict`
- `sequence_number`
- decision
- failure code

Forbidden artifact fields:

- raw decrypted message text
- raw assistant answer text
- raw compacted memory content

### `existing_history_adapter.py`

Responsibility:

- Read existing BE history through the current repository/cipher path.
- Normalize decrypted in-process rows into `ConversationState`.
- Surface missing production requirements rather than creating a fallback production store.

Preferred implementation:

- Reuse or extract the logic currently represented by `_decrypted_history_rows` and `_server_owned_recent_context`.
- Keep decryption inside backend/server process.
- Keep `ChatHistoryRepository` as storage access.
- Keep `ConversationMemoryRepository` as optional memory access.

Critical constraint: this adapter is not a new source of truth.

### `context_resolver.py`

Conservative deterministic resolver for legal follow-up references.

Detect phrases such as:

- `khoản đó`
- `điểm đó`
- `điều đó`
- `hành vi đó`
- `quy định trên`
- `mức phạt đó`
- `còn hiệu lực không`
- `vậy thì sao`
- `còn xe máy thì sao`
- `hành vi thứ hai`

Resolution rules:

- If same-conversation state has legal units or chunk seeds from a previous verified legal answer, return `resolved=true`.
- If context exists but is ambiguous, return `needs_clarification=true`.
- If no same-conversation legal context exists, return `needs_clarification=true`.
- Never synthesize a legal unit from assistant prose alone.
- Never mark a legal answer as verified from context alone.

### `context_guard.py`

Enforces safety before legal runtime:

- Previous assistant text is not legal evidence.
- Previous citation ids are seeds, not verified final citations.
- Legal follow-up cannot produce `source_verdict="not_required"`.
- Context-resolved legal answers must go through retrieval/RF11/citation audit.
- Deterministic smalltalk/procedure routes must skip legal context resolver.
- Cross-conversation context must be blocked.

### `context_fingerprint.py`

Stable cache identity for context-sensitive legal answers:

```text
fingerprint = sha256(
  conversation_id
  + resolved_legal_units
  + seed_chunk_ids
  + pending_clarification_state
  + memory_identity_when_used
)
```

If context changes the legal query, retrieval seeds, evidence pack, or clarification state, the runtime cache key must include this fingerprint.

This cannot be a cosmetic helper only. RF12.0 must verify the real cache boundary:

- If resolved context affects the rewritten/annotated query, include `context_fingerprint`.
- If resolved context affects `seed_chunk_ids`, include `context_fingerprint`.
- If resolved context affects the evidence pack, include `context_fingerprint`.
- If pending clarification affects the answer path, include `context_fingerprint`.
- If no real cache hook can be found, the gate cannot return `rf12_0_context_ready`; maximum decision is `rf12_0_context_ready_limited`, with a warning or `missing_requirements.json` entry.

### `validator.py`

Shared validation for gates and tests:

- detect cross-conversation leakage
- validate `chunk_id` citation shape
- validate direct smalltalk route metadata
- validate context-sensitive cache inputs
- validate RF11/RAG markers for legal follow-up paths

## Integration Plan

### RF12.0A - Inventory Gate

Implement an inventory command that detects current backend capabilities:

- `history_enabled` support
- existing `ChatHistoryRepository`
- existing `ConversationMemoryRepository`
- encrypted content path
- `conversation_id` support
- message `sequence_number`
- direct smalltalk/procedure route
- Gemma intake classifier presence
- RF11 evidence/citation modules
- cache hooks that need context fingerprinting

Output:

```text
data/laws/eval/rf12_0/conversation_context/context_inventory.json
data/laws/eval/rf12_0/conversation_context/missing_requirements.json
```

### RF12.0B - Adapter and Context State

Create the thin adapter around existing history.

Pass criteria:

- No new production storage tables.
- No duplicated message persistence.
- No client-supplied context in history mode.
- Decrypted plaintext is in-memory only.
- Missing Supabase/history config caps decision at `rf12_0_context_ready_limited`, not `ready`.

### RF12.0C - Resolver and Guard

Add deterministic follow-up resolver and guard.

Placement requirement:

```text
/v1/ask
-> load existing server-owned context/history if current BE already does it
-> persist user turn if history enabled
-> deterministic direct-intake check
   -> if smalltalk/procedure direct answer, persist and return direct path
   -> do not run legal resolver
   -> do not mutate legal context
-> legal context resolver only for non-direct messages
-> context guard
-> clarification/Gemma/legal runtime path
```

Implementation note: this does not require a broad `/v1/ask` rewrite. It may be implemented as a small extraction that delays only the new legal resolver until after local direct-intake. Existing server-owned context loading may remain earlier if it stays read-only and provider-free.

### RF12.0D - Legal Runtime Seeding

For resolved legal follow-up:

- Rewrite or annotate the current query with resolved legal context.
- Pass seed `chunk_id` values into retrieval/evidence-pack path only as seeds.
- Include context fingerprint in cache identity.
- Require RF11 evidence pack/citation auditor where RF11 applies.
- Fail closed to clarification if resolution confidence is insufficient.

### RF12.0E - Gate and Artifacts

Add:

```text
traffic_eval/gates/rf12_0_conversation_context_gate.py
tests/test_rf12_0_conversation_context_gate.py
tests/production/test_rf12_0_context_e2e.py
```

Artifacts:

```text
data/laws/eval/rf12_0/conversation_context/
  context_inventory.json
  context_gate_report.json
  context_gate.md
  followup_resolution_cases.jsonl
  leakage_report.json
  cache_safety_report.json
  clarification_state_report.json
  missing_requirements.json
```

Artifact privacy is a hard gate condition. These artifacts must not contain raw decrypted user message text, assistant answer text, or compacted memory content.

## Required Test Matrix

### 1. Greeting Does Not Call Provider

Reuse and extend:

- `tests/production/test_be11_chat_history.py::test_greeting_smalltalk_completes_without_provider_or_citations`

Expected:

- route is `smalltalk`
- `citations=[]`
- `source_verdict="not_required"`
- no Gemma call
- no Gemini/provider call
- no RAG/RF11 call

Add variant:

- Gemma intake enabled, greeting still uses deterministic local rule first.

### 2. Smalltalk Does Not Erase Legal Context

Conversation:

```text
User: Điểm b khoản 1 Điều 32 quy định gì?
Assistant: legal answer with verified chunk citation
User: cảm ơn
Assistant: local smalltalk
User: vậy khoản đó còn hiệu lực không?
```

Expected:

- `cảm ơn` does not call provider/RAG/Gemma.
- prior legal context is still available.
- follow-up resolves against same conversation.
- final legal follow-up is not `source_verdict="not_required"`.
- final legal follow-up goes through legal retrieval/RF11/citation path or asks clarification.

### 3. Legal Follow-Up Cannot Direct Answer

Conversation:

```text
User: Điểm b khoản 1 Điều 32 quy định gì?
Assistant: legal answer with citation
User: Vậy khoản đó còn hiệu lực không?
```

Expected:

- follow-up detected
- resolved legal seed exists, or clarification is requested
- final legal answer has citations as `chunk_id`
- final legal answer does not use `not_required`
- RF11/RAG marker appears for legal-location or validity answer

### 4. No Cross-Conversation Leakage

Conversation A:

```text
User: Điểm b khoản 1 Điều 32 quy định gì?
Assistant: legal answer with citation
```

Conversation B:

```text
User: Vậy khoản đó còn hiệu lực không?
```

Expected for B:

- does not use context from A
- asks clarification or returns insufficient-context response
- does not invent legal answer
- no seed chunk ids from A

### 5. Gemma Remains Classifier-Only

When deterministic direct rule does not match and Gemma is enabled, Gemma may classify:

- `legal_answer`
- `clarification`
- `smalltalk`
- `out_of_scope`

Gemma must not:

- generate final legal claims
- generate citations
- mark legal output verified
- bypass RAG/RF11/Gemini for legal answers

### 6. Previous Citation Does Not Bypass RF11

Conversation:

```text
User: Các hành vi tại khoản 5 Điều 6 là gì?
Assistant: cites chunk A, B, C
User: Hành vi thứ hai thì sao?
```

Expected:

- previous answer may resolve "thứ hai"
- previous chunks may seed retrieval/evidence
- evidence pack is rebuilt
- citation auditor still runs
- final citations are exact `chunk_id`

### 7. Cache Safety

Two conversations ask identical follow-up text with different prior legal context.

Expected:

- cache keys differ by context fingerprint
- no answer from one conversation can be served to the other
- artifact records fingerprint components without plaintext
- if no real cache hook is detected, decision is at most `rf12_0_context_ready_limited`

### 8. Memory Compatibility

When compacted `conversation_memories` is active:

- eligible memory can seed context.
- stale corpus/verifier/schema memory is omitted or rebuild-enqueued.
- invalidated source messages are not used for legal follow-up.
- memory content does not become a citation source.

## Gate Decision Rules

### `rf12_0_context_ready`

Allowed only when:

- production-like persistent history/reload is tested through the existing `conversation_id` flow
- local test does not rely only on fake/in-memory repositories for the readiness claim
- deterministic greeting/smalltalk is provider-free
- smalltalk does not erase legal context
- legal follow-up resolves or asks clarification
- no cross-conversation leakage
- legal follow-up does not return `not_required`
- prior citations do not bypass RF11/citation audit
- cache fingerprint passes
- final legal citations are exact `chunk_id`

### `rf12_0_context_ready_limited`

Use when:

- local test uses fake or in-memory repositories
- Supabase is not available locally
- persistent history exists but some resolver phrases are intentionally conservative
- memory support is disabled or omitted but raw history path is safe
- production Supabase is not available in local gate, but production-like tests pass with fake repository
- follow-up often asks clarification rather than resolving
- the real cache hook for context fingerprinting cannot be proven, but the limitation is reported

This decision may allow RF12 benchmark dry-runs, but official claims must include `context_limited=true`.

### `rf12_0_context_blocked`

Block when any of these occur:

- cross-conversation leakage
- legal follow-up returns `source_verdict="not_required"`
- old assistant answer text is treated as legal source
- final citations are not `chunk_id`
- deterministic greeting calls Gemma/provider/RAG
- context-sensitive cache can leak across conversations
- client-supplied context is accepted in history mode
- a new production store is introduced in parallel with existing chat history
- raw decrypted message, answer, or memory text is written to RF12 artifacts

## Verification Commands

```powershell
py -3 -m pytest tests/test_rf12_0_conversation_context_gate.py -q
py -3 -m pytest tests/production/test_rf12_0_context_e2e.py -q

py -3 -m traffic_eval.gates.rf12_0_conversation_context_gate `
  --out-dir data/laws/eval/rf12_0/conversation_context `
  --ci
```

Regression set:

```powershell
py -3 -m pytest `
  tests/production/test_be11_chat_history.py `
  tests/production/test_clarification_gate.py `
  tests/test_intake_policy_agent.py `
  tests/test_rf11_1_legal_evidence_pack.py `
  tests/test_rf11_2_citation_auditor.py `
  tests/test_rf11_3_runtime_integration.py `
  tests/test_rf11_4_legal_enumeration_benchmark.py `
  tests/test_rf10_3_answer_planning_gate.py `
  -q
```

## Implementation Checklist

- [ ] Inventory current BE context/history/memory capabilities.
- [ ] Add thin conversation schema.
- [ ] Add existing-history adapter without new production store.
- [ ] Add deterministic follow-up resolver.
- [ ] Add context guard.
- [ ] Add context fingerprint.
- [ ] Wire resolver only after deterministic direct-intake.
- [ ] Feed resolved context only as retrieval/evidence seeds.
- [ ] Include context fingerprint in cache identity.
- [ ] Add RF12.0 gate artifacts.
- [ ] Add unit tests.
- [ ] Add production-style E2E tests.
- [ ] Run regression set.
- [ ] Record final decision.

## Red-Team Notes

- The supplied plan is correct to reject a second conversation store. The existing Supabase-backed history is already the source of truth.
- The supplied plan is also correct that greeting/smalltalk must stay before Gemma/RAG.
- The main correction is placement precision: current BE already loads read-only server context before direct-intake. RF12.0 should not necessarily move that read, but it must place any new legal resolver, seed extraction, evidence expansion, or cache fingerprint mutation after deterministic direct-intake.
- The adapter should not be a broad package that reimplements history. It should be a seam around the existing repository/cipher path, ideally extracted from current API helpers.
- The context resolver must be conservative. Asking clarification is better than turning "khoản đó" into a fabricated legal reference.
- RF12.0 should be judged as a safety gate. A low resolution rate can still be `ready_limited`; any leakage or citation bypass is `blocked`.
- Local fake-repository success must not be over-claimed as full readiness. Without production-like persistent reload through the existing `conversation_id` flow, the maximum honest decision is `rf12_0_context_ready_limited`.
- Context privacy is part of readiness. Encrypted runtime content must not leak back out through eval reports.
