import copy

import pytest


def fixture():
    source = {"chunk_id": "date", "doc_id": "LAW-X-P2", "official_symbol": "36/2024/QH15",
              "text": "1. Luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025.",
              "heading_chain": ["Điều 88. Hiệu lực thi hành"], "page_start": 35,
              "page_end": 35, "title": "Luật mẫu", "source_pdf": "source.pdf"}
    seed = {"chunk_id": "rule", "doc_id": "LAW-X-P1", "official_symbol": "36/2024/QH15",
            "text": "Quy định về phương tiện", "validity": {
                "effective_date": "2025-01-01", "effective_date_verified": True,
                "source_chunk_ids": ["date"],
                "official_source_refs": ["https://vanban.chinhphu.vn/example"]}}
    return seed, {"rule": seed, "date": source}


def build(query="Phạt như thế nào?", as_of="2025-01-01", mutate=None):
    from traffic_rag.runtime.temporal_context import build_temporal_context
    seed, corpus = fixture()
    if mutate:
        mutate(seed, corpus)
    return build_temporal_context(query, as_of, [seed], corpus)


@pytest.mark.parametrize("query,expected", [
    ("Ngày 2024-12-31 áp dụng thế nào?", "2024-12-31"),
    ("Ngày 01/01/2025 áp dụng thế nào?", "2025-01-01"),
    ("Phạt như thế nào?", "2025-01-01"),
])
def test_explicit_day_or_supplied_as_of(query, expected):
    assert build(query)["queried_date"] == expected


def test_before_start_reports_date_only_not_current_law():
    result = build("Ngày 2024-12-31 áp dụng thế nào?")
    entry = result["entries"][0]
    assert entry["begins_on"] == "2025-01-01"
    assert entry["date_relation"] == "not_yet_started"
    assert entry["queried_before_start"] is True
    assert entry["current_applicability"] == "unknown"


def test_started_general_date_never_asserts_active():
    entry = build()["entries"][0]
    assert entry["date_relation"] == "started_by_querydate_date_only"
    assert entry["current_applicability"] == "unknown"
    witness = entry["sources"][0]
    assert witness["source_id"] == "date"
    assert witness["page_start"] == 35 and witness["page_end"] == 35
    assert witness["title"] == "Luật mẫu"
    assert witness["full_text"] == fixture()[1]["date"]["text"]


def test_wrong_body_date_does_not_rescue_metadata():
    result = build(mutate=lambda s, c: c["date"].update(text=c["date"]["text"].replace("2025", "2026")))
    assert result["entries"] == []
    assert "source_metadata_date_disagreement" in result["issues"][0]["reason"]


def test_split_document_symbol_must_match():
    result = build(mutate=lambda s, c: c["date"].update(official_symbol="35/2024/QH15"))
    assert result["entries"] == []
    assert result["issues"][0]["reason"] == "foreign_document_source"


def test_exception_is_exposed_with_unknown_scope():
    result = build(mutate=lambda s, c: c["date"].update(text=c["date"]["text"] + " Trừ khoản 2 Điều này."))
    entry = result["entries"][0]
    assert entry["exception_scope"] == "unknown"
    assert entry["exception_text_flagged"] is True
    assert entry["current_applicability"] == "unknown"


def test_missing_witness_does_not_force_refusal():
    result = build(mutate=lambda s, c: c.pop("date"))
    assert result["entries"] == []
    assert result["should_refuse"] is False
    assert result["issues"][0]["reason"] == "dangling_source_reference"


def test_multiple_query_dates_cannot_choose_one_silently():
    result = build("So sánh ngày 2024-12-31 và 01/01/2025")
    assert result["queried_date"] is None
    assert result["entries"] == []
    assert result["issues"][0]["reason"] == "multiple_query_dates"


def test_invalid_query_calendar_date_not_replaced_with_today():
    result = build("Ngày 31/02/2025 thì sao?")
    assert result["queried_date"] is None
    assert result["issues"][0]["reason"] == "invalid_query_date"


def test_ordinary_query_without_metadata_is_preserved():
    from traffic_rag.runtime.temporal_context import build_temporal_context
    assert build_temporal_context("Xin chào", "2025-01-01", [], {})["should_refuse"] is False


def test_requires_deterministic_as_of():
    with pytest.raises(ValueError):
        build(as_of="")


def test_never_mutates_source_records():
    from traffic_rag.runtime.temporal_context import build_temporal_context
    seed, corpus = fixture()
    original = copy.deepcopy(corpus)
    build_temporal_context("Ngày 01/01/2025", "2025-01-01", [seed], corpus)
    assert corpus == original
