"""Fail-closed evidence contracts for legal queries outside RF15 profiles.

The reviewed RF15 registry remains authoritative for its fifteen focused
profiles.  This module only admits an otherwise-unreviewed legal query when
retrieval returns a precise, official, query-relevant legal location.  It also
performs conservative post-generation checks that the existing generic source
verifier cannot perform without benchmark ``required_facts``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable

from traffic_rag.runtime.source_verification import normalize_text


GATE_VERSION = "rf15-legal-candidate-evidence-v1"
MAX_ADMITTED_CHUNKS = 3
OFFICIAL_DOC_ID = re.compile(r"^(?:LAW|ND|TT)-", re.IGNORECASE)
LEGAL_LOCATION = re.compile(r"::dieu_[^:]+(?:::[^:]+)*$", re.IGNORECASE)

# Terms that carry little issue-level meaning.  Removing them makes a query
# such as "xe may khong co bao hiem" depend on the actual issue phrase rather
# than matching any motorcycle penalty provision.
QUERY_STOPWORDS = frozenset(
    "a ai anh ban bi cac can chi cho co cua da dang de den dieu do duoc gi ha hay "
    "hoac hoi khi khong la lai lam mot nao neu nguoi nhu o phai phap luat quy dinh "
    "ra sao se theo the thi toi trong tu va ve voi xu ly xe giao thong".split()
)

ISSUE_PHRASES = (
    "dang ky",
    "bien so",
    "truc tuyen",
    "giay phep lai xe",
    "gplx",
    "hang b",
    "hang c1",
    "hang c",
    "dang kiem",
    "kiem dinh",
    "phuc hoi diem",
    "thoi han",
    "tham quyen",
    "lap bien ban",
    "tam giu",
    "day an toan",
)

NEGATED_ANSWER_PHRASES = (
    "khong can",
    "khong phai",
    "khong duoc",
    "khong bi",
)


@dataclass(frozen=True)
class LegalCandidateGateResult:
    passed: bool
    reason_code: str
    admitted_chunk_ids: tuple[str, ...] = ()
    required_phrases: tuple[str, ...] = ()
    query_term_count: int = 0
    best_overlap_count: int = 0
    best_overlap_ratio: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "version": GATE_VERSION,
            "passed": self.passed,
            "reason_code": self.reason_code,
            "admitted_chunk_ids": list(self.admitted_chunk_ids),
            "required_phrases": list(self.required_phrases),
            "query_term_count": self.query_term_count,
            "best_overlap_count": self.best_overlap_count,
            "best_overlap_ratio": round(self.best_overlap_ratio, 4),
        }


def _text(chunk: dict[str, Any]) -> str:
    return " ".join(
        str(chunk.get(field) or "")
        for field in (
            "chunk_id",
            "doc_id",
            "official_symbol",
            "title",
            "text",
            "content",
            "excerpt",
            "enriched_text",
            "heading_chain",
        )
    )


def _query_terms(query: str) -> set[str]:
    return {
        token
        for token in normalize_text(query).split()
        if len(token) >= 2 and token not in QUERY_STOPWORDS and not token.isdigit()
    }


def _required_phrases(query: str) -> tuple[str, ...]:
    folded = normalize_text(query)
    return tuple(phrase for phrase in ISSUE_PHRASES if phrase in folded)


def _has_precise_official_location(chunk: dict[str, Any]) -> bool:
    chunk_id = str(chunk.get("chunk_id") or "")
    doc_id = str(chunk.get("doc_id") or "")
    article_path = chunk.get("article_path") if isinstance(chunk.get("article_path"), dict) else {}
    has_location = bool(article_path.get("article")) or bool(LEGAL_LOCATION.search(chunk_id))
    has_integrity = bool(chunk.get("content_hash"))
    return bool(OFFICIAL_DOC_ID.match(doc_id)) and has_location and has_integrity


def evaluate_legal_candidate_gate(
    query: str,
    retrieval: dict[str, Any],
    context_chunks: list[dict[str, Any]],
) -> LegalCandidateGateResult:
    """Admit only precise official chunks that materially match the query."""

    if retrieval.get("error"):
        return LegalCandidateGateResult(False, "retrieval_error")
    terms = _query_terms(query)
    phrases = _required_phrases(query)
    if not terms:
        return LegalCandidateGateResult(False, "query_has_no_distinctive_legal_terms")

    rank_by_id = {
        str(row.get("chunk_id") or ""): int(row.get("rank") or 10_000)
        for row in (retrieval.get("ranked_chunks") or [])
        if isinstance(row, dict)
    }
    candidates: list[tuple[int, int, float, str]] = []
    best_overlap = 0
    best_ratio = 0.0
    saw_precise_source = False
    saw_phrase_mismatch = False
    for chunk in context_chunks:
        if not isinstance(chunk, dict) or not _has_precise_official_location(chunk):
            continue
        saw_precise_source = True
        chunk_id = str(chunk.get("chunk_id") or "")
        folded = normalize_text(_text(chunk))
        if phrases and any(phrase not in folded for phrase in phrases):
            saw_phrase_mismatch = True
            continue
        overlap = len(terms & set(folded.split()))
        ratio = overlap / max(len(terms), 1)
        best_overlap = max(best_overlap, overlap)
        best_ratio = max(best_ratio, ratio)
        # Require both an absolute and relative match.  This rejects generic
        # traffic chunks that share only "xe"/"phat" while allowing focused
        # procedure and licensing provisions.
        if overlap < 2 or ratio < 0.34:
            continue
        candidates.append((rank_by_id.get(chunk_id, 10_000), -overlap, -ratio, chunk_id))

    if not candidates:
        reason = (
            "official_legal_location_missing"
            if not saw_precise_source
            else "required_issue_phrase_missing"
            if saw_phrase_mismatch and phrases
            else "insufficient_query_evidence_overlap"
        )
        return LegalCandidateGateResult(
            False,
            reason,
            required_phrases=phrases,
            query_term_count=len(terms),
            best_overlap_count=best_overlap,
            best_overlap_ratio=best_ratio,
        )

    candidates.sort()
    admitted = tuple(item[3] for item in candidates[:MAX_ADMITTED_CHUNKS])
    return LegalCandidateGateResult(
        True,
        "precise_official_query_evidence",
        admitted_chunk_ids=admitted,
        required_phrases=phrases,
        query_term_count=len(terms),
        best_overlap_count=best_overlap,
        best_overlap_ratio=best_ratio,
    )


def verify_legal_candidate_answer(
    *,
    answer: str,
    citations: Iterable[str],
    admitted_chunks: list[dict[str, Any]],
) -> dict[str, Any]:
    """Conservatively verify a generated answer against admitted evidence."""

    citation_ids = tuple(str(item) for item in citations if str(item))
    admitted_by_id = {
        str(chunk.get("chunk_id") or ""): chunk
        for chunk in admitted_chunks
        if isinstance(chunk, dict) and str(chunk.get("chunk_id") or "")
    }
    issues: list[dict[str, str]] = []
    if not citation_ids:
        issues.append({"code": "legal_candidate_citation_missing", "severity": "error", "message": "candidate answer has no citation"})
    outside = sorted(set(citation_ids) - set(admitted_by_id))
    if outside:
        issues.append({"code": "legal_candidate_citation_outside_admission", "severity": "error", "message": "candidate citation was not admitted"})

    cited_chunks = [admitted_by_id[item] for item in citation_ids if item in admitted_by_id]
    evidence = normalize_text(" ".join(_text(chunk) for chunk in cited_chunks))
    answer_folded = normalize_text(answer)
    answer_terms = {
        token
        for token in answer_folded.split()
        if len(token) >= 2 and token not in QUERY_STOPWORDS and not token.isdigit()
    }
    evidence_terms = set(evidence.split())
    overlap = len(answer_terms & evidence_terms)
    overlap_ratio = overlap / max(len(answer_terms), 1)
    if answer_terms and overlap_ratio < 0.45:
        issues.append({"code": "legal_candidate_answer_low_support", "severity": "error", "message": "answer wording is insufficiently supported by cited evidence"})

    answer_numbers = set(re.findall(r"\b\d+(?:[.,]\d+)*\b", answer_folded))
    evidence_numbers = set(re.findall(r"\b\d+(?:[.,]\d+)*\b", evidence))
    unsupported_numbers = sorted(answer_numbers - evidence_numbers)
    if unsupported_numbers:
        issues.append({"code": "legal_candidate_number_unsupported", "severity": "error", "message": "answer contains a number absent from cited evidence"})

    unsupported_negations = [
        phrase for phrase in NEGATED_ANSWER_PHRASES
        if phrase in answer_folded and phrase not in evidence
    ]
    if unsupported_negations:
        issues.append({"code": "legal_candidate_polarity_unsupported", "severity": "error", "message": "answer introduces a negation absent from cited evidence"})

    passed = not issues and bool(cited_chunks) and bool(answer.strip())
    return {
        "verdict": "passed" if passed else "rejected",
        "verifier_version": GATE_VERSION,
        "issues": issues,
        "metrics": {
            "unsupported_claim_count": len(issues),
            "unverified_required_claim_count": len(issues),
            "citation_outside_context_count": len(outside),
            "forbidden_claim_count": 0,
            "legal_candidate_answer_term_count": len(answer_terms),
            "legal_candidate_evidence_overlap_count": overlap,
            "legal_candidate_evidence_overlap_ratio": round(overlap_ratio, 4),
            "legal_candidate_unsupported_number_count": len(unsupported_numbers),
            "legal_candidate_unsupported_polarity_count": len(unsupported_negations),
        },
    }
