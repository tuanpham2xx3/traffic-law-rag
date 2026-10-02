"""Safe, minimal BE15 payload helpers for an RF15 pending leaf."""
from __future__ import annotations

import re
from typing import Any

RF15_PENDING_INTENT = "rf15_leaf_v1"
RF15_PENDING_PREFIX = "__rf15_"


def storage_slots(*, original_message: str, pending: dict[str, Any]) -> dict[str, str]:
    """Return encrypted-slot payload; no citations/evidence are persisted."""
    return {
        "__original_message": original_message[:2000],
        f"{RF15_PENDING_PREFIX}case_id": str(pending["case_id"]),
        f"{RF15_PENDING_PREFIX}issue_id": str(pending["issue_id"]),
        f"{RF15_PENDING_PREFIX}clarification_key": str(pending["clarification_key"]),
        f"{RF15_PENDING_PREFIX}missing_slots": ",".join(str(slot) for slot in pending.get("missing_slots") or ()),
    }


def resolve_reply(*, stored_slots: dict[str, str], message: str) -> tuple[dict[str, str], dict[str, Any] | None]:
    """Accept only deterministic material values for the pending RF15 leaf."""
    missing = tuple(value for value in stored_slots.get(f"{RF15_PENDING_PREFIX}missing_slots", "").split(",") if value)
    values = dict(stored_slots)
    if missing == ("speed_excess_kmh",):
        # This is a typed continuation slot, not a fresh legal query. Parse
        # only the requested scalar instead of invoking the legacy parser.
        match = re.search(r"(?<!\d)(\d+(?:[,.]\d+)?)\s*(?:km\s*/?\s*h|kmh)\b", message.casefold())
        speed = float(match.group(1).replace(",", ".")) if match else None
        if speed is None:
            return values, None
        values[f"{RF15_PENDING_PREFIX}speed_excess_kmh"] = f"{speed:g}"
    else:
        return values, None
    return values, {
        "case_id": values.get(f"{RF15_PENDING_PREFIX}case_id", ""),
        "issue_id": values.get(f"{RF15_PENDING_PREFIX}issue_id", ""),
        "clarification_key": values.get(f"{RF15_PENDING_PREFIX}clarification_key", ""),
        "missing_slots": list(missing),
    }


def resumed_query(stored_slots: dict[str, str]) -> str:
    original = stored_slots.get("__original_message", "")
    speed = stored_slots.get(f"{RF15_PENDING_PREFIX}speed_excess_kmh", "")
    return f"{original}\nVuot toc do {speed} km/h.".strip()
