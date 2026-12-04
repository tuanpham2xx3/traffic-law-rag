# Traffic-law thesis demo

This is a limited demo, not full legal acceptance. Backend source comes from
the preserved live v83 retention/PDF-map archive. Frontend source comes from
the current GP workspace. These are different source origins; the manifest
records the archive hash and every exported file hash.

Read `reports/FINAL_HANDOFF.md` for the current verification boundary and
`docs/09-thesis-demo/` for historical thesis context. Historical thesis docs
and `deployment-reference/daytona/` are references: their versions, hosts,
worker counts and feature defaults do not describe the exact live runtime.
Do not execute historical deployment scripts against a running service without
reviewing their paths and dependencies. Some reference scripts call repository
tools or migrations that this source-only package intentionally omits.

## Replay prerequisites

Supply Python 3.11+, Node.js compatible with Vite 8 (20.19+ or 22.12+), npm,
and the separately preserved corpus matching live SHA-256
`953bcb672d3c1af3773db036337477926a2562f99cd61da03eb5f8d5c631e272`.
The matching corpus is included as compressed
`artifacts/demo-live-corpus-full.tar.gz`, preserved without extraction. Its
archive SHA-256 is recorded in `PACKAGE_MANIFEST.json`; extract its
`corpus/current/` contents into a separate replay environment after verifying
the manifest. PDF assets/service, model artifacts, credentials, runtime state
and infrastructure are not included. Configure the model/provider and any enabled
history, authentication or backup services yourself. The production example
is historical and intentionally has empty credentials.

For a separate local environment, install backend dependencies:

```sh
cd backend
python -m venv .venv
# Activate the virtual environment for your shell.
python -m pip install -e '.[production]'
```

Configure the corpus path, provider/model, allowed origin and required runtime
secrets before starting `uvicorn traffic_rag.api.main:app --host 127.0.0.1 --port 8000`.
Installation alone does not make this a self-contained runnable service. The
archived pyproject also declares ingestion CLI entries whose modules were not
part of the live application archive; those entries are outside this package.

For the frontend:

```sh
cd frontend
npm ci
npm test
npm run lint
npm run build
```

Set the frontend API/PDF configuration appropriate to your replay before
building. No original `.env` files are included. Frontend test source is
included; backend tests are omitted because no matching live test suite was
preserved in the archive. Current check outcomes belong in the handoff report,
not inferred from this export. Fresh Gold15 legal-quality acceptance failed:
fact recall 83.33%, citation recall/precision 87.5%, one hard failure. Functional,
security, citation viewer and bounded load checks passing do not override that
result. The included scorer file retains score fields without raw chat answers
or runtime diagnostics; the source closeout retains the full research evidence.

## Re-export

From the original GP workspace run:

```sh
python tools/ops/export_final_demo.py --destination C:/PROJECT/GP-final-demo-new
```

An existing destination is refused. The exporter validates archive paths,
rejects links, excludes secrets/config env files, generated output and backup
files, and writes a file hash manifest. It does not change deployment, call a
provider, copy research campaigns, or include legal acceptance claims.
