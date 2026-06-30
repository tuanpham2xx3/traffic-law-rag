# BE-15 — Pre-RAG Clarification Gate Plan

Date: 2026-06-30

Status: `implemented / local_verified`

Parent plan:
`docs/02-security/traffic-rag-security-risk-hardening-plan.md` (`BE-15`)

Prerequisites:

- BE-05 persistent quota/rate-limit primitives.
- BE-11 authenticated, owner-scoped encrypted conversation history.
- BE-14A/BE-14B/BE-14C server-owned context and memory trust lifecycle.

## 1. Goal

BE-15 adds a backend-owned intake gate before the existing RAG pipeline. The
gate decides whether a user message is ready for the current
`ProductionRuntime.answer()` path or whether the backend must ask one bounded
clarification question first.

BE-15 is complete only when:

- a cataloged in-scope request that lacks required user facts returns
  `needs_clarification` without entering retriever, source verification, Gemini
  final-answer generation, queue admission, or final-answer quota consumption;
- a complete in-scope request enters the existing RAG pipeline exactly once;
- clarification state is owner-scoped, encrypted, durable, expiring, and
  idempotent;
- collected slot values are catalog-defined, normalized, and traceable to user
  messages;
- the intake gate never produces legal conclusions, penalties, citations, or
  final answers;
- deterministic rules and local matching run before any optional external
  classifier;
- cancellation, new-question override, unknown values, invalid replies,
  max-round fallback, and expiry all terminate safely;
- metrics and analytics contain only low-cardinality safe counters.

## 2. Non-goals

- Do not change core retrieval, generation, source verification, or answer
  post-processing for the first release.
- Do not use BE-15 to compensate for missing corpus evidence, stale law, or
  failed source verification. Those are system-evidence gaps, not user-fact
  gaps.
- Do not let the browser own collected slots, context, or clarification state.
- Do not add legal penalties or legal-rule content to the intent catalog.
- Do not require the optional classifier for normal catalog choices, aliases,
  regex values, or safe generic clarification.
- Do not compact pending clarification state into BE-14 verified legal facts.

## 3. Config and rollback requirements

Add the BE-15 settings to `ProductionConfig`, env examples, and production
config tests:

| Setting | Default | Purpose |
| --- | ---: | --- |
| `TRAFFIC_RAG_CLARIFICATION_ENABLED` | `true` | Main rollback switch. |
| `TRAFFIC_RAG_CLARIFICATION_CATALOG_PATH` | `config/clarification_intents.yaml` | Server-loaded reviewed catalog. |
| `TRAFFIC_RAG_CLARIFICATION_MAX_ROUNDS` | `3` | Prevent infinite clarification loops. |
| `TRAFFIC_RAG_CLARIFICATION_TTL_SECONDS` | `1800` | Expire abandoned pending state. |
| `TRAFFIC_RAG_CLARIFICATION_MESSAGES_PER_MINUTE` | `20` | Cheap intake rate limit placeholder separate from final RAG. |
| `TRAFFIC_RAG_CLARIFICATION_CLASSIFIER_ENABLED` | `false` | Optional last-resort classifier, disabled by default. |

Rollback is controlled by `TRAFFIC_RAG_CLARIFICATION_ENABLED=false`. Rollback
must bypass the intake gate, keep normal BE-11/BE-14 server-owned context, and
never reinterpret existing pending clarification rows as legal answers.

## 4. Recommended slicing

### BE-15A — Deterministic local clarification gate

Ship first and keep external classifier disabled.

- Config flags and limits.
- Versioned intent catalog.
- Pure intake decision engine.
- Local slot parsing for catalog choices, aliases, numbers/ranges, units, dates,
  and yes/no values.
- In-memory/fake repository tests plus HTTP API tests.
- `/v1/ask` integration returning `needs_clarification` before RAG quota and
  queue admission.

### BE-15B — Durable Supabase state and concurrency

- Migration for `pending_clarifications` and `clarification_slot_sources`.
- Service-role RPCs for create/update/cancel/complete/expire with optimistic
  versioning.
- Repository wrapper.
- Docker PostgreSQL migration and race tests.
- Expiry and retention jobs.

### BE-15C — Optional classifier, cache, and reporting

Only start after BE-15A/B are stable.

- Backend-only structured classifier with separate chore model/profile.
- Independent classifier quota and cache identity.
- Failure/timeout/low-confidence fallback.
- Classifier-call share reporting and safe GA4 events.

## 5. Current integration points

`traffic_rag/api/app.py` currently handles `/v1/ask` in this order:

1. verify API/session/CSRF/auth;
2. reject client context in history mode;
3. claim local request idempotency;
4. create/verify conversation and append encrypted user message through
   `ChatHistoryRepository.begin_ask()`;
5. load server-owned recent context and active memory;
6. consume final-answer quota;
7. admit the queued RAG request;
8. return `202` with `request_id`, `event_url`, and `conversation_id`.

BE-15 should insert the deterministic gate after the user message is durably
owned by the authenticated user and before final-answer quota/queue admission.
This gives the gate a real `conversation_id`, `message_id`, and owner-scoped
history while still avoiding RAG/provider cost for clarification.

The provider-breaker check is currently before history append. BE-15 should
move final-answer provider availability checks to the final-answer admission
branch so deterministic clarification can still work when the final answer
provider breaker is open. Optional classifier availability remains separate.

## 6. API contract

### 6.1 Ready branch

The ready branch preserves the existing accepted response:

```json
{
  "request_id": "uuid",
  "event_url": "/v1/requests/uuid/events",
  "conversation_id": "uuid"
}
```

The queued payload changes internally from the raw user message to a
deterministic `resolved_query` when clarification supplied material facts.

### 6.2 Clarification branch

Return a synchronous `200` response with no final-answer SSE request event
stream. The local request row may still be kept for audit/idempotent replay.

Recommended response:

```json
{
  "status": "needs_clarification",
  "request_id": "uuid",
  "conversation_id": "uuid",
  "clarification": {
    "clarification_id": "uuid",
    "round": 1,
    "intent": "speeding_penalty",
    "slot": "vehicle_type",
    "question": "Bạn đang điều khiển loại phương tiện nào?",
    "choices": [
      {"value": "motorcycle", "label": "Xe máy"},
      {"value": "car", "label": "Ô tô"},
      {"value": "other", "label": "Phương tiện khác"},
      {"value": "unknown", "label": "Tôi không biết"}
    ]
  }
}
```

Clarification responses must not include citations, answer text, legal
conclusions, like/dislike affordances, provider metadata, raw slots, or memory
payloads.

### 6.3 Follow-up payload

The frontend should send only the user reply and optional explicit action:

```json
{
  "conversation_id": "uuid",
  "message": "Xe máy",
  "idempotency_key": "client-generated-key",
  "clarification_id": "uuid",
  "clarification_action": "answer"
}
```

Allowed actions:

- `answer`
- `cancel`
- `new_question`
- omitted, in which case backend resolves from active pending state.

The backend must not trust browser-provided collected slots.

## 7. Intent catalog

Create `config/clarification_intents.yaml`.

Initial catalog should be intentionally small and high-impact:

- `speeding_penalty`
- `alcohol_penalty`
- `license_violation`
- `traffic_light_violation`

Each intent defines:

- catalog version;
- required slots;
- optional slots;
- allowed enum values and labels;
- aliases and normalization;
- highest-impact slot order;
- user-facing question text;
- whether `unknown` is allowed and how it affects the resolved query;
- positive and negative reviewed examples;
- local confidence thresholds.

Catalog invariants:

- No penalty amounts.
- No citation IDs.
- No legal conclusions.
- Version bump required for behavior-changing edits.
- Unknown intent must not invent required slots.

## 8. Runtime design

Add modules:

```text
traffic_rag/intake/__init__.py
traffic_rag/intake/intent_catalog.py
traffic_rag/intake/slot_extractor.py
traffic_rag/intake/local_matcher.py
traffic_rag/intake/clarification.py
traffic_rag/intake/resolved_query.py
traffic_rag/intake/classifier.py
```

Core pure types:

```text
ClarificationDecision
  READY(resolved_query, intent, slots, provenance, cache_identity_parts)
  NEEDS_CLARIFICATION(intent, missing_slot, question, choices, round)
  OUT_OF_SCOPE(reason_code)
  UNCERTAIN_GENERIC(question)
  CANCELLED

SlotValue
  slot_name
  normalized_value
  display_value
  confidence
  source_message_id
  source = catalog_choice | alias | regex | local_similarity | classifier
```

Decision ladder:

1. active pending clarification state;
2. exact choice / enum match;
3. aliases and regex parsers;
4. reviewed domain allow/deny rules;
5. local BM25/similarity against catalog examples;
6. safe generic clarification;
7. optional classifier only if enabled and still uncertain.

Stop at the first sufficiently confident stage.

## 9. Data model and migration

Add migration `supabase/migrations/202606300006_be15_clarification_gate.sql`.

Tables:

```text
pending_clarifications
  clarification_id uuid primary key
  user_id uuid not null
  conversation_id uuid not null
  original_message_id uuid not null
  final_request_id uuid
  intent text not null
  intent_catalog_version text not null
  collected_slots_ciphertext text not null
  collected_slots_key_version integer not null
  missing_slots text[] not null
  current_slot text
  round_count integer not null default 0
  status text not null
  version integer not null default 1
  created_at timestamptz not null default now()
  updated_at timestamptz not null default now()
  expires_at timestamptz not null

clarification_slot_sources
  clarification_id uuid not null
  slot_name text not null
  source_message_id uuid not null
  normalized_value_ciphertext text not null
  confidence text not null
  created_at timestamptz not null default now()
```

Constraints:

- `status in ('pending', 'ready', 'completed', 'cancelled', 'expired')`;
- one `pending` clarification per conversation;
- owner-scoped foreign keys to conversations/messages;
- slot source primary key `(clarification_id, slot_name)`;
- bounded text lengths for intent, slots, confidence, and status.

RLS:

- owner `select` policy for user-visible rows if needed;
- service-role-only mutation RPCs;
- no plaintext slot values in tables.

RPCs:

- `create_pending_clarification(...)`
- `answer_pending_clarification(...)`
- `cancel_pending_clarification(...)`
- `complete_pending_clarification(...)`
- `expire_pending_clarifications(...)`

All mutating RPCs must verify `user_id`, `conversation_id`, active status, and
optimistic `version` where relevant.

## 10. Repository design

Add `traffic_rag/repositories/clarification.py`.

Typed methods:

- `get_active_pending(user_id, conversation_id)`
- `create_pending(...)`
- `answer_pending(...)`
- `cancel_pending(...)`
- `complete_pending(...)`
- `expire_pending(...)`
- `list_slot_sources(...)`

Repository rules:

- canonical UUID validation;
- bounded string/list validation;
- no plaintext logs;
- convert conflict/duplicate errors to typed exceptions;
- compatible fake implementation for API tests.

## 11. `/v1/ask` flow after BE-15

History-enabled flow:

```text
verify auth/session/csrf
validate payload and reject client context
claim idempotency
create/verify conversation
append encrypted user message
load active pending clarification, if any
run intake gate

if needs_clarification:
  persist/update pending clarification
  transition local request to clarification_pending or safe terminal
  increment clarification counters
  return needs_clarification

if out_of_scope:
  record controlled refusal without RAG provider call
  return safe refusal contract

if ready:
  build resolved_query
  load server-owned context/memory
  check final provider breaker
  consume final-answer quota exactly once
  admit queue with resolved_query
  mark pending clarification completed after admission
  return existing 202 response
```

Implementation decision to lock before coding:

- Add a local request status `clarification_pending`, or transition the local
  request to a terminal non-answer status. `clarification_pending` is better for
  audit and duplicate idempotency, but it touches SQLite request-state tests.

## 12. Quota and provider rules

- Clarification creation/answer does not consume final-answer RAG quota.
- Final resolved query consumes normal quota exactly once.
- Add separate intake rate limits:
  - per-user pending clarification count;
  - per-user clarification messages per minute;
  - max invalid replies per clarification;
  - max active pending per conversation = 1.
- Optional classifier has separate:
  - enabled flag;
  - per-user daily limit;
  - global daily limit;
  - RPM limit;
  - timeout;
  - cache TTL.
- Classifier calls must not use the final-answer `rag` profile or final-answer
  quota counters.

## 13. BE-14 memory interaction

- Pending clarification state may be serialized into memory under `active_task`
  later, but must not become a `verified_answer`.
- Disliked/stale memory cannot supply required user facts unless the fact is
  traceable to an original user message still in encrypted history.
- When active memory is omitted by BE-14C stale/dispute checks, BE-15 must still
  evaluate recent server-owned messages rather than trusting skipped memory
  coverage.
- Resolved query cache identity must include catalog version and normalized slot
  state hash so different facts cannot collide.

## 14. Frontend contract

Files likely touched:

- `frontend/src/lib/api.ts`
- `frontend/src/types.ts`
- `frontend/src/App.tsx`

Requirements:

- render `needs_clarification` as an intermediate assistant state;
- show choice buttons plus free-text fallback;
- support `Tôi không biết`, `Hủy`, and `Đặt câu hỏi khác`;
- do not show citations, final-answer status, like/dislike, or verified-answer
  affordances on clarification questions;
- never store or replay collected slots from browser state as authority.

## 15. Observability

Add `clarification_counters` to safe metrics, separate from memory counters.

Allowlisted counters:

- `clarification_started`
- `clarification_answered`
- `clarification_completed`
- `clarification_cancelled`
- `clarification_expired`
- `clarification_max_rounds`
- `unknown_slot_selected`
- `resolved_query_admitted`
- `intake_state_resolved`
- `intake_rule_resolved`
- `intake_local_similarity_resolved`
- `intake_generic_clarification`
- `intake_classifier_calls`
- `intake_classifier_cache_hits`
- `intake_classifier_errors`
- `intake_classifier_low_confidence`

No counter, log, GA4 event, or audit detail may contain question text, slot
value text, resolved query text, message IDs, conversation IDs, or raw user IDs.

## 16. Test checklist

Pure runtime:

- catalog loads and validates version/slot schema;
- catalog rejects duplicate slot values, missing questions, and unknown
  behavior where unsafe;
- complete cataloged question returns `READY`;
- missing required slot returns highest-impact `NEEDS_CLARIFICATION`;
- choice labels, aliases, Vietnamese vehicle terms, units, ranges, yes/no, and
  dates normalize deterministically;
- ambiguous values remain uncertain and do not fabricate slots;
- max-round fallback preserves unknown facts rather than choosing a value.

API:

- missing slot returns `needs_clarification` without queue admission;
- missing slot does not consume final-answer quota;
- complete request enters RAG exactly once;
- duplicate idempotency for a clarification returns the same clarification;
- follow-up answer completes pending state and admits one resolved query;
- cancel and new-question override terminate the pending state;
- provider breaker open does not block deterministic clarification;
- final-answer provider breaker still blocks ready branch safely.

Repository/migration:

- create pending is owner-scoped;
- one pending clarification per conversation;
- user A cannot read, answer, cancel, or complete user B's clarification;
- two concurrent replies cannot complete/admit the same clarification twice;
- expiry changes stale pending rows to `expired`;
- slot sources remain encrypted and provenance-linked;
- migration can apply cleanly and reapply idempotently on Docker PostgreSQL.

Classifier, when enabled:

- called only after deterministic/local stages are uncertain;
- never called for exact choices, simple slot replies, aliases, or regex values;
- at most one classifier call per message;
- malformed output, timeout, quota exhaustion, unknown slot, and low confidence
  degrade to generic clarification or uncertain behavior;
- classifier cache key separates users/conversation state/catalog versions.

Observability:

- safe counters include only allowlisted names;
- metrics omit raw text and identifiers;
- GA4 events are sanitized and optional.

Regression:

- existing BE-11 history tests still pass;
- existing BE-14 memory tests still pass;
- full production suite passes.

## 17. Debug checklist

When BE-15 fails, inspect in this order:

1. Did `/v1/ask` append the user message and preserve owner scope?
2. Did active pending state take precedence over standalone classification?
3. Did deterministic slot extraction run before local similarity/classifier?
4. Did the gate return before final-answer quota and queue admission?
5. Did duplicate idempotency reuse the same clarification/request outcome?
6. Did a follow-up answer CAS the pending version before final admission?
7. Did final admission mark clarification completed only after queue success?
8. Did metrics/logs stay content-free?

## 18. Rollback

Add `TRAFFIC_RAG_CLARIFICATION_ENABLED=false`.

Rollback behavior:

- route in-scope messages through existing backend-owned context path;
- do not reinterpret pending clarification rows as legal answers;
- mark active pending rows `cancelled` or leave them read-only for audit;
- keep frontend compatible by treating missing `needs_clarification` as normal
  ask behavior;
- keep BE-14 memory context and BE-14C trust lifecycle unchanged.

## 19. Definition of done

- Plan reviewed against the security hardening BE-15 section.
- BE-15A implemented with deterministic local gate and tests.
- BE-15B migration/repository implemented and Docker PostgreSQL gate passed.
- Optional BE-15C either implemented and tested or explicitly deferred with
  classifier disabled by default.
- Full suite passes.
- Closeout report created and generated HTML rebuilt.
- Commit includes tests, migration, docs, and rollback notes.
