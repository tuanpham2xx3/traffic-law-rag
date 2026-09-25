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
    "vi pham", "quy dinh", "phap luat", "luat ", "nghi dinh", "thong tu",
    "van ban", "can cu", "dinh nghia", "liet ke",
    "dieu ", "khoan ", "gplx", "giay phep lai xe", "bang lai", "dang kiem",
    "bao hiem", "day an toan", "nong do con", "ruou", "bia", "vuot toc do",
    "toc do", "den do", "den tin hieu", "cho qua so nguoi", "cao toc",
    "chuyen lan", "dung xe", "do xe", "cai tao", "bien so", "nop phat",
    "ket cau ha tang duong bo", "hanh lang an toan duong bo", "quan ly giao thong",
)
OUTSIDE_REVIEWED_RF15_TERMS = ("thu tuc", "dang ky", "bien so", "tham quyen", "lap bien ban", "tam giu")
HARD_UNSUPPORTED_TERMS = (
    "khong co bao hiem",
    "bao hiem bat buoc",
    "bao hiem trach nhiem",
    "luat my",
    "luat thai lan",
    "luat lao",
    "luat campuchia",
    "nuoc ngoai",
    "nguoi nuoc ngoai",
    "so sanh voi nuoc",
    # Live/personal state cannot be established from the static legal corpus.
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


def classify_legal_scope(
    *,
    query: str,
    violation_type: str | None,
    issue_count: int,
    bypass: bool,
    plan_action: str,
    reviewed_contract: bool = False,
) -> RF15ScopeDecision:
    """Classify only the generic-fallback boundary.

    Existing RF15 planners own recognised actions.  This function prevents the
    unsafe remaining case: a legal-looking request with no recognised action
    being answered by generic retrieval simply because parsing was incomplete.
    """
    folded = strip_vietnamese_accents(query)
    if any(term in folded for term in HARD_UNSUPPORTED_TERMS):
        return RF15ScopeDecision("hard_unsupported", "unsupported_scope", "explicitly_unsupported_legal_domain")
    # Internal RF15 leaves already carry a server-created reviewed profile.
    # Do not reclassify their focused query as a generic legal candidate merely
    # because it names the decree; that would block the leaf before retrieval.
    if reviewed_contract:
        return RF15ScopeDecision("reviewed", None, "reviewed_leaf_contract")
    named_document = any(term in folded for term in ("luat ", "nghi dinh", "thong tu", "van ban"))
    if named_document and plan_action in {"ask_clarification", "refuse_insufficient_source"}:
        return RF15ScopeDecision("legal_candidate", "evidence_candidate", "named_legal_lookup_requires_evidence")
    if bypass:
        return RF15ScopeDecision("reviewed", None, "exact_or_validity_bypass")
    if violation_type is None and named_document:
        return RF15ScopeDecision("legal_candidate", "evidence_candidate", "named_legal_document_requires_evidence")
    if plan_action == "ask_clarification":
        return RF15ScopeDecision("reviewed_candidate", None, "planner_requires_clarification")
    if any(term in folded for term in OUTSIDE_REVIEWED_RF15_TERMS):
        return RF15ScopeDecision("legal_candidate", "evidence_candidate", "outside_reviewed_profile_requires_evidence")
    if issue_count:
        return RF15ScopeDecision("reviewed_candidate", None, "recognized_rf15_action")
    if violation_type:
        return RF15ScopeDecision("legal_candidate", "evidence_candidate", "recognized_action_without_issue_contract")
    if any(term in folded for term in LEGAL_CLAIM_TERMS):
        return RF15ScopeDecision("legal_candidate", "evidence_candidate", "unrecognized_legal_intent_requires_evidence")
    return RF15ScopeDecision("non_legal", None, "generic_route_allowed")
