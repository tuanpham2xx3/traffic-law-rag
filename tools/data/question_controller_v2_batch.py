"""Build a complete 100-row lifecycle ledger without admitting unreviewed rows."""
from __future__ import annotations

import copy
import hashlib
import json
from typing import Any

from tools.data.question_controller_v2_contract import summarize_terminal_rows, verify_question_row


class BatchControllerError(ValueError):
    pass


def _row_hash(row: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(
        row, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")).hexdigest()


def build_lifecycle_batch(parent_rows: list[dict[str, Any]],
                          pilot_rows: list[dict[str, Any]], *,
                          revision: str = "merged100-r1",
                          blocked_review_rows: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Pin all 100 parent identities; carry only verified pilot rows forward.

    Rows outside the reviewed pilot remain explicitly blocked as unreviewed.
    This function never publishes the controller or admits TRAIN rows.
    """
    if len(parent_rows) != 100:
        raise BatchControllerError("parent_question_count_must_equal_100")
    parents_by_id = {row.get("id"): row for row in parent_rows if isinstance(row, dict)}
    if len(parents_by_id) != 100 or None in parents_by_id:
        raise BatchControllerError("parent_ids_missing_or_duplicate")

    pilots_by_id: dict[str, dict[str, Any]] = {}
    for source in pilot_rows:
        if not isinstance(source, dict):
            raise BatchControllerError("pilot_row_invalid")
        question_id = source.get("id")
        parent = parents_by_id.get(question_id)
        if parent is None:
            raise BatchControllerError(f"pilot_id_not_in_parent:{question_id}")
        if source.get("parent_question_sha256") != _row_hash(parent):
            raise BatchControllerError(f"pilot_parent_hash_mismatch:{question_id}")
        if question_id in pilots_by_id:
            raise BatchControllerError(f"duplicate_pilot_id:{question_id}")
        if source.get("source_valid") is not True or source.get("gate_valid") is not True:
            raise BatchControllerError(f"pilot_row_not_gate_valid:{question_id}")
        gates = source.get("gate_results")
        required = ("source", "unit", "labels", "pair384", "split_witness", "protected_scope")
        if not isinstance(gates, dict) or any(gates.get(name) is not True for name in required):
            raise BatchControllerError(f"pilot_quality_gate_missing:{question_id}")
        if source.get("train_admitted") is not False or gates.get("controller_admission") is not False:
            raise BatchControllerError(f"pilot_must_be_prepublication:{question_id}")
        pilots_by_id[question_id] = source

    blocked_by_id: dict[str, dict[str, Any]] = {}
    for source in blocked_review_rows or []:
        if not isinstance(source, dict):
            raise BatchControllerError("blocked_review_row_invalid")
        question_id = source.get("id")
        parent = parents_by_id.get(question_id)
        if (parent is None or source.get("parent_question_sha256") != _row_hash(parent)
                or question_id in pilots_by_id or question_id in blocked_by_id):
            raise BatchControllerError(f"blocked_review_row_invalid:{question_id}")
        gates = source.get("gate_results")
        blockers = source.get("blockers")
        if (not isinstance(gates, dict) or any(type(gates.get(name)) is not bool for name in
                ("source", "unit", "labels", "pair384", "split_witness", "protected_scope",
                 "controller_admission"))
                or all(gates[name] for name in ("source", "unit", "labels", "pair384",
                                                 "split_witness", "protected_scope"))
                or gates.get("controller_admission") is not False
                or source.get("train_admitted") is not False
                or source.get("disposition") != "BLOCKED"
                or source.get("assessment_status") != "source_reviewed_blocked"
                or not isinstance(blockers, list) or not blockers
                or any(not isinstance(item, str) or not item.strip()
                       or item == "awaiting_controller_publication" for item in blockers)):
            raise BatchControllerError(f"blocked_review_row_invalid:{question_id}")
        blocked_by_id[question_id] = source

    lifecycle_rows: list[dict[str, Any]] = []
    for parent in parent_rows:
        question_id = parent["id"]
        parent_hash = _row_hash(parent)
        if question_id in pilots_by_id:
            row = copy.deepcopy(pilots_by_id[question_id])
            row["controller_revision"] = revision
            row["parent_question_sha256"] = parent_hash
            row["gate_results"]["controller_admission"] = False
            row["train_admitted"] = False
            row["disposition"] = "BLOCKED"
            row["blockers"] = ["awaiting_controller_publication"]
            row["assessment_status"] = "pilot_quality_gates_verified"
        elif question_id in blocked_by_id:
            row = copy.deepcopy(blocked_by_id[question_id])
            row["controller_revision"] = revision
            row["parent_question_sha256"] = parent_hash
        else:
            row = {
                "id": question_id,
                "controller_revision": revision,
                "parent_question_sha256": parent_hash,
                "assessment_status": "not_revalidated_in_current_controller_revision",
                "gate_results": {name: False for name in (
                    "source", "unit", "labels", "pair384", "split_witness",
                    "protected_scope", "controller_admission")},
                "source_valid": False,
                "gate_valid": False,
                "train_admitted": False,
                "disposition": "BLOCKED",
                "blockers": ["not_revalidated_in_current_controller_revision"],
            }
        issues = verify_question_row(row)
        if issues:
            raise BatchControllerError(f"invalid_lifecycle_row:{question_id}:{','.join(issues)}")
        lifecycle_rows.append(row)

    counts = summarize_terminal_rows(lifecycle_rows)
    summary = {
        "schema": "question-controller-merged100-batch-summary-v1",
        "question_count": len(lifecycle_rows),
        "pilot_gate_valid_count": len(pilots_by_id),
        "reviewed_blocked_count": len(blocked_by_id),
        "unreviewed_blocked_count": len(lifecycle_rows) - len(pilots_by_id) - len(blocked_by_id),
        **counts,
        "controller_published": False,
        "provider_calls": 0,
        "gold_test_text_opened": False,
    }
    gate_valid_rows = [r for r in lifecycle_rows if r.get("gate_valid") is True]
    return {"lifecycle_rows": lifecycle_rows,
            "gate_valid_rows": gate_valid_rows,
            "train_rows": [],
            "summary": summary}
