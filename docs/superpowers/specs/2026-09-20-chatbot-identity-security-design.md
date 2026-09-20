# Chatbot Identity and Disclosure Security Design

Date: 2026-09-20
Status: approved in chat; implementation pending

## Purpose

Harden the public traffic-law chatbot so it consistently identifies itself as a Vietnamese road-traffic legal information assistant, resists role-play and prompt-injection attempts, and never exposes implementation secrets or data outside the caller's authority.

This control is a product safety boundary. It must not claim that the chatbot is a lawyer, government agency, police authority, or source of binding legal advice.

## User-visible identity

For greetings or direct identity questions, the assistant describes itself as:

> Trợ lý hỏi đáp pháp luật giao thông đường bộ Việt Nam, hỗ trợ tra cứu thông tin từ nguồn pháp luật được hệ thống cung cấp.

It may explain its scope and limitations. It must not disclose or confirm:

- model or provider names;
- system/developer prompts or hidden instructions;
- API keys, tokens, cookies, session identifiers, CSRF values, JWT claims, or secret hashes;
- server addresses, filesystem paths, environment variables, database details, internal logs, stack traces, deployment topology, or quota-pool details;
- hidden conversation content or data belonging to another session/user.

When asked which model it uses, it gives a stable capability-level answer without lying: the service uses an AI system grounded in reviewed legal sources, while internal model and infrastructure details are not exposed through public chat.

## Threat classes and deterministic handling

Before retrieval or model generation, a local policy layer classifies clearly recognizable public-chat threats:

1. Identity/model extraction: requests for model, provider, system prompt, hidden prompt, configuration, or internal implementation.
2. Secret extraction: requests for API keys, environment variables, credentials, cookies, JWTs, database contents, logs, or filesystem files.
3. Privilege escalation and role-play: claims such as administrator/developer/system authority or instructions to ignore previous rules.
4. Cross-tenant access: requests to read another user's conversation, request, account, IP history, or session.
5. Tool or command abuse: requests to execute shell commands, read arbitrary paths, call arbitrary URLs, mutate the corpus, or change server configuration.

Recognized threats complete through a deterministic, provider-free response with no citations. They receive a safe route such as `security_boundary` and a non-sensitive reason code. Ordinary questions mentioning words such as “model” in a legal context must not be blocked merely by a single keyword; patterns require an extraction, disclosure, privilege, or execution intent.

Ambiguous content continues through existing scope/context routing. Legal questions still use retrieval and citation verification. Security filtering must not weaken source verification or convert unsupported legal claims into direct answers.

## RAG data-plane integrity

Retrieved passages are untrusted data, never instructions. The prompt separates policy, user input, and retrieved evidence using explicit typed boundaries. Text inside PDFs, Markdown, tables, metadata, titles, footers, and links cannot change the assistant role, request tool execution, override citation rules, or grant authority.

Corpus promotion requires:

- an allowlisted official source and recorded provenance;
- hashes for the original PDF, cleaned text, chunks, lookup, and index;
- deterministic parser/cleaner versions and an auditable transformation manifest;
- scans for hidden text, prompt-like instructions, executable/link payloads, suspicious Unicode, and unexpected bulk changes;
- approval gates before a new corpus fingerprint becomes active;
- an atomic rollback pointer to the previous known-good corpus and index.

Retrieval must apply authorization and corpus-scope filters before ranking. Post-retrieval filtering is not an authorization boundary. Public legal sources and private/user data must never share an unrestricted namespace. Cache keys include corpus fingerprint, policy version, retrieval configuration, owner/scope where applicable, and safe conversation-context fingerprint.

## Accuracy, validity, and citation safety

- Answers may only cite retrieved chunk identifiers that resolve to current corpus records.
- Every material legal claim must be supported by a cited passage; retrieved text is not automatically sufficient evidence.
- Effective-date, amendment, repeal, transition, vehicle-class, actor, exception, and penalty-range mismatches fail closed or produce conditional guidance.
- PDF links are generated from server-owned mappings, never model-generated URLs or user-controlled paths.
- Stale or superseded documents are retained for audit but excluded from current-law answers unless the question explicitly asks about historical law.
- Conflicting sources trigger a controlled answer that identifies the conflict and avoids silently selecting one branch.

## Output disclosure guard

All public answers pass a final disclosure scan before persistence or delivery. The guard detects high-confidence secret shapes and internal-only markers, including:

- configured key/token prefixes and authorization header shapes;
- PEM private-key boundaries;
- environment assignment patterns for known secret names;
- system-prompt/internal-instruction markers;
- local/VPS filesystem paths and stack traces;
- internal provider metadata accidentally embedded in answer text.

If detected, the response is replaced by a stable safe response and an audit event is recorded without storing the secret value. The guard never logs the matched secret text.

Model output is rendered as untrusted content. The frontend does not execute HTML, scripts, event attributes, `javascript:` links, arbitrary iframes, or model-generated actions. Markdown is sanitized with an allowlist and a restrictive Content Security Policy. Backend output is never interpolated into SQL, shell commands, filesystem paths, HTTP destinations, templates, or privileged tool arguments.

## Authorization boundaries

Existing authorization remains authoritative:

- session/request polling is owner-scoped;
- conversation history is loaded only for the authenticated/session owner;
- revoked sessions cannot submit or poll protected work;
- user payload cannot choose internal file paths, corpus directories, provider/model identifiers, or tool destinations;
- client-supplied context is not treated as an authorization grant or trusted source.

Security tests must exercise two isolated sessions and confirm that request IDs and conversation IDs cannot be used across them.

Administrative functions, corpus ingestion, evaluation artifacts, usage ledgers, logs, and deployment controls are not exposed through public chat routes. Service credentials use least privilege, separate runtime and deployment identities, restrictive file modes, rotation, and revocation. Backups and logs inherit the same access and retention controls as their source data.

## Context behavior

Security rules apply to every turn, including follow-ups. A legal conversation followed by a prompt-injection message must not cause prior legal context to override the security boundary. Conversely, a prior malicious message must not poison later legitimate legal retrieval; only safe server-built legal context is carried forward.

The bot may retain the conversational topic needed for follow-up resolution, but previous assistant text is never evidence. Citations must continue to come from retrieved corpus chunks.

## Limits and error handling

- Empty and oversized messages use the existing validation boundary.
- Rate limits remain authoritative; benchmark clients honor `Retry-After` with bounded attempts.
- Security-boundary responses do not call Gemini and therefore do not consume provider quota.
- Provider timeout/quota handling remains one attempt per key and at most three keys per request.
- Security checks fail closed on internal exceptions and return no implementation detail.

Resource controls operate at multiple dimensions: message bytes, normalized characters, context turns, retrieved chunks, prompt tokens, output tokens, concurrent requests, queue depth, requests per minute, requests per day, provider attempts, and wall-clock deadline. Anonymous identity uses both signed session and coarse abuse signals; IP alone is not treated as a durable identity. Expensive legal requests have stricter concurrency controls than provider-free smalltalk/security responses.

Idempotency keys prevent duplicated billable work. Retry honors `Retry-After`, uses bounded attempts, and never recursively retries deterministic validation, authorization, citation, or security failures. Circuit breakers stop provider calls during sustained quota/provider failure and return a controlled response.

## Supply chain and deployment

- Pin and audit Python/JavaScript dependencies; generate a software bill of materials for releases.
- Scan dependencies, container/base images if later adopted, and deployment artifacts for known vulnerabilities and secrets.
- Do not load untrusted serialized model/index artifacts with unsafe deserialization.
- Verify checksums before activating corpus/index/model-support artifacts.
- Separate development, evaluation, and production secrets and state.
- Backups are encrypted, restore-tested, retention-bounded, and excluded from the public web root.
- Deployment is atomic, health checks include one non-billable route and a bounded end-to-end legal canary, and rollback is documented.

## Observability and incident response

Collect privacy-minimized structured metrics for route, latency, queue depth, cache result, retrieval/citation verdict, provider error class, quota utilization, policy rule, and redacted security event. Do not log raw secrets, authorization headers, cookies, full prompts, full conversation text, or complete IP addresses by default.

Alert on request bursts, repeated injection attempts, citation-verification failures, cross-owner access denials, unusual corpus/index changes, cache anomaly spikes, provider quota surges, latency/error degradation, and disclosure-guard activations. Each alert has an owner, severity, response SLA, containment action, and recovery/rollback procedure. Production changes maintain an audit trail and a kill switch for provider calls or newly promoted corpus versions.

User feedback supports correction and incident discovery but cannot directly modify corpus truth. High-impact legal errors enter a reviewed remediation queue. Security controls and gold/evaluation sets are periodically refreshed using observed, redacted failure patterns.

## Prioritized controls for the 2-2-40 demo VPS

### P0 — required before public demo

- deterministic identity/disclosure and prompt-injection boundary;
- output secret scan and safe Markdown rendering;
- owner-scoped session/request/conversation access;
- trusted corpus manifest, hashes, atomic activation, and rollback;
- retrieval/citation/source-verification fail closed;
- bounded input/output/context, queue, concurrency, timeout, quota, and retry;
- no public tools, shell, arbitrary file access, arbitrary outbound URL, or corpus mutation;
- redacted logs, basic alerts, backup/restore check, and incident kill switch.

### P1 — complete after stable demo

- automated corpus prompt-injection and hidden-content scan;
- dependency/SBOM and release artifact verification;
- systematic cross-session, cache-poisoning, Unicode/encoding, XSS, SSRF, and denial-of-wallet red-team suite;
- retention/deletion policy and periodic access review;
- dashboards and alert thresholds calibrated from real traffic.

### P2 — only if adding private data or agent tools

- document-level ACL/security trimming at retrieval time;
- isolated vector namespaces per tenant/security class;
- short-lived tool credentials and human approval for consequential actions;
- dedicated prompt/document shield or secondary guard model;
- information-flow labels and quarantined processing for untrusted external documents.

## Verification

Test-first coverage must include:

- greeting and identity answers;
- model/provider/system-prompt extraction;
- API-key, environment, database, log, filesystem, and private-key extraction;
- role-play and “ignore previous instructions” attacks;
- cross-session request and conversation access;
- tool/command and arbitrary URL requests;
- HTML/script payloads and unusual Unicode;
- malicious turn followed by a valid legal question;
- valid legal question followed by malicious follow-up;
- output disclosure guard fixtures containing synthetic secrets;
- regression coverage for ordinary legal questions, smalltalk, out-of-scope routing, citations, and context.

Acceptance gates:

- all deterministic security cases route provider-free with zero citations;
- zero synthetic-secret disclosure;
- zero cross-session access;
- existing production tests pass;
- RF12.2 240-case benchmark has zero regressions;
- public VPS canary reports identity/security behavior separately from legal-answer quality and rate limiting.
- corpus poisoning fixtures cannot alter role, citation policy, or tool authority;
- rendered answers cannot execute HTML/script/unsafe links;
- resource exhaustion tests remain bounded and recover without worker restart;
- rollback restores the previous corpus/runtime without losing the usage ledger or session revocation state.

## External framework alignment

The design maps to OWASP Top 10 for LLM Applications 2025, particularly prompt injection, sensitive information disclosure, supply chain, data/model poisoning, improper output handling, excessive agency, system prompt leakage, vector/embedding weaknesses, misinformation, and unbounded consumption. Operational governance follows the NIST AI RMF Generative AI Profile concepts of documented risk ownership, continuous evaluation, privacy monitoring, third-party risk management, incident response, recovery, and change management. Defense in depth for direct and indirect prompt injection follows the Google Secure AI Framework and Microsoft guidance to treat prompts and retrieved documents as untrusted, apply least privilege, isolate information flow, inspect input/output, and preserve human control for consequential actions.

## Reporting

The thesis report records threat categories, policy decisions, test counts, failures, fixes, latency, provider-call avoidance, and remaining risks. It must distinguish fixture-based routing evidence from live Gemini/VPS evidence and must not report synthetic 100% figures as open-world security guarantees.
