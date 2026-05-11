# GP - Traffic law corpus tools

## Ingestion (PDF to Markdown, checklist section 2)

From the repository root (`c:\PROJECT\GP`):

```bash
py -3 -m pip install -e ".[dev]"
py -3 -m ingestion --help
```

Pilot (one file, output under `data/laws/preprocessed/_pilot/`):

```bash
py -3 -m ingestion --pilot --pdf data/laws/raw/LAW-TTATGTDB-2024_bundle/TT-38-2024-BGTVT.pdf ^
  --doc-id TT-38-2024-BGTVT --official-symbol 38/2024/TT-BGTVT --issuer "BGTVT" ^
  --title "TT38 speed and safe distance"
```

Full corpus v1 (manifest):

```bash
py -3 -m ingestion --manifest data/laws/corpus_v1_manifest.yaml
```

Use `--dry-run` to list files only. Use `--only DOC_ID` to filter manifest entries.
