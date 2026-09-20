# Tencent Lighthouse demo origin

FE is deployed on Vercel at `https://pl.tuanpq.com`.
The VPS origin is private at `127.0.0.1:8000`; Cloudflare Tunnel publishes it as `https://apipl.tuanpq.com`.

Use one Supervisor worker on the 2 vCPU / 2 GB VPS. Keep the session secret out of Git and replace the placeholder in the Supervisor config before enabling it.

Source PDFs used by citation links live outside immutable app releases at
`/opt/traffic-rag/source-pdfs`. Sync the files from
`data/laws/workspace_v2/sources/pdfs/` and set
`TRAFFIC_RAG_SOURCE_PDF_DIR=/opt/traffic-rag/source-pdfs`. The API only serves a
PDF when its `doc_id` is present in the validated corpus; arbitrary filesystem
paths are rejected.
