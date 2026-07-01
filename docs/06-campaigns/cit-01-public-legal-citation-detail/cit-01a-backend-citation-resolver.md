# CIT-01A — Backend Citation Resolver and API

## Objective

Resolve backend-provided citation IDs into safe public legal-source details from
the deployed local corpus cache.

## Inputs

```text
data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl
data/laws/runtime/corpus/current/corpus_v1_lookup.json
data/laws/runtime/corpus/current/corpus-manifest.json
```

## API contract

### Single citation

```http
GET /v1/citations/{citation_id}
```

Responses:

- `200` with `CitationDetail`;
- `400` for malformed ID;
- `404` for unknown ID.

### Batch resolve

```http
POST /v1/citations/resolve
Content-Type: application/json

{
  "citation_ids": ["chunk-id-1", "chunk-id-2"]
}
```

Response:

```json
{
  "citations": [
    {
      "id": "chunk-id-1",
      "doc_id": "LAW-TTATGTDB-2024",
      "title": "...",
      "official_symbol": "36/2024/QH15",
      "provision": "Điều 6 khoản 5 điểm d",
      "article_path": {},
      "heading_chain": [],
      "text": "Nguyên văn...",
      "effective_date": "2025-01-01",
      "content_hash": "sha256:...",
      "corpus_version": "corpus-v1-local-20260628",
      "verifier_status": "passed"
    }
  ],
  "missing": []
}
```

Batch endpoint should preserve input order for resolved citations and list
unknown but well-formed IDs in `missing`.

## Implementation checklist

- [ ] Add `CitationDetail` dataclass/model.
- [ ] Add safe ID validator:
  - max length;
  - no slash/backslash;
  - no `..`;
  - no control characters;
  - allow existing corpus ID characters.
- [ ] Load and cache corpus chunks lazily at app startup/runtime creation.
- [ ] Build `provision` from `article_path`:
  - article;
  - clause;
  - point;
  - appendix/table when present.
- [ ] Include `official_symbol`, `title`, `doc_id`, `text`,
  `content_hash`, `heading_chain`.
- [ ] Add effective metadata from chunk validity/corpus metadata when available.
- [ ] Strip/omit:
  - `source_md`;
  - local filesystem paths;
  - raw PDF local path;
  - internal runtime config;
  - R2 credentials or object signing data.
- [ ] Add API routes to `traffic_rag/api/app.py`.
- [ ] Ensure endpoints are safe for public-law content but still rate-limited
  through normal public API controls if available.
- [ ] Do not require user auth merely to read public citation details, unless
  the app's general public API gate/session policy requires it.

## Tests

- [ ] Known ID resolves to expected document/provision/text.
- [ ] Batch preserves order.
- [ ] Unknown ID returns `missing` in batch and `404` in single endpoint.
- [ ] Malformed ID returns `400`.
- [ ] Response does not contain `source_md`, `data/laws`, Windows paths, or R2
  secret-like keys.
- [ ] Resolver fails closed if corpus manifest/checksum is invalid.
- [ ] No network calls are made during resolution.
