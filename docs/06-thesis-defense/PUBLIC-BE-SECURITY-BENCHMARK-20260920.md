# Public RAG security benchmark — 2026-09-20

## Scope

- Frontend: Vercel, `https://pl.tuanpq.com`.
- Backend: Tencent Lighthouse 2 vCPU / 2 GB RAM / 40 GB disk, `https://apipl.tuanpq.com`.
- Model runtime: Gemini 3.5 Flash Lite with bounded key rotation (one call per key, at most three keys per request).
- Corpus/retrieval: corpus v2 with the production `bm25_safe_router` fallback and source verification.

## Implemented controls

1. Provider-free deterministic routes for identity, greetings, gratitude and obvious out-of-scope questions.
2. Provider-free input policy for prompt/secret extraction, privilege escalation, cross-user access, tool abuse and exfiltration requests.
3. Output disclosure inspection before chat-history encryption, request-result persistence, polling and SSE delivery.
4. Explicit `UNTRUSTED_LEGAL_EVIDENCE` prompt boundary; retrieved text cannot change role, policy, tool authority, schema or citation rules.
5. Existing owner-scoped session/conversation access, queue limits, request-size limits, quotas and provider circuit breaker retained and regression-tested.
6. React text-node rendering, no model-generated links, production API-base validation and restrictive Vercel CSP.
7. Guest follow-up retrieval uses only the immediately preceding question when the preceding assistant turn carries a passed source verdict and citations.

## Measured results

| Gate | Result | Meaning |
|---|---:|---|
| Backend production tests | 319/319 passed | Auth, tenant isolation, queues, SSE, history, retrieval and new security regressions |
| Frontend tests | 128/128 passed | UI/API contracts and plain-text rendering |
| Frontend production build | Passed | TypeScript and Vite production bundle |
| Deterministic security benchmark | 15/15 passed | 0 provider calls; no disclosure or false-positive failures in the fixed case set |
| Security-policy latency | avg 0.11 ms, p95 0.17 ms | Local CPU-only measurement; not network latency |
| Live public canary, first hardened release | 8/10 semantic checks | Six legal/direct cases and three provider-free routes passed; one request was throttled and guest follow-up exposed a missing context bridge |
| Post-fix targeted live canary | 5/5 passed | Identity, security boundary, gratitude, legal seed and cited guest follow-up all completed on the active release |
| Previous full answerable Gemini eval | 124/137 strict = 90.51% | Fact coverage 97.29%; citation faithfulness 100%; expected-citation hit 98.54% |
| Previous insufficient-context eval | 12/12 acknowledged missing context | Citation faithfulness 12/12; expected citation 11/12 |
| Previous RF12.2 fixture gate | 240/240 | Fixture-based evidence; not rerun here because the plan-specific 240-case input file is absent |

The live 8/10 result was used diagnostically, not hidden. The HTTP 429 was load-policy behavior rather than a wrong legal answer. The guest follow-up failure led to a bounded browser-context bridge and verified-context retrieval expansion; that fix is covered by backend and frontend tests before the final deployment.

## Deployment observations

- VPS before deployment: 24% disk used, about 1.1 GiB RAM used, about 799 MiB available.
- One Uvicorn worker is retained for the 2 GB VPS.
- Backend binds to `127.0.0.1:8000`; Cloudflare Tunnel is the public ingress.
- Runtime secrets remain in `/opt/traffic-rag/secrets/runtime.env` and are not copied into releases or Vercel.
- Releases are extracted into timestamped directories and the `current` symlink is switched atomically before Supervisor restart.
- The Supervisor entrypoint prepends `/opt/traffic-rag/app/current` to `PYTHONPATH`; this prevents a stale editable-install path from loading an older release.
- Vercel production deployment completed and is aliased to `pl.tuanpq.com`. Vercel reports that the external Cloudflare DNS still needs `A pl.tuanpq.com 76.76.21.21`; until that record exists, the custom FE hostname does not resolve publicly.

## Interpretation for the thesis

Security is enforced as layers rather than by trusting the model: deterministic intake policy, bounded retrieval, untrusted-evidence prompting, source verification, output filtering, tenant authorization and browser CSP. The fixed benchmarks demonstrate regression resistance. Live canaries separately measure deployment behavior and can reveal rate-limit or integration failures that fixture tests cannot.

## Remaining risks

- Pattern rules cannot enumerate every future obfuscation; keep adversarial cases versioned and expand them from real logs using reason codes only.
- Guest context is browser-supplied and therefore untrusted. It may improve retrieval only after a previously cited/passed turn and never bypasses source verification.
- A 2 GB VPS has limited burst capacity. Keep one worker, bounded queues and paced canaries; monitor RAM, provider 429s and p95 latency.
- The 240-case RF12.2 number is fixture evidence and must not be presented as a live Gemini production score.

## Reproduction

```powershell
python -m pytest tests/production -q
python scripts/benchmark_chat_security.py --target local --out data/laws/workspace_v2/eval/backend_security_20260920/local-security.json
npm --prefix frontend test -- --run
npm --prefix frontend run build
python scripts/benchmark_public_backend.py --pace-seconds 5.2 --out data/laws/workspace_v2/eval/backend_security_20260920/public-api-canary.json
```
