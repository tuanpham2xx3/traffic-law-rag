# Local E5 Demo

This folder runs `intfloat/multilingual-e5-base` directly inside the repo, without Docker.

## Install

From the repository root:

```powershell
py -3 -m pip install -e .
py -3 -m pip install -r embedding/requirements.txt
```

Use `--device cuda` when CUDA is available and stable. Use `--device cpu` for the lowest-friction demo path.

## Precompute The Cache

```powershell
py -3 -m embedding.embed_index --device cpu
```

The default embedding cache is written under `data/laws/vectors/e5_base/`.
The default model cache is written under `.cache/huggingface/`.

## Run The Phase 3 Benchmark

```powershell
py -3 -m traffic_eval.retrieval.embedding_vector_ablation --methods e5_base --top-k 10 --e5-device cpu
```

For GTX 1650, start with `--e5-batch-size 8`. If VRAM is tight, lower it to `4`.
After the model is downloaded once, add `--e5-local-files-only` to avoid HuggingFace network checks.

## Run A Small Local Search API

```powershell
py -3 -m embedding.e5_server --device cpu
```

After the model is downloaded once, add `--local-files-only` for offline startup.

Example request:

```powershell
$body = @{ query = "Thong tu 79 dang ky xe online"; top_k = 5 } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8765/search -Body $body -ContentType "application/json"
```
