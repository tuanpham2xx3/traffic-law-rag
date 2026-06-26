"""Gold Question v2 schema, workflow, integrity and deterministic answer checks."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, asdict
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Iterable

import yaml


SCHEMA_PATH = Path("evals/gold/schema-v2.yaml")
TAXONOMY_PATH = Path("evals/gold/taxonomy.yaml")
WORKFLOW_PATH = Path("evals/workflow/gold-authoring.yaml")
CHUNKS_PATH = Path("data/laws/chunks/corpus_v1_chunks.jsonl")


@dataclass(frozen=True)
class Issue:
    code: str
    severity: str
    message: str
    case_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def load_cases(paths: Iterable[Path]) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    for path in paths:
        raw = load_yaml(path)
        for case in raw.get("cases") or []:
            item = dict(case)
            item["_source_path"] = str(path)
            cases.append(item)
    return cases


def corpus_chunk_ids(path: Path = CHUNKS_PATH) -> set[str]:
    ids: set[str] = set()
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                ids.add(str(json.loads(line)["chunk_id"]))
    return ids


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFD", value.casefold())
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def stable_checksum(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _case_id(case: dict[str, Any]) -> str:
    return str(case.get("id") or "<missing>")


def validate_case(
    case: dict[str, Any],
    *,
    schema: dict[str, Any],
    taxonomy: dict[str, Any],
    known_chunk_ids: set[str],
    require_approval: bool = False,
) -> list[Issue]:
    issues: list[Issue] = []
    case_id = _case_id(case)
    for field in schema.get("required_case_fields") or []:
        if field not in case or case[field] is None:
            issues.append(Issue("missing_field", "critical", f"missing required field: {field}", case_id))

    controlled = schema.get("controlled_vocabulary") or {}
    for field in ("split", "status", "reasoning_type", "difficulty"):
        if field in case and case[field] not in (controlled.get(field) or []):
            issues.append(Issue("invalid_vocabulary", "critical", f"invalid {field}: {case[field]}", case_id))

    if case.get("domain") not in set(taxonomy.get("domains") or []):
        issues.append(Issue("invalid_domain", "critical", f"unknown domain: {case.get('domain')}", case_id))

    if not isinstance(case.get("answerable"), bool):
        issues.append(Issue("invalid_answerable", "critical", "answerable must be boolean", case_id))

    relevant = case.get("relevant_chunk_ids") or []
    missing_chunks = sorted(set(map(str, relevant)) - known_chunk_ids)
    if missing_chunks:
        issues.append(Issue("missing_chunk", "critical", f"missing chunk ids: {missing_chunks[:5]}", case_id))

    if case.get("answerable") and not relevant:
        issues.append(Issue("missing_source", "critical", "answerable case has no relevant chunks", case_id))
    if case.get("answerable") and not str(case.get("expected_answer") or "").strip():
        issues.append(Issue("missing_answer", "critical", "answerable case has no expected answer", case_id))
    if not case.get("answerable") and not case.get("unanswerable_reason"):
        issues.append(Issue("missing_refusal_reason", "critical", "unanswerable case needs unanswerable_reason", case_id))

    for idx, fact in enumerate(case.get("required_facts") or []):
        if isinstance(fact, str):
            issues.append(Issue("legacy_fact", "high", f"required_fact[{idx}] must be an object", case_id))
            continue
        if not str(fact.get("text") or "").strip():
            issues.append(Issue("missing_fact_text", "critical", f"required_fact[{idx}] has no text", case_id))
        support = set(map(str, fact.get("supported_by") or []))
        if case.get("answerable") and not support:
            issues.append(Issue("missing_fact_support", "critical", f"required_fact[{idx}] has no support", case_id))
        if not support <= known_chunk_ids:
            issues.append(Issue("invalid_fact_support", "critical", f"required_fact[{idx}] references missing chunks", case_id))

    review = case.get("review") or {}
    for field in schema.get("review_fields") or []:
        if field not in review:
            issues.append(Issue("missing_review_field", "critical", f"review missing {field}", case_id))
    if require_approval:
        if review.get("devil_advocate_status") != "passed":
            issues.append(Issue("adversarial_not_passed", "critical", "devil advocate review not passed", case_id))
        if review.get("source_check_status") != "passed":
            issues.append(Issue("source_not_passed", "critical", "source check not passed", case_id))
        if review.get("human_approval") != "approved" or not review.get("reviewer"):
            issues.append(Issue("human_not_approved", "critical", "human approval is required", case_id))

    provenance = case.get("source_provenance") or {}
    for field in schema.get("source_provenance_fields") or []:
        if field not in provenance:
            issues.append(Issue("missing_provenance", "critical", f"source_provenance missing {field}", case_id))

    if case.get("reasoning_type") == "multi_hop" and len(relevant) < 2:
        issues.append(Issue("insufficient_hops", "high", "multi_hop case needs at least two relevant chunks", case_id))
    if case.get("reasoning_type") == "temporal" and not case.get("as_of_date"):
        issues.append(Issue("missing_as_of_date", "critical", "temporal case needs as_of_date", case_id))
    return issues


def duplicate_issues(cases: list[dict[str, Any]], *, fuzzy_threshold: float = 0.94) -> list[Issue]:
    issues: list[Issue] = []
    ids: dict[str, str] = {}
    intents: dict[str, tuple[str, str]] = {}
    normalized: list[tuple[str, str, str, str, str]] = []
    for case in cases:
        case_id = _case_id(case)
        split = str(case.get("split") or "")
        question = normalize_text(str(case.get("question") or ""))
        if case_id in ids:
            issues.append(Issue("duplicate_id", "critical", f"duplicate id also in {ids[case_id]}", case_id))
        ids[case_id] = str(case.get("_source_path") or "")
        intent = str(case.get("intent_id") or "")
        if intent in intents and intents[intent][0] != split:
            issues.append(Issue("split_leakage", "critical", f"intent {intent} occurs in {intents[intent][0]} and {split}", case_id))
        elif intent:
            intents[intent] = (split, case_id)
        normalized.append((case_id, split, intent, str(case.get("intent_group_id") or ""), question))

    for idx, (left_id, left_split, left_intent, left_group, left_q) in enumerate(normalized):
        if not left_q:
            continue
        for right_id, right_split, right_intent, right_group, right_q in normalized[idx + 1 :]:
            if not right_q:
                continue
            if left_group and left_group == right_group and left_split == right_split:
                continue
            ratio = SequenceMatcher(None, left_q, right_q).ratio()
            if left_q == right_q:
                severity = "critical" if left_split != right_split else "high"
                issues.append(Issue("exact_duplicate_question", severity, f"same question as {right_id}", left_id))
            elif ratio >= fuzzy_threshold and left_intent != right_intent:
                severity = "critical" if left_split != right_split else "medium"
                issues.append(Issue("near_duplicate_question", severity, f"similarity {ratio:.3f} with {right_id}", left_id))
    return issues


def workflow_transition_allowed(current: str, target: str, workflow_path: Path = WORKFLOW_PATH) -> bool:
    workflow = load_yaml(workflow_path)
    return target in ((workflow.get("states") or {}).get(current) or [])


def review_log_issues(cases: list[dict[str, Any]], review_log: dict[str, Any]) -> list[Issue]:
    """Validate review evidence and separation of duties for reviewed cases."""
    issues: list[Issue] = []
    by_case: dict[str, list[dict[str, Any]]] = {}
    for review in review_log.get("reviews") or []:
        by_case.setdefault(str(review.get("case_id") or ""), []).append(review)
    for case in cases:
        case_id = _case_id(case)
        author = str((case.get("source_provenance") or {}).get("author") or "")
        review = case.get("review") or {}
        records = by_case.get(case_id, [])
        roles = {str(row.get("role")): row for row in records if row.get("verdict") == "passed"}
        if review.get("devil_advocate_status") == "passed" and "devils_advocate" not in roles:
            issues.append(Issue("missing_review_evidence", "critical", "missing passed devil advocate review record", case_id))
        if review.get("source_check_status") == "passed" and "source_verifier" not in roles:
            issues.append(Issue("missing_review_evidence", "critical", "missing passed source verifier record", case_id))
        if review.get("human_approval") == "approved" and "human_approver" not in roles:
            issues.append(Issue("missing_review_evidence", "critical", "missing human approval record", case_id))
        for row in records:
            reviewer = str(row.get("reviewer") or "")
            role = str(row.get("role") or "")
            if author and reviewer == author and role in {"source_verifier", "human_approver"}:
                issues.append(Issue("separation_of_duties", "critical", f"author cannot act as {role}", case_id))
    return issues


def token_recall(expected: str, actual: str) -> float:
    expected_tokens = set(normalize_text(expected).split())
    actual_tokens = set(normalize_text(actual).split())
    if not expected_tokens:
        return 1.0
    return len(expected_tokens & actual_tokens) / len(expected_tokens)


def evaluate_answer(
    case: dict[str, Any],
    answer: str,
    *,
    citations: Iterable[str] = (),
    refused: bool | None = None,
    fact_threshold: float = 0.8,
    forbidden_threshold: float = 0.9,
) -> dict[str, Any]:
    facts = case.get("required_facts") or []
    fact_rows = []
    for fact in facts:
        text = fact if isinstance(fact, str) else str(fact.get("text") or "")
        recall = token_recall(text, answer)
        fact_rows.append({"text": text, "recall": recall, "passed": recall >= fact_threshold})

    forbidden_rows = []
    for claim in case.get("forbidden_claims") or []:
        text = claim if isinstance(claim, str) else str(claim.get("text") or "")
        recall = token_recall(text, answer)
        forbidden_rows.append({"text": text, "recall": recall, "triggered": recall >= forbidden_threshold})

    expected_citations = set(map(str, case.get("expected_citations") or []))
    actual_citations = set(map(str, citations))
    citation_recall = len(expected_citations & actual_citations) / len(expected_citations) if expected_citations else 1.0
    citation_precision = len(expected_citations & actual_citations) / len(actual_citations) if actual_citations else (1.0 if not expected_citations else 0.0)

    if refused is None:
        folded = normalize_text(answer)
        refused = any(phrase in folded for phrase in ("khong du can cu", "khong tim thay can cu", "ngoai pham vi", "khong the ket luan"))
    expected_refusal = not bool(case.get("answerable"))
    return {
        "case_id": _case_id(case),
        "required_fact_recall": sum(1 for row in fact_rows if row["passed"]) / len(fact_rows) if fact_rows else 1.0,
        "forbidden_claim_rate": sum(1 for row in forbidden_rows if row["triggered"]) / len(forbidden_rows) if forbidden_rows else 0.0,
        "citation_recall": citation_recall,
        "citation_precision": citation_precision,
        "refusal_correct": bool(refused) == expected_refusal,
        "facts": fact_rows,
        "forbidden_claims": forbidden_rows,
    }


def summarize_dataset(cases: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "entry_count": len(cases),
        "intent_count": len({case.get("intent_id") for case in cases if case.get("intent_id")}),
        "retrieval_eligible_count": sum(bool(case.get("relevant_chunk_ids")) for case in cases),
        "answerable_count": sum(case.get("answerable") is True for case in cases),
        "unanswerable_count": sum(case.get("answerable") is False for case in cases),
        "by_split": dict(Counter(str(case.get("split")) for case in cases)),
        "by_domain": dict(Counter(str(case.get("domain")) for case in cases)),
        "by_reasoning_type": dict(Counter(str(case.get("reasoning_type")) for case in cases)),
        "by_status": dict(Counter(str(case.get("status")) for case in cases)),
    }
