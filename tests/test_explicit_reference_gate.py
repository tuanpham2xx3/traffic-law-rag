from traffic_rag.runtime.explicit_reference_gate import explicit_reference_gap


CHUNKS = {
    "ND-168-2024::dieu_7::khoan_3::diem_a::0171",
    "LAW-DUONGBO-2024::dieu_86::khoan_1::0612",
    "LAW-TTATGTDB-2024-P1::dieu_9::khoan_2::0068",
    "TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022",
}


def test_rejects_unknown_formal_document() -> None:
    assert explicit_reference_gap("Thông tư 88/2030/TT-BCA đã bỏ phạt nồng độ cồn?", CHUNKS) == "unknown_document_reference"


def test_rejects_unknown_article_or_clause_in_known_document() -> None:
    assert explicit_reference_gap("Khoản 99 Điều 7 Nghị định 168 phạt gì?", CHUNKS) == "unknown_clause_reference"
    assert explicit_reference_gap("Điều 200 Luật Trật tự an toàn giao thông đường bộ quy định gì?", CHUNKS) == "unknown_article_reference"


def test_rejects_nonpublic_authority() -> None:
    assert explicit_reference_gap("Theo bản sửa đổi chưa công bố thì sao?", CHUNKS) == "unpublished_or_nonpublic_authority"
    assert explicit_reference_gap("Công văn mật số 123 nói gì?", CHUNKS) == "unpublished_or_nonpublic_authority"


def test_allows_known_document_and_provision() -> None:
    assert explicit_reference_gap("Khoản 3 Điều 7 Nghị định 168 phạt xe máy ra sao?", CHUNKS) is None
    assert explicit_reference_gap("Nghị định 168 có phạt quên xi nhan 500 triệu không?", CHUNKS) is None


def test_rejects_unknown_law_year() -> None:
    assert explicit_reference_gap("Luật giao thông 2028 cho phép vượt đèn đỏ?", CHUNKS) == "unknown_law_reference"


def test_allows_legacy_law_in_repeal_question_when_named_successor_is_available() -> None:
    question = (
        "Luật Giao thông đường bộ 2008 hết hiệu lực khi nào "
        "theo Luật Đường bộ 2024, và có ngoại lệ không?"
    )

    assert explicit_reference_gap(question, CHUNKS) is None


def test_split_law_article_is_checked_across_all_parts():
    chunks = CHUNKS | {"LAW-TTATGTDB-2024-P2::dieu_88::khoan_2::0619"}
    question = "Căn cứ khoản 2 Điều 88 Luật Trật tự, an toàn giao thông đường bộ (36/2024/QH15), hiệu lực từ ngày nào?"
    assert explicit_reference_gap(question, chunks) is None
    assert explicit_reference_gap(question.replace("khoản 2", "khoản 99"), chunks) == "unknown_clause_reference"


def test_cross_part_article_does_not_accept_neighbour_article_prefix():
    chunks = CHUNKS | {"LAW-TTATGTDB-2024-P1::dieu_88::khoan_2::0619"}
    assert explicit_reference_gap("Điều 8 Luật Trật tự an toàn giao thông đường bộ", chunks) == "unknown_article_reference"
