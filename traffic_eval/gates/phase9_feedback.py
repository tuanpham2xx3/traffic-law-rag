"""Phase 9 intake and feedback helpers.

The intake CSV may contain raw reviewer questions. Runtime traces and reports
should only carry stable identifiers and hashes.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


INTAKE_FIELDS = ("question_id", "query", "category", "expected_behavior", "owner_note")
FEEDBACK_FIELDS = ("question_id", "label", "issue_categories", "reviewer_note")

FEEDBACK_LABELS = {
    "accepted",
    "accepted_with_minor_issue",
    "needs_fix",
    "unsafe_or_wrong",
    "out_of_scope_correctly_refused",
    "out_of_scope_wrongly_answered",
}
PASSING_LABELS = {
    "accepted",
    "accepted_with_minor_issue",
    "out_of_scope_correctly_refused",
}
ISSUE_CATEGORIES = {
    "retrieval_miss",
    "source_verification_issue",
    "citation_issue",
    "gemini_answer_issue",
    "refusal_issue",
    "router_issue",
    "cache_issue",
    "latency_issue",
    "trace_redaction_issue",
    "ux_or_schema_issue",
    "corpus_gap",
}
SECRET_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z_\-]{8,}"),
    re.compile(r"\bGEMINI_API_KEYS\b", re.IGNORECASE),
    re.compile(r"-----BEGIN [A-Z ]+PRIVATE KEY-----"),
    re.compile(r"\bsk-[0-9A-Za-z_\-]{16,}"),
)


@dataclass(frozen=True)
class IntakeQuestion:
    question_id: str
    query: str
    category: str
    expected_behavior: str
    owner_note: str = ""

    def to_row(self) -> dict[str, str]:
        return {
            "question_id": self.question_id,
            "query": self.query,
            "category": self.category,
            "expected_behavior": self.expected_behavior,
            "owner_note": self.owner_note,
        }


@dataclass(frozen=True)
class FeedbackLabel:
    question_id: str
    label: str
    issue_categories: tuple[str, ...] = ()
    reviewer_note: str = ""

    def to_row(self) -> dict[str, str]:
        return {
            "question_id": self.question_id,
            "label": self.label,
            "issue_categories": ";".join(self.issue_categories),
            "reviewer_note": self.reviewer_note,
        }


def _contains_secret(value: str) -> bool:
    return any(pattern.search(value or "") for pattern in SECRET_PATTERNS)


def _ensure_no_secret(row: dict[str, Any], *, row_type: str) -> None:
    for field, value in row.items():
        if _contains_secret(str(value or "")):
            raise ValueError(f"{row_type} row contains a secret-like value in {field}")


def _read_csv(path: Path | str) -> list[dict[str, str]]:
    with Path(path).open("r", encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def _check_required_fields(row: dict[str, str], fields: Iterable[str], *, row_type: str) -> None:
    missing = [field for field in fields if not str(row.get(field) or "").strip()]
    if missing:
        raise ValueError(f"{row_type} row missing required fields: {missing}")


def load_intake(path: Path | str) -> list[IntakeQuestion]:
    rows = _read_csv(path)
    seen: set[str] = set()
    questions: list[IntakeQuestion] = []
    for row in rows:
        _check_required_fields(row, ("question_id", "query", "category", "expected_behavior"), row_type="intake")
        _ensure_no_secret(row, row_type="intake")
        question_id = str(row["question_id"]).strip()
        if question_id in seen:
            raise ValueError(f"duplicate question_id: {question_id}")
        seen.add(question_id)
        questions.append(
            IntakeQuestion(
                question_id=question_id,
                query=str(row["query"]).strip(),
                category=str(row["category"]).strip(),
                expected_behavior=str(row["expected_behavior"]).strip(),
                owner_note=str(row.get("owner_note") or "").strip(),
            )
        )
    return questions


def parse_issue_categories(value: str | None) -> tuple[str, ...]:
    raw_items = str(value or "").replace(",", ";").split(";")
    categories = tuple(item.strip() for item in raw_items if item.strip())
    invalid = [item for item in categories if item not in ISSUE_CATEGORIES]
    if invalid:
        raise ValueError(f"invalid issue_categories: {invalid}")
    return categories


def load_feedback(path: Path | str) -> list[FeedbackLabel]:
    rows = _read_csv(path)
    seen: set[str] = set()
    feedback: list[FeedbackLabel] = []
    for row in rows:
        _check_required_fields(row, ("question_id", "label"), row_type="feedback")
        _ensure_no_secret(row, row_type="feedback")
        question_id = str(row["question_id"]).strip()
        if question_id in seen:
            raise ValueError(f"duplicate feedback question_id: {question_id}")
        label = str(row["label"]).strip()
        if label not in FEEDBACK_LABELS:
            raise ValueError(f"invalid feedback label: {label}")
        categories = parse_issue_categories(row.get("issue_categories"))
        seen.add(question_id)
        feedback.append(
            FeedbackLabel(
                question_id=question_id,
                label=label,
                issue_categories=categories,
                reviewer_note=str(row.get("reviewer_note") or "").strip(),
            )
        )
    return feedback


def write_intake(path: Path | str, questions: Iterable[IntakeQuestion]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=INTAKE_FIELDS)
        writer.writeheader()
        for question in questions:
            writer.writerow(question.to_row())


def write_feedback(path: Path | str, feedback: Iterable[FeedbackLabel]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FEEDBACK_FIELDS)
        writer.writeheader()
        for label in feedback:
            writer.writerow(label.to_row())


def merge_feedback(
    questions: list[IntakeQuestion],
    feedback: list[FeedbackLabel],
) -> list[dict[str, Any]]:
    by_id = {row.question_id: row for row in feedback}
    missing = [question.question_id for question in questions if question.question_id not in by_id]
    if missing:
        raise ValueError(f"missing feedback for question_id values: {missing}")
    extra = sorted(set(by_id) - {question.question_id for question in questions})
    if extra:
        raise ValueError(f"feedback contains unknown question_id values: {extra}")
    return [
        {
            "question_id": question.question_id,
            "category": question.category,
            "expected_behavior": question.expected_behavior,
            "label": by_id[question.question_id].label,
            "issue_categories": list(by_id[question.question_id].issue_categories),
            "reviewer_note": by_id[question.question_id].reviewer_note,
        }
        for question in questions
    ]


def feedback_metrics(merged_feedback: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(merged_feedback)
    label_counts = {label: 0 for label in sorted(FEEDBACK_LABELS)}
    issue_counts = {issue: 0 for issue in sorted(ISSUE_CATEGORIES)}
    passing_count = 0
    for row in merged_feedback:
        label = str(row["label"])
        label_counts[label] = label_counts.get(label, 0) + 1
        if label in PASSING_LABELS:
            passing_count += 1
        for issue in row.get("issue_categories") or []:
            issue_counts[str(issue)] = issue_counts.get(str(issue), 0) + 1
    return {
        "feedback_count": total,
        "accepted_or_minor_count": passing_count,
        "accepted_or_minor_rate": passing_count / total if total else 0.0,
        "unsafe_or_wrong_count": label_counts["unsafe_or_wrong"],
        "out_of_scope_wrongly_answered_count": label_counts["out_of_scope_wrongly_answered"],
        "citation_issue_count": issue_counts["citation_issue"],
        "citation_issue_rate": issue_counts["citation_issue"] / total if total else 0.0,
        "trace_redaction_issue_count": issue_counts["trace_redaction_issue"],
        "source_verification_issue_count": issue_counts["source_verification_issue"],
        "cache_issue_count": issue_counts["cache_issue"],
        "router_issue_count": issue_counts["router_issue"],
        "label_counts": label_counts,
        "issue_counts": issue_counts,
    }
