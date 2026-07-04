# Traffic RAG Frontend

P10.14 light-theme chat frontend for the Traffic RAG production slice.

## Project Location

```text
C:\PROJECT\GP\frontend
```

## Handoff Docs

- [Frontend requirements](docs/frontend-requirements.md)
- [Backend integration contract](docs/backend-contract.md)
- [UI/UX acceptance checklist](docs/ui-ux-checklist.md)

## Scripts

```bash
npm run dev
npm run lint
npm run test
npm run build
```

By default the app runs with local mock SSE data. Set `VITE_TRAFFIC_RAG_API_BASE`
and `VITE_TURNSTILE_SITE_KEY` to exercise the real FastAPI session and request
flow.

For the local production-like backend rehearsal, use:

```bash
npm run build
npm run preview -- --host 0.0.0.0 --port 4173
```

and open the app through Cloudflare Tunnel at:

```text
https://local-hoidapgiaothong.pqt69.site
```

Do not use direct `http://localhost:4173` for session/ask smoke, because the
backend intentionally accepts only the exact HTTPS frontend origin configured in
production-like mode.
