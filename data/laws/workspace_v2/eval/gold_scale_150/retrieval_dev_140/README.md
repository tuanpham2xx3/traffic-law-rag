# Retrieval dev benchmark — corrected Gold split

The reviewed 150-case Gold set contains 140 answerable cases and 10 insufficient-context cases. Two repaired questions (`synthetic_a9d0aeaba09b`, `synthetic_666e17ae9d31`) were reclassified as answerable because their revised wording already specifies the decisive subject/action.

Candidate: `hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf`, top-k 10.

| Metric | Result |
| --- | ---: |
| Any relevant chunk | 139/140 = 99.29% |
| All relevant chunks | 101/140 = 72.14% |
| Mean relevant-chunk recall | 87.92% |
| Supporting-document recall | 99.29% |
| MRR | 0.8350 |
| Average local retrieval latency | 180.1 ms |
| P95 local retrieval latency | 281.5 ms |

The phase-3 aggregate gate passes against full-corpus BM25. This is a development retrieval result, not end-to-end legal accuracy and not a production-promotion result.

Artifacts are under `e5_ablation/`. E5 vectors were reused from the local cache; this run made no API calls and performed no re-embedding.

