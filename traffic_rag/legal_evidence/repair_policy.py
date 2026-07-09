"""RF11 deterministic repair policy."""

from __future__ import annotations

from typing import Mapping, Any


def choose_repair_action(audit_result: Mapping[str, Any], *, attempts: int) -> str:
    if attempts >= 1:
        return "fail_closed"
    action = str(audit_result.get("repair_action") or "none")
    if action in {"expand_pack", "regenerate_with_pack"}:
        return action
    return "fail_closed" if audit_result.get("passed") is False else "none"

