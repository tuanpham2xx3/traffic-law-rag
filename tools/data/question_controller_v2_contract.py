"""Fail-closed lifecycle contract for source-relative reranker questions."""
from __future__ import annotations

import re
from collections import Counter
from typing import Any


SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
GATE_NAMES = (
    "source",
    "unit",
    "labels",
    "pair384",
    "split_witness",
    "protected_scope",
    "controller_admission",
)
TERMINAL = {"TRAIN_ADMITTED", "BLOCKED"}


class ContractError(ValueError):
    """Raised when a row cannot safely participate in lifecycle metrics."""


def verify_question_row(row: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    if not isinstance(row, dict):
        return ["question_row_invalid"]
    if not isinstance(row.get("id"), str) or not row["id"].strip():
        issues.append("question_id_missing")
    if not SHA256_RE.fullmatch(str(row.get("parent_question_sha256", ""))):
        issues.append("parent_question_sha256_missing_or_invalid")

    gate_results = row.get("gate_results")
    if not isinstance(gate_results, dict):
        gate_results = {}
        issues.append("gate_results_missing_or_invalid")
    for name in GATE_NAMES:
        if type(gate_results.get(name)) is not bool:
            issues.append(f"gate_boolean_invalid:{name}")

    for name in ("source_valid", "gate_valid", "train_admitted"):
        if type(row.get(name)) is not bool:
            issues.append(f"lifecycle_boolean_invalid:{name}")

    if all(type(gate_results.get(name)) is bool for name in GATE_NAMES):
        source_expected = gate_results["source"]
        gate_expected = all(gate_results[name] for name in GATE_NAMES[:-1])
        train_expected = gate_expected and gate_results["controller_admission"]
        if type(row.get("source_valid")) is bool and row["source_valid"] != source_expected:
            issues.append("source_valid_gate_mismatch")
        if type(row.get("gate_valid")) is bool and row["gate_valid"] != gate_expected:
            issues.append("gate_valid_gate_mismatch")
        if type(row.get("train_admitted")) is bool and row["train_admitted"] != train_expected:
            issues.append("train_admitted_without_all_gates")

    disposition = row.get("disposition")
    if disposition not in TERMINAL:
        issues.append("terminal_disposition_invalid")
    else:
        expected_disposition = "TRAIN_ADMITTED" if row.get("train_admitted") is True else "BLOCKED"
        if disposition != expected_disposition:
            issues.append("terminal_disposition_mismatch")

    blockers = row.get("blockers")
    if not isinstance(blockers, list) or any(not isinstance(x, str) or not x.strip() for x in blockers):
        issues.append("blocker_codes_invalid")
    elif disposition == "BLOCKED" and not blockers:
        issues.append("blocked_without_blocker_code")
    elif disposition == "TRAIN_ADMITTED" and blockers:
        issues.append("admitted_row_has_blockers")
    return sorted(set(issues))


def classify_question(row: dict[str, Any]) -> str:
    issues = verify_question_row(row)
    if issues:
        raise ContractError(";".join(issues))
    return row["disposition"]


def summarize_terminal_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Count only verified terminal lifecycle rows, never intermediate flags."""
    counts = Counter()
    blocker_counts = Counter()
    for row in rows:
        classify_question(row)
        counts["source_valid"] += row["source_valid"] is True
        counts["gate_valid"] += row["gate_valid"] is True
        counts["train_admitted"] += row["train_admitted"] is True
        counts["blocked"] += row["disposition"] == "BLOCKED"
        blocker_counts.update(row["blockers"])
    return {
        "source_valid": counts["source_valid"],
        "gate_valid": counts["gate_valid"],
        "train_admitted": counts["train_admitted"],
        "blocked": counts["blocked"],
        "blocker_counts": dict(sorted(blocker_counts.items())),
    }
