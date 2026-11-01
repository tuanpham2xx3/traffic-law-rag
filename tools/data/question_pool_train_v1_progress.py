from __future__ import annotations

from datetime import datetime
from typing import Iterable


SCOPE_SIZE = 120
MINIMUM_THROUGHPUT = 15.0
FINAL_STATES = {"verified", "blocked", "admitted"}


def _parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timestamp_timezone_required")
    return parsed


def compute_progress(controller_rows: Iterable[dict], receipts: Iterable[dict]) -> dict:
    rows = list(controller_rows)
    receipts = list(receipts)
    reviewed_ids = {r.get("source_unit_id") for r in receipts}
    final_ids = {r.get("source_unit_id") for r in rows if r.get("state") in FINAL_STATES}
    reviewed = len(final_ids)
    checkpoint_status = {
        str(target): "passed" if reviewed >= target else "not_reached"
        for target in (20, 60, 120)
    }

    throughput = None
    gate = "NOT_REACHED"
    allowed = True
    if reviewed >= 20:
        by_id: dict[str, str] = {}
        try:
            for receipt in receipts:
                source_id = receipt.get("source_unit_id")
                if source_id in by_id:
                    raise ValueError("duplicate_receipt_source_id")
                if source_id not in final_ids:
                    continue
                by_id[source_id] = receipt["reviewed_at"]
            if len(by_id) < 20:
                raise ValueError("fewer_than_20_timed_final_receipts")
            first_twenty = list(by_id.items())[:20]
            starts = [_parse_time(receipt["review_started_at"]) for receipt in receipts if receipt.get("source_unit_id") in {source_id for source_id, _ in first_twenty}]
            ends = [_parse_time(by_id[source_id]) for source_id, _ in first_twenty]
            elapsed = (max(ends) - min(starts)).total_seconds() / 3600
            if elapsed <= 0:
                raise ValueError("nonpositive_elapsed_time")
            throughput = round(20 / elapsed, 2)
            if throughput < MINIMUM_THROUGHPUT:
                gate = "STOP_NOT_MET_THROUGHPUT"
                allowed = False
            else:
                gate = "PASS_THROUGHPUT"
        except (KeyError, TypeError, ValueError, OverflowError):
            gate = "STOP_NOT_MET_INVALID_TIMESTAMPS"
            allowed = False

    return {
        "scope_body_count": len(rows),
        "reviewed_body_count": reviewed,
        "progress_percent": round(100 * reviewed / len(rows), 2) if rows else 0.0,
        "unreceipted_final_state_count": len(final_ids - reviewed_ids),
        "checkpoint_status": checkpoint_status,
        "throughput_bodies_per_hour": throughput,
        "throughput_gate": gate,
        "minimum_throughput_bodies_per_hour": MINIMUM_THROUGHPUT,
        "next_batch_allowed": allowed,
    }
