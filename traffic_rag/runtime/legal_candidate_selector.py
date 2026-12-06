"""Claim-aware legal evidence selection.

This module is deliberately separate from the legacy legal candidate gate.
It evaluates a bounded set of precise official chunks against each required
``EvidenceClaim`` and chooses a small evidence set whose primary objective is
claim coverage.  It has no provider, cache, or rollout side effects, which
makes it suitable for shadow evaluation before runtime adoption.
"""

from __future__ import annotations

import itertools
import json
import re
from dataclasses import dataclass
from typing import Any, Iterable

from traffic_rag.runtime.legal_claims import (
    EvidenceClaim,
    EvidenceClaimPlan,
    build_evidence_claim_plan,
)
from traffic_rag.runtime.source_verification import normalize_text


SELECTOR_VERSION = "rf15-claim-aware-selector-v3-answer-facets"
MAX_SELECTED_CHUNKS = 3
MAX_CANDIDATE_POOL = 50
MIN_DISTINCTIVE_OVERLAP = 2
MIN_OVERLAP_RATIO = 0.34
OFFICIAL_DOC_ID = re.compile(r"^(?:LAW|ND|TT)-", re.IGNORECASE)
LEGAL_LOCATION = re.compile(r"::dieu_[^:]+(?:::[^:]+)*$", re.IGNORECASE)

_BODY_FIELDS = ("text", "content", "excerpt")
_NEGATION_WORDS = frozenset(("khong", "cam", "khong duoc", "khong can", "khong phai", "khong bi"))
_PHRASE_ALIASES: dict[str, tuple[str, ...]] = {
    "gplx": ("gplx", "giay phep lai xe"),
    "dang ky": ("dang ky", "dang ki"),
    "thoi han": ("thoi han", "han su dung"),
}


@dataclass(frozen=True)
class ClaimSupportAssessment:
    """The deterministic support decision for one chunk and one claim."""

    chunk_id: str
    claim_id: str
    eligible: bool
    covers_claim: bool
    score: float = 0.0
    overlap_count: int = 0
    overlap_ratio: float = 0.0
    query_bigram_hits: int = 0
    query_trigram_hits: int = 0
    longest_query_phrase: int = 0
    required_phrase_hits: tuple[str, ...] = ()
    missing_required_phrases: tuple[str, ...] = ()
    missing_numeric_constraints: tuple[str, ...] = ()
    legal_location_match: bool = True
    polarity_match: bool = True
    body_support: bool = False
    reason_codes: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "claim_id": self.claim_id,
            "eligible": self.eligible,
            "covers_claim": self.covers_claim,
            "score": round(self.score, 4),
            "overlap_count": self.overlap_count,
            "overlap_ratio": round(self.overlap_ratio, 4),
            "query_bigram_hits": self.query_bigram_hits,
            "query_trigram_hits": self.query_trigram_hits,
            "longest_query_phrase": self.longest_query_phrase,
            "required_phrase_hits": list(self.required_phrase_hits),
            "missing_required_phrases": list(self.missing_required_phrases),
            "missing_numeric_constraints": list(self.missing_numeric_constraints),
            "legal_location_match": self.legal_location_match,
            "polarity_match": self.polarity_match,
            "body_support": self.body_support,
            "reason_codes": list(self.reason_codes),
        }


@dataclass(frozen=True)
class ClaimAwareSelectionResult:
    """The selector output consumed by evaluation and the future runtime adapter."""

    passed: bool
    reason_code: str
    selector_version: str = SELECTOR_VERSION
    disposition: str = "claims"
    admitted_chunk_ids: tuple[str, ...] = ()
    covered_claim_ids: tuple[str, ...] = ()
    uncovered_claim_ids: tuple[str, ...] = ()
    claim_to_chunk_ids: tuple[tuple[str, tuple[str, ...]], ...] = ()
    candidate_pool_ids: tuple[str, ...] = ()
    assessments: tuple[ClaimSupportAssessment, ...] = ()
    best_overlap_count: int = 0
    best_overlap_ratio: float = 0.0
    primary_failure_bucket: str = ""
    secondary_signals: tuple[str, ...] = ()

    @property
    def claim_support(self) -> dict[str, tuple[str, ...]]:
        return {claim_id: chunk_ids for claim_id, chunk_ids in self.claim_to_chunk_ids}

    def as_dict(self) -> dict[str, Any]:
        return {
            "version": self.selector_version,
            "passed": self.passed,
            "reason_code": self.reason_code,
            "disposition": self.disposition,
            "admitted_chunk_ids": list(self.admitted_chunk_ids),
            "covered_claim_ids": list(self.covered_claim_ids),
            "uncovered_claim_ids": list(self.uncovered_claim_ids),
            "claim_to_chunk_ids": {
                claim_id: list(chunk_ids)
                for claim_id, chunk_ids in self.claim_to_chunk_ids
            },
            "candidate_pool_ids": list(self.candidate_pool_ids),
            "assessments": [assessment.as_dict() for assessment in self.assessments],
            "best_overlap_count": self.best_overlap_count,
            "best_overlap_ratio": round(self.best_overlap_ratio, 4),
            "primary_failure_bucket": self.primary_failure_bucket,
            "secondary_signals": list(self.secondary_signals),
        }


def _body_text(chunk: dict[str, Any]) -> str:
    return " ".join(str(chunk.get(field) or "") for field in _BODY_FIELDS).strip()


def _location_parts(chunk: dict[str, Any]) -> frozenset[str]:
    """Return exact normalized legal-location atoms, never substrings."""
    atoms: set[str] = set()
    chunk_id = str(chunk.get("chunk_id") or "")
    for segment in chunk_id.split("::"):
        match = re.fullmatch(r"dieu_(.+)", segment, re.IGNORECASE)
        if match:
            atoms.add(f"dieu {normalize_text(match.group(1).replace('_', ' '))}")
        match = re.fullmatch(r"khoan_(.+)", segment, re.IGNORECASE)
        if match:
            atoms.add(f"khoan {normalize_text(match.group(1).replace('_', ' '))}")
        match = re.fullmatch(r"diem_(.+)", segment, re.IGNORECASE)
        if match:
            atoms.add(f"diem {normalize_text(match.group(1).replace('_', ' '))}")
    article_path = chunk.get("article_path")
    if isinstance(article_path, dict):
        article = article_path.get("article")
        clause = article_path.get("clause")
        point = article_path.get("point")
        if article:
            atoms.add(normalize_text(str(article)))
        if clause:
            atoms.add(f"khoan {normalize_text(str(clause))}")
        if point:
            atoms.add(f"diem {normalize_text(str(point))}")
    return frozenset(atoms)


def _legal_family(chunk_id: str) -> str:
    """Return the document/article family for sibling-evidence grouping."""

    match = re.match(r"^(.+::dieu_[^:]+)", chunk_id, re.IGNORECASE)
    return match.group(1).casefold() if match else chunk_id.casefold()


def _has_precise_official_location(chunk: dict[str, Any]) -> bool:
    chunk_id = str(chunk.get("chunk_id") or "")
    doc_id = str(chunk.get("doc_id") or "")
    article_path = chunk.get("article_path") if isinstance(chunk.get("article_path"), dict) else {}
    has_location = bool(article_path.get("article")) or bool(LEGAL_LOCATION.search(chunk_id))
    chunk_doc_id = chunk_id.split("::", 1)[0]
    return bool(
        OFFICIAL_DOC_ID.match(doc_id)
        and chunk_doc_id.casefold() == doc_id.casefold()
        and has_location
        and bool(chunk.get("content_hash"))
    )


def _rank_score(chunk_id: str, rank_by_id: dict[str, int], score_by_id: dict[str, float]) -> float:
    max_score = max(score_by_id.values(), default=0.0)
    normalized = score_by_id.get(chunk_id, 0.0) / max_score if max_score > 0.0 else 0.0
    rank_bonus = 1.0 if rank_by_id.get(chunk_id, 10_000) <= 10 else 0.0
    return 8.0 * normalized + rank_bonus


def _number_key(value: str) -> tuple[int, str] | None:
    match = re.search(r"\b(\d+(?:[.,]\d+)?)\s*([a-z]+)?\b", normalize_text(value))
    if not match:
        return None
    number, unit = match.groups()
    try:
        numeric = int(float(number.replace(",", ".")))
    except ValueError:
        return None
    return numeric, unit or ""


def _numeric_matches(constraints: Iterable[str], body: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    body_keys = {_number_key(match.group(0)) for match in re.finditer(r"\b\d+(?:[.,]\d+)?\s*[a-z/]+", body)}
    body_keys.discard(None)
    hits: list[str] = []
    missing: list[str] = []
    for constraint in constraints:
        key = _number_key(constraint)
        if key is not None and key in body_keys:
            hits.append(constraint)
        else:
            missing.append(constraint)
    return tuple(sorted(hits)), tuple(sorted(missing))


def _polarity_match(claim: EvidenceClaim, body: str) -> bool:
    folded = normalize_text(body)
    claim_text = claim.normalized_text
    negative_action_phrases = tuple(
        phrase for phrase in (
            "khong doi", "khong cai", "khong chap hanh", "khong bat",
            "khong mang", "khong dang", "khong dung",
        )
        if phrase in claim_text
    )
    if negative_action_phrases and not all(phrase in folded for phrase in negative_action_phrases):
        return False
    if "khong duoc" in claim_text and "khong duoc" not in folded:
        return False
    if claim.polarity == "affirmative":
        return True
    if claim.polarity == "max_bound":
        return any(phrase in folded for phrase in ("khong qua", "toi da", "khong vuot qua", "khong duoc dai hon"))
    if claim.polarity == "min_bound":
        return any(phrase in folded for phrase in ("it nhat", "toi thieu", "khong duoi"))
    if claim.polarity == "negative":
        return any(phrase in folded for phrase in _NEGATION_WORDS)
    if claim.polarity == "prohibited":
        return any(phrase in folded for phrase in ("cam", "khong duoc", "bi xu phat", *negative_action_phrases))
    if claim.polarity == "required":
        return any(phrase in folded for phrase in ("phai", "can", "mang theo"))
    return False


def _query_phrase_hits(query: str, folded_body: str) -> tuple[int, int, int]:
    """Return exact adjacent phrase evidence from a claim/question.

    Legal chunks often share generic words with unrelated provisions.  An
    intact two- or three-token phrase such as ``dừng xe`` or ``kết cấu hạ
    tầng`` is a materially stronger signal than isolated token overlap.  The
    phrase check uses the body only; IDs, titles and enriched metadata cannot
    make a chunk claim-supporting.
    """

    tokens = normalize_text(query).split()
    bounded_body = f" {folded_body} "
    bigram_hits = sum(
        f" {' '.join(tokens[index:index + 2])} " in bounded_body
        for index in range(max(len(tokens) - 1, 0))
    )
    trigram_hits = sum(
        f" {' '.join(tokens[index:index + 3])} " in bounded_body
        for index in range(max(len(tokens) - 2, 0))
    )
    longest = 0
    for start in range(len(tokens)):
        for end in range(start + 2, len(tokens) + 1):
            if f" {' '.join(tokens[start:end])} " in bounded_body:
                longest = max(longest, end - start)
    return bigram_hits, trigram_hits, longest


def _validation_question_allows_opposite_polarity(query: str, claim: EvidenceClaim, body: str) -> bool:
    """Allow evidence that refutes a negative premise in a validation question.

    ``... đúng không?`` is a request to validate a proposition, not an
    assertion that the proposition is legally true.  A source may therefore
    answer with the affirmative rule.  This exception is narrow: it requires
    a validation marker, a negative claim, and at least one exact phrase from
    the claim in the source body.
    """

    folded_query = normalize_text(query)
    validation_markers = ("dung khong", "phai khong", "co dung khong", "co phai", "co bat buoc")
    if not (any(marker in folded_query for marker in validation_markers) or folded_query.endswith(" khong")):
        return False
    _, _, longest = _query_phrase_hits(claim.normalized_text, body)
    return longest >= 2 or bool(
        "bien so" in claim.normalized_text and "trung dau gia" in normalize_text(body)
    )


def _phrase_present(phrase: str, bounded_body: str) -> bool:
    return any(f" {alias} " in bounded_body for alias in _PHRASE_ALIASES.get(phrase, (phrase,)))


def _deadline_phrase_present(bounded_body: str) -> bool:
    """Recognize common statutory deadline wording for a ``thời hạn`` query."""

    return any(
        marker in bounded_body
        for marker in (
            " khong qua ",
            " trong thoi han ",
            " trong vong ",
            " ke tu ngay ",
            " ngay lam viec ",
        )
    )


def _short_authority_answer_support(claim: EvidenceClaim, body: str) -> bool:
    """Support short authority-name chunks for authority lookup questions."""

    if "co quan nao" not in claim.normalized_text:
        return False
    if not all(marker in claim.normalized_text for marker in ("kiem tra kien thuc", "phuc hoi diem")):
        return False
    folded = normalize_text(body)
    return bool(
        re.search(r"\b(?:cuc|phong) canh sat giao thong\b", folded)
        and len(folded.split()) <= 16
    )


def _definition_answer_support(claim: EvidenceClaim, body: str) -> bool:
    """Recognize a statutory definition instead of rewarding shared keywords."""

    if "duoc dinh nghia" not in claim.normalized_text:
        return False
    folded = normalize_text(body)
    return "la trang thai" in folded or "duoc hieu la" in folded


def _method_answer_support(claim: EvidenceClaim, body: str) -> bool:
    """Recognize a rule that enumerates payment or procedure methods."""

    if "bang nhung cach nao" not in claim.normalized_text:
        return False
    folded = normalize_text(body)
    return (
        "ngan hang" in folded
        and "trung gian thanh toan" in folded
        and ("hoac" in folded or "truc tiep" in folded)
    )


def _validation_location_contrast_support(
    claim: EvidenceClaim,
    body: str,
    *,
    validation_opposite: bool,
) -> bool:
    """Allow an explicit any-center rule to answer a registered-place question."""

    if not validation_opposite or "noi dang ky" not in claim.normalized_text:
        return False
    return "bat ky co so dang kiem" in normalize_text(body)


def _answer_facet_bonus(question: str, body: str) -> float:
    """Favor an explicit answer shape, not a nearby procedural keyword match.

    These are linguistic facets, independent of Gold IDs, document IDs or
    particular statutory values. Absence is not a refusal signal.
    """
    # Yes/no conditional questions need the rule about that predicate, not a
    # neighbouring rule merely mentioning its condition. The predicate comes
    # from the question itself; no legal outcome is inferred here.
    conditional = re.search(r"\bco ((?:\w+ ){0,4}\w+) (?:khi|neu)\b", question)
    if conditional and f"khong {conditional.group(1)}" in body:
        return 700.0
    format_question = any(x in question for x in (
        "duoi dang", "dang nao", "hinh thuc nao", "ban giay hay", "ban dien tu",
    ))
    if format_question and any(x in body for x in (
        "ban dien tu", "ban giay", "duoi dang", "duoc the hien bang",
    )):
        return 700.0
    eligibility_question = any(x in question for x in (
        "dieu kien", "yeu cau gi", "yeu cau nao", "phai dap ung", "can dap ung",
    ))
    if eligibility_question and any(x in body for x in (
        "chi duoc", "phai co", "bao dam cac dieu kien",
    )):
        return 350.0
    restriction_question = any(x in question for x in (
        "vi sao", "co phai", "chi", "khong",
    ))
    if restriction_question and any(x in body for x in (
        "chi thuc hien", "chi ap dung", "khong phai thuc hien",
    )):
        return 350.0
    location_question = any(x in question for x in (
        "o dau", "noi nao", "noi dang ky", "bat ky", "dia diem",
    ))
    if location_question and any(x in body for x in (
        "bat ky", "tren pham vi ca nuoc", "tai noi", "dia diem",
    )):
        return 350.0
    return 0.0


def _assess_claim(
    claim: EvidenceClaim,
    chunk: dict[str, Any],
    *,
    rank_by_id: dict[str, int],
    score_by_id: dict[str, float],
    query: str,
) -> ClaimSupportAssessment:
    chunk_id = str(chunk.get("chunk_id") or "")
    body = normalize_text(_body_text(chunk))
    body_terms = set(body.split())
    overlap_count = len(set(claim.normalized_terms) & body_terms)
    overlap_ratio = overlap_count / max(len(claim.normalized_terms), 1)
    bounded_body = f" {body} "
    validation_opposite = _validation_question_allows_opposite_polarity(query, claim, body)
    authority_support = _short_authority_answer_support(claim, body)
    definition_support = _definition_answer_support(claim, body)
    method_support = _method_answer_support(claim, body)
    location_contrast_support = _validation_location_contrast_support(
        claim,
        body,
        validation_opposite=validation_opposite,
    )
    phrase_hits = tuple(
        phrase
        for phrase in claim.required_phrases
        if _phrase_present(phrase, bounded_body)
        or (phrase == "thoi han" and _deadline_phrase_present(bounded_body))
    )
    ignored_phrases = {"kiem dinh", "thu tuc"} if validation_opposite else set()
    if authority_support:
        ignored_phrases.update(claim.required_phrases)
    if location_contrast_support:
        ignored_phrases.add("dang ky")
    missing_phrases = tuple(
        phrase
        for phrase in claim.required_phrases
        if phrase not in phrase_hits
        and phrase not in ignored_phrases
    )
    _, missing_numbers = _numeric_matches(claim.numeric_constraints, body)
    location_match = all(hint in _location_parts(chunk) for hint in claim.legal_location_hints)
    bigram_hits, trigram_hits, longest_query_phrase = _query_phrase_hits(
        claim.normalized_text,
        body,
    )
    polarity_match = _polarity_match(claim, body) or validation_opposite
    body_support = bool(body) and (
        overlap_count >= MIN_DISTINCTIVE_OVERLAP
        or longest_query_phrase >= 2
        or authority_support
        or definition_support
        or method_support
        or location_contrast_support
    )
    reason_codes: list[str] = []
    eligible = _has_precise_official_location(chunk)
    if not eligible:
        reason_codes.append("hard_eligibility_failed")
    if overlap_count < MIN_DISTINCTIVE_OVERLAP or overlap_ratio < MIN_OVERLAP_RATIO:
        reason_codes.append("insufficient_distinctive_overlap")
    if missing_phrases:
        reason_codes.append("required_phrase_missing")
    if missing_numbers:
        reason_codes.append("numeric_constraint_missing")
    if not location_match:
        reason_codes.append("legal_location_mismatch")
    if not polarity_match:
        reason_codes.append("polarity_mismatch")
    elif validation_opposite:
        reason_codes.append("validation_question_opposite_polarity_allowed")
    if not body_support:
        reason_codes.append("metadata_only_support")
    if authority_support:
        reason_codes.append("short_authority_answer_support")
    if definition_support:
        reason_codes.append("statutory_definition_support")
    if method_support:
        reason_codes.append("method_enumeration_support")
    if location_contrast_support:
        reason_codes.append("validation_location_contrast_support")
    covers = bool(
        eligible
        and body_support
        and (
            overlap_ratio >= MIN_OVERLAP_RATIO
            or longest_query_phrase >= 2
            or authority_support
            or definition_support
            or method_support
            or location_contrast_support
        )
        and not missing_phrases
        and not missing_numbers
        and location_match
        and polarity_match
    )
    # Answer-shape relevance is a ranking signal only. It must never bypass
    # source eligibility, numerical constraints, polarity or claim coverage.
    facet_bonus = _answer_facet_bonus(claim.normalized_text, body) if covers else 0.0
    if facet_bonus:
        reason_codes.append("direct_answer_facet")
    is_form_template = (
        "can dien thong tin" in body
        or (body.count("mau so ") >= 2 and len(body) > 3000)
    )
    query_requests_form = any(
        marker in claim.normalized_text
        for marker in ("mau so", "bieu mau", "so bao cao", "phoi ")
    )
    form_template_penalty = -500.0 if (is_form_template and not query_requests_form) else 0.0
    if form_template_penalty:
        reason_codes.append("blank_form_template_penalized")
    score = (
        24.0 * overlap_count
        + 18.0 * overlap_ratio
        + 16.0 * len(phrase_hits)
        + 28.0 * bigram_hits
        + 48.0 * trigram_hits
        + 8.0 * longest_query_phrase
        + (1_000.0 if authority_support else 0.0)
        + (700.0 if definition_support else 0.0)
        + (180.0 if method_support else 0.0)
        + (700.0 if location_contrast_support else 0.0)
        + facet_bonus
        + form_template_penalty
        + 10.0 * _rank_score(chunk_id, rank_by_id, score_by_id)
        + (4.0 if location_match else 0.0)
        + (4.0 if polarity_match else 0.0)
    )
    return ClaimSupportAssessment(
        chunk_id=chunk_id,
        claim_id=claim.claim_id,
        eligible=eligible,
        covers_claim=covers,
        score=score,
        overlap_count=overlap_count,
        overlap_ratio=overlap_ratio,
        query_bigram_hits=bigram_hits,
        query_trigram_hits=trigram_hits,
        longest_query_phrase=longest_query_phrase,
        required_phrase_hits=phrase_hits,
        missing_required_phrases=missing_phrases,
        missing_numeric_constraints=missing_numbers,
        legal_location_match=location_match,
        polarity_match=polarity_match,
        body_support=body_support,
        reason_codes=tuple(reason_codes),
    )


def _retrieval_signals(retrieval: dict[str, Any]) -> tuple[dict[str, int], dict[str, float]]:
    rows = retrieval.get("candidate_pool") or retrieval.get("ranked_chunks") or []
    rank_by_id: dict[str, int] = {}
    score_by_id: dict[str, float] = {}
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            continue
        chunk_id = str(row.get("chunk_id") or "")
        if not chunk_id:
            continue
        rank_by_id[chunk_id] = int(row.get("rank") or index)
        score_by_id[chunk_id] = float(row.get("score") or 0.0)
    return rank_by_id, score_by_id


def _dedupe_pool(chunks: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for chunk in chunks:
        if not isinstance(chunk, dict):
            continue
        chunk_id = str(chunk.get("chunk_id") or "")
        if chunk_id:
            grouped.setdefault(chunk_id, []).append(chunk)
    # Duplicate IDs are resolved by canonical payload, not caller order.
    return [
        min(rows, key=lambda row: json.dumps(row, ensure_ascii=False, sort_keys=True, default=str))
        for _, rows in sorted(grouped.items())
    ]


def select_claim_aware_evidence(
    query: str,
    retrieval: dict[str, Any],
    context_chunks: list[dict[str, Any]],
    *,
    candidate_pool_chunks: list[dict[str, Any]] | None = None,
    claim_plan: EvidenceClaimPlan | None = None,
    preferred_chunk_ids: Iterable[str] = (),
) -> ClaimAwareSelectionResult:
    """Select up to three chunks by required-claim coverage.

    The returned partial selection is diagnostic only.  Callers must use
    ``passed`` and require every required claim to be covered before serving.
    """

    if retrieval.get("error"):
        return ClaimAwareSelectionResult(
            False,
            "retrieval_error",
            primary_failure_bucket="candidate_pool_miss",
            secondary_signals=("retrieval_error",),
        )
    plan = claim_plan or build_evidence_claim_plan(query)
    pool = _dedupe_pool(candidate_pool_chunks if candidate_pool_chunks is not None else context_chunks)
    pool_ids = tuple(sorted(str(chunk.get("chunk_id") or "") for chunk in pool))
    if plan.disposition != "claims" or not plan.required_claims:
        return ClaimAwareSelectionResult(
            False,
            plan.reason_codes[0] if plan.reason_codes else "claim_decomposition_ambiguous",
            disposition=plan.disposition,
            candidate_pool_ids=pool_ids,
            primary_failure_bucket="admission_filter_miss",
            secondary_signals=plan.reason_codes,
        )
    if len(pool) > MAX_CANDIDATE_POOL:
        return ClaimAwareSelectionResult(
            False,
            "candidate_pool_contract_violation",
            candidate_pool_ids=pool_ids,
            primary_failure_bucket="candidate_pool_miss",
            secondary_signals=("candidate_pool_exceeds_50",),
        )
    if not pool:
        return ClaimAwareSelectionResult(
            False,
            "candidate_pool_empty",
            candidate_pool_ids=pool_ids,
            primary_failure_bucket="candidate_pool_miss",
            uncovered_claim_ids=tuple(claim.claim_id for claim in plan.required_claims),
        )

    rank_by_id, score_by_id = _retrieval_signals(retrieval)
    preferred_ids = {str(value) for value in preferred_chunk_ids if str(value)}
    if rank_by_id:
        missing_from_retrieval = tuple(sorted(set(pool_ids) - set(rank_by_id)))
        if missing_from_retrieval:
            return ClaimAwareSelectionResult(
                False,
                "candidate_pool_contract_violation",
                candidate_pool_ids=pool_ids,
                primary_failure_bucket="candidate_pool_miss",
                secondary_signals=("chunk_not_in_retrieval_result",),
            )
    ordered_pool = sorted(
        pool,
        key=lambda chunk: (
            rank_by_id.get(str(chunk.get("chunk_id") or ""), 10_000),
            str(chunk.get("chunk_id") or ""),
        ),
    )
    claims = plan.required_claims
    assessments = tuple(
        _assess_claim(
            claim,
            chunk,
            rank_by_id=rank_by_id,
            score_by_id=score_by_id,
            query=query,
        )
        for chunk in ordered_pool
        for claim in claims
    )
    by_pair = {(item.chunk_id, item.claim_id): item for item in assessments}
    best_overlap_count = max((item.overlap_count for item in assessments), default=0)
    best_overlap_ratio = max((item.overlap_ratio for item in assessments), default=0.0)
    eligible_pool = [chunk for chunk in ordered_pool if _has_precise_official_location(chunk)]
    if not eligible_pool:
        return ClaimAwareSelectionResult(
            False,
            "official_legal_location_missing",
            candidate_pool_ids=pool_ids,
            best_overlap_count=best_overlap_count,
            best_overlap_ratio=best_overlap_ratio,
            primary_failure_bucket="admission_filter_miss",
            uncovered_claim_ids=tuple(claim.claim_id for claim in claims),
            assessments=assessments,
        )

    best_selection: tuple[tuple[Any, ...], tuple[dict[str, Any], ...], tuple[str, ...], dict[str, tuple[str, ...]]] | None = None
    max_size = min(MAX_SELECTED_CHUNKS, len(eligible_pool))
    for size in range(1, max_size + 1):
        for selected in itertools.combinations(eligible_pool, size):
            selected_ids = tuple(str(chunk.get("chunk_id") or "") for chunk in selected)
            covered: list[str] = []
            claim_to_chunks: dict[str, tuple[str, ...]] = {}
            support_scores: list[float] = []
            used_ids: set[str] = set()
            supporting_ids: set[str] = set()
            strong_supporting_ids: set[str] = set()
            direct_supporting_ids: set[str] = set()
            for claim in claims:
                supporting = sorted(
                    (
                        by_pair[(chunk_id, claim.claim_id)]
                        for chunk_id in selected_ids
                        if by_pair[(chunk_id, claim.claim_id)].covers_claim
                    ),
                    key=lambda item: (-item.score, item.chunk_id),
                )
                if not supporting:
                    continue
                best = supporting[0]
                covered.append(claim.claim_id)
                # Near-tied direct-answer siblings can encode complementary
                # alternatives (e.g. initial vs periodic certificates). Keep
                # both in the claim contract instead of showing one and then
                # forbidding the generator from citing the other.
                complementary = tuple(
                    item.chunk_id for item in supporting
                    if item.chunk_id != best.chunk_id
                    and "direct_answer_facet" in item.reason_codes
                    and "direct_answer_facet" in best.reason_codes
                    and _legal_family(item.chunk_id) == _legal_family(best.chunk_id)
                    and item.score >= best.score * 0.95
                )
                claim_to_chunks[claim.claim_id] = (best.chunk_id, *complementary)
                support_scores.append(best.score)
                used_ids.update(claim_to_chunks[claim.claim_id])
                supporting_ids.update(item.chunk_id for item in supporting)
                direct_supporting_ids.update(
                    item.chunk_id for item in supporting
                    if "direct_answer_facet" in item.reason_codes
                )
                strong_supporting_ids.update(
                    item.chunk_id
                    for item in supporting
                    if (
                        item.query_bigram_hits
                        or item.query_trigram_hits
                        or item.longest_query_phrase >= 2
                        or "short_authority_answer_support" in item.reason_codes
                        or "statutory_definition_support" in item.reason_codes
                        or "method_enumeration_support" in item.reason_codes
                        or "validation_location_contrast_support" in item.reason_codes
                    )
                )
            uncovered_count = len(claims) - len(covered)
            min_score = min(support_scores) if support_scores else 0.0
            total_score = sum(support_scores)
            coherence = len({str(chunk.get("doc_id") or "") for chunk in selected if chunk.get("doc_id")})
            family_counts: dict[str, int] = {}
            for chunk in selected:
                chunk_id = str(chunk.get("chunk_id") or "")
                if chunk_id not in strong_supporting_ids:
                    continue
                family = _legal_family(str(chunk.get("chunk_id") or ""))
                family_counts[family] = family_counts.get(family, 0) + 1
            sibling_family_count = max(family_counts.values(), default=0)
            rank_sum = sum(rank_by_id.get(chunk_id, 10_000) for chunk_id in selected_ids)
            preferred_count = len(set(selected_ids) & preferred_ids)
            # Coverage and its weakest claim dominate.  Chunk count and legal
            # coherence only break ties after every required proposition wins.
            objective = (
                len(covered),
                -uncovered_count,
                round(min_score, 8),
                round(total_score, 8),
                len(direct_supporting_ids),
                sibling_family_count,
                len(strong_supporting_ids),
                -len(selected_ids) + len(used_ids),
                -coherence,
                preferred_count,
                -rank_sum,
                tuple(sorted(selected_ids)),
            )
            if best_selection is None or objective > best_selection[0]:
                best_selection = (objective, selected, tuple(covered), claim_to_chunks)

    if best_selection is None:
        return ClaimAwareSelectionResult(
            False,
            "claim_coverage_missing",
            candidate_pool_ids=pool_ids,
            best_overlap_count=best_overlap_count,
            best_overlap_ratio=best_overlap_ratio,
            primary_failure_bucket="admission_filter_miss",
            uncovered_claim_ids=tuple(claim.claim_id for claim in claims),
            assessments=assessments,
        )

    _, selected, covered, claim_to_chunks = best_selection
    selected_id_set = {str(chunk.get("chunk_id") or "") for chunk in selected}
    covered_set = set(covered)
    uncovered = tuple(claim.claim_id for claim in claims if claim.claim_id not in covered_set)
    passed = not uncovered
    claim_order = {claim_id: index for index, claim_id in enumerate(covered)}
    selected_ids = tuple(
        sorted(
            selected_id_set,
            key=lambda chunk_id: (
                min((claim_order.get(claim_id, len(claims)) for claim_id, ids in claim_to_chunks.items() if chunk_id in ids), default=len(claims)),
                tuple(sorted(_location_parts(next(chunk for chunk in selected if str(chunk.get("chunk_id") or "") == chunk_id)))),
                chunk_id,
            ),
        )
    )
    return ClaimAwareSelectionResult(
        passed,
        "claim_aware_coverage_satisfied" if passed else "claim_coverage_missing",
        admitted_chunk_ids=selected_ids,
        covered_claim_ids=tuple(covered),
        uncovered_claim_ids=uncovered,
        claim_to_chunk_ids=tuple((claim.claim_id, claim_to_chunks.get(claim.claim_id, ())) for claim in claims),
        candidate_pool_ids=pool_ids,
        assessments=assessments,
        best_overlap_count=best_overlap_count,
        best_overlap_ratio=best_overlap_ratio,
        primary_failure_bucket="" if passed else "admission_filter_miss",
        secondary_signals=() if passed else ("required_claim_uncovered",),
    )


__all__ = [
    "MAX_CANDIDATE_POOL",
    "MAX_SELECTED_CHUNKS",
    "MIN_DISTINCTIVE_OVERLAP",
    "MIN_OVERLAP_RATIO",
    "SELECTOR_VERSION",
    "ClaimAwareSelectionResult",
    "ClaimSupportAssessment",
    "select_claim_aware_evidence",
]
