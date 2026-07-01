# CIT-01C — R2 Corpus Release and Sync

Status: implemented as documented runbook/tooling on 2026-07-01. Live R2 smoke
requires local `config/r2.test.env` credentials.

## Objective

Make the structured public legal corpus available to production backend hosts
through R2 release artifacts while keeping citation detail resolution local to
the backend.

## Existing tooling

```text
tools/ops/corpus_release.py
tools/ops/corpus_r2_sync.py
tools/ops/test_r2_backup.py
deploy/r2/README.md
traffic_rag/corpus_release.py
```

`tools/ops/corpus_r2_sync.py` is the CIT-01 public legal-corpus sync command:

1. load corpus-specific R2 env values;
2. validate the local release before upload;
3. upload immutable release objects to `laws/corpus/releases/<version>/`;
4. optionally update `laws/corpus/current/`;
5. download `laws/corpus/current/` into a staging directory;
6. validate checksums before the backend switches local runtime files.

`tools/ops/test_r2_backup.py` remains the broader existing R2 backup/restore
smoke:

1. load `config/r2.test.env`;
2. validate the local immutable release;
3. upload release files to R2;
4. upload manifest index object;
5. list R2 prefix;
6. download into `data/laws/restore-test/r2-smoke/`;
7. validate and warm the restored corpus.

## R2 layout

The CIT-01 corpus sync tool uses:

```text
laws/corpus/releases/<corpus-version>/corpus-manifest.json
laws/corpus/releases/<corpus-version>/corpus_v1_chunks.jsonl
laws/corpus/releases/<corpus-version>/corpus_v1_lookup.json
laws/corpus/releases/<corpus-version>/corpus_v1_bm25.json
laws/corpus/releases/<corpus-version>/corpus_v1_manifest.yaml
laws/corpus/releases/<corpus-version>/corpus_v1_stats.json

laws/corpus/current/corpus-manifest.json
laws/corpus/current/corpus_v1_chunks.jsonl
laws/corpus/current/corpus_v1_lookup.json
laws/corpus/current/corpus_v1_bm25.json
laws/corpus/current/corpus_v1_manifest.yaml
laws/corpus/current/corpus_v1_stats.json
```

`current/` is a convenience pointer for deploy sync. Immutable evidence should
still record the concrete `corpus_version` and `fingerprint`.

## Deployment behavior

- Build/validate immutable release locally.
- Upload immutable release to R2.
- Production host syncs/downloads a pinned release into a restore/staging dir.
- Backend validates `corpus-manifest.json` checksums before serving traffic.
- Citation resolver uses only local files after sync.
- Frontend never receives R2 credentials or direct R2 URLs.

## Commands

Validate current release:

```powershell
python -m tools.ops.corpus_release validate data/laws/runtime/corpus/current
```

Run upload/download/restore smoke with configured R2 credentials:

```powershell
python -m tools.ops.corpus_r2_sync --env-file config/r2.test.env upload-release `
  --release-dir data/laws/runtime/corpus/current `
  --update-current
```

Download current corpus into a staging directory:

```powershell
python -m tools.ops.corpus_r2_sync --env-file config/r2.test.env download-current `
  --target-dir data/laws/restore-test/cit-01-r2-current
```

Dry-run without network writes:

```powershell
python -m tools.ops.corpus_r2_sync `
  --env-file config/r2.test.env `
  --dry-run `
  upload-release `
  --release-dir data/laws/runtime/corpus/current `
  --update-current
```

## Completed checklist

- [x] Confirmed existing corpus release tooling can validate/warm runtime
  corpus releases.
- [x] Added CIT-01 corpus R2 sync tool for upload/download-current.
- [x] Confirmed dry-run emits safe object keys without secrets.
- [x] Confirmed R2 smoke tooling uploads release files and validates restore
  path before use.
- [x] Backend resolver validates manifest/checksums via `validate_release`.
- [x] Added campaign smoke coverage for resolving a known citation through the
  backend API.
- [x] Kept raw PDFs as audit/original source, not browser click path.

## Still requires live operator action

- [ ] Run `python -m tools.ops.corpus_r2_sync --env-file config/r2.test.env
  upload-release --release-dir data/laws/runtime/corpus/current
  --update-current` against the real R2 bucket after credentials are present on
  the machine.
- [ ] Run `python -m tools.ops.corpus_r2_sync --env-file config/r2.test.env
  download-current --target-dir data/laws/restore-test/cit-01-r2-current` and
  validate the downloaded fingerprint.
- [ ] Record the resulting bucket, corpus version, file count, and restored
  fingerprint in Phase 10 promotion evidence.

## Safety rules

- R2 stays backend-only.
- FE calls BE citation endpoint only.
- Never upload `.env`, Gemini keys, Cloudflare tunnel credentials, Telegram
  credentials, raw user queries, prompts, provider payloads, or logs with
  secrets.
- Keep current and previous runtime corpus release locally for rollback.
