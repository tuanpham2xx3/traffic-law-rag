"""Semantic safety checks for one RF15 multi-issue answer leaf."""
from __future__ import annotations

import re
import unicodedata
from typing import Any

from .legal_evidence_profiles import profile_citation_issue


ACTION_ANCHORS: dict[str, tuple[str, ...]] = {
    "traffic_light_violation": ("den do", "tin hieu giao thong", "khong chap hanh hieu lenh"),
    "over_passenger_limit": ("cho qua so nguoi", "cho qua", "qua so nguoi", "cho theo tu 03 nguoi", "tu 03 nguoi tro len"),
    "helmet_violation": ("mu bao hiem", "khong doi mu"),
    # "báo hiệu" alone occurs in the reviewed wrong-lane provision (for
    # example, "không có tín hiệu báo trước").  It is not enough to prove a
    # separate turn-signal offence and previously caused a valid wrong-lane
    # leaf to reject itself as cross-action evidence.
    "missing_turn_signal_penalty": ("xi nhan", "tin hieu bao re", "khong co tin hieu bao re"),
    "no_driver_license": (
        "khong co giay phep lai xe",
        "khong co gplx",
        "khong co bang lai",
        "chua co giay phep lai xe",
        "chua co gplx",
        "chua co bang lai",
        "khong mang giay phep lai xe",
        "khong mang gplx",
        "khong mang bang lai",
    ),
    "expired_driver_license": ("het han", "het han su dung"),
    "speeding": ("toc do", "vuot toc", "qua toc"),
    "alcohol_violation": ("nong do con", "ruou", "bia"),
    "enter_expressway": ("cao toc",),
    "wrong_lane_change": ("chuyen lan",),
    "stopping_parking": ("dung xe", "dung do", "do xe"),
    "modification_declaration": ("cai tao",),
}


def _normalize_text(value: str) -> str:
    folded = unicodedata.normalize("NFD", str(value or "").casefold()).replace("đ", "d")
    folded = "".join(char for char in folded if unicodedata.category(char) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", folded).split())


def verify_leaf_action_evidence(
    *,
    profile_intent: str | None,
    profile_id: str | None,
    answer: str,
    citations: tuple[str, ...],
) -> dict[str, Any]:
    """Require a reviewed leaf to discuss and cite its own action only."""
    if not profile_intent:
        return {"passed": True, "verdict": "not_required", "reason_code": "unreviewed_leaf_action"}
    if not profile_id:
        return {"passed": False, "verdict": "failed", "reason_code": "rf15_leaf_missing_evidence_profile"}
    folded_answer = _normalize_text(answer)
    # The rendered leaf heading already names the required action, while the
    # reviewed profile citation proves its legal scope. Do not reject a valid
    # concise answer merely because it omits the action wording; only a known
    # sibling-action signal is unsafe.
    compatible_intents = {
        frozenset(("no_driver_license", "expired_driver_license")),
    }
    conflicting_intents = [
        intent for intent, signals in ACTION_ANCHORS.items()
        if intent != profile_intent
        and frozenset((intent, profile_intent)) not in compatible_intents
        and any(signal in folded_answer for signal in signals)
    ]
    if conflicting_intents:
        return {"passed": False, "verdict": "failed", "reason_code": "rf15_leaf_cross_action_answer"}
    profile_issue = profile_citation_issue(profile_id, list(citations))
    if profile_issue:
        return {"passed": False, "verdict": "failed", "reason_code": "rf15_leaf_wrong_evidence_profile"}
    return {"passed": True, "verdict": "passed", "reason_code": "action_and_profile_matched"}
