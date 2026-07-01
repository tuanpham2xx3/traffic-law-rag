# Corpus R2 Backup Runbook

P10.16 uses Cloudflare R2 as the canonical private backup for immutable corpus
releases. R2 is never queried during a user request.

## Bucket

Recommended private bucket:

```text
traffic-rag-private
```

Recommended layout:

```text
sources/raw/<source-version>/
corpus/preprocessed/<corpus-version>/
laws/corpus/releases/<corpus-version>/
laws/corpus/current/
eval/<campaign-id>/
vectors/<embedding-version>/
manifests/
```

## Local Env

Copy the example and fill real values locally:

```powershell
Copy-Item config/r2.test.env.example config/r2.test.env
```

`config/r2.test.env` is ignored by git.

Load it before running `aws` commands:

```powershell
Get-Content config/r2.test.env | Where-Object { $_ -and -not $_.StartsWith("#") } | ForEach-Object {
  $name, $value = $_ -split "=", 2
  Set-Item -Path "Env:$name" -Value $value
}
```

## Upload Runtime Corpus Release

After building and validating a local release:

```powershell
python -m tools.ops.corpus_release validate data/laws/runtime/corpus/releases/corpus-v1-local-20260628
```

Preferred CIT-01 upload command:

```powershell
python -m tools.ops.corpus_r2_sync --env-file config/r2.test.env upload-release `
  --release-dir data/laws/runtime/corpus/releases/corpus-v1-local-20260628 `
  --update-current
```

Dry-run the object layout without network writes:

```powershell
python -m tools.ops.corpus_r2_sync --env-file config/r2.test.env --dry-run upload-release `
  --release-dir data/laws/runtime/corpus/releases/corpus-v1-local-20260628 `
  --update-current
```

## Restore Verification

Download to a temporary directory and validate checksums before switching:

```powershell
python -m tools.ops.corpus_r2_sync --env-file config/r2.test.env download-current `
  --target-dir data/laws/restore-test/cit-01-r2-current

python -m tools.ops.corpus_release validate data/laws/restore-test/cit-01-r2-current
python -m tools.ops.corpus_release warm data/laws/restore-test/cit-01-r2-current
```

Only after validation and warm-up may the deployment switch `corpus/current`.

## One-command Smoke

After `config/r2.test.env` is filled, run:

```powershell
python -m tools.ops.test_r2_backup --env-file config/r2.test.env
```

The smoke uploads the immutable runtime corpus release, uploads the manifest
index object, lists the R2 prefix, downloads the release into
`data/laws/restore-test/r2-smoke/`, and validates/warms the restored corpus.

## Safety Rules

- Never upload `.env`, Gemini keys, Cloudflare tunnel credentials, Telegram
  credentials, raw user queries, prompts, provider payloads, or logs with
  secrets.
- Keep R2 private.
- Use bucket-scoped credentials.
- Retain current and previous runtime corpus release locally for fast rollback.
- Keep an additional external copy of authoritative legal PDFs outside VPS and
  outside R2.
