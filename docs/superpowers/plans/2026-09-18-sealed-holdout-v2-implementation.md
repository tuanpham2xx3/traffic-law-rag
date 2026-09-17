# Sealed Holdout v2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build, audit, review, freeze, and safely execute a new 60-case legal-RAG holdout that has zero known overlap with development data and can be opened officially only once.

**Architecture:** Add a small `traffic_eval.holdout_v2` package with separate modules for contamination registry, validation, freeze, and official-run enforcement. Existing Gold generation, 9Router, retrieval ablation, answer benchmark, and PDF review utilities remain the execution engines; new thin scripts compose them and record immutable manifests/receipts.

**Tech Stack:** Python 3.12, PyYAML, JSON/JSONL, hashlib, pytest, existing multilingual-E5 cache, existing 9Router OpenAI-compatible API.

**Spec:** `docs/superpowers/specs/2026-09-18-sealed-holdout-v2-design.md`

## Global Constraints

- Official holdout size is exactly 60 cases: direct 16, penalty 14, exhaustive 10, cross-reference 8, amendment 6, insufficient-context 6.
- Corpus is `data/laws/workspace_v2/build/gold_audit_20260916/candidate/corpus_v1_chunks.jsonl`.
- Retrieval candidate is `hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf`, top-k 10.
- Answer evidence budget is 18 chunks and 1,200 characters per chunk.
- Answer model is `ag/gemini-3-flash`; generation/audit model is Gemini Pro through local 9Router.
- Exclude exact question, near-duplicate question at Jaccard 0.82, citation chunk, `doc_id|article|clause` source group, and evidence-profile overlap.
- Never use holdout v2 to tune parser, corpus, retriever, evidence packing, or prompt.
- No official run before 100% dual audit, flagged-case review, and at least 20% random human sample review are recorded.
- No targeted retry in an official quality run.
- Existing untracked experiment/cache directories are out of scope and must not be added or deleted.

---

## File Map

| File | Responsibility |
| --- | --- |
| `traffic_eval/holdout_v2/__init__.py` | Public package exports only |
| `traffic_eval/holdout_v2/registry.py` | Build normalized contamination registry from observed datasets and runtime profile targets |
| `traffic_eval/holdout_v2/validation.py` | Validate quota, citations, duplicates, source groups, audit verdicts, and review coverage |
| `traffic_eval/holdout_v2/freeze.py` | Write immutable holdout, manifest, protocol, and checksums |
| `traffic_eval/holdout_v2/official_run.py` | Preflight one-run rules, aggregate metrics, write decision and receipt |
| `scripts/build_sealed_holdout_v2_candidate.py` | Select unseen sources and invoke existing 9Router Gold generator |
| `scripts/audit_sealed_holdout_v2_9router.py` | Run two isolated audit prompts and merge verdicts |
| `scripts/build_sealed_holdout_v2_review.py` | Produce review HTML and deterministic sample list |
| `scripts/freeze_sealed_holdout_v2.py` | CLI for validation and freeze |
| `scripts/run_sealed_holdout_v2.py` | CLI for official retrieval/answer execution |
| `tests/test_holdout_v2_registry.py` | Registry and overlap tests |
| `tests/test_holdout_v2_validation.py` | Quota/audit/review validation tests |
| `tests/test_holdout_v2_freeze.py` | Manifest/checksum/protocol tests |
| `tests/test_holdout_v2_official_run.py` | One-run and decision tests |

---

### Task 1: Contamination registry

**Files:**
- Create: `traffic_eval/holdout_v2/__init__.py`
- Create: `traffic_eval/holdout_v2/registry.py`
- Create: `tests/test_holdout_v2_registry.py`

**Interfaces:**
- Consumes: reviewed/provisional YAML payloads, corpus chunk rows, `PROFILES` targets.
- Produces: `ContaminationRegistry`, `build_registry(...)`, `case_overlap_reasons(...)`, `write_registry(...)`.

- [ ] **Step 1: Write failing registry tests**

```python
from traffic_eval.holdout_v2.registry import build_registry, case_overlap_reasons


def test_registry_blocks_question_chunk_group_and_profile_target():
    chunks = {
        "D::1": {"chunk_id": "D::1", "doc_id": "D", "article_path": {"article": "Điều 1", "clause": "2"}},
        "D::2": {"chunk_id": "D::2", "doc_id": "D", "article_path": {"article": "Điều 1", "clause": "2"}},
        "E::1": {"chunk_id": "E::1", "doc_id": "E", "article_path": {"article": "Điều 3", "clause": "1"}},
    }
    registry = build_registry(
        datasets=[{"cases": [{"id": "old", "question": "Xe mô tô vượt đèn đỏ bị phạt bao nhiêu?", "expected_citations": ["D::1"]}]}],
        chunks_by_id=chunks,
        profile_targets={"E::1"},
    )
    reasons = case_overlap_reasons(
        {"question": "Xe mô tô vượt đèn đỏ bị phạt bao nhiêu?", "expected_citations": ["D::2"]},
        registry,
        chunks,
    )
    assert set(reasons) == {"exact_question", "source_group_overlap"}
    assert case_overlap_reasons(
        {"question": "Câu hoàn toàn khác", "expected_citations": ["E::1"]}, registry, chunks,
    ) == ["evidence_profile_target_overlap"]


def test_registry_blocks_near_duplicate_at_threshold():
    registry = build_registry(
        datasets=[{"cases": [{"id": "old", "question": "người lái xe mô tô vượt đèn đỏ bị phạt bao nhiêu", "expected_citations": []}]}],
        chunks_by_id={},
        profile_targets=set(),
    )
    reasons = case_overlap_reasons(
        {"question": "người lái xe mô tô vượt đèn đỏ bị phạt bao nhiêu tiền", "expected_citations": []},
        registry,
        {},
        threshold=0.82,
    )
    assert "near_duplicate_question" in reasons
```

- [ ] **Step 2: Run tests and verify RED**

Run: `python -m pytest tests/test_holdout_v2_registry.py -q`

Expected: collection fails because `traffic_eval.holdout_v2.registry` does not exist.

- [ ] **Step 3: Implement registry primitives**

```python
@dataclass(frozen=True)
class ContaminationRegistry:
    normalized_questions: frozenset[str]
    citation_ids: frozenset[str]
    source_groups: frozenset[str]
    profile_targets: frozenset[str]
    observed_case_ids: frozenset[str]


def source_group(chunk: Mapping[str, Any]) -> str:
    path = chunk.get("article_path") or {}
    return "|".join((str(chunk.get("doc_id") or ""), str(path.get("article") or ""), str(path.get("clause") or "")))


def token_jaccard(left: str, right: str) -> float:
    a, b = set(normalize_text(left).split()), set(normalize_text(right).split())
    return len(a & b) / len(a | b) if a and b else 0.0
```

`build_registry` must collect all case IDs, normalized questions, expected citations, fact citations, answer-unit citations, citation source groups, and resolved evidence-profile targets. `case_overlap_reasons` returns stable sorted reason codes and never silently ignores a missing citation.

- [ ] **Step 4: Run focused tests and verify GREEN**

Run: `python -m pytest tests/test_holdout_v2_registry.py -q`

Expected: all registry tests pass.

- [ ] **Step 5: Commit**

```powershell
git add traffic_eval/holdout_v2/__init__.py traffic_eval/holdout_v2/registry.py tests/test_holdout_v2_registry.py
git commit -m "feat(eval): add holdout contamination registry"
```

---

### Task 2: Candidate structural validator

**Files:**
- Create: `traffic_eval/holdout_v2/validation.py`
- Create: `tests/test_holdout_v2_validation.py`

**Interfaces:**
- Consumes: candidate cases, corpus index, contamination registry, audit rows, review decisions.
- Produces: `ValidationReport`, `validate_candidate(...)`, `required_human_sample_ids(...)`.

- [ ] **Step 1: Write failing quota and audit tests**

```python
from traffic_eval.holdout_v2.validation import HOLDOUT_V2_QUOTAS, required_human_sample_ids, validate_candidate


def test_quota_is_exactly_sixty():
    assert HOLDOUT_V2_QUOTAS == {
        "direct": 16,
        "penalty_vehicle_specific": 14,
        "exhaustive_list": 10,
        "cross_reference": 8,
        "amendment_effective": 6,
        "insufficient_context": 6,
    }
    assert sum(HOLDOUT_V2_QUOTAS.values()) == 60


def test_audit_disagreement_requires_human_review():
    cases = [{"id": "x", "question_type": "direct", "expected_citations": ["c"]}]
    report = validate_candidate(
        cases=cases,
        chunks_by_id={"c": {"chunk_id": "c", "doc_id": "D", "page_start": 1}},
        pdf_doc_ids={"D"},
        registry=None,
        audit_pass_1={"x": "pass"},
        audit_pass_2={"x": "risk"},
        reviewed_ids=set(),
        enforce_quota=False,
    )
    assert report.pass_ is False
    assert report.review_required_ids == ("x",)
```

- [ ] **Step 2: Run tests and verify RED**

Run: `python -m pytest tests/test_holdout_v2_validation.py -q`

Expected: import failure for the missing validation module.

- [ ] **Step 3: Implement fail-closed validation**

```python
HOLDOUT_V2_QUOTAS = {
    "direct": 16,
    "penalty_vehicle_specific": 14,
    "exhaustive_list": 10,
    "cross_reference": 8,
    "amendment_effective": 6,
    "insufficient_context": 6,
}


def required_human_sample_ids(case_ids: Sequence[str], *, seed: int = 20260918) -> tuple[str, ...]:
    count = math.ceil(len(case_ids) * 0.20)
    return tuple(sorted(random.Random(seed).sample(sorted(case_ids), count)))
```

`validate_candidate` must reject wrong quota, duplicate IDs, missing facts/citations, citations absent from corpus, contamination reasons, audit verdict other than pass, audit disagreement without human decision, insufficient human sample, and missing `page_start` or source PDF mapping. Return structured counts and errors; do not raise for quality failures.

- [ ] **Step 4: Add tests for insufficient-context schema and missing citation**

```python
def test_insufficient_case_requires_clarification_and_two_scenarios():
    case = {
        "id": "u", "question_type": "insufficient_context", "answerable": False,
        "expected_citations": ["c"], "required_facts": [{"text": "f", "supported_by": ["c"]}],
        "clarification_fields": [], "covered_scenarios": ["one"],
    }
    report = validate_candidate(
        cases=[case], chunks_by_id={"c": {"chunk_id": "c", "doc_id": "D", "page_start": 1}},
        pdf_doc_ids={"D"},
        registry=None, audit_pass_1={"u": "pass"}, audit_pass_2={"u": "pass"},
        reviewed_ids={"u"}, enforce_quota=False,
    )
    assert "u:insufficient_context_schema" in report.errors
```

- [ ] **Step 5: Run tests and commit**

Run: `python -m pytest tests/test_holdout_v2_validation.py tests/test_holdout_v2_registry.py -q`

Expected: all tests pass.

```powershell
git add traffic_eval/holdout_v2/validation.py tests/test_holdout_v2_validation.py
git commit -m "feat(eval): validate holdout v2 candidates"
```

---

### Task 3: Candidate generation CLI

**Files:**
- Create: `scripts/build_sealed_holdout_v2_candidate.py`
- Modify: `scripts/generate_gold_pilot_blueprint_9router.py`
- Modify: `tests/test_gold_pilot_blueprint.py`
- Create: `tests/test_build_sealed_holdout_v2_candidate.py`

**Interfaces:**
- Consumes: corpus JSONL, observed Gold paths, holdout v1, seed, 9Router configuration.
- Produces: `candidate/provisional.yaml`, `candidate/generation-run.json`, `candidate/contamination-registry.json`.

- [ ] **Step 1: Add failing tests for preserving holdout fields**

```python
def test_generated_insufficient_case_preserves_review_fields():
    row = build_case_record(
        model_row={
            "question": "q", "answerable": False, "expected_answer": "a",
            "required_facts": ["f"], "citation_chunk_ids": ["c"],
            "clarification_fields": ["loại phương tiện"],
            "covered_scenarios": ["ô tô", "mô tô"],
        },
        category="insufficient_context",
        primary={"chunk_id": "c", "doc_id": "D", "page_start": 1, "topics": ["penalty_points"], "article_path": {}},
        split="holdout_candidate",
    )
    assert row["clarification_fields"] == ["loại phương tiện"]
    assert row["covered_scenarios"] == ["ô tô", "mô tô"]
```

- [ ] **Step 2: Run tests and verify RED**

Run: `python -m pytest tests/test_gold_pilot_blueprint.py tests/test_build_sealed_holdout_v2_candidate.py -q`

Expected: `build_case_record` is missing or generated record omits the two fields.

- [ ] **Step 3: Extract a tested case-record helper**

Add this interface to the existing generator:

```python
def build_case_record(*, model_row: dict, category: str, primary: dict, split: str) -> dict:
    citations = list(dict.fromkeys(map(str, model_row["citation_chunk_ids"])))
    return {
        "id": "synthetic_" + hashlib.sha256((str(primary["chunk_id"]) + str(model_row["question"])).encode()).hexdigest()[:12],
        "split": split,
        "status": "provisional_ai_generated" if split == "dev" else "provisional_ai_generated_holdout_candidate",
        "question_type": category,
        "question": str(model_row["question"]).strip(),
        "answerable": bool(model_row["answerable"]),
        "expected_answer": str(model_row["expected_answer"]).strip(),
        "required_facts": [{"text": str(f).strip(), "supported_by": citations} for f in model_row["required_facts"]],
        "expected_citations": citations,
        "clarification_fields": list(model_row.get("clarification_fields") or []),
        "covered_scenarios": list(model_row.get("covered_scenarios") or []),
    }
```

Retain existing provenance/domain fields when integrating the helper.

- [ ] **Step 4: Implement the orchestration CLI**

The new CLI must build the registry from all `--observed` paths, call the existing generator with `--split holdout_candidate --target-multiplier 2`, exclude registry chunk/source groups before model calls, and fail if output is not exactly 60 cases. Default output root:

`data/laws/workspace_v2/eval/sealed_holdout_v2/candidate/`

Required arguments:

```text
--chunks PATH
--observed PATH (repeatable)
--out-dir PATH
--seed 20260918
--model ag/gemini-3.1-pro-low
```

- [ ] **Step 5: Run tests and commit**

Run: `python -m pytest tests/test_gold_pilot_blueprint.py tests/test_build_sealed_holdout_v2_candidate.py tests/test_holdout_v2_registry.py -q`

Expected: all tests pass without calling 9Router.

```powershell
git add scripts/build_sealed_holdout_v2_candidate.py scripts/generate_gold_pilot_blueprint_9router.py tests/test_gold_pilot_blueprint.py tests/test_build_sealed_holdout_v2_candidate.py
git commit -m "feat(eval): build isolated holdout v2 candidates"
```

---

### Task 4: Independent dual audit and review package

**Files:**
- Create: `scripts/audit_sealed_holdout_v2_9router.py`
- Create: `scripts/build_sealed_holdout_v2_review.py`
- Create: `tests/test_audit_sealed_holdout_v2.py`
- Create: `tests/test_build_sealed_holdout_v2_review.py`

**Interfaces:**
- Consumes: provisional YAML, corpus JSONL, PDF directory, two audit prompt versions.
- Produces: two JSONL verdict files, merged risk list, deterministic sample IDs, standalone review HTML.

- [ ] **Step 1: Write failing merge tests**

```python
from scripts.audit_sealed_holdout_v2_9router import merge_audits


def test_merge_audits_flags_disagreement_without_hiding_verdicts():
    merged = merge_audits(
        case_ids=["a", "b"],
        pass_1={"a": {"verdict": "pass"}, "b": {"verdict": "pass"}},
        pass_2={"a": {"verdict": "pass"}, "b": {"verdict": "risk"}},
    )
    assert merged["a"]["needs_human_review"] is False
    assert merged["b"]["needs_human_review"] is True
    assert merged["b"]["pass_1_verdict"] == "pass"
    assert merged["b"]["pass_2_verdict"] == "risk"
```

- [ ] **Step 2: Run tests and verify RED**

Run: `python -m pytest tests/test_audit_sealed_holdout_v2.py tests/test_build_sealed_holdout_v2_review.py -q`

Expected: import failure for both scripts.

- [ ] **Step 3: Implement two isolated prompts**

Pass 1 evaluates only evidence correctness, vehicle/subject scope, citation support, exceptions, references, and amendments. Pass 2 evaluates only question-answer scope, answerability, fact granularity, insufficient-context branching, and citation minimality. Neither request contains the other pass's output.

Each audit row must include:

```json
{"case_id":"...","audit_pass":1,"verdict":"pass|risk|fail","reasons":["..."],"model_id":"...","prompt_sha256":"...","usage":{"total_tokens":0}}
```

- [ ] **Step 4: Implement deterministic review HTML input**

`build_review_queue` returns the union of all risk/disagreement IDs and `required_human_sample_ids(all_pass_ids, seed=20260918)`. The HTML must show question, expected answer, facts, citation text, PDF link/page, both audit verdicts, and controls `approve`, `edit`, `reject`. Export decisions as JSON with `case_id`, `verdict`, `note`, and optional corrected fields.

- [ ] **Step 5: Run tests and commit**

Run: `python -m pytest tests/test_audit_sealed_holdout_v2.py tests/test_build_sealed_holdout_v2_review.py tests/test_holdout_v2_validation.py -q`

Expected: all tests pass.

```powershell
git add scripts/audit_sealed_holdout_v2_9router.py scripts/build_sealed_holdout_v2_review.py tests/test_audit_sealed_holdout_v2.py tests/test_build_sealed_holdout_v2_review.py
git commit -m "feat(eval): add dual audit and holdout review package"
```

---

### Task 5: Freeze and immutable protocol

**Files:**
- Create: `traffic_eval/holdout_v2/freeze.py`
- Create: `scripts/freeze_sealed_holdout_v2.py`
- Create: `tests/test_holdout_v2_freeze.py`

**Interfaces:**
- Consumes: approved candidate, validation report, audit files, review decisions, corpus, candidate config.
- Produces: frozen `holdout.yaml`, `manifest.json`, `contamination-report.json`, `protocol.json`.

- [ ] **Step 1: Write failing freeze tests**

```python
from traffic_eval.holdout_v2.freeze import freeze_holdout, verify_frozen_bundle


def test_freeze_refuses_missing_human_sample(tmp_path):
    result = freeze_holdout(
        cases=[{"id": "a"}],
        validation={"pass": False, "errors": ["human_sample_incomplete"]},
        output_dir=tmp_path,
        inputs={},
        protocol={},
    )
    assert result["frozen"] is False
    assert not (tmp_path / "holdout.yaml").exists()


def test_checksum_change_invalidates_bundle(tmp_path, frozen_fixture):
    frozen_fixture(tmp_path)
    (tmp_path / "holdout.yaml").write_text("tampered", encoding="utf-8")
    assert verify_frozen_bundle(tmp_path)["passed"] is False
```

- [ ] **Step 2: Run tests and verify RED**

Run: `python -m pytest tests/test_holdout_v2_freeze.py -q`

Expected: import failure for `traffic_eval.holdout_v2.freeze`.

- [ ] **Step 3: Implement atomic freeze**

Write all four artifacts to a temporary sibling directory, calculate hashes, then rename that directory to `frozen` only after validation passes. Reject if `frozen` or `official-run/decision.json` already exists.

Protocol constants:

```python
DEFAULT_PROTOCOL = {
    "candidate_variant": "hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf",
    "retrieval_top_k": 10,
    "context_chunks": 18,
    "context_chars": 1200,
    "answer_model": "ag/gemini-3-flash",
    "thresholds": {
        "any_recall_at_10": 0.95,
        "mean_relevant_chunk_recall_at_10": 0.85,
        "supporting_doc_recall_at_10": 0.95,
        "per_group_any_recall_at_10": 0.80,
        "citation_faithfulness_rate": 0.98,
        "expected_citation_hit_rate": 0.95,
        "mean_required_fact_coverage": 0.90,
        "insufficient_context_ack_rate": 0.90,
        "unsupported_decisive_claim_count": 0,
        "retrieval_latency_ms_p95": 500.0,
        "answer_latency_ms_p95": 20000.0,
        "api_error_rate": 0.05,
    },
}
```

- [ ] **Step 4: Test stable hashes and run-count zero**

Assert manifest contains corpus/holdout/protocol/script hashes, freeze commit, review counts, `official_run_count: 0`, and no generated timestamp inside hashed holdout content.

- [ ] **Step 5: Run tests and commit**

Run: `python -m pytest tests/test_holdout_v2_freeze.py tests/test_holdout_v2_validation.py tests/test_holdout_v2_registry.py -q`

Expected: all tests pass.

```powershell
git add traffic_eval/holdout_v2/freeze.py scripts/freeze_sealed_holdout_v2.py tests/test_holdout_v2_freeze.py
git commit -m "feat(eval): freeze sealed holdout v2 bundles"
```

---

### Task 6: Official one-run guard and decision engine

**Files:**
- Create: `traffic_eval/holdout_v2/official_run.py`
- Create: `scripts/run_sealed_holdout_v2.py`
- Create: `tests/test_holdout_v2_official_run.py`

**Interfaces:**
- Consumes: verified frozen bundle, corpus/vector fingerprints, retrieval report, answer report.
- Produces: preflight receipt, aggregate decision, final run receipt; invokes existing benchmark modules only after preflight.

- [ ] **Step 1: Write failing one-run tests**

```python
from traffic_eval.holdout_v2.official_run import classify_decision, preflight_official_run


def test_preflight_rejects_second_run(tmp_path, frozen_bundle):
    frozen_bundle(tmp_path)
    (tmp_path / "official-run").mkdir()
    (tmp_path / "official-run" / "decision.json").write_text("{}", encoding="utf-8")
    result = preflight_official_run(tmp_path, current_config={})
    assert result["allowed"] is False
    assert "official_run_already_exists" in result["errors"]


def test_infrastructure_error_is_not_quality_failure():
    assert classify_decision({"api_error_rate": 0.10}, thresholds={"api_error_rate": 0.05}) == "INVALID_INFRASTRUCTURE_RUN"
```

- [ ] **Step 2: Run tests and verify RED**

Run: `python -m pytest tests/test_holdout_v2_official_run.py -q`

Expected: import failure for the official-run module.

- [ ] **Step 3: Implement fail-closed preflight**

`preflight_official_run(bundle_dir, current_config)` verifies bundle hashes, registered candidate-code hashes/config, corpus fingerprint, vector cache fingerprint, model, empty official-run state, and run count zero. The manifest records the source commit for provenance, but a later artifact-only commit does not invalidate the run when all registered code/config hashes still match. Any mismatch returns `INVALID_PROTOCOL` without invoking retrieval or 9Router.

- [ ] **Step 4: Implement aggregate decision order**

```python
def classify_decision(metrics: Mapping[str, float], thresholds: Mapping[str, float]) -> str:
    if metrics["api_error_rate"] > thresholds["api_error_rate"]:
        return "INVALID_INFRASTRUCTURE_RUN"
    if metrics.get("unsupported_decisive_claim_count", 0) > 0:
        return "FAIL_QUALITY"
    return "PASS_DEMO_CANDIDATE" if all_quality_gates_pass(metrics, thresholds) else "FAIL_QUALITY"
```

Write `decision.json` before any case-level failure export. Receipt stores hashes, start/end time, model, aggregate metrics, decision, and exit code. It must not mutate frozen artifacts.

- [ ] **Step 5: Add fixture-only integration test**

Use a 3-case temporary fixture and stub benchmark result files. Assert first preflight passes, decision is written, second preflight fails, and no raw question appears in the receipt.

- [ ] **Step 6: Run tests and commit**

Run: `python -m pytest tests/test_holdout_v2_official_run.py tests/test_holdout_v2_freeze.py -q`

Expected: all tests pass.

```powershell
git add traffic_eval/holdout_v2/official_run.py scripts/run_sealed_holdout_v2.py tests/test_holdout_v2_official_run.py
git commit -m "feat(eval): enforce one-shot holdout v2 execution"
```

---

### Task 7: Full dry-run verification without opening holdout

**Files:**
- Modify: `docs/06-thesis-defense/RAG-V2-RESEARCH-JOURNEY.md`
- Create: `data/laws/workspace_v2/eval/sealed_holdout_v2/README.md`

**Interfaces:**
- Consumes: all implementation modules and test fixtures.
- Produces: reproducible commands and explicit `NOT_FROZEN`/`NOT_RUN` status documentation.

- [ ] **Step 1: Run complete holdout-v2 test suite**

Run:

```powershell
python -m pytest tests/test_holdout_v2_registry.py tests/test_holdout_v2_validation.py tests/test_build_sealed_holdout_v2_candidate.py tests/test_audit_sealed_holdout_v2.py tests/test_build_sealed_holdout_v2_review.py tests/test_holdout_v2_freeze.py tests/test_holdout_v2_official_run.py -q
```

Expected: all tests pass; no test calls 9Router or reads a frozen production holdout.

- [ ] **Step 2: Run existing regression tests**

Run:

```powershell
python -m pytest tests/test_gold_pilot_blueprint.py tests/test_gold_scale_retrieval_view.py tests/test_run_gold_scale_answer_9router.py tests/test_embedding_vector_ablation.py tests/test_corpus_v2_holdout.py -q
```

Expected: all tests pass.

- [ ] **Step 3: Document lifecycle and commands**

README must list these states in order:

```text
NOT_CREATED -> CANDIDATE_GENERATED -> DUAL_AUDITED -> HUMAN_REVIEWED -> FROZEN -> OFFICIAL_RUN_COMPLETE
```

It must explicitly state that implementation completion does not authorize the official run and that user review is required before freeze.

- [ ] **Step 4: Run repository checks**

Run:

```powershell
git diff --check
graphify update .
git status --short
```

Expected: no whitespace errors; graph updated; only planned files staged for the final implementation commit.

- [ ] **Step 5: Commit documentation**

```powershell
git add docs/06-thesis-defense/RAG-V2-RESEARCH-JOURNEY.md data/laws/workspace_v2/eval/sealed_holdout_v2/README.md graphify-out
git commit -m "docs(eval): document holdout v2 lifecycle"
```

---

### Task 8: Generate and audit the real candidate, then stop for human review

**Files:**
- Generate: `data/laws/workspace_v2/eval/sealed_holdout_v2/candidate/*`
- Do not create: `data/laws/workspace_v2/eval/sealed_holdout_v2/frozen/*`
- Do not create: `data/laws/workspace_v2/eval/sealed_holdout_v2/official-run/*`

**Interfaces:**
- Consumes: committed implementation, corpus, Gold 150, holdout v1, all observed eval registries.
- Produces: 60 provisional cases, two audit files, review HTML, review sample IDs.

- [ ] **Step 1: Generate candidate through 9Router**

Run:

```powershell
python scripts/build_sealed_holdout_v2_candidate.py --chunks data/laws/workspace_v2/build/gold_audit_20260916/candidate/corpus_v1_chunks.jsonl --observed data/laws/workspace_v2/eval/gold_scale_150/human_review_20260917_complete/human_reviewed_pilot.yaml --observed data/laws/workspace_v2/eval/sealed_holdout_v1/holdout.yaml --out-dir data/laws/workspace_v2/eval/sealed_holdout_v2/candidate --seed 20260918 --model ag/gemini-3.1-pro-low
```

Expected: exactly 60 accepted cases with the registered category counts; generation-run records token usage and rejections.

- [ ] **Step 2: Run both audits**

Run:

```powershell
python scripts/audit_sealed_holdout_v2_9router.py --candidate data/laws/workspace_v2/eval/sealed_holdout_v2/candidate/provisional.yaml --chunks data/laws/workspace_v2/build/gold_audit_20260916/candidate/corpus_v1_chunks.jsonl --out-dir data/laws/workspace_v2/eval/sealed_holdout_v2/candidate --model ag/gemini-3.1-pro-low
```

Expected: 60 rows in each audit file; no case silently absent.

- [ ] **Step 3: Build review HTML**

Run:

```powershell
python scripts/build_sealed_holdout_v2_review.py --candidate data/laws/workspace_v2/eval/sealed_holdout_v2/candidate/provisional.yaml --audit-1 data/laws/workspace_v2/eval/sealed_holdout_v2/candidate/audit-pass-1.jsonl --audit-2 data/laws/workspace_v2/eval/sealed_holdout_v2/candidate/audit-pass-2.jsonl --chunks data/laws/workspace_v2/build/gold_audit_20260916/candidate/corpus_v1_chunks.jsonl --pdf-dir data/laws/workspace_v2/sources/pdfs --out data/laws/workspace_v2/eval/sealed_holdout_v2/candidate/review.html --seed 20260918
```

Expected: HTML includes every flagged/disagreement case plus at least 12 random same-pass cases.

- [ ] **Step 4: Verify candidate artifacts without reading case failures for tuning**

Run:

```powershell
python -m pytest tests/test_holdout_v2_registry.py tests/test_holdout_v2_validation.py tests/test_build_sealed_holdout_v2_candidate.py tests/test_audit_sealed_holdout_v2.py tests/test_build_sealed_holdout_v2_review.py -q
git diff --check
```

Expected: tests pass and candidate artifact formatting is valid.

- [ ] **Step 5: Commit candidate and stop**

```powershell
git add data/laws/workspace_v2/eval/sealed_holdout_v2/candidate
git commit -m "test(eval): prepare holdout v2 human review"
```

Stop here and give the user the path to `review.html`. Do not freeze and do not invoke the official runner until the required human decisions file exists and passes validation.

---

## Final implementation verification checklist

- [ ] Every new behavior was introduced by a test that failed first.
- [ ] No official holdout run occurred during implementation or dry-run.
- [ ] Candidate has exactly 60 cases and exact category quotas.
- [ ] Registry reports zero known question/chunk/source-group/profile overlap.
- [ ] Both audit files contain exactly one verdict for every case.
- [ ] Review queue contains all flagged cases and at least 12 deterministic sample cases.
- [ ] Frozen and official-run directories do not exist before human review approval.
- [ ] All listed unit/regression tests pass.
- [ ] `git diff --check` passes.
- [ ] `graphify update .` has been run after code changes.
- [ ] Commit hashes and artifact paths are recorded in the thesis evidence index.
