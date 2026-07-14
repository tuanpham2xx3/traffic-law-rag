"""Fail-closed scope classification for RF15 before generic legal retrieval.

The classifier is intentionally narrower than a legal answer engine.  It only
decides whether an otherwise-unrecognised request is plausibly a traffic-law
claim and therefore must not fall through to generic RAG.  Reviewed profile
selection remains the responsibility of the existing leaf policy registry.
"""
from __future__ import annotations

from dataclasses import dataclass

from traffic_corpus.chunking.bm25 import strip_vietnamese_accents


LEGAL_CLAIM_TERMS = (
    "bi phat", "xu phat", "muc phat", "muc xu ly", "bi xu ly", "xu ly",
    "vi pham", "quy dinh", "phap luat", "nghi dinh", "can cu",
    "dieu ", "khoan ", "gplx", "giay phep lai xe", "bang lai", "dang kiem",
    "bao hiem", "day an toan", "nong do con", "ruou", "bia", "vuot toc do",
    "toc do", "den do", "den tin hieu", "cho qua so nguoi", "cao toc",
    "chuyen lan", "dung xe", "do xe", "cai tao", "bien so", "nop phat",
)
OUTSIDE_REVIEWED_RF15_TERMS = ("thu tuc", "dang ky", "bien so", "tham quyen", "lap bien ban", "tam giu")


@dataclass(frozen=True)
class RF15ScopeDecision:
    classification: str
    disposition: str | None
    reason_code: str


def classify_legal_scope(*, query: str, violation_type: str | None, issue_count: int, bypass: bool, plan_action: str) -> RF15ScopeDecision:
    """Classify only the generic-fallback boundary.

    Existing RF15 planners own recognised actions.  This function prevents the
    unsafe remaining case: a legal-looking request with no recognised action
    being answered by generic retrieval simply because parsing was incomplete.
    """
    if bypass:
        return RF15ScopeDecision("reviewed", None, "exact_or_validity_bypass")
    if plan_action == "ask_clarification":
        return RF15ScopeDecision("reviewed_candidate", None, "planner_requires_clarification")
    folded = strip_vietnamese_accents(query)
    if any(term in folded for term in OUTSIDE_REVIEWED_RF15_TERMS):
        return RF15ScopeDecision("known_unreviewed", "unsupported_scope", "outside_reviewed_rf15_profile")
    if issue_count:
        return RF15ScopeDecision("reviewed_candidate", None, "recognized_rf15_action")
    if violation_type:
        return RF15ScopeDecision("known_unreviewed", "unsupported_scope", "recognized_action_without_issue_contract")
    if any(term in folded for term in LEGAL_CLAIM_TERMS):
        return RF15ScopeDecision("legal_likely_unknown", "unsupported_scope", "unrecognized_legal_intent")
    return RF15ScopeDecision("non_legal", None, "generic_route_allowed")
