# CIT-01 — Public Legal Citation Detail

Status: implemented locally; R2 live sync command documented.

Owner: backend + frontend + corpus/release.

Goal: when a user clicks a verified citation, the UI shows the exact public
legal source used by the answer: document title, official symbol, article,
clause, point, effective metadata, and the full cited legal text.

## Architecture decision

Use this flow:

```text
R2 public/source corpus release
        ↓ sync/deploy
Backend local corpus index/cache
        ↓ citation detail API
Frontend source panel/drawer
```

Do not use this flow:

```text
Frontend → public law website / R2 / raw PDF
```

The browser treats citation IDs as opaque. It asks the backend to resolve them.
The backend resolves only against the currently deployed, verified corpus.

## Source of truth

Use the runtime corpus files:

```text
data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl
data/laws/runtime/corpus/current/corpus_v1_lookup.json
data/laws/runtime/corpus/current/corpus-manifest.json
```

The source PDF files remain useful for audit/original-source review:

```text
data/laws/raw/
```

They are not the primary click-target source because PDF navigation to exact
article/clause/point is less reliable than the structured chunk metadata.

## Scope

In scope:

- backend citation resolver for `chunk_id`;
- backend API for one or many citation IDs;
- frontend source-panel detail fetch and rendering;
- R2 corpus release/sync documentation;
- tests for safe resolution, unknown IDs, and no local-path leakage.

Out of scope for CIT-01 MVP:

- browser direct calls to R2;
- live web scraping at click time;
- legal corpus expansion beyond the current corpus release;
- changing answer generation policy;
- autonomous source browsing;
- storing citation text in Supabase user-history rows.

## Deliverables

1. `traffic_rag/runtime/citations.py`
   - loads `corpus_v1_chunks.jsonl`;
   - builds `chunk_id -> CitationDetail`;
   - validates IDs;
   - strips local-only fields such as `source_md`;
   - exposes batch resolution.
2. API endpoints:
   - `GET /v1/citations/{citation_id}`;
   - `POST /v1/citations/resolve`.
3. Frontend API helper:
   - `resolveCitations(citationIds: string[])`.
4. Frontend SourcePanel upgrade:
   - full legal text;
   - article/clause/point label;
   - official symbol;
   - effective metadata;
   - corpus version/content hash.
5. R2 corpus release/sync runbook update:
   `tools/ops/corpus_r2_sync.py`.
6. Backend and frontend tests.

## Definition of Done

- A verified answer with citation IDs shows clickable citation markers.
- Clicking a citation opens source detail with public legal text from the
  deployed corpus.
- Unknown/malformed citation IDs fail closed.
- Frontend never calls R2 or public legal websites for citation detail.
- Citation detail responses do not expose local paths, private bucket keys,
  secrets, provider payloads, JWT data, or user identifiers.
- Source detail remains stable after answer history reload.
- Tests pass:
- backend citation resolver/API tests;
- frontend API/SourcePanel tests;
- R2 corpus layout dry-run tests;
- targeted production CIT tests remain green.

## Campaign slices

- [CIT-01A](./cit-01a-backend-citation-resolver.md) — backend resolver and API.
- [CIT-01B](./cit-01b-frontend-source-panel.md) — frontend source panel
  integration.
- [CIT-01C](./cit-01c-r2-corpus-release-sync.md) — R2 corpus release/sync and
  production smoke.
