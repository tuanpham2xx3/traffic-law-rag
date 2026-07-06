import json
from pathlib import Path

from traffic_corpus.chunking.__main__ import _disambiguate_duplicate_ids
from traffic_corpus.chunking.bm25 import build_bm25_index, search
from traffic_corpus.chunking.lookup import build_lookup, lookup_query
from traffic_corpus.chunking.splitter import chunk_markdown_file


def _write_md(tmp_path: Path, name: str, body: str, doc_id: str = "ND-168-2024") -> Path:
    p = tmp_path / name
    p.write_text(
        "\n".join(
            [
                "---",
                f"doc_id: {doc_id}",
                "official_symbol: 168/2024/NĐ-CP" if doc_id == "ND-168-2024" else "official_symbol: 79/2024/TT-BCA",
                "title: Test title",
                "issuer: Test issuer",
                "extract_method: pdfplumber",
                "---",
                "",
                body,
            ]
        ),
        encoding="utf-8",
    )
    return p


def test_chunker_parses_article_clause_point_and_diem_dd(tmp_path):
    md = _write_md(
        tmp_path,
        "nd168.md",
        """# Chương I QUY ĐỊNH CHUNG
## Điều 6. Xử phạt người điều khiển xe
1. Phạt tiền từ 100.000 đồng đến 200.000 đồng.
a) Không chấp hành hiệu lệnh.
đ) Không đội mũ bảo hiểm.
2. Phạt tiền từ 300.000 đồng đến 400.000 đồng.
""",
    )
    chunks, warnings, articles = chunk_markdown_file(md)
    assert warnings == []
    assert articles == 1
    assert any(c.article_path.article == "Điều 6" for c in chunks)
    assert any(c.article_path.clause == "1" for c in chunks)
    assert any(c.article_path.point == "đ" for c in chunks)
    assert all(c.extract_method == "pdfplumber" for c in chunks)
    assert all(c.page_start is None and c.page_end is None for c in chunks)
    ids_first = [c.chunk_id for c in chunks]
    ids_second = [c.chunk_id for c in chunk_markdown_file(md)[0]]
    assert ids_first == ids_second


def test_chunker_keeps_table_caption_and_facts_together(tmp_path):
    md = _write_md(
        tmp_path,
        "table.md",
        """## Điều 7. Bảng thử
1. Nội dung trước bảng.
**Bảng 1**
| A | B |
| --- | --- |
| X | Y |

> Diễn giải Bảng 1: X có B=Y.
""",
    )
    chunks, _, _ = chunk_markdown_file(md)
    table_chunks = [c for c in chunks if "Bảng 1" in c.text]
    assert table_chunks
    assert "| A | B |" in table_chunks[0].text
    assert "Diễn giải Bảng 1" in table_chunks[0].text


def test_chunker_strips_page_marker_and_sets_page_span(tmp_path):
    md = _write_md(
        tmp_path,
        "pages.md",
        """<!-- tc_page: 3 method: pdfplumber -->
## Äiá»u 6. Xá»­ pháº¡t
1. Khoáº£n má»™t.
<!-- tc_page: 4 method: pdfplumber -->
2. Khoáº£n hai.
""",
    )
    chunks, warnings, articles = chunk_markdown_file(md)
    assert warnings == []
    assert articles == 1
    assert not any("tc_page" in c.text or "tc_page" in c.enriched_text for c in chunks)
    first_clause = next(c for c in chunks if c.article_path.clause == "1")
    second_clause = next(c for c in chunks if c.article_path.clause == "2")
    assert first_clause.page_start == first_clause.page_end == 3
    assert second_clause.page_start == second_clause.page_end == 4


def test_chunker_accepts_mineru_diu_article_variant(tmp_path):
    md = _write_md(
        tmp_path,
        "mineru_diu.md",
        """<!-- tc_page: 1 method: mineru -->
\u0110iu 6. X\u1eed ph\u1ea1t ng\u01b0\u1eddi \u0111i\u1ec1u khi\u1ec3n xe
1. Kho\u1ea3n m\u1ed9t.
2. Kho\u1ea3n hai.
""",
    )
    chunks, warnings, articles = chunk_markdown_file(md)
    assert warnings == []
    assert articles == 1
    assert any(c.article_path.article and c.article_path.article.endswith("6") for c in chunks)
    assert {c.article_path.clause for c in chunks} >= {"1", "2"}
    assert all(c.page_start == 1 and c.page_end == 1 for c in chunks)


def test_chunker_page_marker_does_not_split_table(tmp_path):
    md = _write_md(
        tmp_path,
        "table_page.md",
        """<!-- tc_page: 5 method: pdfplumber -->
## Äiá»u 7. Báº£ng thá»­
1. Ná»™i dung trÆ°á»›c báº£ng.
**Báº£ng 1**
<!-- tc_page: 6 method: pdfplumber -->
| A | B |
| --- | --- |
| X | Y |

> Diá»…n giáº£i Báº£ng 1: X cÃ³ B=Y.
""",
    )
    chunks, warnings, _ = chunk_markdown_file(md)
    assert warnings == []
    table_chunks = [c for c in chunks if "Báº£ng 1" in c.text]
    assert table_chunks
    assert "tc_page" not in table_chunks[0].text
    assert "| A | B |" in table_chunks[0].text
    assert table_chunks[0].page_start == 5
    assert table_chunks[0].page_end == 6


def test_chunker_fallback_without_article_warns(tmp_path):
    md = _write_md(tmp_path, "fallback.md", "Văn bản mở đầu không có Điều.")
    chunks, warnings, articles = chunk_markdown_file(md)
    assert articles == 0
    assert warnings
    assert chunks[0].level == "section_or_paragraph"
    assert chunks[0].article_path.article is None


def test_lookup_specific_and_ambiguous(tmp_path):
    md1 = _write_md(
        tmp_path,
        "nd168.md",
        """## Điều 6. Xử phạt
1. Khoản một.
2. Khoản hai.
a) Điểm a.
""",
        doc_id="ND-168-2024",
    )
    md2 = _write_md(
        tmp_path,
        "tt79.md",
        """## Điều 6. Trách nhiệm của chủ xe
1. Chủ xe kê khai.
""",
        doc_id="TT-79-2024-BCA",
    )
    chunks = [c.as_dict() for c in chunk_markdown_file(md1)[0] + chunk_markdown_file(md2)[0]]
    index = build_lookup(chunks)
    result = lookup_query(index, "khoản 2 Điều 6 Nghị định 168")
    assert result["status"] == "ok"
    assert result["matches"]
    assert all(m["doc_id"] == "ND-168-2024" for m in result["matches"])
    ambiguous = lookup_query(index, "Điều 6")
    assert ambiguous["status"] == "ambiguous"


def test_bm25_search_and_doc_filter_is_deterministic():
    chunks = [
        {
            "chunk_id": "a",
            "doc_id": "TT-79-2024-BCA",
            "topics": ["vehicle_registration_plates"],
            "doc_role": "vehicle_registration_plates",
            "text": "cấp chứng nhận đăng ký xe",
            "enriched_text": "Thông tư 79 cấp chứng nhận đăng ký xe",
        },
        {
            "chunk_id": "b",
            "doc_id": "ND-168-2024",
            "topics": ["penalty_points"],
            "doc_role": "sanctions_administrative",
            "text": "xử phạt vi phạm",
            "enriched_text": "Nghị định 168 xử phạt vi phạm",
        },
    ]
    index = build_bm25_index(chunks)
    first = search(index, "đăng ký xe", top_k=10, doc_id="TT-79-2024-BCA")
    second = search(json.loads(json.dumps(index, ensure_ascii=False)), "đăng ký xe", top_k=10, doc_id="TT-79-2024-BCA")
    assert first == second
    assert first
    assert all(r["doc_id"] == "TT-79-2024-BCA" for r in first)
def test_disambiguate_split_source_duplicate_chunk_ids():
    rows = [
        {"chunk_id": "DOC::section::0001", "source_md": "DOC__phan1.md"},
        {"chunk_id": "DOC::section::0001", "source_md": "DOC__phan2.md"},
    ]
    result = _disambiguate_duplicate_ids(rows)
    assert result[0]["chunk_id"] == "DOC::section::0001"
    assert result[1]["chunk_id"] == "DOC::section::0001::source_phan2"
    assert result[1]["chunk_id_disambiguated_from"] == "DOC::section::0001"
