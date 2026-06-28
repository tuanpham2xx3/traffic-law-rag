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
runtime/<release-id>/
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

Upload with an S3-compatible client such as `aws`:

```powershell
aws s3 sync data/laws/runtime/corpus/releases/corpus-v1-local-20260628 `
  s3://traffic-rag-private/runtime/corpus-v1-local-20260628/ `
  --endpoint-url $env:R2_ENDPOINT_URL
```

Also upload the manifest to the manifest index:

```powershell
aws s3 cp data/laws/runtime/corpus/releases/corpus-v1-local-20260628/corpus-manifest.json `
  s3://traffic-rag-private/manifests/corpus-v1-local-20260628.corpus-manifest.json `
  --endpoint-url $env:R2_ENDPOINT_URL
```

## Restore Verification

Download to a temporary directory and validate checksums before switching:

```powershell
aws s3 sync s3://traffic-rag-private/runtime/corpus-v1-local-20260628/ `
  data/laws/restore-test/corpus-v1-local-20260628/ `
  --endpoint-url $env:R2_ENDPOINT_URL

python -m tools.ops.corpus_release validate data/laws/restore-test/corpus-v1-local-20260628
python -m tools.ops.corpus_release warm data/laws/restore-test/corpus-v1-local-20260628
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
