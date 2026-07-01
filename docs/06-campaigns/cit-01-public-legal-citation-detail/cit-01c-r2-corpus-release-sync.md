# CIT-01C — R2 Corpus Release and Sync

## Objective

Make the structured public legal corpus available to production backend hosts
through R2 release artifacts while keeping citation detail resolution local to
the backend.

## R2 layout

Recommended object layout:

```text
laws/corpus/current/corpus-manifest.json
laws/corpus/current/corpus_v1_chunks.jsonl
laws/corpus/current/corpus_v1_lookup.json
laws/corpus/current/corpus_v1_bm25.json
laws/corpus/current/corpus_v1_manifest.yaml
laws/corpus/current/corpus_v1_stats.json

laws/corpus/releases/<corpus-version>/...
```

## Deployment behavior

- Backend deploy/preflight syncs `laws/corpus/current/` to:

```text
data/laws/runtime/corpus/current/
```

- Backend validates `corpus-manifest.json` checksums before serving traffic.
- Citation resolver uses only local files after sync.
- Frontend never receives R2 credentials or direct R2 URLs.

## Implementation checklist

- [ ] Confirm existing `tools/ops/corpus_release.py` can package the current
  runtime corpus release.
- [ ] Document upload command for public/source corpus release.
- [ ] Document restore/sync command for production host.
- [ ] Add/confirm checksum validation in backend preflight.
- [ ] Add campaign smoke:
  - resolve a known citation from current corpus;
  - verify provision/text is returned;
  - verify source panel renders it.
- [ ] Keep raw PDFs as audit/original source, not the browser click path.

## Operational notes

The legal text is public, but release integrity still matters. The backend must
pin a corpus version/fingerprint so old answers can be audited against the
source release that produced them.
