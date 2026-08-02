# Traffic-RAG - Situation Parser Candidate Plan

Date: 2026-07-07

Status: `draft / revise_before_implementation`

Verdict from sub-agent review: `revise_then_go`

This document defines the revised plan for building a Situation Parser for
Traffic Law RAG. The parser is intended to improve natural scenario retrieval
without weakening existing exact citation, validity, location-lock, production
default, or rollback safety.

## 1. Current Baseline

Current safe runtime posture:

```text
Production default retriever: bm25_safe_router
Rollback retriever:           bm25_safe_router
Current live canary candidate: bm25_validity_location_locked_candidate
Proposed scenario candidate:   framework_scenario_candidate
```

Existing safety anchors:

- `traffic_corpus/chunking/bm25.py::parse_legal_location`
- `traffic_rag/runtime/retriever.py::_search_validity_location_locked`
- `traffic_rag/runtime/retriever.py::run_variant`
- `traffic_rag/runtime/router.py::route_query`
- `traffic_rag/config.py::ProductionConfig.validate`
- `tests/test_retriever_runtime.py`
- `tests/test_phase8_router.py`
- `traffic_eval/gates/bm25_validity_location_locked_ablation.py`

The new parser must treat these as invariants, not implementation details to
work around.

## 2. Objective

Build a deterministic, rule-based Situation Parser that understands natural
traffic-law scenarios before retrieval.

Example user query:

```text
Tôi đi xe máy rẽ phải khi đèn đỏ, có biển cho phép rẽ phải nhưng không bật xi nhan thì bị phạt không?
```

Expected parser shape:

```json
{
  "query_type": "natural_scenario_lookup",
  "vehicle_type": ["xe mô tô", "xe gắn máy"],
  "actions": [
    "rẽ phải khi đèn đỏ",
    "không bật tín hiệu báo rẽ"
  ],
  "exceptions": [
    "có biển cho phép rẽ phải"
  ],
  "legal_issues": [
    "rẽ phải khi đèn đỏ có biển cho phép thì có được phép không",
    "không bật tín hiệu báo rẽ khi rẽ phải có bị xử phạt không"
  ],
  "query_date": "2026-07-07"
}
```

The parser must only normalize facts, split issues, and construct retrieval
queries. It must not answer legal questions or decide penalties.

## 3. Non-Goals

The first phase must not:

- change production default from `bm25_safe_router`;
- change rollback from `bm25_safe_router`;
- modify `bm25_safe_router`;
- modify `bm25_validity_location_locked_candidate`;
- add LangGraph, Graphiti, or vector-first routing;
- use an LLM parser by default;
- let parser output override exact citation/location-lock behavior;
- use parser output as legal conclusion;
- promote `framework_scenario_candidate` without gates passing.

## 4. Integration Contract

This section is mandatory before implementation.

### 4.1 Original Query Precheck Wins

Before any Situation Parser logic runs, route code must call:

```python
parse_legal_location(original_query)
```

If the original query has detected, lockable, partial, or ambiguous legal
citation signals, the scenario route must not rewrite or decompose it.

Required behavior:

```text
exact or partial citation detected
  -> bm25_validity_location_locked_candidate
  -> no Situation Parser rewrite

ambiguous citation detected
  -> existing fail-closed fallback behavior
  -> no Situation Parser guess
```

This protects exact-citation tests such as:

- exact citation wins validity rerank;
- partial citation locks doc/article/clause;
- ambiguous point fails closed;
- question words are not treated as point letters.

### 4.2 Additive Rewrite Only

The parser must not destructively replace the user query.

Each retrieval query must preserve the original evidence tokens and append
normalized terms:

```text
retrieval_query = original_query + " " + canonical_terms + " " + issue_terms
```

Do not emit only canonical legal phrasing. This prevents losing citation,
exception, time, vehicle, or contextual tokens that existing BM25 and rerank
logic already use.

### 4.3 Low Confidence Fails Closed

If parser confidence is low, it must not run decomposed guessed retrieval.

Allowed outcomes:

```text
low confidence + clarification enabled
  -> ask clarification

low confidence + clarification unavailable
  -> fallback bm25_safe_router on original query
```

Low confidence must include machine-readable reason fields:

```json
{
  "confidence": "low",
  "needs_clarification": true,
  "missing_fields": ["vehicle_type"],
  "parser_warnings": ["ambiguous_vehicle_type"]
}
```

### 4.4 Per-Issue Provenance

For multi-action scenarios, every issue must carry its own provenance:

```json
{
  "issue_id": "issue_1",
  "action": "rẽ phải khi đèn đỏ",
  "conditions": ["đèn tín hiệu giao thông màu đỏ"],
  "exceptions": ["có biển cho phép rẽ phải"],
  "retrieval_query": "...",
  "source_span": "..."
}
```

Context merge must not reuse citation evidence from one issue to answer a
different issue.

### 4.5 Query Date Comes From Runtime

The parser schema may include `query_date`, but implementation must source it
from runtime/request config. It must not hardcode a date inside parser rules.

## 5. Proposed Module Layout

```text
traffic_rag/
  query_understanding/
    __init__.py
    scenario_schema.py
    traffic_ontology.py
    situation_parser.py
    query_decomposer.py
    scenario_router.py
```

Responsibilities:

- `scenario_schema.py`: dataclasses or typed dictionaries for parser output.
- `traffic_ontology.py`: surface-to-canonical traffic term mappings.
- `situation_parser.py`: deterministic rule-based extraction.
- `query_decomposer.py`: split multi-action scenarios into issue records.
- `scenario_router.py`: integration glue for candidate route only.

## 6. Parser Schema

Initial parser output:

```json
{
  "query_type": "natural_scenario_lookup | exact_citation_lookup | validity_lookup | mixed",
  "query_date": "runtime_supplied_date",
  "vehicle_type": [],
  "actor": [],
  "actions": [],
  "conditions": [],
  "exceptions": [],
  "location_context": [],
  "time_context": [],
  "legal_issues": [],
  "normalized_terms": [],
  "retrieval_queries": [],
  "confidence": "high | medium | low",
  "needs_clarification": false,
  "missing_fields": [],
  "parser_warnings": []
}
```

For implementation, prefer a typed Python model over free-form dictionaries so
tests can enforce missing fields, confidence, and issue provenance.

## 7. Traffic Ontology

Initial mappings:

```text
xe máy -> xe mô tô, xe gắn máy
ô tô -> xe ô tô
xi nhan -> tín hiệu báo rẽ
bật đèn rẽ -> tín hiệu báo rẽ
vượt đèn đỏ -> không chấp hành hiệu lệnh đèn tín hiệu giao thông
đi ngược chiều -> đi ngược chiều của đường một chiều / đi ngược chiều trên đường có biển cấm
say rượu -> có nồng độ cồn
thổi nồng độ cồn -> kiểm tra nồng độ cồn
bằng lái -> giấy phép lái xe
mất bằng -> ambiguous: không có giấy phép lái xe / không mang theo giấy phép lái xe
đăng kiểm -> kiểm định
quá tốc độ -> điều khiển xe chạy quá tốc độ quy định
chở 3 -> chở quá số người quy định
không mũ -> không đội mũ bảo hiểm
camera khoang khách -> thiết bị ghi nhận hình ảnh người lái xe / camera
```

Ontology entries must represent ambiguity explicitly:

```json
{
  "surface": "mất bằng",
  "canonical": null,
  "legal_terms": [
    "không có giấy phép lái xe",
    "không mang theo giấy phép lái xe"
  ],
  "confidence": "low",
  "ambiguous": true
}
```

Ambiguous ontology matches should lower parser confidence and may trigger
clarification.

## 8. Query Decomposition

A natural query may contain multiple legal issues.

Example:

```text
Tôi đi xe máy không đội mũ, chở bạn cũng không đội mũ, lại vượt đèn đỏ thì phạt sao?
```

Expected issue split:

```json
{
  "legal_issues": [
    {
      "issue_id": "issue_1",
      "actor": "người điều khiển",
      "action": "không đội mũ bảo hiểm",
      "vehicle_type": ["xe mô tô", "xe gắn máy"]
    },
    {
      "issue_id": "issue_2",
      "actor": "người ngồi sau",
      "action": "không đội mũ bảo hiểm",
      "vehicle_type": ["xe mô tô", "xe gắn máy"]
    },
    {
      "issue_id": "issue_3",
      "actor": "người điều khiển",
      "action": "không chấp hành hiệu lệnh đèn tín hiệu giao thông",
      "vehicle_type": ["xe mô tô", "xe gắn máy"]
    }
  ]
}
```

Each issue creates one additive retrieval query and one independent evidence
bucket.

## 9. Candidate Route

Add an experimental route:

```text
framework_scenario_candidate
```

Required constraints:

- opt-in only through `RETRIEVER_VARIANT`;
- default remains `bm25_safe_router`;
- rollback remains `bm25_safe_router`;
- route must call existing retriever variants, not implement a separate corpus
  search path;
- unknown route must fail closed;
- runtime telemetry must not include raw query, prompt, gold label, expected
  citations, required facts, or case IDs.

Recommended flow:

```text
original query
  -> parse_legal_location(original query)
  -> if citation detected: existing location-locked path wins
  -> else Situation Parser
  -> if low confidence: clarification or bm25_safe_router(original query)
  -> else Query Decomposer
  -> per-issue additive retrieval query
  -> existing BM25/location/validity retriever
  -> per-issue context merge
  -> answer layer uses citations from each issue bucket
```

## 10. Eval Fixture

Create:

```text
tests/fixtures/situation-parser-gold-v1.yaml
```

Required groups:

1. single-action scenario;
2. multi-action scenario;
3. exception-scope scenario;
4. validity/date scenario;
5. ambiguous scenario;
6. exact-citation bypass;
7. mixed exact-citation plus natural scenario;
8. ambiguous ontology;
9. no-diacritics input;
10. adversarial holdout not copied from ontology table.

Parser-only metrics:

```text
vehicle_type_accuracy
action_extraction_accuracy
exception_extraction_accuracy
exception_scope_accuracy
legal_issue_recall
decomposition_count_accuracy
ambiguous_detection_accuracy
exact_citation_bypass_accuracy
```

End-to-end metrics:

```text
natural_scenario Recall@10
natural_scenario Recall@1
answer correctness
citation correctness
validity correctness
wrong top-1 exact citation count
latency p95
```

## 11. Hard Gates

Implementation cannot be considered pass unless all of these hold:

```text
exact citation regression = 0
wrong top-1 exact citation = 0
validity regression = 0
ambiguous citation bypass = pass
low-confidence fail-closed = pass
scenario Recall@10 > baseline
scenario Recall@1 >= baseline
citation correctness >= baseline
latency p95 within approved threshold
production default unchanged
rollback unchanged
```

Hard gates must compare:

```text
bm25_safe_router
bm25_validity_location_locked_candidate
framework_scenario_candidate
```

## 12. Tests To Add

```text
tests/test_situation_parser.py
tests/test_traffic_ontology.py
tests/test_query_decomposer.py
tests/test_framework_scenario_candidate.py
```

Important test cases:

- parse `xe máy` as `xe mô tô` and `xe gắn máy`;
- parse `xi nhan` as `tín hiệu báo rẽ`;
- preserve original query tokens in retrieval query;
- split multi-action scenario correctly;
- keep exception attached to the correct issue;
- exact citation bypasses parser;
- mixed citation plus scenario does not lose citation;
- ambiguous legal location fails closed;
- ambiguous ontology lowers confidence;
- parser does not emit legal conclusion;
- parser does not leak raw prompt/gold labels in telemetry;
- route leaves production default and rollback unchanged.

## 13. Artifacts

Generate isolated artifacts:

```text
data/laws/eval/situation_parser/
  parser_eval_summary.json
  parser_eval_summary.md
  failures.jsonl
  scenario_retrieval_comparison.json
  latency_summary.json
```

Artifacts must distinguish parser accuracy from retrieval/answer correctness.

## 14. Implementation Order

1. Add schema and ontology.
2. Add rule-based parser with no runtime route.
3. Add parser-only tests and fixture.
4. Add query decomposer and per-issue provenance.
5. Add parser eval CLI/report.
6. Add candidate route behind opt-in variant.
7. Add end-to-end retrieval comparison.
8. Add latency and answer hygiene gates.
9. Decide whether to keep, revise, or abandon route.

Do not add LLM parsing until rule-based eval shows a clear ceiling and the
candidate route has no safety regression.

## 15. Promotion Rule

`framework_scenario_candidate` cannot be promoted unless:

- all hard gates pass;
- adversarial holdout passes;
- exact citation and validity gates remain clean;
- answer hygiene passes;
- latency stays within threshold;
- rollback and kill-switch are documented;
- owner approval explicitly authorizes canary/promotion.

Until then:

```text
Production default: bm25_safe_router
Current candidate:  bm25_validity_location_locked_candidate
Scenario route:     framework_scenario_candidate, experimental only
```

## 16. Sub-Agent Review Summary

Integrator advocate verdict:

```text
Revise, then go. The plan targets a real natural-scenario retrieval gap, but it
needs an explicit integration contract and gates before implementation.
```

Retrieval/eval skeptic verdict:

```text
Revise. A parser is not harmless preprocessing; it is a rewrite/decompose layer
that can bypass existing safety unless exact citation, ambiguity, provenance,
and end-to-end eval gates are mandatory.
```

Final working decision:

```text
Do not implement the original plan as-is.
Implement this revised plan only after preserving existing exact citation,
validity, production default, and rollback invariants.
```
