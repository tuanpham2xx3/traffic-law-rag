from __future__ import annotations

import hashlib
import json
import argparse
from collections import defaultdict
from pathlib import Path
from datetime import datetime, timezone
from typing import Iterable


RECEIPT_SCHEMA = "question-pool-train-v1-review-receipt-v1"
FINAL_DISPOSITIONS = {"verified", "blocked"}


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def validate_receipt(controller_row: dict, receipt: dict) -> list[str]:
    errors: list[str] = []
    if receipt.get("schema") != RECEIPT_SCHEMA:
        errors.append("receipt_schema_mismatch")
    if receipt.get("source_unit_id") != controller_row.get("source_unit_id"):
        errors.append("source_unit_id_mismatch")
    if receipt.get("body_sha256") != controller_row.get("body_sha256"):
        errors.append("body_sha256_mismatch")
    if receipt.get("reviewer") != "Codex /root":
        errors.append("reviewer_must_be_codex_root")
    if type(receipt.get("provider_calls")) is not int or receipt.get("provider_calls") != 0:
        errors.append("provider_calls_must_be_zero")
    if not isinstance(receipt.get("reviewed_at"), str) or not receipt.get("reviewed_at", "").strip():
        errors.append("reviewed_at_required")
    disposition = receipt.get("disposition")
    if disposition not in FINAL_DISPOSITIONS:
        errors.append("invalid_disposition")
    if not isinstance(receipt.get("reason"), str) or not receipt.get("reason", "").strip():
        errors.append("reason_required")
    if receipt.get("train_admitted") is not False:
        errors.append("train_admitted_must_remain_false")

    units = receipt.get("answer_units")
    if not isinstance(units, list):
        errors.append("answer_units_must_be_list")
        return errors
    if disposition == "admitted" and not units:
        errors.append("admitted_requires_answer_units")

    visible_body = controller_row.get("text", "")
    for index, unit in enumerate(units):
        if not isinstance(unit, dict):
            errors.append(f"answer_unit_{index}_must_be_object")
            continue
        if not isinstance(unit.get("unit_id"), str) or not unit.get("unit_id", "").strip():
            errors.append(f"answer_unit_{index}_unit_id_required")
        if not isinstance(unit.get("fact"), str) or not unit.get("fact", "").strip():
            errors.append(f"answer_unit_{index}_fact_required")
        quote = unit.get("exact_quote")
        if not isinstance(quote, str) or not quote.strip() or quote not in visible_body:
            errors.append(f"answer_unit_{index}_quote_not_in_visible_body")
        if not isinstance(quote, str) or unit.get("quote_sha256") != _sha256(quote):
            errors.append(f"answer_unit_{index}_quote_hash_mismatch")
    return errors


def make_receipt(controller_row: dict, review: dict, review_started_at: str, reviewed_at: str) -> dict:
    answer_units = []
    for index, fact in enumerate(review.get("facts", []), start=1):
        quote = controller_row.get("text", "")
        answer_units.append(
            {
                "unit_id": f"{controller_row['source_unit_id']}::answer-unit-{index:02d}",
                "fact": fact,
                "exact_quote": quote,
                "quote_sha256": _sha256(quote),
            }
        )
    return {
        "schema": RECEIPT_SCHEMA,
        "source_unit_id": controller_row["source_unit_id"],
        "body_sha256": controller_row["body_sha256"],
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "review_started_at": review_started_at,
        "reviewed_at": reviewed_at,
        "disposition": review["disposition"],
        "reason": review["reason"],
        "answer_units": answer_units,
        "train_admitted": False,
    }


def reduce_state(controller_rows: Iterable[dict], receipts: Iterable[dict]) -> list[dict]:
    controller_rows = list(controller_rows)
    by_id = {row["source_unit_id"]: row for row in controller_rows}
    grouped: dict[str, dict[str, dict]] = defaultdict(dict)
    for receipt in receipts:
        source_id = receipt.get("source_unit_id")
        row = by_id.get(source_id)
        if row is None:
            raise ValueError(f"unknown_source_unit_id:{source_id}")
        errors = validate_receipt(row, receipt)
        if errors:
            raise ValueError(f"invalid_receipt:{source_id}:{','.join(errors)}")
        digest = _sha256(json.dumps(receipt, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
        grouped[source_id][digest] = receipt

    reduced = []
    for row in controller_rows:
        item = dict(row)
        variants = grouped.get(row["source_unit_id"], {})
        if len(variants) > 1:
            raise ValueError(f"conflicting_receipts:{row['source_unit_id']}")
        if variants:
            digest, receipt = next(iter(variants.items()))
            item["state"] = receipt["disposition"]
            item["review_receipt_sha256"] = digest
            item["review_reason"] = receipt["reason"]
            item["answer_units"] = receipt["answer_units"]
            item["train_admitted"] = False
        reduced.append(item)
    return reduced


def persist_receipt(path: Path, controller_row: dict, receipt: dict) -> str:
    errors = validate_receipt(controller_row, receipt)
    if errors:
        raise ValueError(f"invalid_receipt:{controller_row.get('source_unit_id')}:{','.join(errors)}")
    serialized = json.dumps(receipt, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = _sha256(serialized)
    existing = []
    if path.exists():
        existing = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    for old in existing:
        if old.get("source_unit_id") != receipt["source_unit_id"]:
            continue
        old_serialized = json.dumps(old, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        if _sha256(old_serialized) == digest:
            return digest
        raise ValueError(f"conflicting_existing_receipt:{receipt['source_unit_id']}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(serialized + "\n")
        stream.flush()
    return digest


def materialize_decisions(controller_path: Path, decisions_path: Path, output_path: Path, review_started_at: str, reviewed_at: str) -> dict:
    controller = [json.loads(line) for line in controller_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    decisions = [json.loads(line) for line in decisions_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    by_id = {row["source_unit_id"]: row for row in controller}
    if len(by_id) != len(controller):
        raise ValueError("duplicate_controller_source_id")
    seen = set()
    for decision in decisions:
        source_id = decision.get("source_unit_id")
        if source_id in seen:
            raise ValueError(f"duplicate_decision_source_id:{source_id}")
        seen.add(source_id)
        row = by_id.get(source_id)
        if row is None:
            raise ValueError(f"unknown_decision_source_id:{source_id}")
        receipt = make_receipt(row, decision, review_started_at, reviewed_at)
        persist_receipt(output_path, row, receipt)
    return {"decisions_materialized": len(decisions), "output": str(output_path)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--controller", type=Path, required=True)
    parser.add_argument("--decisions", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--started-at", required=True)
    parser.add_argument("--reviewed-at", required=True)
    args = parser.parse_args()
    result = materialize_decisions(args.controller, args.decisions, args.output, args.started_at, args.reviewed_at)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
