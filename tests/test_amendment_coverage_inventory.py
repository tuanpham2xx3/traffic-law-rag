from tools.data.amendment_coverage_inventory import allocate_article_first, inventory_coverage


def test_counts_legal_answer_units_not_chunks_and_excludes_forms():
    chunks = [
        {"chunk_id": "D-PART1::dieu_1::khoan_1::0001", "doc_id": "D-PART1", "text": "1. Hồ sơ gồm giấy A.", "heading_chain": ["Điều 1. Hồ sơ"]},
        {"chunk_id": "D-PART1::dieu_1::khoan_1::0002", "doc_id": "D-PART1", "text": "1. Hồ sơ gồm giấy A.", "heading_chain": ["Điều 1. Hồ sơ"]},
        {"chunk_id": "D-PART2::phu_luc::0003", "doc_id": "D-PART2", "text": "Mẫu đơn [Cần điền thông tin]", "heading_chain": ["Phụ lục Mẫu số 01"]},
    ]
    result = inventory_coverage(chunks)
    assert result["summary"]["source_files"] == 2
    assert result["summary"]["instruments"] == 1
    assert result["summary"]["normative_answer_units"] == 1
    assert result["summary"]["appendix_form_units"] == 1
    assert result["summary"]["useful_articles"] == 1


def test_taxonomy_uses_semantics_and_complexity_drives_extra_variant():
    chunks = [{"chunk_id": "X::dieu_2::khoan_1::0001", "doc_id": "X",
               "text": "Phạt tiền 10 triệu đồng nếu vi phạm, trừ trường hợp được miễn.",
               "heading_chain": ["Điều 2. Xử phạt"]}]
    result = inventory_coverage(chunks)
    unit = result["units"][0]
    assert unit["topic"] == "sanctions"
    assert unit["complexity_score"] >= 2
    assert result["summary"]["recommended_query_variants"] > 1


def test_article_first_allocation_then_complexity_extras():
    articles = [
        {"article_family": "A", "complexity_total": 1, "answer_units": 1},
        {"article_family": "B", "complexity_total": 5, "answer_units": 4},
    ]
    rows = allocate_article_first(articles, budget=3)
    assert {x["article_family"]: x["allocated_queries"] for x in rows} == {"A": 1, "B": 2}
