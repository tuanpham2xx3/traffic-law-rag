# Traffic RAG Frontend

P10.14 light-theme chat frontend for the Traffic RAG production slice.

## Project Directory

```text
frontend/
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

By default the app runs with local mock SSE data. Set
`VITE_TRAFFIC_RAG_API_BASE` to exercise the real FastAPI session and request
flow.

For the local production-like backend rehearsal, use:

```bash
npm run build
npm run preview -- --host 0.0.0.0 --port 4173
```

and open the app through your preview tunnel URL (for example `https://<preview-host>`):

```text
https://<your-preview-tunnel-domain>
```

Do not use direct `http://localhost:4173` for session/ask smoke, because the
backend intentionally accepts only the exact HTTPS frontend origin configured in
production-like mode.
