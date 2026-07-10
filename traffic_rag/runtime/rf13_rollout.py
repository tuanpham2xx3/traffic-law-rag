"""RF13 shadow and canary assignment helpers."""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass

from traffic_rag.runtime.retriever import RETRIEVER_BM25_SAFE_ROUTER
from traffic_rag.runtime.rf13_flags import RF13Flags


RF13_CANDIDATE_VARIANT = "rf13_candidate"
RF13_CONTROL_VARIANT = "rf12_2_stable_control"
ELIGIBLE_INTENTS = {
    "legal-location",
    "legal_location",
    "legal_location_lookup",
    "enumeration",
    "legal_enumeration",
    "enumerate_violations",
    "point_lookup",
    "clause_lookup",
    "article_lookup",
    "explicit_validity_lookup",
}


def stable_bucket(value: str, *, buckets: int = 100) -> int:
    if not value:
        raise ValueError("bucket identity is required")
    return int.from_bytes(hashlib.sha256(value.encode("utf-8")).digest()[:8], "big") % buckets


def is_eligible_traffic(*, intent: str, smalltalk: bool = False, out_of_scope: bool = False, low_confidence: bool = False) -> bool:
    return intent in ELIGIBLE_INTENTS and not smalltalk and not out_of_scope and not low_confidence


@dataclass(frozen=True)
class RF13Assignment:
    request_id: str
    served_variant: str
    served_route: str
    candidate_assigned: bool
    control_assigned: bool
    shadow_mode: bool
    canary_bucket: int
    reason: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def assign_request(*, request_id: str, conversation_id: str, intent: str, flags: RF13Flags) -> RF13Assignment:
    identity = conversation_id or request_id
    bucket = stable_bucket(identity)
    eligible = is_eligible_traffic(intent=intent)
    common = {
        "request_id": request_id,
        "served_route": flags.rollback_route,
        "shadow_mode": flags.shadow_mode,
        "canary_bucket": bucket,
    }
    if flags.kill_switch:
        return RF13Assignment(
            served_variant="rollback",
            candidate_assigned=False,
            control_assigned=True,
            reason="kill_switch",
            **common,
        )
    if not flags.rf13_enabled:
        return RF13Assignment(
            served_variant=RF13_CONTROL_VARIANT,
            candidate_assigned=False,
            control_assigned=True,
            reason="rf13_disabled",
            **common,
        )
    if not eligible:
        return RF13Assignment(
            served_variant=RF13_CONTROL_VARIANT,
            candidate_assigned=False,
            control_assigned=True,
            reason="not_eligible",
            **common,
        )
    if flags.shadow_mode:
        return RF13Assignment(
            served_variant=RF13_CONTROL_VARIANT,
            candidate_assigned=False,
            control_assigned=True,
            reason="shadow_only",
            **common,
        )
    candidate = bucket < int(flags.canary_percent)
    return RF13Assignment(
        served_variant=RF13_CANDIDATE_VARIANT if candidate else RF13_CONTROL_VARIANT,
        candidate_assigned=candidate,
        control_assigned=not candidate,
        reason="canary_bucket_candidate" if candidate else "canary_bucket_control",
        **common,
    )


def kill_switch_route() -> str:
    return RETRIEVER_BM25_SAFE_ROUTER
