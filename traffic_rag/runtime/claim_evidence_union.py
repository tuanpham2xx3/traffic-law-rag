"""Label-blind claim-wise decomposition and evidence union orchestration (P4).

Architecture/orchestration layer on top of a frozen pairwise scorer. Never inspects
Gold labels, never mutates corpus/model weights, and preserves claim-to-citation trace.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
import re
from typing import Any

from traffic_rag.runtime.source_verification import normalize_text

VERSION = "p4-claim-evidence-union-v1"
MAX_ATOMIC_CLAIMS = 4

GOLD_FORBIDDEN_FIELDS = frozenset(
    {
        "relevance_verdict",
        "supported_fact_indices",
        "fully_supported_fact_indices",
        "required_facts",
        "expected_answer",
        "label",
        "gold_citations",
    }
)

_STOPWORDS = frozenset(
    "a ai bi cac can chi cho co cua da dang de den dieu do duoc gi ha hay "
    "hoac hoi khi khong la lai lam mot nao neu nguoi nhu o phai phap luat "
    "quy dinh ra sao se theo the thi toi trong tu va ve voi xe giao thong "
    "nhu nao bao nhieu bao lau giay to".split()
)

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[?;])\s+")
_CONJUNCTION_SPLIT_RE = re.compile(r"\s+(?:và|va|đồng thời|dong thoi|cũng như|cung nhu)\s+", re.IGNORECASE)
_PREMISE_OPENING_RE = re.compile(r"^(?:muốn|muon|khi|nếu|neu|trường hợp|truong hop|đối với|doi voi)\b", re.IGNORECASE)
_INTERROGATIVE_CUT_RE = re.compile(
    r"\s+(?:có nội dung gì|co noi dung gi|phải làm gì|phai lam gi|cần gì|can gi|"
    r"thế nào|the nao|như thế nào|nhu the nao|bao nhiêu|bao nhieu|bao lâu|bao lau|"
    r"ở đâu|o dau|khi nào|khi nao|là gì|la gi|có được|co duoc|có phải|co phai|bị phạt|bi phat)\b",
    re.IGNORECASE,
)
_ELLIPTICAL_START_RE = re.compile(
    r"^(?:xe|người đó|nguoi do|họ|ho|đơn vị|don vi|trường hợp|truong hop|"
    r"giấy phép|giay phep|phù hiệu|phu hieu|biển số|bien so|mức phạt|muc phat|"
    r"thời hạn|thoi han|hồ sơ|ho so|thủ tục|thu tuc|có cần|co can|có phải|co phai|"
    r"phải|phai|cần|can|được|duoc|bị|bi|ngoài ra|ngoai ra|còn|con)\b",
    re.IGNORECASE,
)
_SHARED_PREFIX_CUT_RE = re.compile(
    r"\s+(?:thì\s+(?:bị|bi|phải|phai|cần|can|được|duoc|sẽ|se)?|bị|bi|phải|phai|cần|can|được|duoc|sẽ|se)\s+",
    re.IGNORECASE,
)

_ASPECT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("monetary_penalty", re.compile(r"\b(?:phat tien|muc phat|tien phat|dong|trieu)\b")),
    ("license_points_suspension", re.compile(r"\b(?:tru diem|diem gplx|diem bang lai|tuoc quyen su dung|tuoc giay phep|tuoc gplx|tich thu)\b")),
    ("permit_badge_registration", re.compile(r"\b(?:giay phep|gplx|phu hieu|bien so|dang ky xe|chung nhan|dang kiem|kiem dinh|kinh doanh van tai)\b")),
    ("deadline_validity", re.compile(r"\b(?:thoi han|bao lau|hieu luc|het han|tu ngay|ngay nao)\b")),
    ("condition_exception", re.compile(r"\b(?:dieu kien|truong hop|ngoai tru|ngoai le|mien)\b")),
    ("procedure_documents_fee", re.compile(r"\b(?:thu tuc|ho so|le phi|nop|cap lai|cap doi)\b")),
    ("liability_remedy", re.compile(r"\b(?:boi thuong|trach nhiem|khac phuc|buoc|dinh chi|hinh su)\b")),
)

_CHUNK_DIEU_RE = re.compile(r"::dieu_(\d+[a-z]?)", re.IGNORECASE)
_CHUNK_KHOAN_RE = re.compile(r"::khoan_(\d+[a-z]?)", re.IGNORECASE)
_CHUNK_PHULUC_RE = re.compile(r"::phu_luc_([a-z0-9_]+)", re.IGNORECASE)

ScorerFn = Callable[[str, Sequence[str]], Sequence[float]]
PairScorerFn = Callable[[Sequence[tuple[str, str]]], Sequence[float]]


@dataclass(frozen=True)
class AtomicClaim:
    """One decomposed retrieval claim derived strictly from the input query."""

    claim_id: str
    focus_text: str
    retrieval_query: str
    shared_context: str
    split_reason: str


@dataclass(frozen=True)
class ClaimDecomposition:
    """Result of deterministic query decomposition into 1..MAX_ATOMIC_CLAIMS."""

    original_query: str
    claims: tuple[AtomicClaim, ...]
    is_multi_claim: bool
    version: str = VERSION


@dataclass(frozen=True)
class UnionConfig:
    """Budgeted P4 evidence-union and sibling-expansion configuration."""

    top_k: int = 10
    anchor_global_k: int = 1
    per_claim_slots: int = 2
    max_same_appendix_in_top_k: int = 1
    enable_article_clause_expansion: bool = False
    max_sibling_slots: int = 1
    min_claim_score_gap_from_top: float = 4.0

    def __post_init__(self) -> None:
        if self.top_k < 1:
            raise ValueError("top_k must be >= 1")
        if self.anchor_global_k < 0:
            raise ValueError("anchor_global_k must be >= 0")
        if self.per_claim_slots < 1:
            raise ValueError("per_claim_slots must be >= 1")
        if self.max_same_appendix_in_top_k < 1:
            raise ValueError("max_same_appendix_in_top_k must be >= 1")
        if self.max_sibling_slots < 0:
            raise ValueError("max_sibling_slots must be >= 0")


@dataclass(frozen=True)
class ClaimEvidenceTrace:
    """Full provenance record explaining why a candidate sits at its final rank."""

    chunk_id: str
    final_rank: int
    global_rank: int
    global_score: float
    selection_reason: str
    admitted_by_claims: tuple[str, ...]
    claim_ranks: dict[str, int]
    claim_scores: dict[str, float]
    article_key: str | None
    clause_key: str | None


@dataclass(frozen=True)
class EvidenceUnionResult:
    """Re-ordered candidate pool with synthetic scores and claim-to-citation trace."""

    decomposition: ClaimDecomposition
    ordered_chunk_ids: tuple[str, ...]
    synthetic_scores: dict[str, float]
    traces: tuple[ClaimEvidenceTrace, ...]
    claim_to_citations: dict[str, tuple[str, ...]]
    stats: dict[str, Any] = field(default_factory=dict)


def _content_tokens(text: str) -> list[str]:
    return [tok for tok in normalize_text(text).split() if len(tok) >= 2 and tok not in _STOPWORDS and not tok.isdigit()]


def _aspect_categories(text: str) -> set[str]:
    folded = normalize_text(text)
    return {name for name, pattern in _ASPECT_PATTERNS if pattern.search(folded)}


def _extract_shared_context(sentence: str) -> str:
    clean = sentence.strip().rstrip("?;.")
    if "," in clean:
        prefix = clean.split(",", 1)[0].strip()
        if len(_content_tokens(prefix)) >= 3 or _PREMISE_OPENING_RE.match(prefix):
            return prefix
    match = _INTERROGATIVE_CUT_RE.search(clean)
    if match:
        prefix = clean[: match.start()].strip(" ,;:")
        if len(_content_tokens(prefix)) >= 3:
            return prefix
    return ""


def _needs_shared_context(sentence: str) -> bool:
    words = sentence.strip().split()
    return len(words) < 8 or bool(_ELLIPTICAL_START_RE.match(sentence.strip()))


def _split_intra_sentence_aspects(sentence: str) -> tuple[list[str], str]:
    """Split conjunctions only when both halves express distinct legal aspects."""
    parts = [p.strip(" ,;:") for p in _CONJUNCTION_SPLIT_RE.split(sentence.strip()) if p.strip(" ,;:")]
    if len(parts) < 2:
        return [sentence], ""
    # Try splitting at the first valid multi-aspect conjunction boundary
    for idx in range(1, len(parts)):
        left = " và ".join(parts[:idx]).strip()
        right = " và ".join(parts[idx:]).strip()
        if len(_content_tokens(left)) < 2 or len(_content_tokens(right)) < 2:
            continue
        # Extract shared premise/subject prefix from the left side
        match = None
        for m in _SHARED_PREFIX_CUT_RE.finditer(left):
            match = m
        if match and len(_content_tokens(left[: match.start()])) >= 2:
            shared_prefix = left[: match.start()].strip(" ,;:")
            left_body = left[match.start() :].strip()
        elif "," in left and len(_content_tokens(left.rsplit(",", 1)[0])) >= 2:
            shared_prefix = left.rsplit(",", 1)[0].strip(" ,;:")
            left_body = left.rsplit(",", 1)[1].strip()
        else:
            shared_prefix = ""
            left_body = left
        left_cats = _aspect_categories(left_body)
        right_cats = _aspect_categories(right)
        if left_cats and right_cats and left_cats.isdisjoint(right_cats):
            return [left, right], shared_prefix
    return [sentence], ""


def decompose_query_claims(query: str, *, max_claims: int = MAX_ATOMIC_CLAIMS) -> ClaimDecomposition:
    """Deterministically decompose a user query into 1..max_claims atomic retrieval claims."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("empty_query")
    if max_claims < 1:
        raise ValueError("max_claims must be >= 1")

    raw = " ".join(query.strip().split())
    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(raw) if s.strip()]

    raw_claims: list[tuple[str, str, str, str]] = []  # (focus, retrieval_query, shared_context, reason)
    if len(sentences) >= 2:
        shared_ctx = _extract_shared_context(sentences[0])
        for idx, sent in enumerate(sentences):
            if idx == 0:
                raw_claims.append((sent, sent, "", "multi_sentence"))
            elif shared_ctx and _needs_shared_context(sent):
                raw_claims.append((sent, f"{shared_ctx}, {sent}", shared_ctx, "multi_sentence_with_context"))
            else:
                raw_claims.append((sent, sent, "", "multi_sentence"))
    else:
        aspects, shared_prefix = _split_intra_sentence_aspects(raw)
        if len(aspects) >= 2:
            for idx, asp in enumerate(aspects):
                if idx == 0:
                    raw_claims.append((asp, asp, "", "multi_aspect_conjunction"))
                elif shared_prefix:
                    raw_claims.append((asp, f"{shared_prefix} {asp}", shared_prefix, "multi_aspect_with_context"))
                else:
                    raw_claims.append((asp, asp, "", "multi_aspect_conjunction"))

    if len(raw_claims) > max_claims:
        kept = raw_claims[: max_claims - 1]
        tail_focus = " ".join(item[0] for item in raw_claims[max_claims - 1 :])
        tail_ctx = raw_claims[max_claims - 1][2]
        tail_query = f"{tail_ctx}, {tail_focus}" if tail_ctx else tail_focus
        raw_claims = [*kept, (tail_focus, tail_query, tail_ctx, raw_claims[max_claims - 1][3])]

    if len(raw_claims) <= 1:
        single = AtomicClaim(
            claim_id="claim_1",
            focus_text=raw,
            retrieval_query=raw,
            shared_context="",
            split_reason="single_claim",
        )
        return ClaimDecomposition(original_query=raw, claims=(single,), is_multi_claim=False)

    claims = tuple(
        AtomicClaim(
            claim_id=f"claim_{i}",
            focus_text=focus,
            retrieval_query=rq,
            shared_context=ctx,
            split_reason=reason,
        )
        for i, (focus, rq, ctx, reason) in enumerate(raw_claims, start=1)
    )
    return ClaimDecomposition(original_query=raw, claims=claims, is_multi_claim=True)


def extract_legal_location(candidate: Mapping[str, Any]) -> tuple[str | None, str | None, str | None]:
    """Parse (article_key, clause_key, appendix_key) from candidate metadata and chunk_id."""
    doc = str(candidate.get("doc_id") or candidate.get("source_doc_id") or "").strip()
    cid = str(candidate.get("chunk_id") or "")
    ap = candidate.get("article_path") if isinstance(candidate.get("article_path"), Mapping) else {}

    article = ap.get("article")
    clause = ap.get("clause")
    appendix = ap.get("appendix")

    if not article:
        m = _CHUNK_DIEU_RE.search(cid)
        if m:
            article = f"Điều {m.group(1)}"
    if not clause:
        m = _CHUNK_KHOAN_RE.search(cid)
        if m:
            clause = m.group(1)
    if not appendix:
        m = _CHUNK_PHULUC_RE.search(cid)
        if m:
            appendix = f"Phụ lục {m.group(1)}"

    prefix = f"{doc}::" if doc else ""
    article_key = f"{prefix}{normalize_text(str(article))}" if article else None
    clause_key = f"{article_key}::khoan_{normalize_text(str(clause))}" if (article_key and clause) else None
    appendix_key = f"{prefix}{normalize_text(str(appendix))}" if (appendix and not article_key) else None
    return article_key, clause_key, appendix_key


def validate_label_blind_candidates(candidates: Sequence[Mapping[str, Any]]) -> None:
    """Fail closed if any Gold evaluation label leaks into candidate inputs."""
    seen: set[str] = set()
    for cand in candidates:
        if not isinstance(cand, Mapping):
            raise ValueError("candidate must be a mapping")
        leaked = GOLD_FORBIDDEN_FIELDS.intersection(cand.keys())
        if leaked:
            raise ValueError("gold_label_leakage_forbidden")
        cid = cand.get("chunk_id")
        if not isinstance(cid, str) or not cid.strip():
            raise ValueError("candidate missing chunk_id")
        if cid in seen:
            raise ValueError(f"duplicate chunk_id: {cid}")
        seen.add(cid)
        text = cand.get("passage") if cand.get("passage") is not None else cand.get("text")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"candidate missing text/passage: {cid}")


def _candidate_text(cand: Mapping[str, Any]) -> str:
    text = cand.get("passage") if cand.get("passage") is not None else cand.get("text")
    return str(text)


def run_claim_evidence_union(
    query: str,
    candidates: Sequence[Mapping[str, Any]],
    scorer: ScorerFn,
    *,
    config: UnionConfig | None = None,
    pair_scorer: PairScorerFn | None = None,
) -> EvidenceUnionResult:
    """Score and order candidates via claim-wise decomposition and budgeted evidence union."""
    cfg = config or UnionConfig()
    validate_label_blind_candidates(candidates)
    decomposition = decompose_query_claims(query)
    if not candidates:
        return EvidenceUnionResult(
            decomposition=decomposition,
            ordered_chunk_ids=(),
            synthetic_scores={},
            traces=(),
            claim_to_citations={c.claim_id: () for c in decomposition.claims},
            stats={"is_multi_claim": decomposition.is_multi_claim, "pool_size": 0},
        )

    passages = [_candidate_text(c) for c in candidates]
    cids = [str(c["chunk_id"]) for c in candidates]
    locations = {str(c["chunk_id"]): extract_legal_location(c) for c in candidates}

    if not decomposition.is_multi_claim:
        global_raw = [float(s) for s in scorer(decomposition.original_query, passages)]
        if len(global_raw) != len(candidates):
            raise ValueError("scorer returned mismatched score count")
        global_scores = dict(zip(cids, global_raw, strict=True))
        global_order = sorted(cids, key=lambda cid: (-global_scores[cid], cid))
        n = len(global_order)
        synthetic = {cid: float(n - idx) for idx, cid in enumerate(global_order)}
        traces = tuple(
            ClaimEvidenceTrace(
                chunk_id=cid,
                final_rank=rank,
                global_rank=rank,
                global_score=global_scores[cid],
                selection_reason="global_single_claim",
                admitted_by_claims=("claim_1",),
                claim_ranks={"claim_1": rank},
                claim_scores={"claim_1": global_scores[cid]},
                article_key=locations[cid][0],
                clause_key=locations[cid][1],
            )
            for rank, cid in enumerate(global_order, start=1)
        )
        top_k_ids = tuple(global_order[: cfg.top_k])
        return EvidenceUnionResult(
            decomposition=decomposition,
            ordered_chunk_ids=tuple(global_order),
            synthetic_scores=synthetic,
            traces=traces,
            claim_to_citations={"claim_1": top_k_ids},
            stats={"is_multi_claim": False, "scorer_calls": 1, "pool_size": n},
        )

    effective_pair_scorer = pair_scorer
    if effective_pair_scorer is None:
        bound_self = getattr(scorer, "__self__", None)
        candidate_fn = getattr(bound_self, "score_pairs", None)
        if callable(candidate_fn):
            effective_pair_scorer = candidate_fn

    queries_to_score = [decomposition.original_query, *(claim.retrieval_query for claim in decomposition.claims)]
    batched_pair_scoring = effective_pair_scorer is not None
    scores_by_query: dict[str, list[float]] = {}
    unique_pairs_count = 0
    total_pairs_count = len(queries_to_score) * len(passages)

    if effective_pair_scorer is not None:
        pair_to_idx: dict[tuple[str, str], int] = {}
        unique_pairs: list[tuple[str, str]] = []
        for q_text in queries_to_score:
            for passage in passages:
                pair = (q_text, passage)
                if pair not in pair_to_idx:
                    pair_to_idx[pair] = len(unique_pairs)
                    unique_pairs.append(pair)
        unique_pairs_count = len(unique_pairs)
        raw_pair_scores = [float(s) for s in effective_pair_scorer(unique_pairs)]
        if len(raw_pair_scores) != len(unique_pairs):
            raise ValueError("pair_scorer returned mismatched score count")
        for q_text in queries_to_score:
            if q_text not in scores_by_query:
                scores_by_query[q_text] = [raw_pair_scores[pair_to_idx[(q_text, p)]] for p in passages]
        scorer_calls = 1
    else:
        for q_text in queries_to_score:
            if q_text in scores_by_query:
                continue
            q_scores = [float(s) for s in scorer(q_text, passages)]
            if len(q_scores) != len(candidates):
                raise ValueError(
                    "scorer returned mismatched score count"
                    if q_text == decomposition.original_query
                    else "scorer returned mismatched claim score count"
                )
            scores_by_query[q_text] = q_scores
        scorer_calls = len(scores_by_query)

    global_raw = scores_by_query[decomposition.original_query]
    global_scores = dict(zip(cids, global_raw, strict=True))
    global_order = sorted(cids, key=lambda cid: (-global_scores[cid], cid))
    global_ranks = {cid: rank for rank, cid in enumerate(global_order, start=1)}

    claim_scores_map: dict[str, dict[str, float]] = {}
    claim_orders: dict[str, list[str]] = {}
    claim_ranks_map: dict[str, dict[str, int]] = {}
    claim_top_scores: dict[str, float] = {}
    for claim in decomposition.claims:
        scores_seq = scores_by_query[claim.retrieval_query]
        sc = dict(zip(cids, scores_seq, strict=True))
        order = sorted(cids, key=lambda cid: (-sc[cid], cid))
        claim_scores_map[claim.claim_id] = sc
        claim_orders[claim.claim_id] = order
        claim_ranks_map[claim.claim_id] = {cid: r for r, cid in enumerate(order, start=1)}
        claim_top_scores[claim.claim_id] = sc[order[0]]

    top_k = min(cfg.top_k, len(cids))
    selected: list[str] = []
    selected_set: set[str] = set()
    reasons: dict[str, str] = {}
    admitted_by: dict[str, list[str]] = {cid: [] for cid in cids}
    appendix_counts: dict[str, int] = {}

    def _is_appendix_capped(cid: str) -> bool:
        app_key = locations[cid][2]
        return app_key is not None and appendix_counts.get(app_key, 0) >= cfg.max_same_appendix_in_top_k

    def _admit(cid: str, reason: str, claim_id: str | None = None) -> None:
        selected.append(cid)
        selected_set.add(cid)
        reasons[cid] = reason
        if claim_id:
            admitted_by[cid].append(claim_id)
        app_key = locations[cid][2]
        if app_key is not None:
            appendix_counts[app_key] = appendix_counts.get(app_key, 0) + 1

    # Phase A: global anchor(s)
    for cid in global_order:
        if len(selected) >= min(cfg.anchor_global_k, top_k):
            break
        if cid not in selected_set:
            _admit(cid, "global_anchor")

    # Phase B: round-robin claim evidence union
    for slot_idx in range(cfg.per_claim_slots):
        for claim in decomposition.claims:
            if len(selected) >= top_k:
                break
            cid_scores = claim_scores_map[claim.claim_id]
            top_score = claim_top_scores[claim.claim_id]
            for cid in claim_orders[claim.claim_id]:
                if cid in selected_set or _is_appendix_capped(cid):
                    continue
                if slot_idx >= 1 and cid_scores[cid] < top_score - cfg.min_claim_score_gap_from_top:
                    break
                _admit(cid, "claim_evidence_union", claim.claim_id)
                break

    # Phase C: optional Article -> Clause sibling expansion
    if cfg.enable_article_clause_expansion and cfg.max_sibling_slots > 0 and len(selected) < top_k:
        siblings_added = 0
        while siblings_added < cfg.max_sibling_slots and len(selected) < top_k:
            selected_articles = {locations[cid][0] for cid in selected if locations[cid][0] is not None}
            selected_clauses = {locations[cid][1] for cid in selected if locations[cid][1] is not None}
            best_cid: str | None = None
            best_key: tuple[float, float] | None = None
            for cid in cids:
                if cid in selected_set or _is_appendix_capped(cid):
                    continue
                art_key, cl_key, app_key = locations[cid]
                if app_key is not None or art_key is None or art_key not in selected_articles:
                    continue
                if cl_key is not None and cl_key in selected_clauses:
                    continue
                within_budget = any(
                    claim_scores_map[c.claim_id][cid] >= claim_top_scores[c.claim_id] - cfg.min_claim_score_gap_from_top
                    for c in decomposition.claims
                )
                if not within_budget:
                    continue
                max_claim_score = max(claim_scores_map[c.claim_id][cid] for c in decomposition.claims)
                cand_key = (max_claim_score, global_scores[cid])
                if best_key is None or cand_key > best_key:
                    best_key = cand_key
                    best_cid = cid
            if best_cid is None:
                break
            best_claim = max(decomposition.claims, key=lambda c: claim_scores_map[c.claim_id][best_cid]).claim_id
            _admit(best_cid, "article_clause_sibling", best_claim)
            siblings_added += 1

    # Phase D: backfill Top-K (non-appendix-capped first, then any remaining) and append tail in global_order
    for cid in global_order:
        if len(selected) >= top_k:
            break
        if cid not in selected_set and not _is_appendix_capped(cid):
            _admit(cid, "global_backfill")
    for cid in global_order:
        if len(selected) >= top_k:
            break
        if cid not in selected_set:
            _admit(cid, "global_backfill")

    ordered = list(selected)
    for cid in global_order:
        if cid not in selected_set:
            ordered.append(cid)
            reasons[cid] = "tail_global_order"

    n = len(ordered)
    synthetic = {cid: float(n - idx) for idx, cid in enumerate(ordered)}
    traces = tuple(
        ClaimEvidenceTrace(
            chunk_id=cid,
            final_rank=rank,
            global_rank=global_ranks[cid],
            global_score=global_scores[cid],
            selection_reason=reasons[cid],
            admitted_by_claims=tuple(admitted_by[cid]),
            claim_ranks={c.claim_id: claim_ranks_map[c.claim_id][cid] for c in decomposition.claims},
            claim_scores={c.claim_id: claim_scores_map[c.claim_id][cid] for c in decomposition.claims},
            article_key=locations[cid][0],
            clause_key=locations[cid][1],
        )
        for rank, cid in enumerate(ordered, start=1)
    )

    top_k_set = set(ordered[:top_k])
    claim_to_citations: dict[str, tuple[str, ...]] = {}
    for claim in decomposition.claims:
        direct = [cid for cid in ordered[:top_k] if claim.claim_id in admitted_by[cid]]
        if not direct:
            direct = [cid for cid in claim_orders[claim.claim_id] if cid in top_k_set][:1]
        claim_to_citations[claim.claim_id] = tuple(direct)

    return EvidenceUnionResult(
        decomposition=decomposition,
        ordered_chunk_ids=tuple(ordered),
        synthetic_scores=synthetic,
        traces=traces,
        claim_to_citations=claim_to_citations,
        stats={
            "is_multi_claim": True,
            "claim_count": len(decomposition.claims),
            "scorer_calls": scorer_calls,
            "batched_pair_scoring": batched_pair_scoring,
            "total_pairs": total_pairs_count,
            "unique_pairs": unique_pairs_count if batched_pair_scoring else total_pairs_count,
            "pool_size": n,
            "sibling_slots_used": sum(1 for cid in ordered[:top_k] if reasons[cid] == "article_clause_sibling"),
        },
    )


__all__ = [
    "AtomicClaim",
    "ClaimDecomposition",
    "ClaimEvidenceTrace",
    "EvidenceUnionResult",
    "GOLD_FORBIDDEN_FIELDS",
    "MAX_ATOMIC_CLAIMS",
    "PairScorerFn",
    "ScorerFn",
    "UnionConfig",
    "VERSION",
    "decompose_query_claims",
    "extract_legal_location",
    "run_claim_evidence_union",
    "validate_label_blind_candidates",
]
