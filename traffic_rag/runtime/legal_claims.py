"""Deterministic evidence-claim decomposition for legal-candidate queries.

The RF15 multi-issue planner models execution branches (vehicle, actor and
action).  This module models a different boundary: which independent legal
propositions must each receive evidence before a candidate answer can be
served.  It deliberately contains no retrieval or provider calls.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from traffic_rag.runtime.source_verification import normalize_text


CLAIM_DECOMPOSITION_VERSION = "rf15-evidence-claims-v4-elliptical-context"
MAX_EVIDENCE_CLAIMS = 3

CLAIM_STOPWORDS = frozenset(
    "a ai anh ban bi cac can chi cho co cua da dang de den dieu do duoc gi ha hay "
    "hoac hoi khi khong la lai lam mot nao neu nguoi nhu o phai phap luat quy dinh "
    "ra sao se theo the thi toi trong tu va ve voi xu ly xe giao thong "
    "bao lau dinh nghia moc an toan trat duong bo thuc hien hanh dong".split()
)

_CONNECTOR_RE = re.compile(r"\s+(?:và|va|hoặc|hoac|hay|đồng thời|dong thoi|cũng như|cung nhu)\s+", re.IGNORECASE)
_CONDITION_RE = re.compile(r"\b(?:nếu|neu|khi|trong trường hợp|trong truong hop)\b", re.IGNORECASE)
_EXCEPTION_RE = re.compile(r"\b(?:trừ|tru|ngoại trừ|ngoai tru|ngoại lệ|ngoai le|không áp dụng khi|khong ap dung khi)\b", re.IGNORECASE)
_DEADLINE_RE = re.compile(
    r"\b(?:bao lau|thoi han|moc|"
    r"(?:\d+(?:[.,]\d+)?|bao nhieu|may)\s*(?:ngay|thang|nam)|"
    r"(?:ngay|thang|nam)\s+nao|(?:ke tu|tu)\s+(?:ngay|thang|nam))\b",
    re.IGNORECASE,
)
_ELLIPTICAL_CONDITION_RE = re.compile(
    r"^(?:(?:can|phai)\s+)?(?:(?:dap ung|thoa man)\s+)?"
    r"(?:dieu kien|yeu cau)\s+(?:gi|nao|nhu the nao)(?:\s+khong)?$"
)
_PROCEDURE_RE = re.compile(r"\b(?:thủ tục|thu tuc|phải làm gì|phai lam gi|phải nộp|phai nop|phải mang|phai mang|mang theo|mang gi|giấy tờ|giay to|cần làm gì|can lam gi)\b", re.IGNORECASE)
_LEGAL_HINT_RE = re.compile(r"\b(?:điều|dieu|khoản|khoan|điểm|diem)\s+[\w.]+", re.IGNORECASE)
_NUMBER_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:năm|nam|tháng|thang|ngày|ngay|năm|nam|năm|nam|km/?h|điểm|diem|đồng|dong|người|nguoi)?\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class EvidenceClaim:
    """One proposition that needs independent legal evidence."""

    claim_id: str
    text_span: str
    normalized_text: str
    claim_type: str
    normalized_terms: tuple[str, ...]
    required_phrases: tuple[str, ...]
    legal_location_hints: tuple[str, ...]
    numeric_constraints: tuple[str, ...]
    polarity: str
    relation: str = "independent"
    related_claim_id: str | None = None
    required: bool = True
    decomposition_version: str = CLAIM_DECOMPOSITION_VERSION

    def as_dict(self, *, include_text: bool = False) -> dict[str, Any]:
        result: dict[str, Any] = {
            "claim_id": self.claim_id,
            "claim_type": self.claim_type,
            "normalized_terms": list(self.normalized_terms),
            "required_phrases": list(self.required_phrases),
            "legal_location_hints": list(self.legal_location_hints),
            "numeric_constraints": list(self.numeric_constraints),
            "polarity": self.polarity,
            "relation": self.relation,
            "related_claim_id": self.related_claim_id,
            "required": self.required,
            "decomposition_version": self.decomposition_version,
        }
        if include_text:
            result["text_span"] = self.text_span
            result["normalized_text"] = self.normalized_text
        return result


@dataclass(frozen=True)
class EvidenceClaimPlan:
    claims: tuple[EvidenceClaim, ...] = ()
    disposition: str = "claims"
    reason_codes: tuple[str, ...] = ()
    decomposition_version: str = CLAIM_DECOMPOSITION_VERSION

    @property
    def required_claims(self) -> tuple[EvidenceClaim, ...]:
        return tuple(claim for claim in self.claims if claim.required)

    def as_dict(self, *, include_text: bool = False) -> dict[str, Any]:
        return {
            "version": self.decomposition_version,
            "disposition": self.disposition,
            "reason_codes": list(self.reason_codes),
            "claims": [claim.as_dict(include_text=include_text) for claim in self.claims],
        }


def _distinctive_terms(text: str) -> tuple[str, ...]:
    terms = {
        token
        for token in normalize_text(text).split()
        if len(token) >= 2 and token not in CLAIM_STOPWORDS and not token.isdigit()
    }
    return tuple(sorted(terms))


def _required_phrases(text: str) -> tuple[str, ...]:
    folded = normalize_text(text)
    phrases = (
        "dang ky",
        "bien so",
        "truc tuyen",
        "le phi",
        "dua xe",
        "co so dang kiem",
        "trung dau gia",
        "pham vi quan ly",
        "cap chung nhan dang ky xe",
        "giay phep lai xe",
        "gplx",
        "dang kiem",
        "kiem dinh",
        "phuc hoi diem",
        "thoi han",
        "mang theo",
        "thu tuc",
        "ngoai tru",
    )
    bounded = f" {folded} "
    return tuple(phrase for phrase in phrases if f" {phrase} " in bounded)


def _legal_hints(text: str) -> tuple[str, ...]:
    hints: set[str] = set()
    for match in _LEGAL_HINT_RE.finditer(text):
        hint = normalize_text(match.group(0))
        # "điều kiện" is a substantive phrase, not an article location.
        if hint.startswith("dieu ") and not re.fullmatch(r"dieu \d+[a-z]?", hint):
            continue
        if hint.startswith("khoan ") and not re.fullmatch(r"khoan \d+[a-z]?", hint):
            continue
        if hint.startswith("diem ") and not re.fullmatch(r"diem (?:[a-z]|dd|\d+)", hint):
            continue
        hints.add(hint)
    return tuple(sorted(hints))


def _numeric_constraints(text: str) -> tuple[str, ...]:
    # Article/clause numbers are location anchors, not answer numerics.  Only
    # retain values that carry a legal unit such as days, years, points, or
    # money; location hints are extracted separately.
    folded = normalize_text(text)
    return tuple(sorted({match.group(0) for match in re.finditer(
        r"\b\d+(?:[.,]\d+)?\s*(?:nam|thang|ngay|km/?h|diem|dong|nguoi)\b",
        folded,
    )}))


def _claim_type(text: str) -> str:
    folded = normalize_text(text)
    if _EXCEPTION_RE.search(folded):
        return "exception"
    if _DEADLINE_RE.search(folded):
        return "deadline"
    if _PROCEDURE_RE.search(folded):
        return "procedure"
    if _CONDITION_RE.search(folded):
        return "condition"
    return "rule"


def _polarity(text: str) -> str:
    folded = normalize_text(text)
    if any(phrase in folded for phrase in (
        "khong doi", "khong cai", "khong chap hanh", "khong bat",
        "khong mang", "khong dang", "khong dung",
    )):
        return "prohibited"
    if any(phrase in folded for phrase in ("khong qua", "toi da", "khong vuot qua", "khong duoc dai hon")):
        return "max_bound"
    if any(phrase in folded for phrase in ("it nhat", "toi thieu", "khong duoi")):
        return "min_bound"
    if any(phrase in folded for phrase in ("khong duoc", "cam", "phai")):
        return "prohibited" if "khong duoc" in folded or "cam" in folded else "required"
    if any(phrase in folded for phrase in ("khong can", "khong phai", "khong bi")):
        return "negative"
    return "affirmative"


def _split_fragments(query: str) -> tuple[str, ...]:
    """Split only when every fragment still has meaningful legal content."""

    raw = " ".join(str(query or "").strip().split())
    if not raw:
        return ()
    paired = re.match(
        r"^(.*?)\s+(?:vừa|vua)\s+(.+?)\s+(?:vừa|vua)\s+(.+)$",
        raw, re.IGNORECASE,
    )
    if paired:
        subject, first, second = paired.groups()
        # Preserve the shared subject/condition in both obligations. Do not
        # split a paired construction into a context-only third claim.
        paired_fragments = tuple(f"{subject} {part}".strip(' ,;:?') for part in (first, second))
        if all(len(_distinctive_terms(part)) >= 2 for part in paired_fragments):
            return paired_fragments
    # "hoặc" usually joins alternatives inside one proposition (for example
    # two vehicle conditions), so only split top-level conjunctions here.
    top_level_connector = re.compile(
        r"\s+(?:v\u00e0|va|hay|d\u1ed3ng th\u1eddi|dong thoi|c\u0169ng nh\u01b0|cung nhu)\s+",
        re.IGNORECASE,
    )
    fragments = tuple(
        fragment.strip(" ,;:?")
        for fragment in top_level_connector.split(raw)
        if fragment.strip(" ,;:?")
    )
    merged: list[str] = []
    for fragment in fragments:
        folded_fragment = normalize_text(fragment)
        if merged and (
            folded_fragment.startswith("viec ")
            or folded_fragment.startswith("cai tao ")
        ) and "doi voi" in normalize_text(merged[-1]):
            merged[-1] = f"{merged[-1]} va {fragment}"
        elif merged and _ELLIPTICAL_CONDITION_RE.fullmatch(folded_fragment):
            # Actor-free follow-ups refer to the preceding situation. Copy
            # only its stated context, not the yes/no predicate being asked
            # about (which would otherwise become a second required action).
            # A fully specified clause cannot match this bounded pattern.
            context = re.split(
                r"\s+(?:có|co)\s+(?:phải|phai|cần|can|được|duoc)\b",
                merged[-1], maxsplit=1, flags=re.IGNORECASE,
            )[0].strip(' ,;:?')
            if len(_distinctive_terms(context)) >= 2:
                merged.append(f"{context} {fragment}")
            else:
                merged.append(fragment)
        else:
            merged.append(fragment)
    fragments = tuple(merged)
    if len(fragments) > MAX_EVIDENCE_CLAIMS:
        return fragments
    if len(fragments) <= 1 or any(len(_distinctive_terms(fragment)) < 2 for fragment in fragments):
        return (raw,)
    return fragments


def _relation_for(index: int, text: str) -> tuple[str, str | None]:
    folded = normalize_text(text)
    if index == 0:
        return "independent", None
    if _EXCEPTION_RE.search(folded):
        return "exception_to", "claim_1"
    if _CONDITION_RE.search(folded):
        return "condition_for", "claim_1"
    return "independent", None


def build_evidence_claim_plan(query: str) -> EvidenceClaimPlan:
    """Build a bounded deterministic plan without making legal conclusions."""

    raw = " ".join(str(query or "").strip().split())
    if not raw:
        return EvidenceClaimPlan(disposition="ambiguous", reason_codes=("empty_query",))

    fragments = _split_fragments(raw)
    if len(fragments) > MAX_EVIDENCE_CLAIMS:
        return EvidenceClaimPlan(disposition="ambiguous", reason_codes=("claim_cap_exceeded",))

    claims: list[EvidenceClaim] = []
    for index, fragment in enumerate(fragments, start=1):
        terms = _distinctive_terms(fragment)
        if len(terms) < 2:
            return EvidenceClaimPlan(disposition="ambiguous", reason_codes=("claim_decomposition_ambiguous",))
        relation, related = _relation_for(index - 1, fragment)
        claims.append(
            EvidenceClaim(
                claim_id=f"claim_{index}",
                text_span=fragment,
                normalized_text=normalize_text(fragment),
                claim_type=_claim_type(fragment),
                normalized_terms=terms,
                required_phrases=_required_phrases(fragment),
                legal_location_hints=_legal_hints(fragment),
                numeric_constraints=_numeric_constraints(fragment),
                polarity=_polarity(fragment),
                relation=relation,
                related_claim_id=related,
            )
        )

    if not claims:
        return EvidenceClaimPlan(disposition="ambiguous", reason_codes=("no_evidence_claims",))
    return EvidenceClaimPlan(claims=tuple(claims), disposition="claims")


__all__ = [
    "CLAIM_DECOMPOSITION_VERSION",
    "MAX_EVIDENCE_CLAIMS",
    "EvidenceClaim",
    "EvidenceClaimPlan",
    "build_evidence_claim_plan",
]
