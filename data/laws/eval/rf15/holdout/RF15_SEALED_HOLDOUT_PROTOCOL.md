# RF15 sealed holdout protocol

Protocol version: `rf15-sealed-holdout-v1`

Pre-registered: 2026-07-29

Status: `PROTOCOL_FROZEN_CONTENT_UNOPENED`

## Purpose

This protocol evaluates one frozen RF15 release tuple without exposing holdout
queries or reviewer-only legal oracles to implementers before the official run.
It is a release gate, not a tuning set.

## Ownership and separation

- A legal reviewer owns query selection, applicability decisions and answer
  oracles.
- A release owner seals the package hash and authorizes exactly one official
  run for a named release tuple.
- Implementers may see this protocol, aggregate counts and the final redacted
  decision. They must not receive holdout query/oracle contents before the run.
- The package must contain at least 100 unique case IDs.

No approval is inferred from a fixture author name, a benchmark result, or this
protocol being committed.

## Split policy

- Split by `template_family` and `split_group`, never by random paraphrase row.
- No holdout family/group may appear in the RF15 dev-300 fixture, prompt
  examples, profile tuning examples or regression cases for the same candidate.
- Include every eligible reviewed action family in proportion sufficient to
  produce at least five evaluated cases per included family.
- Include answer, clarify, not-applicable and unsupported-scope dispositions.
- Include single-leaf, multi-leaf, shared-axis, wrong-profile negative,
  cross-action negative, validity-bound and pending-leaf-resume cases.
- Reviewer records source document/chunk IDs for applicable answer cases.

## Frozen release tuple

Before package access, the release owner records:

- Git commit and `dirty=false`;
- runtime and prompt versions;
- model/config fingerprint;
- corpus release ID, content-tree SHA-256 and runtime manifest fingerprint;
- profile registry SHA-256;
- dev fixture, reviewed contract and promotion manifest SHA-256;
- holdout encrypted-package SHA-256 and case count.

Any change to code, prompt, model config, corpus, profile registry, fixture or
contract creates a new candidate. A failed candidate cannot reuse this holdout.

## One-shot execution rule

- Run deterministic preflight first without opening the holdout.
- Open and execute the official holdout exactly once for the frozen tuple.
- Infrastructure failure before any case result is recorded may be retried only
  with a release-owner incident record proving no oracle/result was exposed.
- Any semantic, provenance, policy or SLO failure rejects the candidate.
- A rejected result becomes a sanitized dev regression only after the candidate
  is closed; the next promotion needs an independent sealed holdout.
- Do not tune prompt, profile, router, verifier or runtime from partial official
  results and rerun against the same package.

## Metrics and hard gates

The official decision requires:

- at least 100 completed, unique IDs; no missing or duplicate ID;
- 100% execution-contract assertions pass;
- citation-profile mismatch = 0;
- cross-action/cross-vehicle citation leakage = 0;
- failed leaf borrowing citation = 0;
- policy-only retrieval call = 0;
- policy-only provider call = 0;
- policy-only citation = 0;
- unexpected `source_verification_failed` = 0;
- provider/infrastructure error = 0;
- trace/schema/redaction failure = 0;
- p95 end-to-end <= 5 seconds;
- p99 end-to-end <= 10 seconds.

The report must expose denominators separately for `eligible_total`,
`candidate_assigned`, `candidate_executed`, `candidate_served`,
`control_served`, `shadow_compared` and each disposition. Synthetic traffic
never counts as public canary traffic.

## Allowed output

The committed redacted decision may contain release fingerprints, aggregate
counts, latency percentiles, reason-code counts and pass/fail status. It must
not contain raw queries, prompts, answers, IP/cookie/session identifiers,
provider responses, API keys or reviewer-only oracle text.

Required sign-off fields remain empty until performed by the responsible
humans:

- legal reviewer ID and review reference;
- release owner ID and approval timestamp;
- official runner ID;
- encrypted package SHA-256;
- exact release tuple;
- final decision.

