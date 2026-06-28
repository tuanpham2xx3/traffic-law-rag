# Traffic-RAG Production Deployment Architecture

Date: 2026-06-28

Status: `selected`

## 1. Runtime overview

The product has three logical layers but only two long-running processes.

```text
User browser
    |
    v
Cloudflare DNS / TLS / WAF / Turnstile / Access
    |
    v
cloudflared --protocol http2                 process 1
    |
    v
FastAPI + Uvicorn on 127.0.0.1:8000         process 2
    |                |                |
    |                |                +-- operations API
    |                +-- public/API routes
    +-- static frontend files
    |
    +-- load local read-only corpus/index
    +-- read/write local SQLite runtime state
    +-- call Gemini API over HTTPS
    +-- send Telegram alerts over HTTPS
```

Supervisor, launched by the Daytona entrypoint, owns the two long-running
processes: `cloudflared` and Uvicorn.

## 2. Logical components

### Frontend web

Technology:

```text
React + Vite + TypeScript
assistant-ui primitives
Tailwind + shadcn/ui + Lucide
```

Production form:

- compiled static HTML, CSS, and JavaScript;
- no Node.js server in production;
- no Gemini/API secrets in browser code;
- served by FastAPI from the active application release;
- browser history stored in IndexedDB.

Hostname:

```text
https://hoidapgiaothong.pqt69.site
```

The frontend calls the API hostname after Turnstile/session establishment.

### Backend/API

Technology:

```text
FastAPI + Uvicorn
Python 3.11 virtualenv
one worker
async queue and quota limiter
SQLite WAL
```

Responsibilities:

- serve frontend static files;
- validate Turnstile, sessions, CSRF, CORS, and Cloudflare Access JWTs;
- expose public, API, health, and operations endpoints;
- accept chat context and manage the bounded generation queue;
- retrieve chunks from the local corpus;
- call Gemini through the rotating key pool;
- verify sources/citations and fail closed;
- stream safe progress/final events through SSE;
- maintain quota counters, cache metadata, safe audit events, and alerts.

Hostnames:

```text
https://apihoidapgiaothong.pqt69.site
https://opshoidapgiaothong.pqt69.site
```

Both hostnames may route through the same tunnel to the same FastAPI process.
FastAPI must validate `Host` and permit only the routes assigned to that
hostname. The operations hostname additionally requires Cloudflare Access.

### Corpus/RAG data

The corpus is not an API, database server, container, or running process.

It is a versioned local directory containing:

```text
chunks JSONL
BM25 index
lookup metadata
source/provenance manifest
schema and corpus versions
checksums/fingerprints
```

FastAPI loads this directory directly at startup from:

```text
/home/daytona/traffic-rag/corpus/current/
```

The current corpus is approximately 22 MiB. Local read-only access is simpler
and faster than PostgreSQL, pgvector, or object-storage calls per question.

Cloudflare R2 stores canonical corpus release bundles and backups. It is not
queried during a user request.

## 3. Host filesystem

```text
/home/daytona/traffic-rag/
  app/
    releases/<git-sha>/
      backend/
      frontend-dist/
      release-manifest.json
    current -> releases/<git-sha>/
  corpus/
    releases/<corpus-version>/
      corpus_v1_chunks.jsonl
      corpus_v1_bm25.json
      corpus_v1_lookup.json
      corpus-manifest.json
    current -> releases/<corpus-version>/
  state/
    runtime.sqlite3
  secrets/
    production.env
  logs/
  supervisor/
    supervisord.conf
```

Only `app/current` and `corpus/current` are active. Keep one previous
application release and one previous corpus release for rollback.

## 4. Build and deployment flow

### Application release

```text
manual release on the development machine
  -> run backend and frontend tests
  -> build React/Vite frontend
  -> create release artifact with Python source + frontend dist + manifest
  -> secret/forbidden-file scan
  -> owner-controlled upload to Daytona
  -> create/update Python virtualenv dependencies
  -> verify manifest and smoke test
  -> atomically switch app/current
  -> graceful Uvicorn restart
  -> post-deploy health check
```

CI/CD is deferred. Node/npm is used while building the manual release, not by
the running production service.

### Corpus release

```text
law/source update campaign
  -> ingest/chunk/index/evaluation gates
  -> build immutable corpus bundle
  -> upload bundle + checksums to private R2
  -> download into a temporary Daytona directory
  -> verify checksums, provenance, schema, and compatibility
  -> rename into corpus/releases/<version>
  -> warm retrieval and source checks
  -> atomically switch corpus/current
  -> invalidate corpus-dependent caches
  -> post-switch smoke test
```

Backend and corpus releases are independent. A corpus update does not require a
new frontend/backend build when its schema remains compatible.

## 5. Failure and rollback

```text
Frontend/backend defect:
  switch app/current to previous release and restart Uvicorn

Corpus/source defect:
  switch corpus/current to previous bundle, invalidate cache, restart/warm

Gemini/provider exhaustion:
  rotate healthy project key; queue or controlled 503 when none remain

Tunnel failure:
  Supervisor restarts cloudflared; Telegram/external uptime alert

Overload:
  bounded queue, 429 Retry-After, never an unbounded backlog
```

The rollback retriever remains `bm25_safe_router`. No rollback operation
depends on GitHub, R2, npm, or a fresh package download because the previous
application and corpus releases remain local.
