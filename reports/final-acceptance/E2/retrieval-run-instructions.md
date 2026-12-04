# E2: fresh retrieval-only measurement

Date: 2026-10-04. This is an offline benchmark in an isolated Daytona incoming directory. No serving code replacement, restart, database write, answer generation, Gemini call, or provider quota use is required.

## Verified read-only prerequisites

- Daytona sandbox: `75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7`.
- Live symlink: `/home/daytona/traffic-rag/app/current` → `app/releases/rag-v83-license-exam-citation-parity`.
- Interpreter: `/home/daytona/traffic-rag/venv/bin/python`.
- Actual live default retriever: `langgraph_scenario_candidate`, **not** the benchmark CLI default `bm25_safe_router`.
- Actual live ONNX settings: candidate 50, batch 4, 4 threads, 5,000 ms fallback budget, enabled.
- Installed: onnxruntime 1.30.0, tokenizers 0.23.2, numpy 2.5.3, PyYAML 6.0.3.
- Gold YAML and standalone benchmark are absent from the live release. Stage only these files in the isolated incoming directory; do not upload local runtime modules over live modules.
- Local frozen Gold: 90 unique questions, 87 answerable with relevant IDs, all 87 `status=human_approved`; 3 expected refusals. This is previously inspected development regression, not untouched holdout.

| Asset | Path | SHA256 |
| --- | --- | --- |
| Live corpus, 17,284,536 bytes | `/home/daytona/traffic-rag/corpus/current/corpus_v1_chunks.jsonl` | `f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e` |
| Live ONNX, 118,235,028 bytes | `/home/daytona/traffic-rag/models/legal-reranker-v2-int8/model-int8.onnx` | `6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052` |
| Tokenizer, 17,082,987 bytes | model sibling `tokenizer.json` | `344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7` |
| Gold dev | `evals/gold/dev.yaml` | `881fa38cdbb55bbd3c7a45e1d3c9ac44b1ee1bfdbc31781c10641b2f55a82cea` |
| Gold validation | `evals/gold/validation.yaml` | `b90b91c48b3206313dca432e8f1b9c180899632b1991696454671eff6df2f528` |
| Live retriever module | `app/current/traffic_rag/runtime/retriever.py` | `26e79cb63f0ffd59a9a9282f0e0092cd21f861bbbf0dcc2299955503baac949f` |
| Live ONNX implementation | `app/current/traffic_rag/runtime/onnx_reranker.py` | `d5e3c0d351f7846b02ef614d4984401ea1928b89718da49d8a9ab19416fec586` |
| Live BM25 | `app/current/traffic_corpus/chunking/bm25.py` | `9f3bf71698e0962b922bf92a3a0c3c9dcf43fdaaa3d6a6e63eaa70823f88c216` |

## Parity and metric risks

Local retriever/BM25/Gold loader code differs from live. Import **the live package** with `PYTHONPATH=/home/daytona/traffic-rag/app/current`, and run the standalone benchmark by absolute incoming file path. Running the local module and merely copying historical model names would not measure the serving retriever implementation.

The CLI's `langgraph_scenario_candidate` branch builds a local scenario route. It does **not** reproduce the full production Gemini intake, trusted conversation context, answer planner, evidence selector, or legal verifier. Report this as raw-query retrieval/reranking, not end-to-end chatbot accuracy. Top-20 is an explicit measurement cutoff; production may select fewer chunks later.

The old scorer gave repeated gain to several chunks mapping to one stable legal unit. The revised scorer awards gain only at the **first occurrence within original raw Top-K positions**. Duplicates do not shift subsequent ranks. Historical nDCG cannot be directly compared without rescoring historical raw ranks. Stable IDs still collapse build ordinal and law P1/P2 suffix; that is a cross-build location heuristic, not proof of legal equivalence or effective-date correctness. Retain exact and stable metrics together.

Latency includes the first query's cold index/model cost. A single sequential benchmark is not a concurrent load test or P95 end-to-end response time. The 5-second reranker budget checks elapsed time after scoring; it is fallback behavior, not an interrupting hard timeout.

## Reproducible commands

Local PowerShell, after authenticating Daytona CLI with the existing profile. Never echo the profile, provider `.env`, or process environment; inventory only an explicit safe retrieval-config allowlist. For reruns choose a fresh `...-v2` directory, never reuse or delete frozen `v1` evidence.

Stage a new isolated directory with an existence guard:

```powershell
py tools/deploy/daytona_exec.py --sandbox 75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7 --timeout 20 --command "test ! -e /home/daytona/traffic-rag/incoming/final-acceptance-E2-retrieval-v1 && mkdir -p /home/daytona/traffic-rag/incoming/final-acceptance-E2-retrieval-v1"
py tools/deploy/daytona_fs.py upload --sandbox 75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7 --local tools/eval/benchmark_reranker_ab.py --remote /home/daytona/traffic-rag/incoming/final-acceptance-E2-retrieval-v1/benchmark_reranker_ab.py
py tools/deploy/daytona_fs.py upload --sandbox 75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7 --local evals/gold/dev.yaml --remote /home/daytona/traffic-rag/incoming/final-acceptance-E2-retrieval-v1/dev.yaml
py tools/deploy/daytona_fs.py upload --sandbox 75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7 --local evals/gold/validation.yaml --remote /home/daytona/traffic-rag/incoming/final-acceptance-E2-retrieval-v1/validation.yaml
```

Execute retrieval only:

```powershell
py tools/deploy/daytona_exec.py --sandbox 75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7 --timeout 300 --command "cd /home/daytona/traffic-rag/app/current && PYTHONPATH=/home/daytona/traffic-rag/app/current /home/daytona/traffic-rag/venv/bin/python /home/daytona/traffic-rag/incoming/final-acceptance-E2-retrieval-v1/benchmark_reranker_ab.py --gold /home/daytona/traffic-rag/incoming/final-acceptance-E2-retrieval-v1/dev.yaml /home/daytona/traffic-rag/incoming/final-acceptance-E2-retrieval-v1/validation.yaml --chunks /home/daytona/traffic-rag/corpus/current/corpus_v1_chunks.jsonl --model /home/daytona/traffic-rag/models/legal-reranker-v2-int8/model-int8.onnx --variant langgraph_scenario_candidate --top-k 20 --candidate-k 50 --batch-size 4 --threads 4 --max-latency-ms 5000 --output /home/daytona/traffic-rag/incoming/final-acceptance-E2-retrieval-v1/result.json --source-packs-output /home/daytona/traffic-rag/incoming/final-acceptance-E2-retrieval-v1/generation-source-packs.json"
```

The tool uses create-only final output checks. It freezes input/model/tokenizer hashes, actual imported live Python source hashes, complete dataclass configs, all 87 per-question pre/post ranks, exact/stable scores and fallback counts. It also emits **all 90** generation source packs with question/date, actual ranked IDs and full corpus records plus body hashes. Gold labels, relevant target IDs, expected answers and required facts are excluded from that generation artifact.

Download without exposing credentials:

```powershell
py tools/deploy/daytona_fs.py download --sandbox 75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7 --remote /home/daytona/traffic-rag/incoming/final-acceptance-E2-retrieval-v1/result.json --local reports/final-acceptance/E2/fresh-retrieval-v1/result.json
py tools/deploy/daytona_fs.py download --sandbox 75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7 --remote /home/daytona/traffic-rag/incoming/final-acceptance-E2-retrieval-v1/generation-source-packs.json --local reports/final-acceptance/E2/fresh-retrieval-v1/generation-source-packs.json
```

## Acceptance checks before publishing

1. Assert exact Gold hashes, 90 unique original IDs, 87 scored answerable cases in **both** A/B arms, and 90 source packs. Failed/missing queries cannot be silently removed.
2. Verify corpus/model/tokenizer and imported live retriever hashes above; record all code pins in the raw report.
3. All ranking metrics must be in `[0,1]`; inspect repeated canonical units, exact-ID misses, low all-hit and query-date routing separately.
4. Require zero model fallbacks before interpreting the neural-reranker arm as reranker quality. A fallback does not become a pass merely because the query still retrieves something.
5. Cross-check each admitted record's exact original corpus body and heading, ordered rank membership, and source body hash. Generation may apply a further **explicit pinned** budget but must not add Gold target chunks.
6. Keep new results separate from the 2026-10-03 historical A/B report. A positive `decision.promote` field is only an offline numerical gate suggestion, never deployment authorization or overall E0–E5 acceptance.
