# RF10.1 Gemini Answer Benchmark Run

Status: `COMPLETED`

Decision: `rf10_1_answer_benchmark_pass`

RF10.1 turns on Gemini answer generation after RF10 retrieval-only and RF10-D selected `B_parser_only_router_guard` as the retrieval baseline/control.

## Scope

- Retrieval control: `B_parser_only_router_guard`
- Model: `gemini-3.1-flash-lite`
- Mode: answer generation + citation faithfulness
- Cases: `50`
- Context policy: top `6` retrieved chunks, `900` chars per chunk
- Source retrieval artifact: `data/laws/eval/rf10/retrieval_benchmark_official/rf10_retrieval_benchmark_results.jsonl`

## Metrics

| Metric | Value |
|---|---:|
| OK rate | `1.000` |
| Citation faithfulness | `1.000` |
| Expected citation hit | `0.780` |
| Mean required fact coverage | `0.616` |
| Refusal rate | `0.000` |
| Avg latency ms | `1386.1` |
| P95 latency ms | `1855.1` |
| Total tokens | `123517` |
| Input tokens | `115958` |
| Output tokens | `7559` |

## Conclusion

RF10.1 confirms that `gemini-3.1-flash-lite` can produce structured JSON answers over the RF10-D selected retrieval control with stable provider behavior and fully faithful citations to retrieved context in this 50-case run.

The main remaining quality gap is answer completeness: mean required fact coverage is `0.616`, while expected citation hit is `0.780`. This points to prompt/context selection and answer-completeness work, not provider instability.

## Recommendation

Use `B_parser_only_router_guard` as the RF10.1 answer-generation control. The next improvement pass should focus on:

- context packing tuned for required facts,
- stronger instruction to cite the primary supporting chunk,
- failure triage for low fact coverage cases,
- a larger follow-up run only after prompt/context changes are validated on a small smoke set.

RF10.1 does not change the RF10-D conclusion about Graphiti: Graphiti gain remains unproven until a concrete graph/facts artifact is consumed by the benchmark runner.
