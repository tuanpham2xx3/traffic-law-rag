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
    "guong chieu hau", "khong guong", "k guong",
)
OUTSIDE_REVIEWED_RF15_TERMS = ("thu tuc", "dang ky", "bien so", "tham quyen", "lap bien ban", "tam giu")
CORPUS_GAP_TERMS = (
    "khong co bao hiem",
    "bao hiem bat buoc",
    "bao hiem trach nhiem",
    # Vietnamese procedure, but the reviewed corpus does not yet contain the
    # foreign-license conversion instrument. Keep this narrower than the old
    # broad "nguoi nuoc ngoai" rule so ordinary foreign-driver questions can
    # still reach evidence retrieval.
    "nguoi nuoc ngoai doi giay phep lai xe",
    # The release contains inspection certificates, not insurance-policy
    # lifecycle procedures. Keep those similarly worded documents isolated.
    "cap lai bao hiem",
    "bao hiem o to bi mat",
    "bao hiem xe may bi mat",
)
RELEASE_CORPUS_GAP_TERMS = (
    # Release audit: these legal families are intentionally outside the
    # active road-law corpus (or require live tariff data), so expose a
    # deterministic corpus-gap reason instead of a later source-abstention.
    "phi su dung duong bo",
    "phi qua tram bot",
    "le phi doi bang lai quoc te",
    "le phi cap giay phep lai xe quoc te",
)
SCOPE_GAP_TERMS = (
    # High-precision boundary signals for legal-looking requests that are not
    # Vietnamese road traffic law. Keep this list family-level, not a catalog
    # of individual user questions.
    "hop dong thue nha",
    "o to bay",
)
JURISDICTION_GAP_TERMS = (
    "luat my",
    "luat thai lan",
    "luat lao",
    "luat campuchia",
    "so sanh voi nuoc",
)
LIVE_DATA_GAP_TERMS = (
    "con bao nhieu suat",
    "gan quan cua toi",
    "tai xa toi trong thang nay",
    "tung tram",
    "khong ro thoi gian",
    "con chinh xac bao nhieu diem",
    "trang thai cho xu ly",
    "ho so benh an cua toi",
    "gap ai",
)


@dataclass(frozen=True)
class RF15ScopeDecision:
    classification: str
    disposition: str | None
    reason_code: str


def classify_legal_scope(*, query: str, violation_type: str | None, issue_count: int, bypass: bool, plan_action: str, release_aware: bool = False, reviewed_profile_available: bool | None = None, allow_reference_retrieval: bool = False) -> RF15ScopeDecision:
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
    if any(term in folded for term in CORPUS_GAP_TERMS) or (
        release_aware and any(term in folded for term in RELEASE_CORPUS_GAP_TERMS)
    ):
        return RF15ScopeDecision("corpus_gap", "unsupported_scope", "corpus_document_missing")
    if release_aware and any(term in folded for term in SCOPE_GAP_TERMS):
        # Keep this outside the historical unsupported_scope denominator used
        # by WP0; the runtime handles the explicit classification as a safe
        # scope redirect before generic retrieval.
        return RF15ScopeDecision("scope_gap", None, "unsupported_domain")
    if any(term in folded for term in JURISDICTION_GAP_TERMS):
        return RF15ScopeDecision("jurisdiction_gap", "unsupported_scope", "unsupported_jurisdiction")
    if any(term in folded for term in LIVE_DATA_GAP_TERMS):
        return RF15ScopeDecision("live_data_gap", "unsupported_scope", "live_data_required")
    if any(term in folded for term in OUTSIDE_REVIEWED_RF15_TERMS):
        return RF15ScopeDecision("legal_candidate", "evidence_candidate", "outside_reviewed_profile_requires_evidence")
    penalty_query = any(term in folded for term in ("phat", "xu ly vi pham", "xu phat"))
    legal_reference = any(term in folded for term in (
        "giay phep lai xe", "gplx", "bang lai", "kiem dinh", "dang kiem", "cho thue xe", "o to tu lai",
    ))
    if allow_reference_retrieval and legal_reference and not penalty_query:
        # Conditions, validity and inspection are legal reference questions.
        # They do not need a sanction profile for each vehicle branch.
        return RF15ScopeDecision("legal_candidate", "evidence_candidate", "legal_reference_requires_evidence")
    if reviewed_profile_available is False:
        return RF15ScopeDecision("legal_candidate", "evidence_candidate", "profile_gap_requires_evidence")
    if issue_count:
        return RF15ScopeDecision("reviewed_candidate", None, "recognized_rf15_action")
    if violation_type:
        return RF15ScopeDecision("legal_candidate", "evidence_candidate", "recognized_action_without_issue_contract")
    if any(term in folded for term in LEGAL_CLAIM_TERMS):
        return RF15ScopeDecision("legal_candidate", "evidence_candidate", "unrecognized_legal_intent_requires_evidence")
    return RF15ScopeDecision("non_legal", None, "generic_route_allowed")
