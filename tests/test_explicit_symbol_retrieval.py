import pytest

from traffic_corpus.chunking.bm25 import build_bm25_index, parse_legal_location
from traffic_rag.runtime.retriever import _search_validity_location_locked


def make_index(extra=()):
    rows = [
        ("TT-11-2024-BGTVT", "11/2024/TT-BGTVT"),
        ("ND-166-2024", "166/2024/NĐ-CP"),
        *extra,
    ]
    return build_bm25_index([
        {"chunk_id": doc + "::effective", "doc_id": doc,
         "official_symbol": symbol, "text": "Thông tư Nghị định có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025",
         "article_path": {"article": "Điều 10"}, "heading": "Hiệu lực thi hành"}
        for doc, symbol in rows
    ])


@pytest.mark.parametrize("symbol,doc", [
    ("11/2024/TT-BGTVT", "TT-11-2024-BGTVT"),
    ("166/2024/NĐ-CP", "ND-166-2024"),
])
def test_temporal_symbol_routes_only_matching_corpus_document(symbol, doc):
    index = make_index()
    query = f"Văn bản {symbol} có hiệu lực từ ngày nào?"
    rows, filters = _search_validity_location_locked(index, query, top_k=10, query_date=None)
    assert rows
    assert {row["doc_id"] for row in rows} == {doc}
    assert filters["location_lock"]["parsed_location"]["doc_id"] == doc


@pytest.mark.parametrize("query,extra", [
    ("99/2024/TT-BGTVT có hiệu lực khi nào?", ()),
    ("Thông tư 11/2024 có hiệu lực khi nào?", (("TT-11-2024-BCA", "11/2024/TT-BCA"),)),
    ("11/2024/TT-BGTVT và 166/2024/NĐ-CP có hiệu lực khi nào?", ()),
])
def test_unknown_or_ambiguous_explicit_symbols_never_return_other_documents(query, extra):
    rows, filters = _search_validity_location_locked(make_index(extra), query, top_k=10, query_date=None)
    assert rows == []
    assert filters["location_lock"]["ambiguous"]


def test_new_document_symbol_is_resolved_from_metadata_without_alias_registration():
    index = make_index((("TT-912-2027-BXD", "912/2027/TT-BXD"),))
    parsed = parse_legal_location("Điều 10 Thông tư 912/2027/TT-BXD", documents=index["documents"])
    assert parsed["lockable"]
    assert parsed["parsed_location"]["doc_id"] == "TT-912-2027-BXD"


def test_old_index_without_official_symbol_uses_document_identity_metadata():
    index = make_index()
    for row in index["documents"]:
        row.pop("official_symbol", None)
    parsed = parse_legal_location("166/2024/NĐ-CP có hiệu lực khi nào?", documents=index["documents"])
    assert parsed["parsed_location"]["doc_id"] == "ND-166-2024"


def test_month_year_in_question_is_not_misread_as_explicit_law_symbol():
    parsed = parse_legal_location("Nghị định 168 có hiệu lực trong tháng 01/2025 không?", documents=make_index()["documents"])
    assert parsed["parsed_location"]["doc_id"] == "ND-168-2024"


def test_split_parts_of_same_law_share_a_scope_without_unrelated_documents():
    index = make_index((("LAW-TTATGTDB-2024-P1", "36/2024/QH15"),
                        ("LAW-TTATGTDB-2024-P2", "36/2024/QH15")))
    rows, filters = _search_validity_location_locked(index, "Luật 36/2024/QH15 có hiệu lực khi nào?", top_k=10, query_date=None)
    assert {row["doc_id"] for row in rows} == {"LAW-TTATGTDB-2024-P1", "LAW-TTATGTDB-2024-P2"}
    assert not filters["location_lock"]["ambiguous"]


def test_repeated_type_in_legacy_document_identity_does_not_break_symbol_resolution():
    index = make_index((("TT-238-2016-TT-BTC", ""),))
    parsed = parse_legal_location("238/2016/TT-BTC có hiệu lực khi nào?", documents=index["documents"])
    assert parsed["parsed_location"]["doc_id"] == "TT-238-2016-TT-BTC"


def test_known_source_symbol_survives_unknown_relation_target():
    index = make_index((("TT-47-2024-BGTVT", "47/2024/TT-BGTVT"),))
    parsed = parse_legal_location(
        "Thông tư 47/2024/TT-BGTVT thay thế Thông tư 85/2014/TT-BGTVT từ ngày nào?",
        documents=index["documents"],
    )
    assert parsed["parsed_location"]["doc_id"] == "TT-47-2024-BGTVT"
    assert not parsed["ambiguous"]


def test_unknown_symbol_still_fails_closed_outside_relation_query():
    index = make_index((("TT-47-2024-BGTVT", "47/2024/TT-BGTVT"),))
    parsed = parse_legal_location(
        "So sánh Thông tư 47/2024/TT-BGTVT và Thông tư 85/2014/TT-BGTVT",
        documents=index["documents"],
    )
    assert parsed["parsed_location"]["doc_id"] is None
    assert parsed["ambiguous"]


def test_known_source_survives_implicit_relation_wording():
    index = make_index((("TT-47-2024-BGTVT", "47/2024/TT-BGTVT"),))
    parsed = parse_legal_location(
        "Từ ngày Thông tư 47/2024/TT-BGTVT có hiệu lực, Thông tư 08/2023/TT-BGTVT và Điều 2 Thông tư 42/2018/TT-BGTVT được xử lý thế nào?",
        documents=index["documents"],
    )
    assert parsed["parsed_location"]["doc_id"] == "TT-47-2024-BGTVT"
    assert not parsed["ambiguous"]
