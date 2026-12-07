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


GATE_VERSION = "rf15-legal-candidate-evidence-v3-labelled-number-provenance"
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
EXCEPTION_MARKERS = (
    "tru truong hop",
    "ngoai tru",
    "tru khi",
    "ngoai le",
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
    primary_failure_bucket: str = ""
    secondary_signals: tuple[str, ...] = ()
    candidate_pool_ids: tuple[str, ...] = ()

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
            "primary_failure_bucket": self.primary_failure_bucket,
            "secondary_signals": list(self.secondary_signals),
            "candidate_pool_ids": list(self.candidate_pool_ids),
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
    bounded = f" {folded} "
    return tuple(phrase for phrase in ISSUE_PHRASES if f" {phrase} " in bounded)


def _exception_context_supports_negation(*, query: str, evidence: str) -> bool:
    """Allow a negated answer only when the cited text states its exception.

    A source may state the general rule positively and encode the answer as an
    exception, for example ``phai dua xe ... (tru truong hop dang ky xe truc
    tuyen toan trinh)``.  The old lexical check treated the valid exception as
    an unsupported negation.  Require query terms to occur in the exception
    clause so an unrelated exception cannot authorize a broad negative claim.
    """

    query_terms = _query_terms(query)
    if len(query_terms) < 2:
        return False
    for marker in EXCEPTION_MARKERS:
        if marker not in evidence:
            continue
        exception_tail = evidence.split(marker, 1)[1]
        exception_clause = re.split(r"[.;)]", exception_tail, maxsplit=1)[0]
        exception_terms = set(exception_clause.split())
        if len(query_terms & exception_terms) >= 2:
            return True
    return False


def _query_phrase_hits(query: str, folded_chunk: str) -> tuple[int, int]:
    """Count exact adjacent query phrases for deterministic legal reranking."""

    query_tokens = normalize_text(query).split()
    bounded_chunk = f" {folded_chunk} "
    bigrams = sum(
        f" {' '.join(query_tokens[index:index + 2])} " in bounded_chunk
        for index in range(max(len(query_tokens) - 1, 0))
    )
    trigrams = sum(
        f" {' '.join(query_tokens[index:index + 3])} " in bounded_chunk
        for index in range(max(len(query_tokens) - 2, 0))
    )
    return bigrams, trigrams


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
    *,
    candidate_pool_chunks: list[dict[str, Any]] | None = None,
) -> LegalCandidateGateResult:
    """Admit only precise official chunks that materially match the query."""

    if retrieval.get("error"):
        return LegalCandidateGateResult(False, "retrieval_error", primary_failure_bucket="candidate_pool_miss", secondary_signals=("retrieval_error",))
    terms = _query_terms(query)
    phrases = _required_phrases(query)
    if not terms:
        return LegalCandidateGateResult(False, "query_has_no_distinctive_legal_terms", primary_failure_bucket="admission_filter_miss", secondary_signals=("no_distinctive_legal_terms",))

    pool = candidate_pool_chunks if candidate_pool_chunks is not None else context_chunks
    pool_ids = tuple(str(chunk.get("chunk_id") or "") for chunk in pool if isinstance(chunk, dict))

    rank_by_id = {
        str(row.get("chunk_id") or ""): int(row.get("rank") or 10_000)
        for row in (retrieval.get("candidate_pool") or retrieval.get("ranked_chunks") or [])
        if isinstance(row, dict)
    }
    score_by_id = {
        str(row.get("chunk_id") or ""): float(row.get("score") or 0.0)
        for row in (retrieval.get("candidate_pool") or retrieval.get("ranked_chunks") or [])
        if isinstance(row, dict)
    }
    targeted_ids = {
        str(item)
        for item in ((retrieval.get("filters") or {}).get("target_chunk_ids") or ())
        if str(item)
    }
    max_retrieval_score = max(score_by_id.values(), default=0.0)
    candidates: list[tuple[float, int, str]] = []
    best_overlap = 0
    best_ratio = 0.0
    saw_precise_source = False
    saw_phrase_mismatch = False
    for chunk in pool:
        if not isinstance(chunk, dict) or not _has_precise_official_location(chunk):
            continue
        saw_precise_source = True
        chunk_id = str(chunk.get("chunk_id") or "")
        folded = normalize_text(_text(chunk))
        phrase_hits = sum(f" {phrase} " in f" {folded} " for phrase in phrases)
        if phrases and not phrase_hits:
            saw_phrase_mismatch = True
        overlap = len(terms & set(folded.split()))
        ratio = overlap / max(len(terms), 1)
        best_overlap = max(best_overlap, overlap)
        best_ratio = max(best_ratio, ratio)
        # Require both an absolute and relative match.  This rejects generic
        # traffic chunks that share only "xe"/"phat" while allowing focused
        # procedure and licensing provisions.
        targeted = chunk_id in targeted_ids
        # A deterministic legal-unit target is already selected from a
        # reviewed intent map.  Keep the official-location/integrity checks,
        # but do not reject it solely because a multi-clause natural question
        # distributes its words across several provisions.
        if ((overlap < 1 or ratio < 0.08) if targeted else (overlap < 2 or ratio < 0.34)):
            continue
        # The candidate pool is deliberately deeper than prompt context. Keep
        # BM25 as the primary semantic signal, then add deterministic lexical
        # evidence so a precise result at ranks 11-50 can recover before the
        # three-chunk cap. Issue phrases are soft signals: requiring every
        # phrase in one chunk incorrectly rejects multi-clause answers.
        bigram_hits, trigram_hits = _query_phrase_hits(query, folded)
        normalized_retrieval_score = (
            score_by_id.get(chunk_id, 0.0) / max_retrieval_score
            if max_retrieval_score > 0.0
            else 0.0
        )
        is_form_template = (
            "can dien thong tin" in folded
            or (folded.count("mau so ") >= 2 and len(folded) > 3000)
        )
        query_folded = normalize_text(query)
        query_requests_form = any(
            marker in query_folded
            for marker in ("mau so", "bieu mau", "so bao cao", "phoi ")
        )
        form_template_penalty = -500.0 if (is_form_template and not query_requests_form) else 0.0
        ranking_score = (
            (4.0 * normalized_retrieval_score)
            + (24.0 * overlap)
            + (12.0 * ratio)
            + (24.0 * bigram_hits)
            + (12.0 * trigram_hits)
            + (4.0 if rank_by_id.get(chunk_id, 10_000) <= 10 else 0.0)
            + (100.0 if targeted else 0.0)
            + form_template_penalty
        )
        # For an explicit multi-part legal-unit target, preserve the complete
        # reviewed set before neighbouring chunks; otherwise a three-chunk cap
        # can drop the last required clause despite retrieval finding it.
        if targeted and len(targeted_ids) >= 2 and targeted_ids.issubset(set(pool_ids)):
            ranking_score += 500.0
        candidates.append((ranking_score, rank_by_id.get(chunk_id, 10_000), chunk_id))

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
            primary_failure_bucket="candidate_pool_miss" if not pool_ids else "admission_filter_miss",
            secondary_signals=tuple(
                signal for signal, present in (
                    ("candidate_pool_empty", not pool_ids),
                    ("required_issue_phrase_missing", saw_phrase_mismatch and bool(phrases)),
                    ("insufficient_query_evidence_overlap", best_overlap < 2 or best_ratio < 0.34),
                ) if present
            ),
            candidate_pool_ids=pool_ids,
            required_phrases=phrases,
            query_term_count=len(terms),
            best_overlap_count=best_overlap,
            best_overlap_ratio=best_ratio,
        )

    candidates.sort(key=lambda item: (-item[0], item[1], item[2]))
    admitted = tuple(item[2] for item in candidates[:MAX_ADMITTED_CHUNKS])
    return LegalCandidateGateResult(
        True,
        "precise_official_query_evidence",
        admitted_chunk_ids=admitted,
        required_phrases=phrases,
        query_term_count=len(terms),
        best_overlap_count=best_overlap,
        best_overlap_ratio=best_ratio,
        candidate_pool_ids=pool_ids,
    )


def verify_legal_candidate_answer(
    *,
    answer: str,
    citations: Iterable[str],
    admitted_chunks: list[dict[str, Any]],
    query: str = "",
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

    # Strip line-leading list ordinals (e.g. "1. ", "2) ") so markdown/numbered
    # structure is never misread as an invented legal fine or quantity.
    answer_without_list_ordinals = re.sub(r"(?m)^\s*\d+[.)]\s+", " ", str(answer or ""))
    numeric_answer = normalize_text(answer_without_list_ordinals)
    unit_suffix = r"(?!\s+(?:dong|vnd|trieu|ty|diem|phut|gio|tuoi|km|mg|nguoi|phan tram)\b)"
    raw_query = str(query or "")
    for day, month, year in re.findall(r"\b(0?[1-9]|[12]\d|3[01])[/-](0?[1-9]|1[0-2])[/-]((?:19|20)\d{2})\b", raw_query):
        numeric_answer = re.sub(
            rf"\b(?:ngay\s+)?0?{int(day)}\s+(?:thang\s+)?0?{int(month)}\s+(?:nam\s+)?{year}\b{unit_suffix}",
            " ",
            numeric_answer,
        )
    for day, month, year in re.findall(
        r"(?i)\bng[aà]y\s+(0?[1-9]|[12]\d|3[01])\s+th[aá]ng\s+(0?[1-9]|1[0-2])\s+n[aă]m\s+((?:19|20)\d{2})\b",
        raw_query,
    ):
        numeric_answer = re.sub(
            rf"\b(?:ngay\s+)?0?{int(day)}\s+(?:thang\s+)?0?{int(month)}\s+(?:nam\s+)?{year}\b{unit_suffix}",
            " ",
            numeric_answer,
        )
    for year in re.findall(r"(?i)\bn[aă]m\s+((?:19|20)\d{2})\b", raw_query):
        numeric_answer = re.sub(rf"\bnam\s+{year}\b{unit_suffix}", " ", numeric_answer)
    for chunk in cited_chunks:
        symbol = normalize_text(str(chunk.get("official_symbol") or ""))
        if symbol:
            # A verified document reference is provenance, not a fine/age/
            # threshold. Strip only that labelled reference, never globally
            # whitelist its digits (which could conceal an invented fine).
            numeric_answer = re.sub(
                rf"\b(?:thong tu|nghi dinh|luat)(?: so)? {re.escape(symbol)}\b",
                " ", numeric_answer,
            )
        for part in str(chunk.get("chunk_id") or "").split("::"):
            location = re.fullmatch(r"(dieu|khoan)_(\d+[a-z]?)", part)
            if location:
                numeric_answer = re.sub(
                    rf"\b{location.group(1)} {re.escape(location.group(2))}\b",
                    " ", numeric_answer,
                )
    def numeric_values(text: str) -> set[str]:
        return {
            str(int(value)) if value.isdigit() else value
            for value in re.findall(r"\b\d+(?:[.,]\d+)*\b", text)
        }
    answer_numbers = numeric_values(numeric_answer)
    numeric_evidence = normalize_text(" ".join(
        str(chunk.get(field) or "")
        for chunk in cited_chunks for field in ("text", "content", "excerpt")
    ))
    evidence_numbers = numeric_values(numeric_evidence)
    unsupported_numbers = sorted(answer_numbers - evidence_numbers)
    if unsupported_numbers:
        issues.append({"code": "legal_candidate_number_unsupported", "severity": "error", "message": "answer contains a number absent from cited evidence"})

    exception_supports_negation = _exception_context_supports_negation(
        query=normalize_text(query),
        evidence=evidence,
    )
    negation_equivalents = {
        "khong duoc": ("khong duoc", "chua duoc"),
        "khong can": ("khong can", "khong phai"),
        "khong phai": ("khong phai", "khong can"),
        "khong bi": ("khong bi",),
    }
    unsupported_negations = [
        phrase for phrase in NEGATED_ANSWER_PHRASES
        if phrase in answer_folded
        and not any(marker in evidence for marker in negation_equivalents.get(phrase, (phrase,)))
        and not exception_supports_negation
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
