import pytest

import pytest

from tools.data.question_pool_train_v1_author import (
    _normalize_query,
    build_questions,
    validate_question,
)


def _unit(text, *, doc_id="ND-166-2024", symbol="166/2024/NĐ-CP", chunk="ND-166-2024::dieu_3::khoan_1::0011"):
    return {
        "source_unit_id": "sourcebody:test",
        "body_sha256": "a" * 64,
        "canonical_family": "ND-166-2024::dieu_3",
        "source_group_id": "group:test",
        "chunk_id": chunk,
        "text": text,
        "heading_chain": ["Điều 3. Giải thích từ ngữ"],
        "source_md": "data/laws/workspace_v2/documents/normative/ND-166-2024.md",
        "page_start": 2,
        "page_end": 2,
        "official_symbol": symbol,
        "doc_id": doc_id,
        "source_content_hash": "b" * 64,
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "source_review_state": "verified",
        "train_admitted": True,
    }


def test_definition_question_has_exact_source_fact_and_positive():
    unit = _unit("1. Cơ sở đăng kiểm là đơn vị được cấp phép theo pháp luật.")
    questions, _ = build_questions([unit])
    assert len(questions) == 1
    row = questions[0]
    assert "cơ sở đăng kiểm" in row["query"].casefold()
    assert row["query"].endswith("?")
    assert row["required_facts"][0]["quote"] == unit["text"]
    assert row["candidates"][0]["chunk_id"] == unit["chunk_id"]
    assert row["candidates"][0]["label"] == "positive"
    assert row["topic"] == "vehicle_inspection_terminology"
    assert validate_question(row) == []


def test_complete_enumeration_is_grouped_and_keeps_every_positive():
    units = [
        _unit(
            f"4. Giấy chứng nhận kiểm định, tem kiểm định không có hiệu lực khi: {letter}) {reason}",
            chunk=f"ND-166-2024::dieu_13::khoan_4::diem_{letter}::00{i}",
        )
        for i, (letter, reason) in enumerate(
            [("a", "A."), ("b", "B."), ("c", "C."), ("d", "D."), ("dd", "Đ.")], 1
        )
    ]
    questions, audit = build_questions(units)
    assert len(questions) == 1
    assert len(questions[0]["required_facts"]) == 5
    assert len(questions[0]["candidates"]) == 5
    assert audit["grouped_complete_enumerations"] == 1


def test_incomplete_or_unadmitted_source_never_creates_question():
    unit = _unit("1. Cơ sở đăng kiểm là đơn vị được cấp phép theo pháp luật.")
    unit["train_admitted"] = False
    questions, audit = build_questions([unit])
    assert questions == []
    assert audit["rejected_source_count"] == 1


def test_question_with_fact_not_quoted_fails_closed():
    unit = _unit("1. Cơ sở đăng kiểm là đơn vị được cấp phép theo pháp luật.")
    questions, _ = build_questions([unit])
    questions[0]["required_facts"][0]["quote"] = "một nội dung không có trong nguồn"
    assert "fact_quote_not_exact_substring" in validate_question(questions[0])


def test_broader_fact_claim_than_exact_quote_fails_closed():
    unit = _unit("1. Cơ sở đăng kiểm là đơn vị được cấp phép theo pháp luật.")
    row = build_questions([unit])[0][0]
    row["required_facts"][0]["fact"] = "Tất cả cơ sở đăng kiểm đều do Sở cấp phép."
    assert "fact_claim_not_verbatim_source_quote" in validate_question(row)


def test_missing_subject_or_vague_question_fails_closed():
    unit = _unit("1. Cơ sở đăng kiểm là đơn vị được cấp phép theo pháp luật.")
    row = build_questions([unit])[0][0]
    row["query"] = "Ai làm việc?"
    assert "query_too_short_or_missing_subject" in validate_question(row)


def test_unresolved_cross_reference_cannot_be_turned_into_complete_case_list():
    unit = _unit("9. Không thực hiện kiểm định phương tiện theo điểm a khoản 1 Điều 12.", chunk="ND-166-2024::dieu_11::khoan_9::0076")
    row = build_questions([unit])[0][0]
    row["style"] = "cross_reference"
    row["query"] = "Những trường hợp nào tại Điều 12 không được kiểm định?"
    assert "cross_reference_not_resolved_for_enumeration" in validate_question(row)


def test_incomplete_enumeration_fails_closed_instead_of_emitting_partial_answer():
    units = [
        _unit(
            f"4. Giấy chứng nhận kiểm định, tem kiểm định không có hiệu lực khi: {letter}) {reason}",
            chunk=f"ND-166-2024::dieu_13::khoan_4::diem_{letter}::00{i}",
        )
        for i, (letter, reason) in enumerate(
            [("a", "A."), ("b", "B."), ("c", "C."), ("d", "D.")], 1
        )
    ]
    with pytest.raises(ValueError, match="incomplete_or_changed_enumeration"):
        build_questions(units)


def test_duplicate_canonical_query_is_rejected():
    unit = _unit("1. Cơ sở đăng kiểm là đơn vị được cấp phép theo pháp luật.")
    row = build_questions([unit])[0][0]
    duplicate = {**row, "id": "other"}
    errors = validate_question(duplicate, seen_queries={_normalize_query(row["query"])})
    assert "duplicate_normalized_query" in errors


def test_semantic_paraphrase_with_same_canonical_intent_is_rejected():
    unit = _unit("1. Cơ sở đăng kiểm là đơn vị được cấp phép theo pháp luật.")
    row = build_questions([unit])[0][0]
    paraphrase = {**row, "id": "other", "query": "Cơ sở đăng kiểm được xác định theo tiêu chí nào?"}
    errors = validate_question(paraphrase, seen_intents={row["intent"]})
    assert "duplicate_canonical_intent" in errors
