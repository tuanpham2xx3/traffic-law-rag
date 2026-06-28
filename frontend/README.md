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
