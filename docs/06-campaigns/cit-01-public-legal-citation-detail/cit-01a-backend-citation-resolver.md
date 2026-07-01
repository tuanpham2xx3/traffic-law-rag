# CIT-01A — Backend Citation Resolver and API

Status: implemented and target-tested on 2026-07-01.

## Objective

Resolve backend-provided citation IDs into safe public legal-source details from
the deployed local corpus cache.

## Inputs

```text
data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl
data/laws/runtime/corpus/current/corpus_v1_lookup.json
data/laws/runtime/corpus/current/corpus-manifest.json
```

## Implemented files

```text
traffic_rag/runtime/citations.py
traffic_rag/api/app.py
tests/production/test_cit01_citation_resolver.py
tests/production/test_citation_api.py
```

## API contract

### Single citation

```http
GET /v1/citations/{citation_id}
```

Responses:

- `200` with `CitationDetail`;
- `400` for malformed ID;
- `404` for unknown ID;
- `503` when the local corpus release fails validation.

### Batch resolve

```http
POST /v1/citations/resolve
Content-Type: application/json

{
  "citation_ids": ["chunk-id-1", "chunk-id-2"]
}
```

Response shape:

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
      "corpus_fingerprint": "...",
      "verifier_status": "passed",
      "verified": true
    }
  ],
  "missing": [],
  "corpus_version": "corpus-v1-local-20260628"
}
```

Batch endpoint preserves input order for resolved citations and lists unknown
but well-formed IDs in `missing`.

## Completed checklist

- [x] Added `CitationDetail` dataclass.
- [x] Added safe ID validator:
  - max length;
  - no slash/backslash;
  - no `..`;
  - no control characters;
  - only existing corpus-safe ID characters.
- [x] Load and cache corpus chunks lazily after local release validation.
- [x] Build `provision` from `article_path`: chapter, section, article,
  clause, point, appendix/table.
- [x] Include `official_symbol`, `title`, `doc_id`, `text`, `content_hash`,
  `heading_chain`, `corpus_version`, and `corpus_fingerprint`.
- [x] Strip/omit `source_md`, local filesystem paths, raw PDF local paths,
  internal runtime config, and R2 credential/signing data.
- [x] Added API routes to `traffic_rag/api/app.py`.
- [x] Kept citation detail unauthenticated at app level, behind normal API host
  routing and body-size controls.

## Tests

Command:

```powershell
py -3 -m pytest -q tests/production/test_citation_api.py
```

Covered:

- [x] Known ID resolves to expected document/provision/text.
- [x] Batch returns `missing` for unknown but valid IDs.
- [x] Malformed path-like ID is rejected.
- [x] Response does not contain `source_md`, `data/laws`, or local preprocessed
  paths.
- [x] Resolver fails closed through release checksum validation before loading.
