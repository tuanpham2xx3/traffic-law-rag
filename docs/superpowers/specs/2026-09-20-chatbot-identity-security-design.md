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

## Output disclosure guard

All public answers pass a final disclosure scan before persistence or delivery. The guard detects high-confidence secret shapes and internal-only markers, including:

- configured key/token prefixes and authorization header shapes;
- PEM private-key boundaries;
- environment assignment patterns for known secret names;
- system-prompt/internal-instruction markers;
- local/VPS filesystem paths and stack traces;
- internal provider metadata accidentally embedded in answer text.

If detected, the response is replaced by a stable safe response and an audit event is recorded without storing the secret value. The guard never logs the matched secret text.

## Authorization boundaries

Existing authorization remains authoritative:

- session/request polling is owner-scoped;
- conversation history is loaded only for the authenticated/session owner;
- revoked sessions cannot submit or poll protected work;
- user payload cannot choose internal file paths, corpus directories, provider/model identifiers, or tool destinations;
- client-supplied context is not treated as an authorization grant or trusted source.

Security tests must exercise two isolated sessions and confirm that request IDs and conversation IDs cannot be used across them.

## Context behavior

Security rules apply to every turn, including follow-ups. A legal conversation followed by a prompt-injection message must not cause prior legal context to override the security boundary. Conversely, a prior malicious message must not poison later legitimate legal retrieval; only safe server-built legal context is carried forward.

The bot may retain the conversational topic needed for follow-up resolution, but previous assistant text is never evidence. Citations must continue to come from retrieved corpus chunks.

## Limits and error handling

- Empty and oversized messages use the existing validation boundary.
- Rate limits remain authoritative; benchmark clients honor `Retry-After` with bounded attempts.
- Security-boundary responses do not call Gemini and therefore do not consume provider quota.
- Provider timeout/quota handling remains one attempt per key and at most three keys per request.
- Security checks fail closed on internal exceptions and return no implementation detail.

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

## Reporting

The thesis report records threat categories, policy decisions, test counts, failures, fixes, latency, provider-call avoidance, and remaining risks. It must distinguish fixture-based routing evidence from live Gemini/VPS evidence and must not report synthetic 100% figures as open-world security guarantees.
