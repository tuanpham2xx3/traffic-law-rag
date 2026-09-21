# GP - Traffic law corpus tools

## Ingestion (PDF to Markdown, checklist section 2)

From this repository's root (for example `C:\PROJECT\GP-corpus-clean-v2`):

```bash
py -3 -m pip install -e ".[dev]"
py -3 -m traffic_corpus.ingestion --help
```

Pilot (one file, output under `data/laws/preprocessed/_pilot/`):

```bash
py -3 -m traffic_corpus.ingestion --pilot --pdf data/laws/raw/LAW-TTATGTDB-2024_bundle/TT-38-2024-BGTVT.pdf ^
  --doc-id TT-38-2024-BGTVT --official-symbol 38/2024/TT-BGTVT --issuer "BGTVT" ^
  --title "TT38 speed and safe distance"
```

Full corpus v1 (manifest):

```bash
py -3 -m traffic_corpus.ingestion --manifest data/laws/corpus_v1_manifest.yaml
```

Use `--dry-run` to list files only. Use `--only DOC_ID` to filter manifest entries.

## Local E5 demo

Run `intfloat/multilingual-e5-base` directly inside this repo:

```powershell
py -3 -m pip install -e .
py -3 -m pip install -r embedding/requirements.txt
py -3 -m embedding.embed_index --device cpu
py -3 -m traffic_eval.retrieval.embedding_vector_ablation --methods e5_base --top-k 10 --e5-device cpu
```

The generated embedding cache is ignored by git under `data/laws/vectors/e5_base/`.
The model cache is ignored by git under `.cache/huggingface/`.
After the first model download, add `--e5-local-files-only` for benchmark runs.
