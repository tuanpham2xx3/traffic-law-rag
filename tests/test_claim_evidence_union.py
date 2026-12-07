"""Unit tests for label-blind P4 claim decomposition and evidence union."""

from __future__ import annotations

import pytest

from traffic_rag.runtime.claim_evidence_union import (
    GOLD_FORBIDDEN_FIELDS,
    UnionConfig,
    decompose_query_claims,
    extract_legal_location,
    run_claim_evidence_union,
    validate_label_blind_candidates,
)


def _cand(
    chunk_id: str,
    passage: str,
    *,
    doc_id: str = "ND-158-2024",
    article: str | None = None,
    clause: str | None = None,
    appendix: str | None = None,
) -> dict:
    return {
        "chunk_id": chunk_id,
        "passage": passage,
        "doc_id": doc_id,
        "article_path": {"article": article, "clause": clause, "appendix": appendix},
    }


@pytest.mark.parametrize("field", sorted(GOLD_FORBIDDEN_FIELDS))
def test_rejects_gold_label_leakage(field: str) -> None:
    cands = [_cand("c1", "Noi dung dieu 10") | {field: "secret"}]
    with pytest.raises(ValueError, match="gold_label_leakage_forbidden"):
        validate_label_blind_candidates(cands)
    with pytest.raises(ValueError, match="gold_label_leakage_forbidden"):
        run_claim_evidence_union("Hỏi về điều 10?", cands, lambda q, ps: [1.0] * len(ps))


def test_multi_sentence_question_inherits_shared_context() -> None:
    q = (
        "Muốn dùng xe bốn bánh có gắn động cơ kinh doanh chở hàng, "
        "giấy phép kinh doanh vận tải của đơn vị phải có nội dung gì? "
        "Xe phải dán phù hiệu nào?"
    )
    plan = decompose_query_claims(q)
    assert plan.is_multi_claim is True
    assert len(plan.claims) == 2
    assert plan.claims[0].claim_id == "claim_1"
    assert "giấy phép kinh doanh vận tải" in plan.claims[0].retrieval_query
    assert plan.claims[1].focus_text == "Xe phải dán phù hiệu nào?"
    assert "xe bốn bánh có gắn động cơ kinh doanh chở hàng" in plan.claims[1].retrieval_query.lower()


def test_multi_aspect_conjunction_splits_and_inherits_subject() -> None:
    q = (
        "Lái xe vệ sinh môi trường không chạy đúng tuyến, phạm vi, thời gian quy định "
        "trong đô thị thì bị phạt tiền và trừ điểm bằng lái thế nào?"
    )
    plan = decompose_query_claims(q)
    assert plan.is_multi_claim is True
    assert len(plan.claims) == 2
    assert "phạt tiền" in plan.claims[0].retrieval_query
    assert "trừ điểm bằng lái" in plan.claims[1].retrieval_query
    assert "Lái xe vệ sinh môi trường" in plan.claims[1].retrieval_query


@pytest.mark.parametrize(
    "query",
    [
        "Xe chạy sai tuyến, phạm vi, thời gian quy định bị phạt bao nhiêu?",
        "Quy định tốc độ tối đa đối với xe ô tô và xe máy trong khu dân cư?",
        "Thủ tục lập và nộp hồ sơ đăng ký xe lần đầu như thế nào?",
    ],
)
def test_does_not_split_noun_or_verb_enumerations(query: str) -> None:
    plan = decompose_query_claims(query)
    assert plan.is_multi_claim is False
    assert len(plan.claims) == 1
    assert plan.claims[0].retrieval_query == query


def test_single_claim_passthrough_calls_scorer_once_and_preserves_order() -> None:
    cands = [
        _cand("c1", "A", article="Điều 1", clause="1"),
        _cand("c2", "B", article="Điều 1", clause="2"),
        _cand("c3", "C", article="Điều 2", clause="1"),
    ]
    calls: list[str] = []

    def scorer(query: str, passages: list[str] | tuple[str, ...]) -> list[float]:
        calls.append(query)
        return [0.2, 0.9, 0.5]

    res = run_claim_evidence_union("Mức phạt vượt đèn đỏ xe máy là bao nhiêu?", cands, scorer)
    assert res.decomposition.is_multi_claim is False
    assert len(calls) == 1
    assert res.ordered_chunk_ids == ("c2", "c3", "c1")
    assert all(t.selection_reason == "global_single_claim" for t in res.traces)
    assert res.synthetic_scores["c2"] > res.synthetic_scores["c3"] > res.synthetic_scores["c1"]


def test_multi_claim_union_with_appendix_cap_rescues_complementary_clause_into_top3() -> None:
    q = (
        "Muốn dùng xe bốn bánh có gắn động cơ kinh doanh chở hàng, "
        "giấy phép kinh doanh vận tải phải có nội dung gì? Xe phải dán phù hiệu nào?"
    )
    cands = [
        _cand("app_1", "Phu luc XIII mau 11 phu hieu xe cho hang", appendix="Phụ lục XIII"),
        _cand("app_2", "Phu luc XIII mau 12 phu hieu xe cho hang", appendix="Phụ lục XIII"),
        _cand("app_3", "Phu luc XIII mau 13 phu hieu xe cho hang", appendix="Phụ lục XIII"),
        _cand("d10_k4", "Dieu 10 khoan 4 phai co phu hieu XE CHO HANG", article="Điều 10", clause="4"),
        _cand("d10_k1", "Dieu 10 khoan 1 giay phep kinh doanh van tai co loai hinh xe bon banh", article="Điều 10", clause="1"),
    ]

    def scorer(query: str, passages):
        ql = query.lower()
        scores = []
        for p in passages:
            pl = p.lower()
            if "giay phep kinh doanh van tai" in ql and "phù hiệu" not in ql:
                # Claim 1 strongly prefers d10_k1
                scores.append(9.5 if "khoan 1" in pl else (1.0 if "khoan 4" in pl else 0.5))
            elif "phù hiệu" in ql and "giấy phép" not in ql:
                # Claim 2 likes d10_k4 and appendix chunks
                scores.append(9.0 if "khoan 4" in pl else (8.0 if "phu luc" in pl else 0.5))
            else:
                # Global query flooded by appendix chunks before d10_k1
                if "khoan 4" in pl:
                    scores.append(8.5)
                elif "mau 11" in pl:
                    scores.append(7.5)
                elif "mau 12" in pl:
                    scores.append(7.4)
                elif "mau 13" in pl:
                    scores.append(7.3)
                else:
                    scores.append(2.0)
        return scores

    res = run_claim_evidence_union(
        q,
        cands,
        scorer,
        config=UnionConfig(top_k=4, anchor_global_k=1, per_claim_slots=1, max_same_appendix_in_top_k=1),
    )
    top3 = set(res.ordered_chunk_ids[:3])
    assert "d10_k4" in top3
    assert "d10_k1" in top3
    assert set(res.ordered_chunk_ids) == {"app_1", "app_2", "app_3", "d10_k4", "d10_k1"}
    assert len(res.ordered_chunk_ids) == len(cands)
    assert res.claim_to_citations["claim_1"]
    assert res.claim_to_citations["claim_2"]


def test_article_clause_sibling_expansion_admits_sibling_within_cap() -> None:
    q = "Lái xe vi phạm thì bị phạt tiền và trừ điểm bằng lái thế nào?"
    cands = [
        _cand("d25_k1", "Dieu 25 khoan 1 phat tien 2 den 3 trieu", doc_id="ND-168-2024", article="Điều 25", clause="1"),
        _cand("other_1", "Dieu 99 khoan 1 noi dung khac", doc_id="ND-168-2024", article="Điều 99", clause="1"),
        _cand("other_2", "Dieu 88 khoan 1 noi dung khac", doc_id="ND-168-2024", article="Điều 88", clause="1"),
        _cand("d25_k2", "Dieu 25 khoan 2 tru 02 diem gplx", doc_id="ND-168-2024", article="Điều 25", clause="2"),
        _cand("d25_k3", "Dieu 25 khoan 3 hinh phat bo sung", doc_id="ND-168-2024", article="Điều 25", clause="3"),
    ]

    def scorer(query: str, passages):
        ql = query.lower()
        scores = []
        for p in passages:
            pl = p.lower()
            if "trừ điểm" in ql and "phạt tiền" not in ql:
                # Claim 2 puts other_1 slightly above d25_k2, so sibling phase rescues d25_k2 (not d25_k3 because cap=1)
                if "other_1" in pl or "dieu 99" in pl:
                    scores.append(7.5)
                elif "khoan 2" in pl:
                    scores.append(7.2)
                elif "khoan 3" in pl:
                    scores.append(7.1)
                else:
                    scores.append(1.0)
            else:
                if "khoan 1" in pl and "dieu 25" in pl:
                    scores.append(9.0)
                elif "dieu 88" in pl:
                    scores.append(7.6)
                elif "dieu 99" in pl:
                    scores.append(7.5)
                elif "khoan 2" in pl:
                    scores.append(5.5)
                else:
                    scores.append(5.4)
        return scores

    res = run_claim_evidence_union(
        q,
        cands,
        scorer,
        config=UnionConfig(
            top_k=5,
            anchor_global_k=1,
            per_claim_slots=1,
            enable_article_clause_expansion=True,
            max_sibling_slots=1,
            min_claim_score_gap_from_top=4.0,
        ),
    )
    reasons = {t.chunk_id: t.selection_reason for t in res.traces}
    assert reasons["d25_k2"] == "article_clause_sibling"
    assert sum(1 for r in reasons.values() if r == "article_clause_sibling") == 1
    assert res.stats["sibling_slots_used"] == 1


def test_extract_legal_location_falls_back_to_chunk_id() -> None:
    art, cl, app = extract_legal_location(
        {"chunk_id": "context-v3::ND-168-2024::dieu_25::khoan_2::0570", "doc_id": "ND-168-2024", "article_path": {}}
    )
    assert art == "ND-168-2024::dieu 25"
    assert cl == "ND-168-2024::dieu 25::khoan_2"
    assert app is None


def test_multi_claim_batched_pair_scorer_parity_and_dedup() -> None:
    q = "Lái xe vi phạm thì bị phạt tiền và trừ điểm bằng lái thế nào?"
    cands = [
        _cand("d25_k1", "Dieu 25 khoan 1 phat tien 2 den 3 trieu", doc_id="ND-168-2024", article="Điều 25", clause="1"),
        _cand("d25_k2", "Dieu 25 khoan 2 tru 02 diem gplx", doc_id="ND-168-2024", article="Điều 25", clause="2"),
        # Duplicate passage text verifies pair deduplication across candidates
        _cand("d25_k2_dup", "Dieu 25 khoan 2 tru 02 diem gplx", doc_id="ND-168-2024", article="Điều 25", clause="2"),
        _cand("other_1", "Dieu 99 khoan 1 noi dung khac", doc_id="ND-168-2024", article="Điều 99", clause="1"),
    ]

    def score_pair(query_text: str, passage_text: str) -> float:
        ql = query_text.lower()
        pl = passage_text.lower()
        if "trừ điểm" in ql and "phạt tiền" not in ql:
            return 9.0 if "tru 02 diem" in pl else 1.0
        if "phạt tiền" in ql and "trừ điểm" not in ql:
            return 9.5 if "phat tien" in pl else 1.5
        return 8.0 if "phat tien" in pl else (6.0 if "tru 02 diem" in pl else 2.0)

    seq_calls: list[str] = []

    def seq_scorer(query_text: str, passages):
        seq_calls.append(query_text)
        return [score_pair(query_text, p) for p in passages]

    pair_calls: list[list[tuple[str, str]]] = []

    def batch_pair_scorer(pairs):
        batch = list(pairs)
        pair_calls.append(batch)
        return [score_pair(a, b) for a, b in batch]

    cfg = UnionConfig(top_k=4, anchor_global_k=1, per_claim_slots=1, enable_article_clause_expansion=True)
    res_seq = run_claim_evidence_union(q, cands, seq_scorer, config=cfg)
    res_batched = run_claim_evidence_union(q, cands, seq_scorer, config=cfg, pair_scorer=batch_pair_scorer)

    assert len(seq_calls) == 3  # original + 2 claims
    assert len(pair_calls) == 1  # single batched call
    # 3 queries * 4 candidates = 12 total pairs, but 2 candidates share text -> 3 * 3 = 9 unique pairs
    assert res_batched.stats["scorer_calls"] == 1
    assert res_batched.stats["batched_pair_scoring"] is True
    assert res_batched.stats["total_pairs"] == 12
    assert res_batched.stats["unique_pairs"] == 9
    assert len(pair_calls[0]) == 9

    assert res_batched.ordered_chunk_ids == res_seq.ordered_chunk_ids
    assert res_batched.synthetic_scores == res_seq.synthetic_scores
    assert res_batched.claim_to_citations == res_seq.claim_to_citations
    assert res_batched.traces == res_seq.traces


def test_multi_claim_pair_scorer_mismatched_count_raises() -> None:
    q = "Lái xe vi phạm thì bị phạt tiền và trừ điểm bằng lái thế nào?"
    cands = [
        _cand("c1", "Phạt tiền 1 triệu", article="Điều 1", clause="1"),
        _cand("c2", "Trừ 2 điểm", article="Điều 1", clause="2"),
    ]
    with pytest.raises(ValueError, match="pair_scorer returned mismatched score count"):
        run_claim_evidence_union(
            q,
            cands,
            lambda _q, ps: [0.0] * len(ps),
            pair_scorer=lambda _pairs: [1.0],
        )
