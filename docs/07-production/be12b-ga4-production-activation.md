# BE-12B GA4 production activation checklist

Status 2026-06-30: BE-12B is implemented locally and remains disabled by
default. This checklist is the production-only activation gate for the optional
GA4 sink.

## Scope

BE-12B GA4 is a secondary, sanitized product-analytics sink only. Supabase
remains authoritative for usage and feedback reporting. If GA4 is disabled,
blocked, or misconfigured, chat, history, ask, and feedback must keep working.

## Required production inputs

Configure these as frontend build/deploy variables only:

```text
VITE_GA4_ENABLED=true
VITE_GA4_MEASUREMENT_ID=G-...
```

Do not put backend secrets, Supabase service keys, JWTs, provider keys, or R2
credentials into the frontend build environment.

## Local release gate before deployment

Run from `frontend/`:

```bash
npm test -- --run
npm run lint
npm run build
```

Required evidence:

- `frontend/src/lib/analytics.test.ts` passes.
- The build does not require GA4 env by default.
- `frontend/dist` does not contain provider keys, backend secrets, JWTs, or raw
  test prompts.

Optional browser smoke against a local or deployed frontend bundle:

```bash
npm run test:e2e:analytics
```

For a local activation rehearsal, start the frontend with the public GA4 build
variables first:

```bash
VITE_GA4_ENABLED=true VITE_GA4_MEASUREMENT_ID=G-... npm run dev -- --host 127.0.0.1
E2E_BASE_URL=http://127.0.0.1:5173/ npm run test:e2e:analytics
```

On Windows PowerShell:

```powershell
$env:VITE_GA4_ENABLED='true'
$env:VITE_GA4_MEASUREMENT_ID='G-...'
npm run dev -- --host 127.0.0.1
```

Then, in another shell:

```powershell
$env:E2E_BASE_URL='http://127.0.0.1:5173/'
npm run test:e2e:analytics
```

## Deployment activation steps

1. Keep the current production build with GA4 disabled as the rollback target.
2. Set `VITE_GA4_ENABLED=true` and the real `VITE_GA4_MEASUREMENT_ID` in the
   frontend build/deploy layer.
3. Rebuild and deploy the frontend bundle.
4. Open a clean browser profile or incognito window.
5. Confirm no GA4 script loads before consent:
   - no `https://www.googletagmanager.com/gtag/js?id=...` request;
   - no `script[data-traffic-rag-ga4="true"]` element.
6. Choose opt-out and confirm:
   - no GA4 script is added;
   - a mock or real chat question still completes;
   - feedback remains usable when the backend returns an assistant message ID.
7. Clear browser storage or use a second clean profile.
8. Choose opt-in and confirm:
   - exactly one GA4 script loads for the configured `G-...` ID;
   - `chat_started`, `question_submitted`, `answer_completed`, and
     post-success feedback events can be observed in GA4 debug/realtime tooling
     or browser instrumentation;
   - event payloads contain only allowlisted fields.
9. Block `googletagmanager.com` in the browser/devtools/network layer and
   confirm chat and feedback still work without retrying richer analytics
   payloads.

## Browser console probes

These probes are safe because they inspect only public browser state.

Before consent or after opt-out:

```js
document.querySelectorAll('script[data-traffic-rag-ga4="true"]').length
```

Expected: `0`.

After opt-in:

```js
Array.from(document.querySelectorAll('script[data-traffic-rag-ga4="true"]'))
  .map((script) => script.src)
```

Expected: one `https://www.googletagmanager.com/gtag/js?id=G-...` URL for the
configured measurement ID.

Optional payload inspection during smoke:

```js
window.dataLayer
```

Expected: only BE-12B events and allowlisted parameters. It must not contain
chat text, feedback comments, citations, JWTs, user IDs, request IDs, message
IDs, conversation IDs, provider keys, or raw model labels.

## Pass/fail criteria

Pass only if all of the following are true:

- GA4 is absent before consent and after opt-out.
- GA4 loads only after opt-in.
- GA4 payloads contain no content, direct identifiers, internal identifiers, or
  secrets.
- `/v1/feedback` remains the authoritative write. GA4 feedback events are
  emitted only after backend success.
- Chat, history, ask, and feedback continue working when GA4 is blocked.

## Rollback

Rebuild/redeploy with either:

```text
VITE_GA4_ENABLED=false
```

or no `VITE_GA4_*` variables.

No database rollback is required because GA4 is not authoritative state.
