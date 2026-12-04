# Independent paired retrieval integration audit

Read-only audit, 2026-10-04. **Artifact consistency and metric replay PASS; retrieval release gates FAIL; no promotion.** No provider calls, remote operations or source/artifact repairs in this audit.

Both `retrieval/scenario-v1` and `retrieval/bm25safe-v1` contain complete paired results. Independently replayed source validation confirms **90 unique original question IDs per source pack**, with unchanged questions; **87 unique answerable IDs in each OFF/ON arm**. Three refusal questions remain source probes, not removed answerable cases. All expected target lists match this candidate Gold edition.

Every admitted record equals its exact candidate-corpus record, including metadata and body SHA: **1745 record occurrences for scenario, 1800 for bm25safe**. Source pack rank order equals ON-arm post-rerank order for every answerable case. Completion output SHA pins match actual result/source-pack bytes.

Request pins and recorded worker input provenance agree on:

- Candidate corpus: `0b76514fd2987e6d5b085e8c1a6a3e025efd448e6b46295f6c9cc83069cf9f21`.
- Development Gold: `881fa38cdbb55bbd3c7a45e1d3c9ac44b1ee1bfdbc31781c10641b2f55a82cea`.
- Candidate validation Gold: `deec90742469b56a0e0ff89d0aa8d5bcc1bab4a36117a587d97a12455a824569`.
- ONNX model: `6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052`.
- Tokenizer: `344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7`.
- Actual worker retriever: `26e79cb63f0ffd59a9a9282f0e0092cd21f861bbbf0dcc2299955503baac949f`.

Corpus/Gold pins are corroborated by previously verified local candidate/source files. Model/retriever pins above are recorded worker provenance and request guards; this audit does not download or re-hash live model/runtime files again.

Recomputed every OFF/ON per-case exact/stable Recall, MRR, nDCG and all-hit metric from original raw ranks; recomputed candidate-pool metrics at10/20/50 and every arm summary (including measured latency aggregates). All agree exactly. Stable-ID scoring preserves original positions and awards repeated legal units gain once, without moving duplicates before TopK slicing. Integrated ON summaries match route result files.

Recomputed all integrated gates against the separately corrected-label baseline:

- Scenario: Recall20 **90.80%**, all-hit10 **87.36%**. Recall99%, all-hit90%, MRR no-drop and nDCG no-drop fail; no-fallback passes.
- BM25safe: Recall20 **96.55%**, all-hit10 **90.80%**. Recall99% and nDCG no-drop fail; all-hit90%, MRR no-drop and no-fallback pass.
- `all_retrieval_gates_pass: false` is correct. Do not select/splice per-case best ranks or count a corrected Gold locator as a model improvement.

`EDITION_STATUS.json` explicitly sets `candidate_approval_status: pending`, `fresh_human_approval: false`, `deploy_allowed: false`, pins candidate corpus/Gold, and states historical YAML approvals do not approve this edition. Its retained-TT65 policy correctly distinguishes actual retained page3/span `[0,519)` from nested correction-event page4/span `[519,1045)`. These policies address the independent candidate review's interpretation ambiguities, provided downstream consumers actually require the sidecar.

Recorded protocol, worker scope and integrated result state zero provider calls/serving mutations and `promoted: false`. The worker executes isolated retrieval using local CPU ONNX, not chat generation; code inspection shows no source/model-provider inference calls. This is an inspected development retrieval experiment, not unseen holdout, full chatbot quality, current-law validity, native PDF rendering, dialogue or load acceptance. There is no 100% or overall gate-pass claim.
