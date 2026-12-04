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
    # Preserve semantic equivalence before punctuation is discarded:
    # ``6.000.000 đồng`` and ``6 triệu đồng`` should score as the same amount.
    value = re.sub(
        r"(?<!\d)(\d{1,3})(?:[.\s]000){2}(?!\d)",
        r"\1 triệu",
        str(value),
    )
    value = unicodedata.normalize("NFD", value.casefold()).replace("đ", "d")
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


def _evaluation_normalized(value: str) -> str:
    """Normalize integer zero padding only in evaluation, not serving input."""
    return re.sub(r'\b0+(\d+)\b', lambda match: str(int(match.group(0))), normalize_text(value))


def token_recall(expected: str, actual: str) -> float:
    expected_tokens = set(_evaluation_normalized(expected).split())
    actual_tokens = set(_evaluation_normalized(actual).split())
    if not expected_tokens:
        return 1.0
    return len(expected_tokens & actual_tokens) / len(expected_tokens)


def _numeric_fact_covered(expected: str, actual: str, *, lexical_recall: float) -> bool:
    """Accept a fact whose complete numeric contract is present.

    Legal answers commonly spell the same money band as either ``6–8 triệu``
    or ``6.000.000 đến 8.000.000``.  Requiring every surrounding prose token
    makes a correct answer fail because of harmless wording differences.  The
    lexical floor prevents an unrelated list containing the same numbers from
    passing.
    """
    expected_numbers = set(re.findall(r"\b\d+(?:[.,]\d+)?\b", _evaluation_normalized(expected)))
    actual_numbers = set(re.findall(r"\b\d+(?:[.,]\d+)?\b", _evaluation_normalized(actual)))
    return len(expected_numbers) >= 2 and expected_numbers <= actual_numbers and lexical_recall >= 0.5


_FACT_CONNECTOR_TOKENS = {
    "co", "cua", "cho", "la", "ma", "phai", "thi", "thoi", "gian", "va",
}


def _fact_semantic_tokens(value: str) -> set[str]:
    """Return deterministic content tokens for conservative fact matching.

    This is deliberately not an embedding or LLM judge: benchmark results must
    remain reproducible offline.  Only reviewed legal shorthand and a narrow
    comparative phrase are canonicalized; connector words are then ignored.
    """
    normalized = _evaluation_normalized(value)
    normalized = re.sub(r"\bgplx\b", "giay phep lai xe", normalized)
    normalized = re.sub(r"\btoi thieu\b", "it nhat", normalized)
    return {token for token in normalized.split() if token not in _FACT_CONNECTOR_TOKENS}


def _semantic_fact_covered(expected: str, actual: str, *, lexical_recall: float) -> tuple[bool, float]:
    """Accept conservative paraphrases while preserving legal numeric terms."""
    if lexical_recall < 0.45:
        return False, 0.0
    expected_tokens = _fact_semantic_tokens(expected)
    actual_tokens = _fact_semantic_tokens(actual)
    if not expected_tokens:
        return True, 1.0
    semantic_recall = len(expected_tokens & actual_tokens) / len(expected_tokens)
    if semantic_recall < 0.85:
        return False, semantic_recall

    expected_norm = normalize_text(expected)
    actual_norm = normalize_text(actual)
    numeric_units = re.findall(r"\b(\d+)\s+(phut|gio|ngay|thang|nam|diem|trieu)\b", expected_norm)
    if any(re.search(rf"\b{re.escape(number)}\s+{re.escape(unit)}\b", actual_norm) is None for number, unit in numeric_units):
        return False, semantic_recall

    expected_negations = {token for token in ("khong", "chua") if token in expected_norm.split()}
    if not expected_negations <= set(actual_norm.split()):
        return False, semantic_recall
    return True, semantic_recall


def answer_units(answer: str) -> list[str]:
    units = []
    for line in str(answer or "").splitlines():
        line = line.strip()
        if not line:
            continue
        line = re.sub(r"^\s*[-*]\s*", "", line)
        for part in re.split(r"(?<=[.!?;:])\s+", line):
            part = part.strip()
            if part:
                units.append(part)
    return units or [str(answer or "")]


def _has_scope_mismatch(claim_norm: str, unit_norm: str) -> bool:
    def broad_scope(text: str) -> bool:
        return "toan bo" in text or "tat ca" in text or (
            re.search(r"\bmoi\b", text) is not None and re.search(r"\bdeu\b", text) is not None
        )

    partial_scope = (
        "chi", "cac diem", "diem", "khoan", "dieu 2", "khi", "doi voi",
        "truong hop", "ngoai le", "cong dan viet nam",
    )
    if broad_scope(claim_norm):
        if not broad_scope(unit_norm) and any(scope in unit_norm for scope in partial_scope):
            return True
        if "toan bo" in claim_norm and "toan bo" not in unit_norm and "tat ca" not in unit_norm:
            return True
    return False


def _has_numeric_unit_mismatch(claim_norm: str, unit_norm: str) -> bool:
    for match in re.finditer(r"\b(\d+)\s+([a-z]+)\b", claim_norm):
        number, unit = match.groups()
        if unit in {"phut", "gio", "ngay", "thang", "nam", "diem"}:
            if re.search(rf"\b{re.escape(number)}\s+{re.escape(unit)}\b", unit_norm) is None:
                return True
    return False


def _has_polarity_mismatch(claim_norm: str, unit_norm: str) -> bool:
    # A positive forbidden predicate must not match its explicit denial merely
    # because almost all words overlap. Scope this to the predicate, not every
    # occurrence of "khong" anywhere in a sentence.
    for negation in re.finditer(r"\b(?:khong|chua)(?: duoc|phai|can)? ((?:\w+ ){1,4}\w+)", unit_norm):
        predicate = ' '.join(negation.group(1).split()[:3])
        if any(token in {'khong', 'chua'} for token in predicate.split()):
            continue
        if not re.search(rf"\b{re.escape(predicate)}\b", claim_norm):
            continue
        if re.search(rf"\b(?:khong|chua)(?: duoc|phai|can)? {re.escape(predicate)}\b", claim_norm):
            continue
        occurrences = list(re.finditer(rf"\b{re.escape(predicate)}\b", unit_norm))
        if occurrences and all(re.search(
            r"\b(?:khong|chua)(?: duoc|phai|can)? $", unit_norm[:occurrence.start()]
        ) for occurrence in occurrences):
            return True
    negated_phrases = ("khong can", "khong phai", "khong duoc")
    for phrase in negated_phrases:
        if phrase not in claim_norm:
            continue
        if phrase in unit_norm:
            return False
        if any(word in unit_norm.split() for word in ("phai", "can", "dung", "co")):
            return True
    if "sang hang a" in claim_norm and "khong phai hang a" in unit_norm:
        return True
    if "tru diem" in claim_norm and "khong tru diem" in unit_norm and "khong tru diem" not in claim_norm:
        return True
    if "phuc hoi" in claim_norm and "ngay" in claim_norm and "bao luu" in unit_norm:
        return True
    if "cung" in claim_norm and any(phrase in unit_norm for phrase in ("khac nhau", "khac biet", "trong khi")):
        return True
    if "re trai" in claim_norm and "re phai" in unit_norm and "re trai" not in unit_norm:
        return True
    if "re phai" in claim_norm and "re trai" in unit_norm and "re phai" not in unit_norm:
        return True
    if (
        re.search(r"\bvan dat\b", claim_norm)
        and re.search(r"\b(?:van )?khong dat\b", unit_norm)
    ):
        return True
    if "da co hieu luc" in claim_norm and (
        re.search(r"\b(?:chua|khong)\b.{0,80}\b(?:co|da co) hieu luc\b", unit_norm)
        or re.search(r"\bchua\b.{0,80}\b(?:phat sinh|bat dau|co) hieu luc\b", unit_norm)
        or any(phrase in unit_norm for phrase in ("chua the vien dan", "khong the vien dan"))
    ):
        return True
    # A forbidden claim may share nearly every token with a correct legal
    # answer while reversing the signal's meaning.  In the overtaking rule,
    # a left indicator means that the following vehicle must *not* overtake;
    # token recall alone would otherwise flag the correct negated answer.
    if (
        "re trai" in claim_norm
        and "vuot" in claim_norm
        and any(phrase in unit_norm for phrase in ("chua duoc vuot", "khong duoc vuot"))
    ):
        return True
    return False


def forbidden_claim_match(claim: str, answer: str, *, threshold: float = 0.9) -> dict[str, Any]:
    claim_norm = normalize_text(claim)
    best_recall = 0.0
    for unit in answer_units(answer):
        unit_norm = normalize_text(unit)
        recall = token_recall(claim, unit)
        best_recall = max(best_recall, recall)
        if recall < threshold:
            continue
        # These composite predicates cannot be assembled from unrelated words
        # ("tu" in a range, "dong" in engine, law "hieu luc"). Keep mode and
        # predicate together; keyword overlap alone is not an assertion.
        if any(predicate in claim_norm and predicate not in unit_norm
               for predicate in ('tu dong mat hieu luc', 'het hieu luc ngay')):
            continue
        if _has_scope_mismatch(claim_norm, unit_norm):
            continue
        if _has_numeric_unit_mismatch(claim_norm, unit_norm):
            continue
        if _has_polarity_mismatch(claim_norm, unit_norm):
            continue
        return {"recall": recall, "triggered": True}
    return {"recall": best_recall, "triggered": False}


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
        semantic_passed, semantic_recall = _semantic_fact_covered(text, answer, lexical_recall=recall)
        expected_numbers = set(re.findall(r'\b\d+\b', _evaluation_normalized(text)))
        actual_numbers = set(re.findall(r'\b\d+\b', _evaluation_normalized(answer)))
        numeric_contract_present = expected_numbers <= actual_numbers
        fact_rows.append({
            "text": text,
            "recall": recall,
            "semantic_recall": semantic_recall,
            "numeric_contract_present": numeric_contract_present,
            "passed": numeric_contract_present and (
                recall >= fact_threshold
                or _numeric_fact_covered(text, answer, lexical_recall=recall)
                or semantic_passed
            ),
        })

    forbidden_rows = []
    for claim in case.get("forbidden_claims") or []:
        text = claim if isinstance(claim, str) else str(claim.get("text") or "")
        match = forbidden_claim_match(text, answer, threshold=forbidden_threshold)
        forbidden_rows.append({"text": text, "recall": match["recall"], "triggered": match["triggered"]})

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
