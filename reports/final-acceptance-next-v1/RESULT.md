# Identity-corrected retrieval experiment — NOT release acceptance

Original corpus, Gold and historical scores remain unchanged. This new edition is pending
fresh human approval; inherited YAML approval fields are historical only. Zero provider
calls and no serving changes. Previously inspected development regression, not holdout.

| Route, reranker ON | Recall20 | All-hit10 | MRR10 | nDCG10 | P95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| scenario | 90.80% | 87.36% | 0.8529 | 0.8508 | 1352 |
| bm25safe | 96.55% | 90.80% | 0.8943 | 0.8788 | 1517 |

## Interpretation

Raw exact-ID metrics are preserved in both result.json files. Stable locator scores do not
justify global ID aliases or current-law validity claims. Dataset label effects are separately
reported in retrieval-integrated-result.json; do not count them as model improvements.
Each source pack has90unique IDs and every admitted record/body SHA matches candidate corpus.
Both arms have87answerable cases; three refusal questions remain source-pack probes only.

No automatic promotion. Inspect remaining candidate-generation versus ranking failures in
the integrated JSON. Next direction: source-aware multi-intent allocation, then full-flow
intake/support/completeness tests under a separate bounded provider protocol.

Native PDF/mobile, dialogues, expiry/reconnect/load and validity timeline are not measured.
