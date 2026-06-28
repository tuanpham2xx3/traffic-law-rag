# Traffic RAG Frontend

P10.14 light-theme chat frontend for the Traffic RAG production slice.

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
